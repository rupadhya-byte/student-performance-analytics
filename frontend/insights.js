import {esc,note,panel,failure} from "./ui.js";

export function insights(data){
  const limit=(value,source)=>value+"% ("+(source==="configured"?"configured":"demo default")+")";
  const risk=key=>limit(data.thresholds[key].percentage,data.thresholds[key].source);
  const criteria="Pass ≥ "+limit(data.pass_threshold,data.threshold_source)+
    " · Screening marks ≥ "+risk("risk_marks")+" · Attendance ≥ "+risk("risk_attendance");
  return panel("Academic Insights",note(criteria)+
    '<div class="findings">'+data.findings.map(f=>'<article><h3>'+esc(f.topic)+'</h3><p>'+
    esc(f.evidence)+'</p>'+note(f.suggestion)+'</article>').join("")+'</div>'+
    note("Means use valid results. Changes are percentage points (pp). Participants may vary. Faculty decide on support."));
}

export async function attachInsights(view,api,student){
  const box=document.createElement("div");
  view.append(box);
  box.innerHTML=note("Checking academic evidence…");
  try{
    const data=await api.analytics("insights",student?{student_id:student}:{});
    if(box.isConnected)box.innerHTML=insights(data);
  }catch(error){if(box.isConnected)failure(box,error);}
}
