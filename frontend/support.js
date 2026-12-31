import {$,badge,esc,kpis,note,panel,pct,table,searchBox,opt,categories,failure,bindSearch} from "./ui.js";
import {studentRows} from "./analysis-pages.js";

const records=id=>"students/"+id+"/interventions";
const statuses=["open","in_progress","closed"];
const statusSelect=chosen=>'<label>Status<select name="status">'+statuses.map(v=>opt(v,v.replace("_"," "),chosen)).join("")+'</select></label>';
const dateInput=value=>'<label>Follow-up date<input name="follow_up" type="date" value="'+esc(value)+'" required></label>';
export function history(list){
  return table(["Created (UTC)","Faculty notes","Support action","Follow-up","Status"],
    list.map(x=>[esc(x.created_at),esc(x.notes),esc(x.recommended_action||"—"),esc(x.follow_up||"—"),esc(x.status)]));
}
function historyForms(list){
  return list.length?list.map(x=>'<article class="entry"><small>Recorded '+esc(x.created_at)+' UTC</small><p>'+esc(x.notes)+'</p><b>Recommended action</b><p>'+esc(x.recommended_action||"—")+'</p>'+
    '<form data-update="'+x.id+'">'+dateInput(x.follow_up)+statusSelect(x.status)+'<button>Save follow-up</button><output></output></form></article>').join(""):note("No interventions recorded for this student.");
}
export const reviewList=list=>studentRows(list,p=>'<a href="#risk/'+p.student_id+'">Review →</a>');
export async function risk(api,id){
  const data=await api.risk(id?"/students/"+id:"");
  const limits=Object.entries(data.thresholds).map(([k,v])=>k.replace("risk_","")+" ≥ "+v.percentage+"%"+(v.source==="configured"?"":" (default)")).join(" · ");
  const intro=panel("Screening criteria",note(limits)+note(data.guidance),'<a href="#settings">Configure thresholds →</a>');
  if(!id){
    return intro+kpis(categories.map((c,i)=>["risk",c,data.distribution[c],"of "+data.total_students+" students"]))+
      panel("Student screening",'<div class="controls">'+searchBox("Search student or ID")+'<select id="category" aria-label="Risk category">'+
        opt("","All categories")+categories.map(c=>opt(c,c)).join("")+'</select></div><div id="matches">'+reviewList(data.students)+'</div>');
  }
  const p=data.student, list=await api.list(records(id));
  return '<a href="#risk">← All screening results</a>'+intro+
    panel(p.name+" · "+p.identifier,'<ul>'+p.reasons.map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul><h3>Suggested support</h3><ul>'+
      p.suggestions.map(x=>'<li>'+esc(x)+'</li>').join("")+'</ul><a href="#students/'+id+'">View academic profile →</a>',badge(p.category))+
    panel("Record an intervention",'<form id="intervene"><label>Faculty notes<textarea name="notes" required maxlength="4000"></textarea></label>'+
      '<label>Recommended support action<textarea name="recommended_action" maxlength="4000" required></textarea></label><div class="controls">'+dateInput("")+statusSelect("open")+
      '<button>Record intervention</button></div><output></output></form>')+
    panel("Intervention history",note("Across all revisions of this dataset.")+'<div id="history">'+historyForms(list)+'</div>');
}
export function bindRisk(api,id){
  if(!id){
    bindSearch(api,$("matches"),async(q,category)=>{
      const data=await api.risk("",category?{q,category}:{q});
      return note(data.matched_students+" matching students")+reviewList(data.students);
    });
    return;
  }
  const create=$("intervene"), box=$("history");
  let saving=false;
  create.onsubmit=box.onsubmit=async e=>{
    e.preventDefault();
    if(saving)return;
    saving=true;
    const form=e.target, key=form.dataset.update;
    const fields=Object.fromEntries(new FormData(form));
    const output=form.querySelector("output");
    const buttons=[...document.querySelectorAll("#view form :is(button,input,textarea,select)")];
    buttons.forEach(b=>b.disabled=true);
    output.textContent="Saving…";
    try{
      await api.save(records(id)+(key?"/"+key:""),key?"PATCH":"POST",fields);
      if(!box.isConnected)return;
      if(!key)form.reset();
      output.textContent="Saved.";
      try {
        const list=await api.list(records(id));
        if(!box.isConnected)return;
        box.innerHTML=historyForms(list);
        create.querySelector("output").textContent=key?"Follow-up updated.":"Intervention recorded.";
      }catch(error){failure(box,error);}
    }catch(error){output.textContent=error.message;}
    finally{saving=false;buttons.forEach(b=>b.disabled=false);}
  };
}
const criteria=[
  ["pass","Academic pass mark",40,"Applies to individual results in performance summaries."],
  ["risk_marks","Screening · marks",50,"Minimum average normalized marks per student."],
  ["risk_attendance","Screening · attendance",75,"Minimum average attendance per student."]
];
export async function settings(api){
  const values=await api.list("thresholds");
  return panel("Academic thresholds",note("These percentages apply to every revision of the selected dataset. Equality meets the threshold. Changes leave faculty records intact.")+
    criteria.map(([key,title,defaultValue,description])=>{
      const saved=values.find(s=>s.criterion===key);
      return '<form class="setting" data-key="'+key+'"><div><h3>'+title+'</h3>'+note(description)+'<small>'+(saved?"Configured":"Demonstration default")+'</small></div>'+
        '<label>Percentage<input aria-label="'+title+'" type="number" required min="0" max="100" step="any" name="percentage" value="'+(saved?.percentage??defaultValue)+'"></label><button>Save</button><output></output></form>';
    }).join(""));
}
export function bindSettings(api){
  document.querySelectorAll(".setting").forEach(form=>form.onsubmit=async e=>{
    e.preventDefault();
    const button=form.querySelector("button"), output=form.querySelector("output");
    if(button.disabled)return;
    const input=form.elements.percentage;
    input.disabled=button.disabled=true;output.textContent="Saving…";
    try{
      const result=await api.save("thresholds/"+form.dataset.key,"PUT",{percentage:form.elements.percentage.valueAsNumber});
      form.querySelector("small").textContent="Configured";
      output.textContent="Saved "+pct(result.percentage);
    }catch(error){output.textContent=error.message;}
    finally{input.disabled=button.disabled=false;}
  });
}
