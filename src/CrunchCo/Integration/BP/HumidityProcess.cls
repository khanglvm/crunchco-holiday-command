/// BPL Business Process upserting CrunchCo.Data.WarehouseHumidity and raising SCO Issues on RH >= 65%.
Class CrunchCo.Integration.BP.HumidityProcess Extends Ens.BusinessProcessBPL [ ClassType = persistent ]
{

XData BPL [ XMLNamespace = "http://www.intersystems.com/bpl" ]
{
<process language='objectscript' request='CrunchCo.Integration.Message.HumidityRequest' height='2000' width='2000' >
<sequence xend='200' yend='400' >
  <scope name='Upsert humidity and check threshold' xpos='200' ypos='250' >
    <code name='Upsert reading and raise issue' xpos='200' ypos='350' >
      <![CDATA[
        Set tTarget = ##class(CrunchCo.Data.WarehouseHumidity).uidIndexOpen(request.uid)
        If '$IsObject(tTarget) { Set tTarget = ##class(CrunchCo.Data.WarehouseHumidity).%New() }
        Set tTarget.uid = request.uid
        Set tTarget.locationId = $Select(request.locationId'="":request.locationId, 1:"LOC-WARE-001")
        Set tTarget.observedAt = request.observedAt
        Set tTarget.relativeHumidityPct = +request.relativeHumidityPct
        Set tTarget.temperatureC = +request.temperatureC
        Set tTarget.dewPointC = +request.dewPointC
        Set tTarget.source = $Select(request.source'="":request.source, 1:"Harrisburg Weather Feed")
        Set status = tTarget.%Save()
        If $$$ISERR(status) { Throw ##class(%Exception.StatusException).CreateFromStatus(status) }
        If tTarget.relativeHumidityPct >= 65 {
            Set tIssueUid = ##class(CrunchCo.Util.FefoUtil).RaiseHumidityIssue(tTarget)
            If tIssueUid '= "" {
                Set tTarget.issueRaisedUid = tIssueUid
                Do tTarget.%Save()
            }
        }
      ]]>
    </code>
    <faulthandlers>
      <catchall xpos='200' ypos='450' >
        <code name='Log skipped humidity record' xpos='200' ypos='550' >
          <![CDATA[
            Do ##class(Ens.Util.Log).LogError($classname(), "OnFailure", "Skipped humidity reading - "_$System.Status.GetErrorText(..%Context.%LastError))
          ]]>
        </code>
      </catchall>
    </faulthandlers>
  </scope>
</sequence>
</process>
}

}
