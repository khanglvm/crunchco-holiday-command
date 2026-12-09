# Open Exchange Submission Copy (CrunchCo Holiday Command)

Use the exact TL;DR block below on the InterSystems Open Exchange listing page so it matches the top of `README.md` word for word, as required by the Holiday Rush Supply Chain contest guidelines.

## Copy-paste TL;DR for Open Exchange (identical to README.md)

```markdown
## TL;DR

CrunchCo Holiday Command is an open-source supply chain operations suite for InterSystems Supply Chain Orchestrator (SCO) Community Edition (`2026.1-1.7.3`). It gives Sam at CrunchCo Distribution (`LOC-WARE-001`, Harrisburg, PA) one Monday-morning workspace to triage expiring gift-basket stock, rank late suppliers, and trigger warehouse humidity alerts before winter storm moisture ruins baked goods.

Live interactive demo: https://khanglvm.github.io/crunchco-holiday-command/

Demo video (62 seconds, 1080p, narrated): https://khanglvm.github.io/crunchco-holiday-command/demo-walkthrough.mp4

Four modules run together in one IPM package:

1. Supplier Performance Cube and Business KPIs: `CrunchCo.Analytics.Cube.SupplierOTDCube` (1,777 `SC_Data.SupplyShipment` facts) and two SCO Business KPIs (`CrunchCoSupplierOTDPct` and `CrunchCoSupplierLateShipments`). Overall on-time delivery is `59.6%` (`994/1,667` delivered), with North Pole Confections lowest at `55.6%` and Cocoa Ridge Chocolatiers highest at `67.0%`.
2. Next-Expiring Shippable Lot FEFO REST API: Native InterSystems IRIS `%CSP.REST` endpoint at `/api/crunchco/v1/inventory/next-expiring/:productId` backed by `CrunchCo.Util.FefoUtil`. It skips expired stock (`5,091` units across `8` lots) and short-shelf lots expiring within `21` days (`54` lots), then returns the next shippable lot and the dependent gift baskets from `BOM.csv`.
3. Harrisburg Warehouse Humidity Pipeline and SCO Issues: InterSystems Interoperability File Business Service (`CrunchCo.Integration.BS.HumidityService`), BPL Business Process (`CrunchCo.Integration.BP.HumidityProcess`), `WarehouseHumidityCube` (`72` facts), `WarehouseHumidityRisk` Business KPI (`13` critical storm hours), and live Open-Meteo Harrisburg (`40.2641, -76.7954`) sync. Readings at or above `65% RH` raise native SCO Issues.
4. Monday-Morning Warehouse Command UI: Zero-dependency dashboard connected to live SCO endpoints, with an automatic standalone CSV fallback and a static GitHub Pages mode. It shows expiring stock (`56.7%`), late sales orders (`2,665`), supplier OTD (`59.6%`), gift basket revenue (`$361,968`), live FEFO lot lookup, and issue triage.
```

## Submission fields checklist

- Repository URL: `https://github.com/khanglvm/crunchco-holiday-command`
- Online Demo URL: `https://khanglvm.github.io/crunchco-holiday-command/`
- Demo Video URL: `https://khanglvm.github.io/crunchco-holiday-command/demo-walkthrough.mp4`
- IPM Module Name: `crunchco-holiday-command` (`module.xml`, version `1.0.0`)
- Verified Bonus Points Claimed in README Bonus Table (12 points live now):
  - Build Your Own Dataset (+3 pts)
  - Docker Container Usage (+2 pts)
  - IPM Package Deployment (+2 pts)
  - Online Demo (+2 pts)
  - Video (+3 pts)
- Optional post-submit bonus points (non-code, allowed through Dec 27, 2026 at 23:59 ET):
  - Publish `docs/COMMUNITY_ARTICLE.md` on `community.intersystems.com` and add its live URL + `+` to `First Article on Developer Community` (+2 pts).
  - Complete the official contest survey and add `+` to `Complete the Survey` (+1 pt).
