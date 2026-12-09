#!/usr/bin/env python3
"""
Bonus Dataset Generator: CrunchCo Harrisburg Winter Storm Humidity & Rush-Order Scenario.
Generates deterministic 72-hour hourly warehouse humidity telemetry (Dec 11-14, 2026) for
LOC-WARE-001 (Harrisburg, PA 40.264070, -76.795410) featuring a coastal nor'easter moisture surge
reaching 82.4% RH, plus optional live Open-Meteo Harrisburg weather fetch.
"""
import csv
import datetime
import json
import math
import urllib.request
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "bonus-dataset"
HARRISBURG_LAT = 40.264070
HARRISBURG_LON = -76.795410


def generate_storm_humidity_csv(out_path: Path) -> list[dict]:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    start = datetime.datetime(2026, 12, 11, 6, 0, 0)
    rows = []
    for h in range(72):
        ts = start + datetime.timedelta(hours=h)
        # Baseline 51% RH; winter nor'easter ramps in hours 24..54 peaking at 82.4% RH
        storm = 0.0
        if 18 <= h <= 60:
            storm = 31.4 * math.exp(-((h - 40) ** 2) / (2 * 9.5 ** 2))
        diurnal = 3.2 * math.sin((h - 6) * math.pi / 12.0)
        rh = round(min(94.0, max(42.0, 50.5 + storm + diurnal)), 1)
        temp_c = round(2.4 + 2.8 * math.sin((h - 9) * math.pi / 12.0) - (1.8 if 28 <= h <= 52 else 0.0), 1)
        # Magnus approximation for dew point
        a, b = 17.625, 243.04
        gamma = math.log(rh / 100.0) + (a * temp_c) / (b + temp_c)
        dew_c = round((b * gamma) / (a - gamma), 1)
        rows.append({
            "uid": f"HUM-PA-{ts.strftime('%Y%m%d%H')}",
            "locationId": "LOC-WARE-001",
            "observedAt": ts.strftime("%Y-%m-%d %H:%M:%S"),
            "relativeHumidityPct": rh,
            "temperatureC": temp_c,
            "dewPointC": dew_c,
            "source": "Harrisburg Winter Storm Scenario (Bonus Dataset)",
        })

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return rows


def fetch_live_open_meteo() -> list[dict]:
    url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={HARRISBURG_LAT}&longitude={HARRISBURG_LON}"
        "&hourly=relative_humidity_2m,temperature_2m,dew_point_2m&forecast_days=2&timezone=America%2FNew_York"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "crunchco-holiday-command/1.0"})
    data = json.loads(urllib.request.urlopen(req, timeout=15).read().decode("utf-8"))
    hourly = data.get("hourly", {})
    times = hourly.get("time", [])
    rhs = hourly.get("relative_humidity_2m", [])
    temps = hourly.get("temperature_2m", [])
    dews = hourly.get("dew_point_2m", [])
    out = []
    for t, rh, tc, dc in zip(times[:48], rhs[:48], temps[:48], dews[:48]):
        ts = t.replace("T", " ") + ":00"
        out.append({
            "uid": f"OM-PA-{t.replace('-', '').replace('T', '').replace(':', '')}",
            "locationId": "LOC-WARE-001",
            "observedAt": ts,
            "relativeHumidityPct": round(float(rh), 1),
            "temperatureC": round(float(tc), 1),
            "dewPointC": round(float(dc), 1),
            "source": "Open-Meteo Live Forecast (Harrisburg PA)",
        })
    return out


if __name__ == "__main__":
    csv_path = OUT_DIR / "warehouseHumidityStorm72h.csv"
    rows = generate_storm_humidity_csv(csv_path)
    elev = sum(1 for r in rows if 65 <= r["relativeHumidityPct"] < 75)
    crit = sum(1 for r in rows if r["relativeHumidityPct"] >= 75)
    peak = max(rows, key=lambda r: r["relativeHumidityPct"])
    print(f"Wrote {len(rows)} rows to {csv_path} | elevated(65-74%)={elev} | critical(>=75%)={crit} | peak={peak['relativeHumidityPct']}% at {peak['observedAt']}")
    try:
        live = fetch_live_open_meteo()
        live_path = OUT_DIR / "warehouseHumidityLiveOpenMeteo.csv"
        with open(live_path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(live[0].keys()))
            w.writeheader()
            w.writerows(live)
        lpeak = max(live, key=lambda r: r["relativeHumidityPct"])
        print(f"Fetched {len(live)} live Open-Meteo Harrisburg hours -> {live_path} | peak={lpeak['relativeHumidityPct']}% at {lpeak['observedAt']}")
    except Exception as e:
        print(f"Live Open-Meteo optional fetch skipped: {e}")
