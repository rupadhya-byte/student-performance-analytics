import {$,esc,pct,panel,table,note,empty,opt,failure} from "./ui.js";
import {timeline,comparison,cleanup} from "./charts.js";

function change(value,unit=" pp"){
  if(value==null)return "—";
  return (value>0?"+":"")+Number(value.toFixed(6))+unit;
}
function evidence(row){
  return row.valid_marks?row.passed+" / "+row.valid_marks+" · "+pct(row.pass_rate):"—";
}
function periodTable(rows){
  return table(["Assessment","Students","Results","Marks","Scored","Δ marks","Attendance","Recorded","Δ attendance",
    "Passing / scored","Δ pass rate","Marks direction"], rows.map(r=>[
    esc(r.period),r.students,r.observations,pct(r.average_marks),r.valid_marks,change(r.marks_change_pp),
    pct(r.average_attendance),r.valid_attendance,change(r.attendance_change_pp),evidence(r),
    change(r.pass_rate_change_pp),r.direction
  ]));
}
function comparePeriods(rows,index){
  const previous=rows[index-1],current=rows[index];
  const metrics=[
    ["Normalized marks","average_marks","marks_change_pp","valid_marks","marks_count_change"],
    ["Attendance","average_attendance","attendance_change_pp","valid_attendance","attendance_count_change"],
    ["Passing results","pass_rate","pass_rate_change_pp","valid_marks","marks_count_change"]
  ];
  const comparable=metrics.some(([,key,delta])=>current[delta]!=null);
  const chart=comparable?comparison(previous,current):note("No metric has evidence in both assessments. Missing periods are never skipped.");
  const values=metrics.map(([label,key,delta,count,countDelta])=>[
    label,pct(previous[key]),pct(current[key]),change(current[delta]),
    previous[count]+" → "+current[count],change(current[countDelta],"")
  ]);
  return '<h3>Marks: '+current.direction+'</h3>'+chart+
    table(["Metric",previous.period,current.period,"Change","Valid counts","Count change"],values)+
    note("Each percentage uses the valid results for that assessment. Counts and participating students can change.");
}
function seriesView(title,series,target){
  const rows=series.periods;
  const controls=rows.length<2?note("Insufficient history for a comparison."):
    '<label>Compare adjacent assessments<select id="'+target+'Pair">'+
    rows.slice(1).map((r,i)=>opt(i+1,rows[i].period+" → "+r.period,rows.length-1)).join("")+
    '</select></label><div id="'+target+'Comparison"></div>';
  return timeline(title,series)+panel("Previous vs. current",controls)+
    panel("Assessment results",note("Passing results use ≥ "+series.pass_threshold+"%"+
      (series.threshold_source==="configured"?" (configured).":" (demonstration default).")+
      " Changes are percentage points (pp). A dash means evidence is unavailable.")+
      periodTable(rows));
}
function bindComparison(series,target){
  const select=$(target+"Pair");
  if(!select)return;
  const box=$(target+"Comparison");
  select.onchange=()=>{
    box.innerHTML=comparePeriods(series.periods,Number(select.value));
    cleanup();
  };
  select.onchange();
}

export async function trends(api){
  const subject=api.filters.subject_id?$("subject_id").selectedOptions[0].textContent:null;
  const [series,roster]=await Promise.all([api.analytics("trends"),api.analytics("students")]);
  if(!series.observations)return empty("No matching results","Choose another assessment or clear the academic filters.",
    '<button id="clearTrend">Clear filters</button>');
  const select='<label>Individual student<select id="trendPerson">'+opt("","Choose a student")+
    roster.students.map(p=>opt(p.student_id,p.name+" · "+p.identifier)).join("")+'</select></label>';
  const single=series.mode==="single_assessment";
  const scope=panel(single?"Single assessment · "+series.periods[0].period:"Assessment history",
    note("Choose a subject in Academic filters to focus on one subject. Direction compares adjacent mean normalized marks. Positive changes are improving, negative changes declining and zero unchanged. Missing scores prevent that comparison.")+
    (single?'<button class="secondary" id="showHistory">Show all assessments</button>':""));
  return {series,html:scope+seriesView(subject?"Subject · "+subject:"Class performance",series,"class")+
    panel("Individual performance",select+'<div id="individual"></div>')};
}

export function bindTrends(api,series){
  if($("clearTrend")){
    $("clearTrend").onclick=()=>$("reset").click();
    return;
  }
  if($("showHistory"))$("showHistory").onclick=()=>{
    $("period_id").value="";
    $("period_id").dispatchEvent(new Event("change",{bubbles:true}));
  };
  bindComparison(series,"class");
  let ticket=0;
  $("trendPerson").onchange=async e=>{
    const current=++ticket;
    const id=e.target.value, el=$("individual");
    el.innerHTML=id?note("Loading student history…"):"";
    cleanup();
    if(!id)return;
    try{
      const result=await api.analytics("trends",{student_id:id});
      if(current!==ticket||!el.isConnected)return;
      el.innerHTML=seriesView(e.target.selectedOptions[0].textContent,result,"person");
      bindComparison(result,"person");
    }catch(error){if(current===ticket)failure(el,error);}
  };
}
