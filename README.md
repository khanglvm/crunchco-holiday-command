# CrunchCo Holiday Command

## TL;DR

CrunchCo Holiday Command is an open-source supply chain operations suite for InterSystems Supply Chain Orchestrator (SCO) Community Edition (`2026.1-1.7.3`). It gives Sam at CrunchCo Distribution (`LOC-WARE-001`, Harrisburg, PA) one Monday-morning workspace to triage expiring gift-basket stock, rank late suppliers, and trigger warehouse humidity alerts before winter storm moisture ruins baked goods.

Live interactive demo: https://khanglvm.github.io/crunchco-holiday-command/

Demo video (62 seconds, 1080p, narrated): https://khanglvm.github.io/crunchco-holiday-command/demo-walkthrough.mp4

Four modules run together in one IPM package:

1. Supplier Performance Cube and Business KPIs: `CrunchCo.Analytics.Cube.SupplierOTDCube` (1,777 `SC_Data.SupplyShipment` facts) and two SCO Business KPIs (`CrunchCoSupplierOTDPct` and `CrunchCoSupplierLateShipments`). Overall on-time delivery is `59.6%` (`994/1,667` delivered), with North Pole Confections lowest at `55.6%` and Cocoa Ridge Chocolatiers highest at `67.0%`.
2. Next-Expiring Shippable Lot FEFO REST API: Native InterSystems IRIS `%CSP.REST` endpoint at `/api/crunchco/v1/inventory/next-expiring/:productId` backed by `CrunchCo.Util.FefoUtil`. It skips expired stock (`5,091` units across `8` lots) and short-shelf lots expiring within `21` days (`54` lots), then returns the next shippable lot and the dependent gift baskets from `BOM.csv`.
3. Harrisburg Warehouse Humidity Pipeline and SCO Issues: InterSystems Interoperability File Business Service (`CrunchCo.Integration.BS.HumidityService`), BPL Business Process (`CrunchCo.Integration.BP.HumidityProcess`), `WarehouseHumidityCube` (`72` facts), `WarehouseHumidityRisk` Business KPI (`13` critical storm hours), and live Open-Meteo Harrisburg (`40.2641, -76.7954`) sync. Readings at or above `65% RH` raise native SCO Issues.
4. Monday-Morning Warehouse Command UI: Zero-dependency dashboard connected to live SCO endpoints, with an automatic standalone CSV fallback and a static GitHub Pages mode. It shows expiring stock (`56.7%`), late sales orders (`2,665`), supplier OTD (`59.6%`), gift basket revenue (`$361,968`), live FEFO lot lookup, and issue triage.

![CrunchCo Holiday Command: Monday Briefing and SCO Issues](docs/screenshot-command.png)

## Bonus Table

Official InterSystems Holiday Rush Supply Chain Technology Bonus claims (only verified, implemented items are marked with `+`; unused bonus categories are left unclaimed):

| Bonus Title | Proof | Added |
| --- | --- | --- |
| Build Your Own Dataset | `scripts/generate_storm_dataset.py` builds `bonus-dataset/warehouseHumidityStorm72h.csv` (72-hour Harrisburg coastal moisture surge peaking at `84.0% RH`, `13` critical hours) and `bonus-dataset/warehouseHumidityLiveOpenMeteo.csv` (real Harrisburg Open-Meteo telemetry), ingested into `CrunchCo.Data.WarehouseHumidity` (`src/CrunchCo/Data/WarehouseHumidity.cls:1-40`) via `CrunchCo.Integration.BS.HumidityService` (`src/CrunchCo/Integration/BS/HumidityService.cls:1-44`). | + |
| Business Intelligence Visualization | Not claimed (requires Power BI or Tableau; dashboard is built in HTML/JS over SCO REST and DeepSee KPIs). | |
| Embedded Python | Not claimed (IRIS backend classes are pure ObjectScript; Python is used externally for bootstrap, dataset generation, and standalone fallback). | |
| Docker Container Usage | `docker-compose.yml` (`lines 1-46`) runs `supplychainorchestrator-community:2026.1-1.7.3`, `webgateway:2026.1`, and `command-ui`, bootstrapped by `scripts/bootstrap_sco.py` (`lines 1-136`). Verified live on IRIS 2026.1 with 0 compile errors across all 8 ObjectScript classes. | + |
| IPM Package Deployment | `module.xml` (`lines 1-22`) packages `CrunchCo.PKG` and configures `/api/crunchco/v1` (`CrunchCo.API.Rest`). Install inside IRIS (`SC` namespace) via `zpm "load /opt/crunchco"`, then verify `GET /api/crunchco/v1/health` returns `{"status":"ok","namespace":"SC"}`. | + |
| Online Demo | Live at https://khanglvm.github.io/crunchco-holiday-command/ (no login required; serves verified SCO 2026.1 outputs plus live browser Open-Meteo Harrisburg weather sync). | + |
| Implement an InterSystems Community Idea | Not claimed. | |
| Find a Bug in Supply Chain Orchestrator | Not claimed. | |
| Complete the Survey | Pending contest survey submission. | |
| First Article on Developer Community | Draft prepared at `docs/COMMUNITY_ARTICLE.md`; pending publication on `community.intersystems.com`. | |
| Second Article on Developer Community | Not claimed. | |
| Video | 62-second 1080p narrated product demo film covering Sam's Monday-morning workflow, FEFO REST API, Supplier OTD Cube, Harrisburg storm humidity pipeline, and Docker/IPM deployment at https://khanglvm.github.io/crunchco-holiday-command/demo-walkthrough.mp4 (`docs/demo-walkthrough.mp4`). | + |

## InterSystems IRIS and SCO technology inventory

Every InterSystems IRIS and SCO feature listed below is implemented directly in this repository:

| InterSystems Technology | Verified Implementation | File and Line Evidence |
| --- | --- | --- |
| InterSystems SCO Community Edition `2026.1-1.7.3` + Web Gateway | Containerized SCO runtime (`SC` namespace) paired with `webgateway:2026.1` | `docker-compose.yml:1-29`, `webgateway/CSP.ini`, `webgateway/CSP.conf` |
| DeepSee Analytics Cubes (`%DeepSee.CubeDefinition`) | `SupplierOTDCube` over `SC.Data.SupplyShipment` (1,777 facts, `rangeExpression` lateness buckets, Year/Month/Day time hierarchy) and `WarehouseHumidityCube` over `CrunchCo.Data.WarehouseHumidity` (72 facts, Normal/Elevated/Critical bands) | `src/CrunchCo/Analytics/Cube/SupplierOTDCube.cls:1-74`, `src/CrunchCo/Analytics/Cube/WarehouseHumidityCube.cls:1-46` |
| SCO Business KPIs (`/api/SC/scbi/v1/kpi/definitions`) | Three active DeepSee Business KPI definitions (`CrunchCoSupplierLateShipments`, `CrunchCoSupplierOTDPct`, `WarehouseHumidityRisk`) registered via REST | `kpis/sco-kpis.json:1-79`, `scripts/bootstrap_sco.py:94-104` |
| IRIS REST API (`%CSP.REST`) | Seven JSON routes under `/api/crunchco/v1` (`/health`, `/inventory/next-expiring/:productId`, `/inventory/fefo-matrix`, `/suppliers/performance`, `/humidity/latest`, `/humidity/ingest`, `/dashboard/summary`) with CORS enabled | `src/CrunchCo/API/Rest.cls:1-187`, `module.xml:11-19` |
| IRIS SQL (`%SQL.Statement` and Embedded `&sql`) | Parameterized FEFO lot query ordered by `expirationDate`, supplier OTD aggregation over `SC_Data.SupplyShipment`, and revenue/expiration summaries over `SC_Data.ProductInventory` and `SC_Data.SalesOrderLine` | `src/CrunchCo/Util/FefoUtil.cls:33,49,64-75`, `src/CrunchCo/API/Rest.cls:46-48,61-67,91-93,149-162` |
| IRIS Persistent Classes (`%Persistent`, `%JSON.Adaptor`) | `CrunchCo.Data.WarehouseHumidity` with unique `uidIndex`, composite `locTimeIndex`, and `%OnBeforeSave` risk classification (`Normal`, `Elevated`, `Critical`) | `src/CrunchCo/Data/WarehouseHumidity.cls:1-40` |
| InterSystems Interoperability (`Ens.BusinessService`, `Ens.BusinessProcessBPL`, `Ens.Request`) | `HumidityService` (`EnsLib.File.InboundAdapter`, `DeleteFromServer = 0`) parses CSV drops into `HumidityRequest` messages and invokes `HumidityProcess` BPL with fault handling | `src/CrunchCo/Integration/BS/HumidityService.cls:1-44`, `src/CrunchCo/Integration/BP/HumidityProcess.cls:1-46`, `src/CrunchCo/Integration/Message/HumidityRequest.cls:1-19` |
| Native SCO Issue Management (`SC.Core.Data.Internal.Issue`) | Automatic Priority 1 (`>= 75% RH`) and Priority 2 (`65-74.9% RH`) SCO Issue creation tied to `WarehouseHumidityRisk` and `LOC-WARE-001` | `src/CrunchCo/Util/FefoUtil.cls:130-153`, `src/CrunchCo/Integration/BP/HumidityProcess.cls:23-29`, `src/CrunchCo/API/Rest.cls:132-136` |
| ObjectScript Package Manager (IPM / ZPM) | Module descriptor packaging `CrunchCo.PKG` and `/api/crunchco/v1` CSP dispatch | `module.xml:1-22` |
| Atelier REST API (`/api/atelier/v1/SC`) | Automated upload and compilation of all 8 `.cls` files during container bootstrap | `scripts/bootstrap_sco.py:64-93` |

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
docker compose up -d --build
```

The included `Dockerfile` and `iris.script` automatically un-expire the default `SuperUser`/`SYS` password, register the `/api/crunchco/v1` REST web application, and compile all 8 ObjectScript classes into namespace `SC`. Wait roughly 45 seconds for IRIS to finish startup, then run `bootstrap_sco.py` to upload/compile classes via Atelier, register the 3 Business KPIs, and ingest the 72-hour storm readings:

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
