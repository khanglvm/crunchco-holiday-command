/// Persistent warehouse environmental telemetry for CrunchCo Distribution (LOC-WARE-001, Harrisburg PA).
/// Feeds WarehouseHumidityCube and triggers SCO Issues when relative humidity >= 65%.
Class CrunchCo.Data.WarehouseHumidity Extends (%Persistent, %JSON.Adaptor)
{

Property uid As %String(MAXLEN = 128) [ Required ];

Property locationId As %String(MAXLEN = 64) [ InitialExpression = "LOC-WARE-001", Required ];

Property observedAt As %TimeStamp [ Required ];

Property relativeHumidityPct As %Numeric(SCALE = 1) [ Required ];

Property temperatureC As %Numeric(SCALE = 1);

Property dewPointC As %Numeric(SCALE = 1);

Property riskStatus As %String(MAXLEN = 32);

Property source As %String(MAXLEN = 128);

Property issueRaisedUid As %String(MAXLEN = 128);

Index uidIndex On uid [ Unique ];

Index locTimeIndex On (locationId, observedAt);

Method %OnBeforeSave(insert As %Boolean) As %Status
{
    If ..relativeHumidityPct >= 75 {
        Set ..riskStatus = "Critical"
    } ElseIf ..relativeHumidityPct >= 65 {
        Set ..riskStatus = "Elevated"
    } Else {
        Set ..riskStatus = "Normal"
    }
    Quit $$$OK
}

}
