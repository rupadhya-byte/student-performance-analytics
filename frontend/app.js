import {pages,shell,activate,icon} from "./shell.js";
import {client,request,waitForWrites} from "./api.js";
import {$,esc,opt,empty,note,failure} from "./ui.js";
import {cleanup} from "./charts.js";
import {overview,classes,attendance,students,bindDirectory} from "./analysis-pages.js";
import {trends,bindTrends} from "./trends.js";
import {risk,settings,bindRisk,bindSettings} from "./support.js";
import {reports,bindReports} from "./reports.js";
import {attachHeatmap} from "./heatmaps.js";
import {attachInsights} from "./insights.js";

const views={overview,class:classes,attendance,students,trends,risk,settings,reports};
const descriptions={
  overview:"Performance, participation and academic support at a glance.",
  class:"Compare results across subjects and assessment groups.",
  students:"Explore individual performance and academic history.",
  attendance:"Review participation alongside normalized marks.",
  risk:"Review screening evidence and manage faculty interventions.",
  trends:"Follow class and student averages across assessment periods.",
  reports:"Review evidence, download CSV or print a report to PDF.",
  settings:"Manage academic criteria for the selected dataset."
};
const dimensions=[
  ["department_id","Department","departments"],["class_id","Class","classes"],
  ["section_id","Section","sections"],["subject_id","Subject","subjects"],
  ["period_id","Assessment","periods"]
];
let controller;
function selector(key,title,options,chosen,all=false){
  return '<label>'+title+'<select id="'+key+'">'+(all?opt("","All",chosen):"")+options.map(o=>opt(o.id,o.name,chosen)).join("")+'</select></label>';
}
function welcome(){
  return '<section class="panel welcome"><div><small>GET STARTED</small><h2>Bring your class into focus</h2>'+
    note("Upload a CSV or Excel workbook to see marks, attendance and students who may need support. No dataset is loaded yet.")+
    '<div class="controls"><a class="action" href="/upload">'+icon("upload")+'Upload dataset</a><a href="/samples/clean.xlsx">Fictional sample · XLSX ↓</a></div></div>'+
    '<div class="illustration" aria-hidden="true"><div class="paper">'+icon("quality")+'<b></b><b></b><b></b></div><div class="stamp">'+icon("mark")+'</div></div></section>'+
    '<div class="steps">'+[["upload","01","Map columns","Match your file headings to academic fields."],["quality","02","Review data","Check conflicts and approve a cleaned revision."],["overview","03","Explore results","Compare subjects and choose students to support."]].map(([key,n,title,body])=>'<section class="panel">'+icon(key)+'<small>STEP '+n+'</small><h3>'+title+'</h3>'+note(body)+'</section>').join("")+'</div>';
}
function readScope(id){
  try{
    const saved=JSON.parse(sessionStorage.getItem("tracker.scope")||"{}");
    const keys=["version_id",...dimensions.map(d=>d[0])];
    return saved.id===id?Object.fromEntries(keys.filter(k=>/^[1-9]\d*$/.test(saved.filters?.[k])).map(k=>[k,String(saved.filters[k])])):{};
  }catch{return {};}
}
async function render(){
  controller?.abort();
  controller=new AbortController();
  const {signal}=controller;
  const [route,detail]=location.hash.slice(1).split("/");
  const key=Object.hasOwn(views,route)?route:"overview";
  const student=["students","risk"].includes(key)&&/^[1-9]\d*$/.test(detail)?detail:null;
  activate(key);
  $("heading").innerHTML="<h1>"+(key==="overview"?"Overview Dashboard":pages[key])+"</h1>"+note(descriptions[key]);
  const scope=$("scope"),view=$("view");
  scope.replaceChildren();
  view.innerHTML=note("Loading workspace…");
  view.setAttribute("aria-busy","true");
  cleanup();
  try{
    await waitForWrites();
    if(signal.aborted)return;
    const datasets=await request("",signal);
    if(signal.aborted)return;
    if(!datasets.length){view.innerHTML=welcome();return;}
    const id=String(datasets.find(d=>String(d.id)===sessionStorage.getItem("tracker.dataset"))?.id??datasets.at(-1).id);
    sessionStorage.setItem("tracker.dataset",id);
    const filters=readScope(id);
    const datasetSelect=selector("dataset","Dataset",datasets.map(d=>({id:d.id,name:d.filename+" · #"+d.id})),id);
    const lists=client(id,{},signal);
    let controls=datasetSelect;
    const context=key==="settings"?{versions:[]}:await lists.list("workspace"+(filters.version_id?"?version_id="+filters.version_id:""));
    const {versions}=context;
    if(versions.length){
      const metadata=context.options;
      filters.version_id=String(context.version_id);
      controls+=selector("version_id","Cleaned revision",versions.map(v=>({id:v.id,name:"Revision "+v.revision})),filters.version_id);
      let academic="";
      const departments=new Map(metadata.departments.map(o=>[o.id,o.name]));
      const classes=new Map(metadata.classes.map(o=>[o.id,o.name]));
      dimensions.forEach(([field,title,list])=>{
        const choices=metadata[list].filter(o=>["department_id","class_id"].every(parent=>
          !(parent in o)||!filters[parent]||String(o[parent])===filters[parent]));
        if(!choices.some(o=>String(o.id)===filters[field]))delete filters[field];
        const names=new Set(), repeated=new Set();
        for(const o of choices){
          if(names.has(o.name))repeated.add(o.name);
          names.add(o.name);
        }
        const named=choices.map(o=>repeated.has(o.name)?{...o,name:[o.name,classes.get(o.class_id),
          departments.get(o.department_id),"#"+o.id].filter(Boolean).join(" · ")}:o);
        academic+=selector(field,title,named,filters[field],true);
      });
      const count=dimensions.filter(([field])=>filters[field]).length;
      controls+='<details class="academic" '+(innerWidth>680||count?'open':'')+'><summary>Academic filters'+(count?' · '+count+' selected':'')+'</summary><div class="dimensions">'+academic+'<button id="reset" class="secondary">Clear filters</button></div></details>';
    }
    if(signal.aborted)return;
    sessionStorage.setItem("tracker.scope",JSON.stringify({id,filters}));
    scope.innerHTML='<section class="filterbar">'+controls+'</section>';
    function refresh(){
      sessionStorage.setItem("tracker.scope",JSON.stringify({id,filters}));
      if(student)location.hash=key;
      else render();
    }
    scope.onchange=e=>{
      const field=e.target.id;
      if(field==="dataset"){
        sessionStorage.setItem("tracker.dataset",e.target.value);
        sessionStorage.removeItem("tracker.scope");
        if(student)location.hash=key;
        else render();
        return;
      }else{
        if(field==="version_id")for(const [key] of dimensions)delete filters[key];
        if(e.target.value)filters[field]=e.target.value;
        else delete filters[field];
        if(field==="department_id")delete filters.class_id;
        if(["department_id","class_id"].includes(field))delete filters.section_id;
      }
      refresh();
    };
    if($("reset"))$("reset").onclick=()=>{for(const [key] of dimensions)delete filters[key];refresh();};
    if(!versions.length&&!["settings","reports"].includes(key)){
      view.innerHTML=empty("Review your dataset first","Approve a cleaned revision before viewing academic results.",'<a class="action" href="/upload#quality">Review data quality →</a>');
      return;
    }
    const api=client(id,{...filters},signal);
    const content=await views[key](api,student);
    if(signal.aborted)return;
    view.innerHTML=content.html??content;
    if($("clearEmpty"))$("clearEmpty").onclick=()=>$("reset").click();
    if(["overview","attendance","class","trends"].includes(key)||student)attachInsights(view,api,student);
    if(!student)attachHeatmap(view,key,api);
    if(key==="students"&&!student)bindDirectory(api);
    if(key==="trends")bindTrends(api,content.series);
    if(key==="risk")bindRisk(api,student);
    if(key==="settings")bindSettings(api);
    if(key==="reports")bindReports(api);
  }catch(error){
    if(!signal.aborted){
      failure(view,error);
      if(student)view.insertAdjacentHTML("beforeend",'<a href="#'+key+'">Back to list</a>');
    }
  }finally{if(!signal.aborted)view.setAttribute("aria-busy","false");}
}
shell();
window.addEventListener("hashchange",render);
window.addEventListener("pageshow",event=>{if(event.persisted)render();});
render();
