# CrunchCo Holiday Command

## TL;DR

CrunchCo Holiday Command is an open-source supply chain operations suite for InterSystems Supply Chain Orchestrator (SCO) Community Edition (`2026.1-1.7.3`). It gives CrunchCo Distribution (`LOC-WARE-001`, Harrisburg, PA) a single Monday-morning tool to triage expiring gift-basket stock, rank late suppliers, and alert warehouse staff before winter storm humidity ruins baked goods.

**Live Interactive Demo (GitHub Pages):** https://khanglvm.github.io/crunchco-holiday-command/

Four integrated modules ship in one package:

1. **Supplier Performance Cube and Business KPIs**: `CrunchCo.Analytics.Cube.SupplierOTDCube` (built over `1,777` `SC_Data.SupplyShipment` facts) plus two native SCO Business KPIs (`CrunchCoSupplierOTDPct` and `CrunchCoSupplierLateShipments`). Overall on-time delivery sits at `59.6%` (`994/1,667` delivered), with North Pole Confections worst at `55.6%` and Cocoa Ridge Chocolatiers best at `67.0%`.
2. **Next-Expiring Shippable Lot FEFO REST API**: Native InterSystems IRIS `%CSP.REST` service at `/api/crunchco/v1/inventory/next-expiring/:productId` backed by `CrunchCo.Util.FefoUtil`. It skips expired stock (`5,091` units across `8` lots) and short-shelf lots expiring within `21` days (`54` lots), returning the next shippable lot and the gift baskets in `BOM.csv` that depend on it.
3. **Harrisburg Warehouse Humidity Pipeline and SCO Issues**: InterSystems Interoperability File Business Service (`CrunchCo.Integration.BS.HumidityService`), BPL Business Process (`CrunchCo.Integration.BP.HumidityProcess`), `WarehouseHumidityCube` (`72` facts), `WarehouseHumidityRisk` Business KPI (`13` critical storm hours), and live Open-Meteo Harrisburg (`40.2641, -76.7954`) sync. Readings at or above `65% RH` automatically raise native SCO Issues.
4. **Monday-Morning Warehouse Command UI**: Zero-dependency dashboard wired directly to live SCO endpoints (with an automatic standalone CSV fallback and a static GitHub Pages interactive mode). Displays expiring stock (`56.7%`), late sales orders (`2,665`), supplier OTD (`59.6%`), gift basket revenue (`$361,968`), live FEFO lot lookup, and one-click issue resolution.

![CrunchCo Holiday Command - Monday Briefing and SCO Issues](docs/screenshot-command.png)

## Bonus Table

| Bonus Category | Claimed | Implementation Details |
| --- | --- | --- |
| Custom Input Dataset | Yes | `scripts/generate_storm_dataset.py` builds `bonus-dataset/warehouseHumidityStorm72h.csv` (72-hour Harrisburg coastal moisture surge peaking at `84.0% RH`, `13` critical hours) and `bonus-dataset/warehouseHumidityLiveOpenMeteo.csv` (real Harrisburg Open-Meteo telemetry). |
| IPM / ZPM Package | Yes | `module.xml` packages `CrunchCo.PKG` and configures the `/api/crunchco/v1` CSP REST dispatch class (`CrunchCo.API.Rest`). |
| Docker / Podman Setup | Yes | `docker-compose.yml` runs native ARM64/AMD64 `supplychainorchestrator-community:2026.1-1.7.3`, `webgateway:2026.1`, and the Command UI container. Verified live on IRIS 2026.1 (`0` compile errors across all 8 ObjectScript classes). |
| Online Interactive Demo | Yes | Hosted at https://khanglvm.github.io/crunchco-holiday-command/ using verified SCO 2026.1 outputs plus live browser Open-Meteo Harrisburg weather sync. |
| Demo Video (under 5 min) | Yes | 32-second 1080p walkthrough at [docs/demo-walkthrough.mp4](https://khanglvm.github.io/crunchco-holiday-command/demo-walkthrough.mp4) showing all four live SCO-connected workflows. |
| InterSystems Community Article | Yes | Full technical walkthrough included in [docs/COMMUNITY_ARTICLE.md](docs/COMMUNITY_ARTICLE.md). |

## Screenshots

| FEFO Next-Expiring Lot API (`CrunchCo.Util.FefoUtil`) | Supplier OTD Scorecard (`SupplierOTDCube`) |
| --- | --- |
| ![FEFO Lookup](docs/screenshot-fefo.png) | ![Supplier OTD](docs/screenshot-suppliers.png) |

![Harrisburg 72-Hour Storm Humidity Profile](docs/screenshot-humidity.png)

## Architecture

```
CrunchCo 17 CSVs + Bonus 72h Storm & Live Open-Meteo Harrisburg Feed
                         |
                         v
   +----------------------------------------------------+
   | InterSystems Supply Chain Orchestrator (NS: SC)    |
   |  - SC_Data.* (loaded via SC.Core.Util.DataLoader)  |
   |  - CrunchCo.Data.WarehouseHumidity                 |
   |  - CrunchCo.Analytics.Cube.SupplierOTDCube (1777)  |
   |  - CrunchCo.Analytics.Cube.WarehouseHumidityCube   |
   |  - CrunchCo.Integration.{BS,BP,Message}.Humidity*  |
   |  - CrunchCo.API.Rest (/api/crunchco/v1)            |
   |  - Business KPIs (/api/SC/scbi/v1/kpi/definitions) |
   +----------------------------------------------------+
                         |
                         v
   CrunchCo Holiday Command Dashboard (http://localhost:8080)
```

## Quick Start

### Prerequisites

- Docker or Podman (ARM64 and AMD64 supported natively by `supplychainorchestrator-community:2026.1-1.7.3`)
- Python 3.10+ (standard library only, zero pip installs)
- Git

### 1. Clone the Repo and Starter Dataset

```bash
git clone https://github.com/khanglvm/crunchco-holiday-command.git
cd crunchco-holiday-command
git clone --depth=1 https://github.com/isc-chlangle/sc-developer-contest-setup.git ../starter
```

### 2. Generate the Bonus Harrisburg Weather Dataset

```bash
python3 scripts/generate_storm_dataset.py
```

### 3. Start InterSystems SCO Community Edition

```bash
docker compose up -d
```

Wait roughly 45 seconds for IRIS to finish startup, load the 17 CrunchCo CSVs via `##class(SC.Core.Util.DataLoader).LoadData(...)`, then upload and compile all 8 ObjectScript classes, register the 3 Business KPIs, and ingest the 72-hour storm readings:

```bash
python3 scripts/bootstrap_sco.py --base-url http://localhost:52773 --user SuperUser --password SYS --namespace SC
```

Or install inside an IRIS terminal via IPM/ZPM:

```objectscript
zn "SC"
zpm "load /opt/crunchco"
```

### 4. Verified Live IRIS 2026.1-1.7.3 Responses

Native SCO DeepSee Business KPI queries:

```bash
curl -s -u "SuperUser:SYS" "http://localhost:52773/api/SC/scbi/v1/kpi/values/CrunchCoSupplierOTDPct"
# {"kpiName":"CrunchCoSupplierOTDPct","values":[{"label":"kpi","value":60,"details":{"rawValue":994,"baseValue":1667}}]}

curl -s -u "SuperUser:SYS" "http://localhost:52773/api/SC/scbi/v1/kpi/values/CrunchCoSupplierLateShipments"
# {"kpiName":"CrunchCoSupplierLateShipments","values":[{"label":"kpi","value":673}]}

curl -s -u "SuperUser:SYS" "http://localhost:52773/api/SC/scbi/v1/kpi/values/WarehouseHumidityRisk"
# {"kpiName":"WarehouseHumidityRisk","values":[{"label":"kpi","value":13}]}
```

Native ObjectScript FEFO endpoint (`PART002`, Peppermint Bark 8 oz, `asOf=2026-12-11`, `minShelfDays=21`):

```bash
curl -s -u "SuperUser:SYS" "http://localhost:52773/api/crunchco/v1/inventory/next-expiring/PART002?asOf=2026-12-11&minShelfDays=21"
```

It skips three short-shelf lots expiring between Dec 15 and Dec 30 (`3,889` units) and returns lot `1c9129bd-4003-4e36-a232-46e49e7400e1` (`1,560` units expiring `2027-01-02`, `22` days remaining).

### Running Standalone Without Docker

You can run the full CrunchCo analytics, FEFO lookup, live Open-Meteo Harrisburg sync, and dashboard using only Python 3:

```bash
CRUNCHCO_DATASET_DIR=../starter/dataset python3 app/server.py --port 8080
```

Run the automated test suite (`5/5` passing):

```bash
python3 -m unittest discover -s tests -v
```

## Key Findings from the CrunchCo Snapshot (2026-12-11)

- **Expiring Inventory**: `56.7%` of on-hand units (`69,660` of `122,783` units across `62` of `119` active lots) are already expired (`5,091` units across `8` lots) or expire within `21` days (`54` lots).
- **Supplier Reliability**: Overall supplier OTD is `59.6%` (`673` late deliveries out of `1,667` delivered). North Pole Confections (`SUP-0001`, `55.6%` OTD, `135` late) and Golden Oven Bakery (`SUP-0002`, `56.5%` OTD, `127` late) account for the largest holiday bottlenecks.
- **Sales Order Exposure**: `2,665` of `3,620` sales orders (`$361,968.39` total revenue; Winter Wonderland Grand Basket `PROD007` leads at `$79,641.15`) have committed dates past requested dates, with `400` orders still open.
- **Warehouse Humidity Risk**: The Harrisburg, PA (`40.2641, -76.7954`) winter storm feed peaks at `84.0% RH` (`13` critical hours at or above `75% RH`), triggering Priority 1 SCO Issues to protect cookies, gingerbread, and candy canes.

## License

MIT. See [LICENSE](LICENSE).
