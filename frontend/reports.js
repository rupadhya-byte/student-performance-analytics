import {$,panel,table,esc,pct,opt,note,failure} from "./ui.js";
import {historyTable} from "./analysis-pages.js";
import {history} from "./support.js";
import {insights} from "./insights.js";
import {download} from "./report-export.js";
import {cleanup,subjectChart,riskChart,timeline,histogram} from "./charts.js";

const formats=["Class","Individual","Subject","Risk","Intervention","Data quality"];
const personal=type=>["Individual","Intervention"].includes(type);
let selection={};
export async function reports(api){
  const reviewed=!!api.filters.version_id;
  const people=reviewed?(await api.analytics("students")).students:[];
  const chosen=selection.version===api.filters.version_id?selection.id:"";
  const types=reviewed?formats:["Data quality"];
  return panel("Report options",(reviewed?"":note("Approve a cleaned revision to enable academic reports."))+
    '<div class="controls"><label>Report type<select id="format">'+types.map(v=>opt(v,v,selection.type)).join("")+'</select></label>'+
    '<label id="which" hidden>Student<select id="reportStudent">'+opt("",people.length?"Choose a student":"No matching students")+
    people.map(p=>opt(p.student_id,p.name+" · "+p.identifier,chosen)).join("")+'</select></label></div>')+
    '<div id="paper"></div>';
}

function scope(type){
  const fields=Array.from(document.querySelectorAll("#scope select"));
  const labels=fields.filter(s=>type!=="Data quality"||s.id==="dataset")
    .map(s=>s.parentElement.firstChild.textContent+" · "+s.selectedOptions[0].textContent);
  if(personal(type))labels.push("Student · "+$("reportStudent").selectedOptions[0].textContent);
  return note(labels.join(" | "))+note("Generated "+new Date().toISOString()+" · Student Tracker");
}

function measures(values){
  return table(["Measure","Value"],Object.entries(values).map(([k,v])=>[esc(k),esc(v)]));
}
function summary(c){
  return measures({"Students":c.students,"Academic results":c.observations,"Valid marks":c.valid_marks,
    "Average normalized marks":pct(c.average_marks),"Passing academic results":pct(c.pass_rate)+" ("+c.passed+" of "+c.valid_marks+" scored)",
    "Valid attendance":c.valid_attendance,"Average attendance":pct(c.average_attendance),
    "Highest marks":pct(c.highest_marks),"Lowest marks":pct(c.lowest_marks)});
}

function quality(q){
  const flagged=q.rows.filter(r=>r.errors.length||r.warnings.length);
  return note("Original upload before review. All source rows, independent of cleaned revision and filters.")+
    measures({"Original rows":q.rows.length,"Blocking rows":q.blocked,"Rows with issues":flagged.length,...q.counts})+
    note(flagged.length?"Check blocking errors before approval. Verify unusual values against source records.":"No source issues detected.")+
    (flagged.length?table(["Source row","Blocking errors","Review warnings"],flagged.map(r=>[
      r.row,esc(r.errors.join(" ")),esc(r.warnings.join(" "))])):"");
}

async function content(api,type,id){
  if(type==="Data quality")return quality(await api.list("quality"));
  const extra=personal(type)?{student_id:id}:{};
  const data=await api.analytics("insights",extra);
  const findings=insights(data);
  if(!data.summary.observations)return findings;
  const stats=summary(data.summary);
  if(type==="Class"){
    const series=await api.analytics("trends");
    return stats+histogram("Marks distribution",data.summary.marks_distribution)+timeline("Assessment history",series)+findings;
  }
  if(type==="Subject"){
    const result=await api.analytics("subjects");
    if(result.pass_threshold!==data.pass_threshold)throw Error("Pass threshold changed. Refresh this report.");
    return table(["Subject","Students","Scored","Mean marks","Attendance count","Attendance","Passing","Pass rate"],
      result.subjects.map(s=>[esc(s.subject),s.students,s.valid_marks,pct(s.average_marks),s.valid_attendance,
        pct(s.average_attendance),s.passed,pct(s.pass_rate)]))+subjectChart(result)+findings;
  }
  if(type==="Risk"){
    const risk=await api.risk();
    for(const key of Object.keys(data.thresholds)){
      if(risk.thresholds[key].percentage!==data.thresholds[key].percentage)throw Error("Screening settings changed. Refresh this report.");
    }
    return measures({"Students":risk.total_students,"Requiring support":risk.requiring_support,...risk.distribution})+
      riskChart(risk)+table(["Identifier","Name","Marks","Attendance","Status","Evidence","Suggested support"],
      risk.students.map(s=>[esc(s.identifier),esc(s.name),pct(s.average_marks),pct(s.average_attendance),
        esc(s.category),esc(s.reasons.join(" ")),esc(s.suggestions.join(" "))]))+findings;
  }
  if(type==="Individual"){
    const [profile,series]=await Promise.all([api.analytics("students/"+id),api.analytics("trends",extra)]);
    return stats+timeline("Individual history",series)+note("Class means include this student in matching classes, subjects and assessments.")+
      historyTable(profile)+findings;
  }
  const records=await api.list("students/"+id+"/interventions");
  return note("Interventions cover this student across all revisions of this dataset. Academic evidence below uses the selected filters.")+
    measures({"Interventions":records.length,...Object.fromEntries(["open","in_progress","closed"].map(k=>[k,records.filter(x=>x.status===k).length]))})+
    history(records)+findings;
}

async function figure(api,kind){
  const tile=await api.heatmap(kind,{});
  if(!tile.observations||!tile.rows.length||!tile.columns.length)return note(tile.description);
  const caption=tile.title+" · Included heatmap only: row page 1 of "+tile.row_pages+
    ", column page 1 of "+tile.column_pages+". "+tile.description;
  const grid=table(["Heatmap",...tile.columns],tile.rows.map((label,i)=>[esc(label),...tile.cells[i].map(c=>
    (c.value==null?"Unavailable":tile.unit==="percent"?pct(c.value):c.value)+" (n="+c.count+")")]));
  return '<figure><figcaption>'+esc(caption)+'</figcaption><img alt="'+esc(tile.title)+
    '" src="'+esc(api.heatmapURL(kind,{}))+'"></figure>'+grid;
}

export function bindReports(api){
  let n=0;
  const format=$("format"),student=$("reportStudent"),paper=$("paper");
  const active=ticket=>ticket===n&&paper.isConnected&&!api.signal.aborted;
  format.onchange=student.onchange=async()=>{
    const ticket=++n,type=format.value,id=student.value;
    selection={type,id,version:api.filters.version_id};
    $("which").hidden=!personal(type);
    paper.innerHTML=note("Preparing report…");
    cleanup();
    if(personal(type)&&!id){
      paper.innerHTML=note(student.options.length>1?"Select a student to prepare this report.":"No students match these filters.");
      return;
    }
    try{
      const heading=scope(type);
      const kind={Class:"correlation",Subject:"subject-period",Risk:"student-subject"}[type];
      const heat=kind?await figure(api,kind).catch(()=>note("Heatmap unavailable. Refresh to retry. This export contains no heatmap.")):"";
      if(!active(ticket))return;
      const html=await content(api,type,id);
      if(!active(ticket))return;
      const actions='<div class="controls no-print"><button id="csvReport">Download CSV</button>'+
        '<button id="printReport" class="secondary" disabled>Print / Save as PDF</button></div>';
      paper.innerHTML=panel(type+" report",heading+html+heat,actions);
      $("csvReport").onclick=()=>download(paper,type);
      const image=paper.querySelector("img");
      if(image)await image.decode().catch(()=>{
        if(active(ticket))image.outerHTML=note("Image unavailable. Heatmap values are provided in the table.");
      });
      requestAnimationFrame(()=>{
        if(!active(ticket))return;
        $("printReport").disabled=false;
        $("printReport").onclick=()=>window.print();
      });
    }catch(error){if(active(ticket))failure(paper,error);}
  };
  format.onchange();
}
