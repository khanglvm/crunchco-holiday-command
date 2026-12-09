/// Interoperability request message for CrunchCo warehouse humidity CSV ingestion.
Class CrunchCo.Integration.Message.HumidityRequest Extends Ens.Request
{

Property uid As %String(MAXLEN = 128);

Property locationId As %String(MAXLEN = 64);

Property observedAt As %String(MAXLEN = 64);

Property relativeHumidityPct As %Numeric(SCALE = 1);

Property temperatureC As %Numeric(SCALE = 1);

Property dewPointC As %Numeric(SCALE = 1);

Property source As %String(MAXLEN = 128);

}
