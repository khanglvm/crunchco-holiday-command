/// Native InterSystems IRIS %CSP.REST dispatch class for CrunchCo Holiday Command.
/// Mount at /api/crunchco/v1 in namespace SC.
Class CrunchCo.API.Rest Extends %CSP.REST
{

Parameter HandleCorsRequest = 1;

Parameter CONTENTTYPE = "application/json";

XData UrlMap [ XMLNamespace = "http://www.intersystems.com/urlmap" ]
{
<Routes>
  <Route Url="/health" Method="GET" Call="Health"/>
  <Route Url="/inventory/next-expiring/:productId" Method="GET" Call="GetNextExpiringLot"/>
  <Route Url="/inventory/fefo-matrix" Method="GET" Call="GetFefoMatrix"/>
  <Route Url="/suppliers/performance" Method="GET" Call="GetSupplierPerformance"/>
  <Route Url="/humidity/latest" Method="GET" Call="GetLatestHumidity"/>
  <Route Url="/humidity/ingest" Method="POST" Call="IngestHumidity"/>
  <Route Url="/dashboard/summary" Method="GET" Call="GetDashboardSummary"/>
</Routes>
}

ClassMethod Health() As %Status
{
    Set tObj = {"status":"ok","service":"crunchco-holiday-command","namespace":($Namespace),"ts":($ZDateTime($ZTimeStamp,3))}
    Write tObj.%ToJSON()
    Quit $$$OK
}

/// Task 2: Next-Expiring Lot FEFO REST API.
ClassMethod GetNextExpiringLot(pProductId As %String) As %Status
{
    Set tAsOf = $Get(%request.Data("asOf", 1), "2026-12-11")
    Set tMinDays = +$Get(%request.Data("minShelfDays", 1), 21)
    Set tRes = ##class(CrunchCo.Util.FefoUtil).NextExpiringLot(pProductId, tAsOf, tMinDays)
    Write tRes.%ToJSON()
    Quit $$$OK
}

/// Warehouse-wide FEFO matrix across all products in SC_Data.ProductInventory.
ClassMethod GetFefoMatrix() As %Status
{
    Set tAsOf = $Get(%request.Data("asOf", 1), "2026-12-11")
    Set tMinDays = +$Get(%request.Data("minShelfDays", 1), 21)
    Set tOut = {"asOfDate":(tAsOf),"minShelfDays":(tMinDays),"items":[]}
    Set tStmt = ##class(%SQL.Statement).%New()
    Do tStmt.%Prepare("SELECT DISTINCT productId FROM SC_Data.ProductInventory ORDER BY productId")
    Set tRS = tStmt.%Execute()
    While tRS.%Next() {
        Set tPid = tRS.%Get("productId")
        Do tOut.items.%Push(##class(CrunchCo.Util.FefoUtil).NextExpiringLot(tPid, tAsOf, tMinDays))
    }
    Write tOut.%ToJSON()
    Quit $$$OK
}

/// Task 1: Supplier On-Time Delivery scorecard over SC_Data.SupplyShipment.
ClassMethod GetSupplierPerformance() As %Status
{
    Set tOut = {"suppliers":[]}
    Set tSQL = "SELECT supplierId, COUNT(*) AS totalShipments, " _
               "SUM(CASE WHEN actualTimeOfArrival IS NOT NULL THEN 1 ELSE 0 END) AS deliveredCount, " _
               "SUM(CASE WHEN actualTimeOfArrival IS NOT NULL AND actualTimeOfArrival > COALESCE(committedTimeOfArrival, requestedTimeOfArrival) THEN 1 ELSE 0 END) AS lateCount " _
               "FROM SC_Data.SupplyShipment GROUP BY supplierId ORDER BY supplierId"
    Set tStmt = ##class(%SQL.Statement).%New()
    Do tStmt.%Prepare(tSQL)
    Set tRS = tStmt.%Execute()
    While tRS.%Next() {
        Set tSid = tRS.%Get("supplierId")
        Set tTotal = +tRS.%Get("totalShipments")
        Set tDeliv = +tRS.%Get("deliveredCount")
        Set tLate = +tRS.%Get("lateCount")
        Set tOtd = $Select(tDeliv>0: $FNumber(100*(tDeliv-tLate)/tDeliv, "", 1), 1: 0)
        Do tOut.suppliers.%Push({
            "supplierId": (tSid),
            "supplierName": (##class(CrunchCo.Util.FefoUtil).GetSupplierName(tSid)),
            "totalShipments": (tTotal),
            "deliveredCount": (tDeliv),
            "lateCount": (tLate),
            "onTimeDeliveryPct": (+tOtd)
        })
    }
    Write tOut.%ToJSON()
    Quit $$$OK
}

/// Task 3: Latest humidity readings for CrunchCo warehouse (LOC-WARE-001).
ClassMethod GetLatestHumidity() As %Status
{
    Set tOut = {"readings":[]}
    Set tStmt = ##class(%SQL.Statement).%New()
    Do tStmt.%Prepare("SELECT TOP 24 uid, locationId, observedAt, relativeHumidityPct, temperatureC, dewPointC, riskStatus, source, issueRaisedUid FROM CrunchCo_Data.WarehouseHumidity ORDER BY observedAt DESC")
    Set tRS = tStmt.%Execute()
    While tRS.%Next() {
        Do tOut.readings.%Push({
            "uid": (tRS.%Get("uid")),
            "locationId": (tRS.%Get("locationId")),
            "observedAt": (tRS.%Get("observedAt")),
            "relativeHumidityPct": (+tRS.%Get("relativeHumidityPct")),
            "temperatureC": (+tRS.%Get("temperatureC")),
            "dewPointC": (+tRS.%Get("dewPointC")),
            "riskStatus": (tRS.%Get("riskStatus")),
            "source": (tRS.%Get("source")),
            "issueRaisedUid": (tRS.%Get("issueRaisedUid"))
        })
    }
    Write tOut.%ToJSON()
    Quit $$$OK
}

/// Task 3: Ingest humidity observation and auto-create SCO Issue if RH >= 65%.
ClassMethod IngestHumidity() As %Status
{
    Set tBody = {}.%FromJSON(%request.Content)
    Set tUid = tBody.%Get("uid")
    If tUid = "" Set tUid = "RH-" _ $ZDateTime($ZTimeStamp, 8) _ "-" _ $Random(9999)
    Set tObj = ##class(CrunchCo.Data.WarehouseHumidity).uidIndexOpen(tUid)
    If '$IsObject(tObj) Set tObj = ##class(CrunchCo.Data.WarehouseHumidity).%New()
    Set tObj.uid = tUid
    Set tObj.locationId = $Select(tBody.%Get("locationId")'="":tBody.%Get("locationId"), 1:"LOC-WARE-001")
    Set tObj.observedAt = $Select(tBody.%Get("observedAt")'="":tBody.%Get("observedAt"), 1:$ZDateTime($ZTimeStamp, 3))
    Set tObj.relativeHumidityPct = +tBody.%Get("relativeHumidityPct")
    Set tObj.temperatureC = +tBody.%Get("temperatureC")
    Set tObj.dewPointC = +tBody.%Get("dewPointC")
    Set tObj.source = $Select(tBody.%Get("source")'="":tBody.%Get("source"), 1:"Open-Meteo Harrisburg PA")
    Set tSC = tObj.%Save()
    If $$$ISERR(tSC) {
        Set %response.Status = "400 Bad Request"
        Write {"error":($System.Status.GetErrorText(tSC))}.%ToJSON()
        Quit $$$OK
    }
    Set tIssueUid = ##class(CrunchCo.Util.FefoUtil).RaiseHumidityIssue(tObj)
    If tIssueUid '= "" {
        Set tObj.issueRaisedUid = tIssueUid
        Do tObj.%Save()
    }
    Write {"ok":true,"uid":(tObj.uid),"riskStatus":(tObj.riskStatus),"issueRaisedUid":(tIssueUid)}.%ToJSON()
    Quit $$$OK
}

/// Task 4: Executive Monday-Morning Warehouse Dashboard Summary.
ClassMethod GetDashboardSummary() As %Status
{
    Set tAsOf = $Get(%request.Data("asOf", 1), "2026-12-11")
    Set tMinDays = +$Get(%request.Data("minShelfDays", 1), 21)
    Set tCutoff = $ZDate($ZDateH(tAsOf, 3) + tMinDays, 3)

    Set tTotalLots = 0, tAtRiskLots = 0, tTotalQty = 0, tAtRiskQty = 0
    &sql(SELECT COUNT(*), SUM(quantity),
         SUM(CASE WHEN SUBSTRING(expirationDate,1,10) <= :tCutoff THEN 1 ELSE 0 END),
         SUM(CASE WHEN SUBSTRING(expirationDate,1,10) <= :tCutoff THEN quantity ELSE 0 END)
         INTO :tTotalLots, :tTotalQty, :tAtRiskLots, :tAtRiskQty
         FROM SC_Data.ProductInventory WHERE quantity > 0)

    Set tLateSales = 0, tOpenSales = 0
    &sql(SELECT COUNT(*) INTO :tOpenSales FROM SC_Data.SalesOrder WHERE orderStatus = 'Open')
    &sql(SELECT COUNT(*) INTO :tLateSales FROM SC_Data.SalesOrder WHERE committedDeliveryDate > requestedDeliveryDate)

    Set tRevByProd = []
    Set tStmt = ##class(%SQL.Statement).%New()
    Do tStmt.%Prepare("SELECT l.productId, p.name, SUM(l.value) AS revenue, SUM(l.quantity) AS units FROM SC_Data.SalesOrderLine l LEFT JOIN SC_Data.Product p ON p.uid = l.productId GROUP BY l.productId, p.name ORDER BY revenue DESC")
    Set tRS = tStmt.%Execute()
    While tRS.%Next() {
        Do tRevByProd.%Push({
            "productId": (tRS.%Get("productId")),
            "productName": (tRS.%Get("name")),
            "revenue": (+$FNumber(+tRS.%Get("revenue"), "", 2)),
            "units": (+tRS.%Get("units"))
        })
    }

    Set tExpPct = $Select(tTotalQty>0: +$FNumber(100*tAtRiskQty/tTotalQty, "", 1), 1: 0)
    Set tOut = {
        "asOfDate": (tAsOf),
        "minShelfDays": (tMinDays),
        "expiringInventoryPct": (tExpPct),
        "atRiskLots": (+tAtRiskLots),
        "totalLots": (+tTotalLots),
        "openSalesOrders": (+tOpenSales),
        "lateSalesOrders": (+tLateSales),
        "revenueByProduct": (tRevByProd)
    }
    Write tOut.%ToJSON()
    Quit $$$OK
}

}
