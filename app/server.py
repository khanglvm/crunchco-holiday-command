#!/usr/bin/env python3
"""
CrunchCo Holiday Command — Unified Web & API Server (zero external dependencies).
- Proxies to live InterSystems SCO (/api/crunchco/v1 + /api/SC/scbi/v1 + /api/SC/scdata/v1)
  when SCO_BASE_URL is reachable.
- Computes identical metrics from the official CrunchCo 17-CSV dataset + bonus storm/Open-Meteo
  weather telemetry when running standalone or before SCO finishes starting.
"""
import argparse
import base64
import collections
import csv
import datetime
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_LOCAL_DATASET = ROOT / "dataset"
_FALLBACK_DATASET = ROOT.parent / "starter" / "dataset"
DEFAULT_DATASET = Path(
    os.environ.get(
        "CRUNCHCO_DATASET_DIR",
        str(_LOCAL_DATASET if _LOCAL_DATASET.exists() else _FALLBACK_DATASET),
    )
)
BONUS_DIR = ROOT / "bonus-dataset"
WEB_DIR = ROOT / "web"

SCO_BASE_URL = os.environ.get("SCO_BASE_URL", "http://localhost:52773").rstrip("/")
SCO_USER = os.environ.get("SCO_USER", "SuperUser")
SCO_PASS = os.environ.get("SCO_PASS", "SYS")
SCO_NS = os.environ.get("SCO_NAMESPACE", "SC")


def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


class CrunchCoEngine:
    def __init__(self, dataset_dir: Path, bonus_dir: Path):
        self.dataset_dir = dataset_dir
        self.bonus_dir = bonus_dir
        self.products = {r["ID"]: r for r in read_csv(dataset_dir / "products.csv")}
        self.suppliers = {r["ID"]: r for r in read_csv(dataset_dir / "suppliers.csv")}
        self.customers = {r["ID"]: r for r in read_csv(dataset_dir / "customers.csv")}
        self.locations = {r["ID"]: r for r in read_csv(dataset_dir / "locations.csv")}
        self.bom = read_csv(dataset_dir / "BOM.csv")
        self.inventory = read_csv(dataset_dir / "productInventory.csv")
        self.thresholds = {r["ProductId"]: r for r in read_csv(dataset_dir / "inventoryThresholds.csv")}
        self.supply_shipments = read_csv(dataset_dir / "supplyShipments.csv")
        self.supply_shipment_lines = read_csv(dataset_dir / "supplyShipmentLines.csv")
        self.purchase_orders = read_csv(dataset_dir / "purchaseOrders.csv")
        self.sales_orders = read_csv(dataset_dir / "salesOrders.csv")
        self.sales_order_lines = read_csv(dataset_dir / "salesOrderLines.csv")
        self.sales_shipments = read_csv(dataset_dir / "salesShipments.csv")

        # Map ingredient -> gift baskets using BOM
        self.part_to_baskets = collections.defaultdict(list)
        for row in self.bom:
            pid = row.get("ProductId")
            iid = row.get("ItemId")
            if pid and iid:
                pname = self.products.get(pid, {}).get("Name", pid)
                self.part_to_baskets[iid].append({"basketId": pid, "basketName": pname, "qtyPerBasket": float(row.get("Quantity") or 1)})

        self.humidity_readings = []
        self._load_initial_humidity()
        self.issues = self._build_initial_issues()

    def _load_initial_humidity(self):
        storm_csv = self.bonus_dir / "warehouseHumidityStorm72h.csv"
        live_csv = self.bonus_dir / "warehouseHumidityLiveOpenMeteo.csv"
        for p in (storm_csv, live_csv):
            for r in read_csv(p):
                rh = float(r.get("relativeHumidityPct") or 0)
                self.humidity_readings.append({
                    "uid": r.get("uid"),
                    "locationId": r.get("locationId", "LOC-WARE-001"),
                    "observedAt": r.get("observedAt"),
                    "relativeHumidityPct": rh,
                    "temperatureC": float(r.get("temperatureC") or 0),
                    "dewPointC": float(r.get("dewPointC") or 0),
                    "riskStatus": "Critical" if rh >= 75 else ("Elevated" if rh >= 65 else "Normal"),
                    "source": r.get("source", "Bonus Dataset"),
                })

    def _build_initial_issues(self) -> list[dict]:
        issues = []
        # 1. Humidity critical issues from storm readings
        crit_readings = [r for r in self.humidity_readings if r["relativeHumidityPct"] >= 75]
        if crit_readings:
            peak = max(crit_readings, key=lambda x: x["relativeHumidityPct"])
            issues.append({
                "uid": f"HUM-LOC-WARE-001-{peak['uid']}",
                "severity": 1,
                "status": "open",
                "triggerType": "KPI",
                "triggerObjectId": "WarehouseHumidityRisk",
                "impactedObjectType": "Location",
                "impactedObjectId": "LOC-WARE-001",
                "description": (
                    f"Winter storm humidity alert at CrunchCo Distribution Center (Harrisburg, PA): "
                    f"peak {peak['relativeHumidityPct']}% RH at {peak['observedAt']} ({len(crit_readings)} critical hours >= 75% RH). "
                    f"Soft baked goods (Butter Sugar Cookies, Gingerbread Cookies) and Candy Canes at moisture risk."
                ),
                "recommendedAction": "Enable warehouse dehumidifiers in Bay B/C, seal loading dock drafts, and prioritize FEFO packing for soft cookie lots.",
            })
        # 2. Supplier OTD issues for suppliers below 60% OTD
        for s in self.supplier_performance()["suppliers"]:
            if s["onTimeDeliveryPct"] < 60.0:
                issues.append({
                    "uid": f"SUP-OTD-{s['supplierId']}",
                    "severity": 2,
                    "status": "open",
                    "triggerType": "KPI",
                    "triggerObjectId": "CrunchCoSupplierLateShipments",
                    "impactedObjectType": "Supplier",
                    "impactedObjectId": s["supplierId"],
                    "description": (
                        f"{s['supplierName']} ({s['supplierId']}) on-time delivery dropped to {s['onTimeDeliveryPct']}% "
                        f"({s['lateCount']} of {s['deliveredCount']} shipments late; avg +{s['avgHoursLate']}h past committed date)."
                    ),
                    "recommendedAction": f"Escalate {s['inTransitCount']} in-transit shipments with {s['supplierName']} and shift urgent POs to Cocoa Ridge Chocolatiers (67.0% OTD).",
                })
        # 3. Expired / near-expiry inventory alerts
        fefo = self.fefo_matrix("2026-12-11", 21)
        expired_items = [x for x in fefo["items"] if x["summary"]["expiredQuantity"] > 0]
        if expired_items:
            tot_exp = int(sum(x["summary"]["expiredQuantity"] for x in expired_items))
            names = ", ".join(f"{x['productName']} ({int(x['summary']['expiredQuantity'])})" for x in expired_items[:4])
            issues.append({
                "uid": "INV-EXPIRED-QUARANTINE",
                "severity": 2,
                "status": "open",
                "triggerType": "FEFO",
                "triggerObjectId": "NextExpiringLotAPI",
                "impactedObjectType": "ProductInventory",
                "impactedObjectId": "LOC-WARE-001",
                "description": f"{len(expired_items)} SKUs hold {tot_exp:,} expired units on the floor as of 2026-12-11: {names}.",
                "recommendedAction": "Quarantine expired lots immediately; packers must pull exclusively from /api/crunchco/v1/inventory/next-expiring/{sku}.",
            })
        return issues

    def next_expiring_lot(self, product_id: str, as_of: str = "2026-12-11", min_shelf_days: int = 21) -> dict:
        as_of_dt = datetime.date.fromisoformat(as_of[:10])
        cutoff_dt = as_of_dt + datetime.timedelta(days=int(min_shelf_days))
        pinfo = self.products.get(product_id, {})

        lots = []
        for r in self.inventory:
            if r.get("ProductId") != product_id:
                continue
            qty = float(r.get("Quantity") or 0)
            if qty <= 0:
                continue
            exp_raw = (r.get("ExpirationDate") or "")[:10]
            if not exp_raw:
                continue
            lots.append((exp_raw, qty, r))
        lots.sort(key=lambda x: x[0])

        expired_lots, expired_qty = 0, 0.0
        too_soon_lots, too_soon_qty = 0, 0.0
        shippable_lots, shippable_qty = 0, 0.0
        next_lot = None
        skipped = []

        for exp_raw, qty, r in lots:
            exp_dt = datetime.date.fromisoformat(exp_raw)
            days_left = (exp_dt - as_of_dt).days
            if exp_dt <= as_of_dt:
                expired_lots += 1
                expired_qty += qty
                skipped.append({
                    "lotId": r["id"], "locationId": r["LocationId"], "quantity": qty,
                    "expirationDate": exp_raw, "daysRemaining": days_left, "reason": "expired"
                })
            elif exp_dt <= cutoff_dt:
                too_soon_lots += 1
                too_soon_qty += qty
                skipped.append({
                    "lotId": r["id"], "locationId": r["LocationId"], "quantity": qty,
                    "expirationDate": exp_raw, "daysRemaining": days_left, "reason": "expiring_within_min_shelf_window"
                })
            else:
                shippable_lots += 1
                shippable_qty += qty
                if next_lot is None:
                    next_lot = {
                        "lotId": r["id"], "locationId": r["LocationId"], "quantity": qty,
                        "uom": r.get("UoM", "Each"), "expirationDate": exp_raw, "daysRemaining": days_left
                    }

        thr = self.thresholds.get(product_id, {})
        return {
            "productId": product_id,
            "productName": pinfo.get("Name", product_id),
            "productType": pinfo.get("Type", ""),
            "category": pinfo.get("Category", ""),
            "asOfDate": as_of_dt.isoformat(),
            "minShelfDays": int(min_shelf_days),
            "minShippableExpirationDate": cutoff_dt.isoformat(),
            "status": "OK" if next_lot else "NO_SHIPPABLE_STOCK",
            "nextExpiringShippableLot": next_lot,
            "lowerThreshold": float(thr["LowerThreshold"]) if thr.get("LowerThreshold") else None,
            "upperThreshold": float(thr["UpperThreshold"]) if thr.get("UpperThreshold") else None,
            "usedInBaskets": self.part_to_baskets.get(product_id, []),
            "summary": {
                "shippableLots": shippable_lots,
                "shippableQuantity": round(shippable_qty, 1),
                "tooSoonLots": too_soon_lots,
                "tooSoonQuantity": round(too_soon_qty, 1),
                "expiredLots": expired_lots,
                "expiredQuantity": round(expired_qty, 1),
            },
            "skippedLots": skipped,
        }

    def fefo_matrix(self, as_of: str = "2026-12-11", min_shelf_days: int = 21) -> dict:
        pids = sorted({r["ProductId"] for r in self.inventory if r.get("ProductId")})
        items = [self.next_expiring_lot(pid, as_of, min_shelf_days) for pid in pids]
        return {"asOfDate": as_of, "minShelfDays": int(min_shelf_days), "items": items}

    def supplier_performance(self) -> dict:
        stats = collections.defaultdict(lambda: {
            "total": 0, "delivered": 0, "onTime": 0, "late": 0, "inTransit": 0, "lateHours": []
        })
        for r in self.supply_shipments:
            sid = r.get("SupplierId") or "Unknown"
            st = stats[sid]
            st["total"] += 1
            dd = (r.get("DeliveryDate") or "").strip()
            cd = (r.get("CommittedDeliveryDate") or r.get("RequestedDeliveryDate") or "").strip()
            if dd:
                st["delivered"] += 1
                try:
                    d_dt = datetime.datetime.fromisoformat(dd[:19])
                    c_dt = datetime.datetime.fromisoformat(cd[:19])
                    diff_h = (d_dt - c_dt).total_seconds() / 3600.0
                except Exception:
                    diff_h = 0.0
                if diff_h > 0:
                    st["late"] += 1
                    st["lateHours"].append(diff_h)
                else:
                    st["onTime"] += 1
            else:
                st["inTransit"] += 1

        po_val = collections.defaultdict(float)
        po_cnt = collections.defaultdict(int)
        for p in self.purchase_orders:
            sid = p.get("SupplierId")
            po_cnt[sid] += 1
            po_val[sid] += float(p.get("OrderValue") or 0)

        out = []
        for sid, st in sorted(stats.items()):
            otd = round(100.0 * st["onTime"] / st["delivered"], 1) if st["delivered"] else 0.0
            avg_late = round(sum(st["lateHours"]) / len(st["lateHours"]), 1) if st["lateHours"] else 0.0
            out.append({
                "supplierId": sid,
                "supplierName": self.suppliers.get(sid, {}).get("Name", sid),
                "totalShipments": st["total"],
                "deliveredCount": st["delivered"],
                "onTimeCount": st["onTime"],
                "lateCount": st["late"],
                "inTransitCount": st["inTransit"],
                "onTimeDeliveryPct": otd,
                "avgHoursLate": avg_late,
                "purchaseOrderCount": po_cnt[sid],
                "totalPurchaseValue": round(po_val[sid], 2),
                "riskBand": "Critical" if otd < 58 else ("Watch" if otd < 65 else "Healthy"),
            })
        out.sort(key=lambda x: x["onTimeDeliveryPct"])
        tot_deliv = sum(x["deliveredCount"] for x in out)
        tot_ot = sum(x["onTimeCount"] for x in out)
        return {
            "overallOnTimePct": round(100.0 * tot_ot / tot_deliv, 1) if tot_deliv else 0.0,
            "totalLateShipments": sum(x["lateCount"] for x in out),
            "suppliers": out,
        }

    def dashboard_summary(self, as_of: str = "2026-12-11", min_shelf_days: int = 21) -> dict:
        fefo = self.fefo_matrix(as_of, min_shelf_days)
        sup = self.supplier_performance()

        tot_qty = sum(x["summary"]["shippableQuantity"] + x["summary"]["tooSoonQuantity"] + x["summary"]["expiredQuantity"] for x in fefo["items"])
        risk_qty = sum(x["summary"]["tooSoonQuantity"] + x["summary"]["expiredQuantity"] for x in fefo["items"])
        exp_qty = sum(x["summary"]["expiredQuantity"] for x in fefo["items"])
        risk_lots = sum(x["summary"]["tooSoonLots"] + x["summary"]["expiredLots"] for x in fefo["items"])
        tot_lots = sum(x["summary"]["shippableLots"] + x["summary"]["tooSoonLots"] + x["summary"]["expiredLots"] for x in fefo["items"])

        open_so = 0
        late_so = 0
        total_so_value = 0.0
        for r in self.sales_orders:
            total_so_value += float(r.get("OrderValue") or 0)
            if r.get("Status") == "Open":
                open_so += 1
            req_d = (r.get("RequestedDeliveryDate") or "")[:10]
            com_d = (r.get("CommittedDeliveryDate") or "")[:10]
            if req_d and com_d and com_d > req_d:
                late_so += 1

        rev_map = collections.defaultdict(lambda: {"revenue": 0.0, "units": 0})
        for l in self.sales_order_lines:
            pid = l.get("ProductId")
            rev_map[pid]["revenue"] += float(l.get("Value") or 0)
            rev_map[pid]["units"] += int(float(l.get("Quantity") or 0))

        rev_by_prod = []
        for pid, v in rev_map.items():
            rev_by_prod.append({
                "productId": pid,
                "productName": self.products.get(pid, {}).get("Name", pid),
                "family": self.products.get(pid, {}).get("Family", ""),
                "revenue": round(v["revenue"], 2),
                "units": v["units"],
            })
        rev_by_prod.sort(key=lambda x: x["revenue"], reverse=True)

        storm_series = [r for r in self.humidity_readings if "Storm" in r.get("source", "")]
        live_series = [r for r in self.humidity_readings if "Open-Meteo" in r.get("source", "")]
        active_hum = storm_series if storm_series else self.humidity_readings
        peak_hum = max(active_hum, key=lambda x: x["relativeHumidityPct"]) if active_hum else None
        latest_live = live_series[0] if live_series else None

        return {
            "asOfDate": as_of,
            "minShelfDays": int(min_shelf_days),
            "warehouse": self.locations.get("LOC-WARE-001", {}),
            "kpis": {
                "expiringOrExpiredInventoryPct": round(100.0 * risk_qty / tot_qty, 1) if tot_qty else 0.0,
                "expiredOnlyUnits": int(exp_qty),
                "atRiskUnits": int(risk_qty),
                "totalUnits": int(tot_qty),
                "atRiskLots": risk_lots,
                "totalLots": tot_lots,
                "lateSalesOrders": late_so,
                "openSalesOrders": open_so,
                "totalSalesOrders": len(self.sales_orders),
                "totalSalesRevenue": round(total_so_value, 2),
                "overallSupplierOtdPct": sup["overallOnTimePct"],
                "totalLateSupplyShipments": sup["totalLateShipments"],
                "peakStormHumidityPct": peak_hum["relativeHumidityPct"] if peak_hum else None,
                "peakStormTime": peak_hum["observedAt"] if peak_hum else None,
                "liveHarrisburgHumidityPct": latest_live["relativeHumidityPct"] if latest_live else None,
                "liveHarrisburgTempC": latest_live["temperatureC"] if latest_live else None,
                "openIssuesCount": sum(1 for i in self.issues if i["status"] == "open"),
            },
            "suppliers": sup["suppliers"],
            "revenueByProduct": rev_by_prod,
            "fefoMatrix": fefo["items"],
            "humidityStormSeries": storm_series,
            "humidityLiveSeries": live_series[:24],
            "issues": self.issues,
        }

    def sync_live_weather(self) -> dict:
        url = (
            "https://api.open-meteo.com/v1/forecast?latitude=40.26407&longitude=-76.79541"
            "&current=relative_humidity_2m,temperature_2m,dew_point_2m"
            "&hourly=relative_humidity_2m,temperature_2m,dew_point_2m&forecast_days=2&timezone=America%2FNew_York"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "crunchco-holiday-command/1.0"})
        data = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
        cur = data.get("current", {})
        rh = round(float(cur.get("relative_humidity_2m", 0)), 1)
        tc = round(float(cur.get("temperature_2m", 0)), 1)
        dc = round(float(cur.get("dew_point_2m", 0)), 1)
        ts = str(cur.get("time", "")).replace("T", " ") + ":00"
        reading = {
            "uid": f"LIVE-OM-{ts.replace('-', '').replace(' ', '').replace(':', '')}",
            "locationId": "LOC-WARE-001",
            "observedAt": ts,
            "relativeHumidityPct": rh,
            "temperatureC": tc,
            "dewPointC": dc,
            "riskStatus": "Critical" if rh >= 75 else ("Elevated" if rh >= 65 else "Normal"),
            "source": "Open-Meteo Live Current (Harrisburg PA)",
        }
        self.humidity_readings.insert(0, reading)
        issue_created = None
        if rh >= 65:
            issue_created = {
                "uid": f"HUM-LIVE-{reading['uid']}",
                "severity": 1 if rh >= 75 else 2,
                "status": "open",
                "triggerType": "LiveWeather",
                "triggerObjectId": "WarehouseHumidityRisk",
                "impactedObjectType": "Location",
                "impactedObjectId": "LOC-WARE-001",
                "description": f"Live Harrisburg PA weather alert: {rh}% RH (temp {tc}C, dew point {dc}C) at {ts}. Exceeds 65% soft-goods moisture threshold.",
                "recommendedAction": "Inspect warehouse HVAC and seal drafty perimeter bays storing cookies and candy canes.",
            }
            if not any(i["uid"] == issue_created["uid"] for i in self.issues):
                self.issues.insert(0, issue_created)
        return {"ok": True, "reading": reading, "issueCreated": issue_created}


def _sco_request(method: str, path: str, body=None, timeout: float = 2.0):
    auth = base64.b64encode(f"{SCO_USER}:{SCO_PASS}".encode()).decode()
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Authorization": f"Basic {auth}", "Accept": "*/*"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{SCO_BASE_URL}{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode("utf-8", errors="replace")
        try:
            return r.status, json.loads(raw)
        except Exception:
            return r.status, raw


def try_sco_health() -> bool:
    try:
        st, _ = _sco_request("GET", f"/api/{SCO_NS}/scdata/v1/backend-version", timeout=1.5)
        return st == 200
    except Exception:
        return False


def fetch_sco_live_kpis() -> dict:
    out = {}
    for name in ("CrunchCoSupplierOTDPct", "CrunchCoSupplierLateShipments", "WarehouseHumidityRisk"):
        try:
            st, data = _sco_request("GET", f"/api/{SCO_NS}/scbi/v1/kpi/values/{name}", timeout=2.0)
            if st == 200 and isinstance(data, dict):
                vals = data.get("values") or []
                out[name] = vals[0] if vals else data
        except Exception:
            pass
    return out


def make_handler(engine: CrunchCoEngine):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def _send_json(self, obj, code=200):
            body = json.dumps(obj, indent=2).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            parsed = urllib.parse.urlparse(self.path)
            qs = urllib.parse.parse_qs(parsed.query)
            path = parsed.path
            as_of = qs.get("asOf", ["2026-12-11"])[0]
            min_days = int(qs.get("minShelfDays", ["21"])[0])

            if path == "/api/health":
                sco_live = try_sco_health()
                return self._send_json({
                    "status": "ok",
                    "scoConnected": sco_live,
                    "mode": "InterSystems SCO Live" if sco_live else "CrunchCo CSV + Open-Meteo Engine",
                    "datasetDir": str(engine.dataset_dir),
                })

            if path == "/api/dashboard/summary":
                out = engine.dashboard_summary(as_of, min_days)
                sco_live = try_sco_health()
                out["scoConnected"] = sco_live
                if sco_live:
                    out["scoLiveKpis"] = fetch_sco_live_kpis()
                return self._send_json(out)

            if path == "/api/suppliers/performance":
                return self._send_json(engine.supplier_performance())

            if path == "/api/inventory/fefo-matrix":
                return self._send_json(engine.fefo_matrix(as_of, min_days))

            if path.startswith("/api/inventory/next-expiring/"):
                pid = urllib.parse.unquote(path.split("/api/inventory/next-expiring/", 1)[1]).strip("/")
                try:
                    q = urllib.parse.urlencode({"asOf": as_of, "minShelfDays": min_days})
                    st, live_res = _sco_request("GET", f"/api/crunchco/v1/inventory/next-expiring/{urllib.parse.quote(pid)}?{q}", timeout=2.5)
                    if st == 200 and isinstance(live_res, dict) and "status" in live_res:
                        live_res["source"] = "InterSystems IRIS ObjectScript (CrunchCo.Util.FefoUtil)"
                        live_res["usedInBaskets"] = engine.part_to_baskets.get(pid, [])
                        return self._send_json(live_res)
                except Exception:
                    pass
                return self._send_json(engine.next_expiring_lot(pid, as_of, min_days))

            if path in ("/", "/index.html"):
                html_path = WEB_DIR / "index.html"
                body = html_path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            self._send_json({"error": "Not found"}, 404)

        def do_POST(self):
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            if path == "/api/humidity/sync-live":
                try:
                    res = engine.sync_live_weather()
                    try:
                        _sco_request("POST", "/api/crunchco/v1/humidity/ingest", body=res["reading"], timeout=2.5)
                        res["persistedToIris"] = True
                    except Exception:
                        res["persistedToIris"] = False
                    return self._send_json(res)
                except Exception as e:
                    return self._send_json({"ok": False, "error": str(e)}, 502)

            if path.startswith("/api/issues/") and path.endswith("/resolve"):
                uid = urllib.parse.unquote(path[len("/api/issues/"):-len("/resolve")])
                for iss in engine.issues:
                    if iss["uid"] == uid:
                        iss["status"] = "closed"
                        return self._send_json({"ok": True, "issue": iss})
                return self._send_json({"error": "Issue not found"}, 404)

            self._send_json({"error": "Not found"}, 404)

    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args()
    engine = CrunchCoEngine(DEFAULT_DATASET, BONUS_DIR)
    srv = ThreadingHTTPServer((args.host, args.port), make_handler(engine))
    print(f"CrunchCo Holiday Command listening on http://{args.host}:{args.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
