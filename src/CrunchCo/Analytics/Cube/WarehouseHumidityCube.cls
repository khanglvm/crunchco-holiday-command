/// DeepSee Analytics Cube for CrunchCo Warehouse Humidity Monitoring (Task 3).
Class CrunchCo.Analytics.Cube.WarehouseHumidityCube Extends %DeepSee.CubeDefinition [ DependsOn = CrunchCo.Data.WarehouseHumidity ]
{

Parameter DOMAIN = "CrunchCo";

XData Cube [ XMLNamespace = "http://www.intersystems.com/deepsee" ]
{
<cube xmlns="http://www.intersystems.com/deepsee"
      name="WarehouseHumidityCube"
      displayName="CrunchCo Warehouse Humidity"
      sourceClass="CrunchCo.Data.WarehouseHumidity"
      countMeasureName="%COUNT">

  <dimension name="location" displayName="Warehouse Location" type="data">
    <hierarchy name="H1">
      <level name="locationId" sourceProperty="locationId" nullReplacement="Unknown"/>
    </hierarchy>
  </dimension>

  <dimension name="humidityRisk" displayName="Humidity Risk Band" type="data">
    <hierarchy name="H1">
      <level name="band" sourceProperty="relativeHumidityPct"
             rangeExpression="(,65):Normal;[65,75):Elevated;[75,):Critical;"
             nullReplacement="Unknown"/>
    </hierarchy>
  </dimension>

  <dimension name="observedDate" displayName="Observed Date" sourceProperty="observedAt" type="time">
    <hierarchy name="H1">
      <level name="Year"  timeFunction="Year"/>
      <level name="Month" timeFunction="MonthYear"/>
      <level name="Day"   timeFunction="DayMonthYear"/>
    </hierarchy>
  </dimension>

  <measure name="avgHumidityPct" displayName="Average Relative Humidity (%)"
           sourceProperty="relativeHumidityPct" aggregate="AVG" type="number"/>

  <measure name="maxHumidityPct" displayName="Peak Relative Humidity (%)"
           sourceProperty="relativeHumidityPct" aggregate="MAX" type="number"/>

</cube>
}

}
