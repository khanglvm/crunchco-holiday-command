/// Inbound File Business Service ingesting Harrisburg PA warehouse humidity CSV drops.
/// Follows SCO Interoperability retention pattern (DeleteFromServer = 0, $ZStrip + $Piece).
Class CrunchCo.Integration.BS.HumidityService Extends Ens.BusinessService
{

Parameter ADAPTER = "EnsLib.File.InboundAdapter";

Method OnInit() As %Status
{
    Set ..Adapter.FilePath = "/external/humidity-inbox"
    Set ..Adapter.FileSpec = "*.csv"
    Set ..Adapter.DeleteFromServer = 0
    Quit $$$OK
}

Method OnProcessInput(pInput As %FileCharacterStream, Output pOutput As %RegisteredObject) As %Status
{
    Set tSC = $$$OK
    Set tResponse = ""
    Try {
        Set tHeaderDone = 0
        While 'pInput.AtEnd {
            Set tLine = $ZStrip(pInput.ReadLine(), "<>WC")
            Continue:tLine=""
            If 'tHeaderDone { Set tHeaderDone = 1  Continue }
            Set tRequest = ##class(CrunchCo.Integration.Message.HumidityRequest).%New()
            Set tRequest.uid = $ZStrip($Piece(tLine, ",", 1), "<>WC")
            Set tRequest.locationId = $ZStrip($Piece(tLine, ",", 2), "<>WC")
            Set tRequest.observedAt = $ZStrip($Piece(tLine, ",", 3), "<>WC")
            Set tRequest.relativeHumidityPct = +$ZStrip($Piece(tLine, ",", 4), "<>WC")
            Set tRequest.temperatureC = +$ZStrip($Piece(tLine, ",", 5), "<>WC")
            Set tRequest.dewPointC = +$ZStrip($Piece(tLine, ",", 6), "<>WC")
            Set tRequest.source = $ZStrip($Piece(tLine, ",", 7), "<>WC")
            Set tSC = ..SendRequestSync("CrunchCo.Integration.BP.HumidityProcess", tRequest, .tResponse)
            Quit:$$$ISERR(tSC)
        }
        Set:($IsObject(tResponse)) pOutput = tResponse
    } Catch ex {
        Set tSC = ex.AsStatus()
    }
    Quit tSC
}

}
