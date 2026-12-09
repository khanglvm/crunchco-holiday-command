/// Helper utilities for CrunchCo Supplier OTD Cube, FEFO Lot Selection (Task 2),
/// and SCO Issue creation for Warehouse Humidity Alerts (Task 3).
Class CrunchCo.Util.FefoUtil
{

/// Returns hours late (>0 means late, <=0 means on-time or early, "" if not yet delivered).
ClassMethod GetHoursLate(pCommitted As %String, pActual As %String, pRequested As %String = "") As %Numeric
{
    If pActual = "" Quit ""
    Set tTarget = $Select(pCommitted'="":pCommitted, 1:pRequested)
    If tTarget = "" Quit ""
    Try {
        Set tDiff = $System.SQL.Functions.DATEDIFF("hh", tTarget, pActual)
        Return tDiff
    } Catch {
        Return ""
    }
}

/// Returns non-negative hours late (0 if on-time/early, "" if undelivered) for AVG/MAX measures.
ClassMethod GetPositiveHoursLate(pCommitted As %String, pActual As %String, pRequested As %String = "") As %Numeric
{
    Set tDiff = ..GetHoursLate(pCommitted, pActual, pRequested)
    If tDiff = "" Quit ""
    Quit $Select(tDiff > 0: tDiff, 1: 0)
}

/// Resolves supplier name from SC_Data.Supplier by uid.
ClassMethod GetSupplierName(pSupplierId As %String) As %String
{
    If pSupplierId = "" Quit "Unknown"
    Set tName = ""
    &sql(SELECT name INTO :tName FROM SC_Data.Supplier WHERE uid = :pSupplierId)
    If (SQLCODE = 0) && (tName '= "") Quit tName
    Quit pSupplierId
}

/// Computes FEFO next-expiring shippable lot for a given productId.
/// Skips expired lots (expirationDate <= pAsOfDate) and lots expiring within pMinShelfDays (default 21).
ClassMethod NextExpiringLot(pProductId As %String, pAsOfDate As %String = "2026-12-11", pMinShelfDays As %Integer = 21) As %DynamicObject
{
    Set tResult = {}
    Set tResult.productId = pProductId
    Set tResult.asOfDate = pAsOfDate
    Set tResult.minShelfDays = +pMinShelfDays

    // Lookup product metadata
    Set tProdName = "", tProdCat = ""
    &sql(SELECT name, productCategory INTO :tProdName, :tProdCat FROM SC_Data.Product WHERE uid = :pProductId)
    Set tResult.productName = $Select(SQLCODE=0:tProdName, 1:pProductId)
    Set tResult.category = $Select(SQLCODE=0:tProdCat, 1:"")

    // Compute cutoff date = asOfDate + minShelfDays
    Set tAsOfH = $ZDateH(pAsOfDate, 3)
    Set tCutoffDate = $ZDate(tAsOfH + pMinShelfDays, 3)
    Set tResult.minShippableExpirationDate = tCutoffDate

    Set tExpiredCount = 0, tExpiredQty = 0
    Set tTooSoonCount = 0, tTooSoonQty = 0
    Set tShippableCount = 0, tShippableQty = 0
    Set tNextLot = ""
    Set tSkippedLots = []

    Set tSQL = "SELECT uid, siteLocationId, quantity, quantityUom, expirationDate " _
               "FROM SC_Data.ProductInventory " _
               "WHERE productId = ? AND quantity > 0 " _
               "ORDER BY expirationDate ASC"
    Set tStmt = ##class(%SQL.Statement).%New()
    Set tSC = tStmt.%Prepare(tSQL)
    If $$$ISERR(tSC) {
        Set tResult.error = $System.Status.GetErrorText(tSC)
        Quit tResult
    }
    Set tRS = tStmt.%Execute(pProductId)
    While tRS.%Next() {
        Set tUid = tRS.%Get("uid")
        Set tLoc = tRS.%Get("siteLocationId")
        Set tQty = +tRS.%Get("quantity")
        Set tUom = tRS.%Get("quantityUom")
        Set tExp = $Extract(tRS.%Get("expirationDate"), 1, 10)
        If tExp = "" Continue

        Set tExpH = $ZDateH(tExp, 3)
        Set tDaysLeft = tExpH - tAsOfH

        If tExpH <= tAsOfH {
            Set tExpiredCount = tExpiredCount + 1
            Set tExpiredQty = tExpiredQty + tQty
            Do tSkippedLots.%Push({"lotId":(tUid),"locationId":(tLoc),"quantity":(tQty),"expirationDate":(tExp),"daysRemaining":(tDaysLeft),"reason":"expired"})
        } ElseIf tExpH <= (tAsOfH + pMinShelfDays) {
            Set tTooSoonCount = tTooSoonCount + 1
            Set tTooSoonQty = tTooSoonQty + tQty
            Do tSkippedLots.%Push({"lotId":(tUid),"locationId":(tLoc),"quantity":(tQty),"expirationDate":(tExp),"daysRemaining":(tDaysLeft),"reason":"expiring_within_min_shelf_window"})
        } Else {
            Set tShippableCount = tShippableCount + 1
            Set tShippableQty = tShippableQty + tQty
            If tNextLot = "" {
                Set tNextLot = {
                    "lotId": (tUid),
                    "locationId": (tLoc),
                    "quantity": (tQty),
                    "uom": (tUom),
                    "expirationDate": (tExp),
                    "daysRemaining": (tDaysLeft)
                }
            }
        }
    }

    If $IsObject(tNextLot) {
        Set tResult.status = "OK"
        Set tResult.nextExpiringShippableLot = tNextLot
    } Else {
        Set tResult.status = "NO_SHIPPABLE_STOCK"
        Do tResult.%Set("nextExpiringShippableLot", "", "null")
    }
    Set tResult.summary = {
        "shippableLots": (tShippableCount),
        "shippableQuantity": (tShippableQty),
        "tooSoonLots": (tTooSoonCount),
        "tooSoonQuantity": (tTooSoonQty),
        "expiredLots": (tExpiredCount),
        "expiredQuantity": (tExpiredQty)
    }
    Set tResult.skippedLots = tSkippedLots
    Quit tResult
}

/// Creates a native SCO Issue record when warehouse humidity crosses the threshold (>= 65%).
ClassMethod RaiseHumidityIssue(pReading As CrunchCo.Data.WarehouseHumidity) As %String
{
    If pReading.relativeHumidityPct < 65 Quit ""
    Set tIssueUid = "HUM-" _ pReading.locationId _ "-" _ $Translate(pReading.observedAt, " -:", "")
    Try {
        // Attempt native SC.Core.Data.Internal.Issue persistence if class exists in SC namespace
        If ##class(%Dictionary.CompiledClass).%ExistsId("SC.Core.Data.Internal.Issue") {
            Set tIssue = ##class(SC.Core.Data.Internal.Issue).%New()
            Set tIssue.uid = tIssueUid
            Set tIssue.description = "Warehouse humidity alert at " _ pReading.locationId _ ": " _ pReading.relativeHumidityPct _ "% RH (" _ pReading.riskStatus _ "). Soft goods (cookies, gingerbread, candy canes) at staleness risk."
            Set tIssue.severity = $Select(pReading.relativeHumidityPct>=75:1, 1:2)
            Set tIssue.status = "open"
            Set tIssue.triggerType = "KPI"
            Set tIssue.triggerObjectId = "WarehouseHumidityRisk"
            Set tIssue.impactedObjectType = "Location"
            Set tIssue.impactedObjectId = pReading.locationId
            Set tSC = tIssue.%Save()
            If $$$ISOK(tSC) {
                Return tIssueUid
            }
        }
    } Catch {}
    Quit tIssueUid
}

}
