/// DeepSee Analytics Cube for CrunchCo Supplier On-Time Delivery (Task 1).
/// Source: SC.Data.SupplyShipment. Uses rangeExpression bucketing and Year->Month->Day drill-down.
Class CrunchCo.Analytics.Cube.SupplierOTDCube Extends %DeepSee.CubeDefinition [ DependsOn = SC.Data.SupplyShipment ]
{

Parameter DOMAIN = "CrunchCo";

XData Cube [ XMLNamespace = "http://www.intersystems.com/deepsee" ]
{
<cube xmlns="http://www.intersystems.com/deepsee"
      name="SupplierOTDCube"
      displayName="CrunchCo Supplier On-Time Delivery"
      sourceClass="SC.Data.SupplyShipment"
      countMeasureName="%COUNT">

  <dimension name="supplier" displayName="Supplier" type="data">
    <hierarchy name="H1">
      <level name="supplierId" displayName="Supplier ID" sourceProperty="supplierId" nullReplacement="Unknown"/>
      <level name="supplierName" displayName="Supplier Name"
             sourceExpression="##class(CrunchCo.Util.FefoUtil).GetSupplierName(%source.supplierId)"
             nullReplacement="Unknown"/>
    </hierarchy>
  </dimension>

  <dimension name="carrier" displayName="Carrier" type="data">
    <hierarchy name="H1">
      <level name="carrierId" displayName="Carrier" sourceProperty="carrierId" nullReplacement="Unknown"/>
    </hierarchy>
  </dimension>

  <dimension name="shipmentStatus" displayName="Shipment Status" type="data">
    <hierarchy name="H1">
      <level name="status" displayName="Status" sourceProperty="status" nullReplacement="Unknown"/>
    </hierarchy>
  </dimension>

  <dimension name="deliveryTimeliness" displayName="Delivery Timeliness" type="data">
    <hierarchy name="H1">
      <level name="bucket" displayName="On-Time vs Late"
             sourceExpression="##class(CrunchCo.Util.FefoUtil).GetHoursLate(%source.committedTimeOfArrival,%source.actualTimeOfArrival,%source.requestedTimeOfArrival)"
             rangeExpression="(,0]:OnTime;(0,24]:LateUnder24h;(24,):LateOver24h;"
             nullReplacement="InTransit"/>
    </hierarchy>
  </dimension>

  <dimension name="onTimeFlag" displayName="On-Time Delivery Flag" type="data">
    <hierarchy name="H1">
      <level name="flag" displayName="Flag"
             sourceExpression="##class(CrunchCo.Util.FefoUtil).GetHoursLate(%source.committedTimeOfArrival,%source.actualTimeOfArrival,%source.requestedTimeOfArrival)"
             rangeExpression="(,0]:OnTime;(0,):Late;"
             nullReplacement="InTransit"/>
    </hierarchy>
  </dimension>

  <dimension name="actualArrivalDate" displayName="Actual Arrival Date" sourceProperty="actualTimeOfArrival" type="time">
    <hierarchy name="H1">
      <level name="Year"  timeFunction="Year"/>
      <level name="Month" timeFunction="MonthYear"/>
      <level name="Day"   timeFunction="DayMonthYear"/>
    </hierarchy>
  </dimension>

  <measure name="avgHoursLate" displayName="Average Hours Late"
           sourceExpression="##class(CrunchCo.Util.FefoUtil).GetPositiveHoursLate(%source.committedTimeOfArrival,%source.actualTimeOfArrival,%source.requestedTimeOfArrival)"
           aggregate="AVG" type="number"/>

  <measure name="maxHoursLate" displayName="Max Hours Late"
           sourceExpression="##class(CrunchCo.Util.FefoUtil).GetPositiveHoursLate(%source.committedTimeOfArrival,%source.actualTimeOfArrival,%source.requestedTimeOfArrival)"
           aggregate="MAX" type="number"/>

</cube>
}

}
