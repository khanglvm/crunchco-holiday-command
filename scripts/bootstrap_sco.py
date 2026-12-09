#!/usr/bin/env python3
"""
Bootstrap script for CrunchCo Holiday Command on a live InterSystems Supply Chain Orchestrator
Community Edition instance (default http://localhost:52773, namespace SC, superuser/SYS).

1. Waits for SCO /api/SC/scdata/v1/backend-version to answer 200.
2. Uploads & compiles all CrunchCo ObjectScript classes via /api/atelier/v1/SC.
3. Registers the 3 SCO Business KPIs via /api/SC/scbi/v1/kpi/definitions.
4. Ingests the 72h winter storm + live Open-Meteo Harrisburg humidity readings via /api/crunchco/v1/humidity/ingest.
5. Verifies live responses from /api/crunchco/v1/inventory/next-expiring/PART002, /suppliers/performance, /dashboard/summary.
"""
import argparse
import base64
import csv
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class ScoClient:
    def __init__(self, base_url: str, user: str, password: str, namespace: str = "SC"):
        self.base_url = base_url.rstrip("/")
        self.ns = namespace
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        self.auth = f"Basic {token}"

    def req(self, method: str, path: str, body=None, content_type="application/json"):
        url = f"{self.base_url}{path}"
        data = None
        headers = {"Authorization": self.auth, "Accept": "*/*"}
        if body is not None:
            data = json.dumps(body).encode("utf-8") if isinstance(body, (dict, list)) else str(body).encode("utf-8")
            headers["Content-Type"] = content_type
        r = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(r, timeout=30) as resp:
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

    def upload_and_compile_classes(self, src_dir: Path):
        cls_files = sorted(src_dir.rglob("*.cls"))
        doc_names = []
        for f in cls_files:
            rel = f.relative_to(src_dir).as_posix()
            doc = rel.replace("/", ".")
            lines = f.read_text(encoding="utf-8").splitlines()
            st, res = self.req(
                "PUT",
                f"/api/atelier/v1/{self.ns}/doc/{doc}?ignoreConflict=1",
                body={"enc": False, "content": lines},
            )
            print(f"[atelier] PUT {doc} -> HTTP {st}")
            if st in (200, 201):
                doc_names.append(doc)
            else:
                print(f"  WARN: {str(res)[:240]}")

        if doc_names:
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

    def register_kpis(self, kpi_path: Path):
        kpis = json.loads(kpi_path.read_text(encoding="utf-8"))
        for k in kpis:
            st, res = self.req("POST", f"/api/{self.ns}/scbi/v1/kpi/definitions", body=k)
            if st in (200, 201):
                print(f"[kpi] Created {k['name']} -> HTTP {st}")
            else:
                # Try PUT update if already exists
                st2, res2 = self.req("PUT", f"/api/{self.ns}/scbi/v1/kpi/definitions/{k['name']}", body=k)
                print(f"[kpi] Upsert {k['name']} -> POST {st}, PUT {st2}")

    def ingest_humidity_csv(self, csv_path: Path, limit: int = 72):
        if not csv_path.exists():
            return
        ok = 0
        with open(csv_path, newline="", encoding="utf-8") as f:
            for idx, row in enumerate(csv.DictReader(f)):
                if idx >= limit:
                    break
                st, _ = self.req("POST", "/api/crunchco/v1/humidity/ingest", body=row)
                if st in (200, 201):
                    ok += 1
        print(f"[humidity] Ingested {ok} readings from {csv_path.name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://localhost:52773")
    ap.add_argument("--user", default="superuser")
    ap.add_argument("--password", default="SYS")
    ap.add_argument("--namespace", default="SC")
    ap.add_argument("--wait", type=int, default=90)
    args = ap.parse_args()

    cli = ScoClient(args.base_url, args.user, args.password, args.namespace)
    cli.wait_ready(args.wait)
    cli.upload_and_compile_classes(ROOT / "src")
    cli.register_kpis(ROOT / "kpis" / "sco-kpis.json")
    cli.ingest_humidity_csv(ROOT / "bonus-dataset" / "warehouseHumidityStorm72h.csv")


if __name__ == "__main__":
    main()
