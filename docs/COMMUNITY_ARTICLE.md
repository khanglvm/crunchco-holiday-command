# Building CrunchCo Holiday Command on InterSystems Supply Chain Orchestrator (2026.1)

When I loaded CrunchCo's 17 CSV files into InterSystems Supply Chain Orchestrator Community Edition (`2026.1-1.7.3`) for the Holiday Rush contest, three operational problems jumped out immediately from the `2026-12-11` snapshot:

- `56.7%` of on-hand inventory (`69,660` of `122,783` units across `62` of `119` active lots) is already expired (`5,091` units) or expires within 21 days.
- Overall supplier on-time delivery sits at `59.6%` (`673` late deliveries out of `1,667` delivered shipments), with North Pole Confections (`SUP-0001`) down at `55.6%`.
- `2,665` of `3,620` sales orders (`$361,968.39` total value) already have committed dates past requested delivery dates, while Harrisburg, PA (`LOC-WARE-001`) faces winter moisture spikes that threaten soft cookies and candy canes.

Rather than building isolated scripts for each problem, I built **CrunchCo Holiday Command** as a single SCO package: two DeepSee BI cubes, three SCO Business KPIs, a native `%CSP.REST` FEFO lot-selection API, an Interoperability humidity ingestion pipeline, and a Monday-morning command UI.

- Repository: https://github.com/khanglvm/crunchco-holiday-command
- Live Interactive Demo: https://khanglvm.github.io/crunchco-holiday-command/

## 1. Supplier On-Time Delivery Cube and Business KPIs

`SC.Data.SupplyShipment` already stores `committedTimeOfArrival`, `actualTimeOfArrival`, `supplierId`, and `status`. To slice on-time delivery by supplier and carrier in SCO BI, I defined `CrunchCo.Analytics.Cube.SupplierOTDCube` backed by helper methods in `CrunchCo.Util.FefoUtil`:

- `GetHoursLate(committed, actual, requested)` computes `$System.SQL.Functions.DATEDIFF("hh", target, actual)`.
- A cube dimension buckets every delivered shipment into `OnTime` (`<= 0h`) or `Late` (`> 0h`) plus `NotDelivered`.
- Two SCO Business KPIs sit on top of the cube (`kpis/sco-kpis.json`):
  - `CrunchCoSupplierOTDPct` (`valueType: "percentage"` with `watchingThreshold: 75`, `warningThreshold: 65`)
  - `CrunchCoSupplierLateShipments` (count of late deliveries)

After loading all `1,777` supply shipments with `##class(SC.Core.Util.DataLoader).LoadData(...)` and building `SupplierOTDCube` in `0.283s`, querying SCO's native BI API returns:

```bash
curl -s -u "SuperUser:SYS" "http://localhost:52773/api/SC/scbi/v1/kpi/values/CrunchCoSupplierOTDPct"
# {"kpiName":"CrunchCoSupplierOTDPct","values":[{"label":"kpi","value":60,"details":{"rawValue":994,"baseValue":1667}}]}

curl -s -u "SuperUser:SYS" "http://localhost:52773/api/SC/scbi/v1/kpi/values/CrunchCoSupplierLateShipments"
# {"kpiName":"CrunchCoSupplierLateShipments","values":[{"label":"kpi","value":673}]}
```

## 2. Next-Expiring Shippable Lot FEFO REST API

Warehouse pickers do not want the raw earliest `expirationDate` in `SC_Data.ProductInventory`; they want the earliest lot that is still legal to ship. CrunchCo requires at least `21` days of remaining shelf life.

`CrunchCo.API.Rest` exposes `/api/crunchco/v1/inventory/next-expiring/:productId?asOf=2026-12-11&minShelfDays=21`. Calling `CrunchCo.Util.FefoUtil.NextExpiringLot(...)` for `PART002` (Peppermint Bark 8 oz) skips three short-shelf lots expiring between Dec 15 and Dec 30 (`3,889` units) and returns lot `1c9129bd-4003-4e36-a232-46e49e7400e1` (`1,560` units expiring `2027-01-02`, `22` days remaining), together with the gift baskets from `BOM.csv` that consume it.

## 3. Harrisburg Humidity Alerts and Automatic SCO Issues

CrunchCo's warehouse sits in Harrisburg, PA (`40.2641, -76.7954`). Soft baked goods absorb moisture quickly above `65% RH`, and anything at or above `75% RH` warrants an immediate floor alert.

I created:

- `CrunchCo.Data.WarehouseHumidity` to persist hourly observations (`observedAt`, `relativeHumidityPct`, `temperatureC`, `dewPointC`, `riskStatus`, `source`, `issueRaisedUid`).
- `CrunchCo.Integration.BS.HumidityService` and `CrunchCo.Integration.BP.HumidityProcess` to ingest CSV drops into IRIS Interoperability and call `RaiseHumidityIssue()` whenever humidity crosses `65% RH`.
- `CrunchCo.Analytics.Cube.WarehouseHumidityCube` and the `WarehouseHumidityRisk` Business KPI (`13` critical storm hours in the 72-hour Harrisburg nor'easter dataset, plus live Open-Meteo current conditions).

## Three Real IRIS 2026.1 Gotchas I Hit Along the Way

Testing every line against a real ARM64 `supplychainorchestrator-community:2026.1-1.7.3` container caught three bugs that static reading alone missed:

1. **`Accept: application/json` fails on `backend-version`**: SCO's `/api/SC/scdata/v1/backend-version` responds with `text/plain` (`1.7.3`), so sending `Accept: application/json` returns `HTTP 406 (ERROR #8757: Unexpected ACCEPT header)`. Switching the client header to `Accept: */*` fixes it cleanly.
2. **String date comparison with `'>` in ObjectScript**: Writing `If tExp '> pAsOfDate` compares numeric prefixes (`2026 '> 2026` is true!), which marked `2026-12-15` as expired relative to `2026-12-11`. Converting both dates with `$ZDateH(..., 3)` and comparing Horolog integers (`tExpH <= tAsOfH`) fixed the FEFO filter on the first recompile.
3. **Trailing slash on `SC.Core.Util.DataLoader.LoadData()`**: Passing `"/tmp/crunchco-dataset"` without a trailing `/` concatenates directly onto filenames (`crunchco-datasetproducts.csv`). Passing `"/tmp/crunchco-dataset/"` loads all tables cleanly in under three seconds.

## Try It Yourself

Check out the [live interactive demo](https://khanglvm.github.io/crunchco-holiday-command/) or run the full stack locally with Docker/Podman using the [GitHub repository](https://github.com/khanglvm/crunchco-holiday-command). Feedback and questions are welcome in the comments.
