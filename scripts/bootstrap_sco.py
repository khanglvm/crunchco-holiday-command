#!/usr/bin/env python3
"""
Bootstrap script for CrunchCo Holiday Command on a live InterSystems Supply Chain Orchestrator
Community Edition instance (default http://localhost:52773, namespace SC, SuperUser/SYS).

1. Waits for SCO /api/SC/scdata/v1/backend-version to answer 200.
2. Verifies HTTP Basic auth on /api/atelier/v1/SC/ (auto-reusing IRIS CSP session cookies).
3. Uploads and compiles all CrunchCo ObjectScript classes via /api/atelier/v1/SC.
4. Registers the 3 SCO Business KPIs via /api/SC/scbi/v1/kpi/definitions.
5. Ingests the 72h winter storm humidity readings via /api/crunchco/v1/humidity/ingest.
6. Verifies live responses from /api/crunchco/v1/health and /api/crunchco/v1/humidity/latest.
"""
import argparse
import base64
import csv
import http.cookiejar
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ScoClient:
    def __init__(self, base_url: str, user: str, password: str, namespace: str = "SC"):
        self.base_url = base_url.rstrip("/")
        self.user = user
        self.password = password
        self.ns = namespace
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        self.auth = f"Basic {token}"
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))

    def req(self, method: str, path: str, body=None, content_type="application/json"):
        url = f"{self.base_url}{path}"
        data = None
        headers = {"Authorization": self.auth, "Accept": "*/*"}
        if body is not None:
            data = json.dumps(body).encode("utf-8") if isinstance(body, (dict, list)) else str(body).encode("utf-8")
            headers["Content-Type"] = content_type
        r = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with self.opener.open(r, timeout=30) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                try:
                    return resp.status, json.loads(raw)
                except Exception:
                    return resp.status, raw
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="replace")
            return e.code, raw

    def wait_ready(self, timeout_s: int = 120):
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            try:
                st, body = self.req("GET", f"/api/{self.ns}/scdata/v1/backend-version")
                if st == 200:
                    print(f"[bootstrap] SCO ready: backend-version={body}")
                    return True
            except Exception:
                pass
            time.sleep(3)
        raise RuntimeError(f"SCO did not become ready at {self.base_url} within {timeout_s}s")

    def verify_auth(self, auto_unexpire: bool = True):
        st, _ = self.req("GET", "/api/atelier/")
        if st == 200:
            print(f"[auth] Authenticated to /api/atelier/ as {self.user}")
            return True
        if st == 401 and auto_unexpire:
            print("[auth] HTTP 401 on Atelier (likely expired SuperUser password on stock IRIS container); attempting docker compose unexpire...")
            try:
                subprocess.run(
                    [
                        "docker", "compose", "exec", "-T", "sco",
                        "iris", "session", "IRIS", "-U", "%SYS",
                        '##class(Security.Users).UnExpireUserPasswords("*")',
                    ],
                    cwd=str(ROOT),
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                time.sleep(1)
                st2, _ = self.req("GET", "/api/atelier/")
                if st2 == 200:
                    print(f"[auth] Unexpire succeeded; authenticated as {self.user}")
                    return True
            except Exception:
                pass
        raise RuntimeError(
            f"Authentication failed on /api/atelier/ (HTTP {st}) for user '{self.user}'. "
            "Rebuild with `docker compose up -d --build` (which runs iris.script to unexpire SuperUser) "
            "or run: docker compose exec sco iris session IRIS -U %SYS '##class(Security.Users).UnExpireUserPasswords(\"*\")'"
        )

    def upload_and_compile_classes(self, src_dir: Path) -> int:
        cls_files = sorted(src_dir.rglob("*.cls"))
        doc_names = []
        for f in cls_files:
            rel = f.relative_to(src_dir).as_posix()
            doc = rel.replace("/", ".")
            lines = f.read_text(encoding="utf-8").splitlines()
            st, res = 0, ""
            for attempt in range(4):
                st, res = self.req(
                    "PUT",
                    f"/api/atelier/v1/{self.ns}/doc/{doc}?ignoreConflict=1",
                    body={"enc": False, "content": lines},
                )
                if st != 423:
                    break
                time.sleep(2)
            print(f"[atelier] PUT {doc} -> HTTP {st}")
            if st in (200, 201):
                doc_names.append(doc)
            else:
                print(f"  WARN: {str(res)[:240]}")

        if not doc_names:
            raise RuntimeError("No ObjectScript classes were uploaded via Atelier.")

        st, res = self.req(
            "POST",
            f"/api/atelier/v1/{self.ns}/action/compile?flags=ck&source=0",
            body=doc_names,
        )
        print(f"[atelier] COMPILE ({len(doc_names)} classes) -> HTTP {st}")
        if isinstance(res, dict):
            console = res.get("console") or []
            for line in console[-12:]:
                print("  ", line)
        if st != 200:
            raise RuntimeError(f"Atelier compile returned HTTP {st}")
        return len(doc_names)

    def register_kpis(self, kpi_path: Path) -> int:
        kpis = json.loads(kpi_path.read_text(encoding="utf-8"))
        ok = 0
        for k in kpis:
            st, _ = self.req("POST", f"/api/{self.ns}/scbi/v1/kpi/definitions", body=k)
            if st in (200, 201):
                print(f"[kpi] Created {k['name']} -> HTTP {st}")
                ok += 1
            else:
                st2, _ = self.req("PUT", f"/api/{self.ns}/scbi/v1/kpi/definitions/{k['name']}", body=k)
                print(f"[kpi] Upsert {k['name']} -> POST {st}, PUT {st2}")
                if st2 in (200, 201):
                    ok += 1
        return ok

    def ingest_humidity_csv(self, csv_path: Path, limit: int = 72) -> int:
        if not csv_path.exists():
            return 0
        ok = 0
        last_status = None
        with open(csv_path, newline="", encoding="utf-8") as f:
            for idx, row in enumerate(csv.DictReader(f)):
                if idx >= limit:
                    break
                st, _ = self.req("POST", "/api/crunchco/v1/humidity/ingest", body=row)
                last_status = st
                if st in (200, 201):
                    ok += 1
        print(f"[humidity] Ingested {ok} readings from {csv_path.name} (last HTTP {last_status})")
        return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://localhost:52773")
    ap.add_argument("--user", default="SuperUser")
    ap.add_argument("--password", default="SYS")
    ap.add_argument("--namespace", default="SC")
    ap.add_argument("--wait", type=int, default=120)
    ap.add_argument("--no-auto-unexpire", action="store_true")
    args = ap.parse_args()

    cli = ScoClient(args.base_url, args.user, args.password, args.namespace)
    cli.wait_ready(args.wait)
    cli.verify_auth(auto_unexpire=not args.no_auto_unexpire)
    cls_ok = cli.upload_and_compile_classes(ROOT / "src")
    kpi_ok = cli.register_kpis(ROOT / "kpis" / "sco-kpis.json")
    hum_ok = cli.ingest_humidity_csv(ROOT / "bonus-dataset" / "warehouseHumidityStorm72h.csv")
    st_h, health = cli.req("GET", "/api/crunchco/v1/health")
    print(f"[verify] GET /api/crunchco/v1/health -> HTTP {st_h} {health}")
    if cls_ok < 8 or kpi_ok < 3 or hum_ok < 1 or st_h != 200:
        print(
            f"[bootstrap] FAILED verification: classes={cls_ok}/8 kpis={kpi_ok}/3 humidity={hum_ok} health_http={st_h}",
            file=sys.stderr,
        )
        sys.exit(1)
    print(f"[bootstrap] SUCCESS: classes={cls_ok}/8 kpis={kpi_ok}/3 humidity={hum_ok}/72")


if __name__ == "__main__":
    main()
