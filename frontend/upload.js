const $ = id => document.getElementById(id);
const fields = ["student_id","name","department","class","section","subject","period","marks","maximum","attendance"];
const required = ["student_id","name","marks"];
const labels = {student_id:"Student ID", period:"Assessment period", marks:"Marks obtained", maximum:"Maximum marks"};
const label = key => labels[key] || key[0].toUpperCase()+key.slice(1);
const aliases = {
  student_id:["student number","roll number","roll no"],
  name:["student name","student full name","full name"],
  department:["department name","dept"],
  class:["class name"],
  section:["section name"],
  subject:["subject name"],
  period:["assessment name","exam name","exam period"],
  marks:["obtained marks","score obtained"],
  maximum:["max marks","max score","maximum score"],
  attendance:["attendance percentage","attendance percent","attendance pct"]
};
function suggestedHeader(key,headers){
  const normalize=s=>s.toLowerCase().replace(/[^a-z0-9]/g,"");
  const names=new Set([key,label(key),...(aliases[key]||[])].map(normalize));
  const matches=headers.filter(header=>names.has(normalize(header)));
  return matches.length===1?matches[0]:"";
}
const node = (tag, text, css="") => {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = css;
  return el;
};
let file, report, edits, excluded, page, busy = false;
const base = () => "/api/datasets/" + $("datasets").value;

async function request(url, body) {
  const options = body instanceof FormData ? {method:"POST",body} :
    body ? {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)} : {};
  let response,data;
  try{
    response=await facultyRequest(url,{...options,cache:"no-store",signal:AbortSignal.timeout(120000)});
    data=await response.json();
  }catch{
    throw Error(body?"Request interrupted. Check saved datasets or revisions before retrying.":"Unable to load records. Check the server and retry.");
  }
  if (!response.ok) throw Error(typeof data.detail==="string" ? data.detail : JSON.stringify(data.detail));
  return data;
}
function message(text, error=false) {
  $("message").textContent=text;
  $("message").className=error?"error":"";
}
async function run(fn) {
  if (busy) return;
  busy=true;
  document.querySelector("main").inert=true;
  message("Working…");
  try { message(await fn() || ""); }
  catch (err) {
    message(err.message,true);
    if(err.message.startsWith("Unable to load")){
      const retry=node("button","Reload page","secondary");
      retry.onclick=()=>location.reload();
      $("message").append(" ",retry);
    }
  }
  finally { busy=false; document.querySelector("main").inert=false; }
}
function form() {
  const data=new FormData();
  data.append("file",file);
  return data;
}
function preview(f) {
  if (!f) return;
  run(async()=>{
    $("mapping").hidden=true;
    file=f;
    if (file.size>5242880) throw Error("File exceeds 5 MiB.");
    const data=await request("/api/uploads/preview",form());
    $("title").textContent=file.name+" · "+data.total+" rows · first "+data.preview.length;
    const table=node("table","");
    const head=table.insertRow();
    data.headers.forEach(h=>head.append(node("th",h)));
    for (const row of data.preview) {
      const tr=table.insertRow();
      data.headers.forEach(h=>tr.insertCell().textContent=row[h]);
    }
    $("preview").replaceChildren(table);
    $("fields").replaceChildren();
    for (const key of fields) {
      const needed=required.includes(key);
      const wrap=node("label",label(key)+(needed?" *":""));
      const select=node("select","");
      select.id="map-"+key;
      select.add(new Option(needed?"Choose column":key==="attendance"?"Leave missing":"Use default",""));
      for (const h of data.headers) select.add(new Option(h,h));
      select.value=suggestedHeader(key,data.headers);
      const input=node("input","");
      input.placeholder="Enter "+label(key);
      input.id="default-"+key;
      select.onchange=()=>input.hidden=needed || key==="attendance" || !!select.value;
      select.onchange();
      wrap.append(select,input);
      $("fields").append(wrap);
    }
    $("mapping").hidden=false;
    return "Preview only. Verify the mapping before import.";
  });
}
$("file").onchange=e=>preview(e.target.files[0]);
$("drop").ondragover=e=>{e.preventDefault(); $("drop").classList.add("over");};
$("drop").ondragleave=()=>$("drop").classList.remove("over");
$("drop").ondrop=e=>{
  e.preventDefault();
  $("drop").classList.remove("over");
  $("file").value="";
  preview(e.dataTransfer.files[0]);
};
$("import").onclick=()=>run(async()=>{
  const mapping={columns:{}, defaults:{}};
  for (const key of fields) {
    const col=$("map-"+key).value;
    if (col) mapping.columns[key]=col;
    else if (required.includes(key)) throw Error("Map "+label(key));
    else if (key!=="attendance") mapping.defaults[key]=$("default-"+key).value;
  }
  const body=form();
  body.append("mapping",JSON.stringify(mapping));
  const data=await request("/api/uploads/import",body);
  $("mapping").hidden=true;
  sessionStorage.setItem("tracker.dataset",data.dataset_id);
  sessionStorage.removeItem("tracker.scope");
  await datasets(data.dataset_id);
  await openReview();
  location.hash="quality";
  window.scrollTo(0,0);
  return "Originals saved. Check issues before creating a revision.";
});
async function datasets(id="") {
  const list=await request("/api/datasets");
  $("datasets").replaceChildren(new Option("Choose a dataset",""));
  list.forEach(d=>$("datasets").add(new Option(d.id+" · "+d.filename,d.id)));
  $("datasets").value=id;
  $("noSources").hidden=!!list.length;
}
let choices=[],activeRevision="";
async function versions() {
  const list=await request(base()+"/clean-versions");
  choices=list;
  $("exports").replaceChildren();
  $("revision").replaceChildren(new Option("Start from originals",""));
  for (const v of list) {
    $("revision").add(new Option("Revision "+v.revision,v.id));
    const a=node("a","Download revision "+v.revision+" CSV");
    a.href=base()+"/clean-versions/"+v.id+"/export";
    $("exports").append(a);
  }
}
function rememberRevision(id){
  activeRevision=String(id);
  $("revision").value=activeRevision;
  if(!id)return;
  const dataset=$("datasets").value;
  const previous=JSON.parse(sessionStorage.getItem("tracker.scope")||"{}");
  if(previous.id!==dataset||previous.filters?.version_id!==activeRevision){
    sessionStorage.setItem("tracker.scope",JSON.stringify({id:dataset,filters:{version_id:activeRevision}}));
  }
}
async function openReview() {
  $("review").hidden=true;
  $("exports").replaceChildren();
  if (!$("datasets").value) return;
  edits={}; excluded=new Set(); page=0;
  await versions();
  const previous=JSON.parse(sessionStorage.getItem("tracker.scope")||"{}");
  const selected=previous.id===$("datasets").value&&choices.find(v=>String(v.id)===previous.filters?.version_id);
  activeRevision="";
  if(selected){
    await compare(selected.id);
  }else{
    report=await request(base()+"/quality");
    $("filter").value=Object.keys(report.counts).length?"issues":"all";
  }
  $("review").hidden=false;
  $("save").disabled=true;
  render();
}
$("datasets").onchange=()=>run(async()=>{
  sessionStorage.removeItem("tracker.scope");
  sessionStorage.setItem("tracker.dataset",$("datasets").value);
  await openReview();
});
async function compare(id){
  const choice=choices.find(v=>String(v.id)===String(id));
  const saved=choice?JSON.parse(choice.review_notes):{edits:{},exclude:[]};
  const result=await request(base()+"/review",{edits:saved.edits,exclude:saved.exclude});
  edits=saved.edits;
  excluded=new Set(saved.exclude);
  page=0;
  report=result;
  $("save").disabled=true;
  $("filter").value="all";
  rememberRevision(id);
}
$("revision").onchange=()=>run(async()=>{
  try{await compare($("revision").value);}
  catch(error){$("revision").value=activeRevision;throw error;}
  render();
  return "Loaded for comparison. Edits will create a separate revision.";
});
function dirty() {
  $("save").disabled=true;
  message("Unsaved changes. Check again to refresh issues and totals.");
}
function render() {
  const flagged=report.rows.filter(r=>r.errors.length || r.warnings.length || edits[r.row] || excluded.has(r.row));
  const rows=$("filter").value==="all"?report.rows:flagged;
  $("summary").textContent=report.rows.length+" original · "+report.retained+" retained · "+report.blocked+" blocking rows · "+
    Object.entries(report.counts).map(([k,v])=>k.replaceAll("_"," ")+": "+v).join(" · ");
  $("prev").disabled=page===0;
  $("next").disabled=(page+1)*25>=rows.length;
  $("page").textContent=(page+1)+" / "+Math.max(1,Math.ceil(rows.length/25));
  const table=node("table","");
  const head=table.insertRow();
  ["Review",...fields.map(label)].forEach(h=>head.append(node("th",h)));
  for (const r of rows.slice(page*25,page*25+25)) {
    const n=r.row, tr=table.insertRow(), info=tr.insertCell();
    const checkbox=node("input","");
    checkbox.type="checkbox";
    checkbox.checked=excluded.has(n);
    const wrap=node("label","Row "+n+" · Exclude ");
    wrap.append(checkbox);
    info.append(wrap);
    checkbox.onchange=()=>{
      if (checkbox.checked) {excluded.add(n); delete edits[n];}
      else excluded.delete(n);
      dirty(); render();
    };
    r.errors.forEach(e=>info.append(node("span",e,"error")));
    r.warnings.forEach(e=>info.append(node("span",e,"warning")));
    for (const key of fields) {
      const cell=tr.insertCell(), input=node("input","");
      input.type="text";
      input.id="edit-"+n+"-"+key;
      input.setAttribute("aria-label",label(key)+" row "+n);
      input.value=edits[n]?.[key] ?? r.original[key];
      input.disabled=excluded.has(n);
      cell.append(node("span",r.original[key] || "—"),input);
      cell.classList.toggle("changed",input.value!==r.original[key]);
      input.oninput=()=>{
        edits[n]??={};
        if (input.value===r.original[key]) delete edits[n][key];
        else edits[n][key]=input.value;
        if (!Object.keys(edits[n]).length) delete edits[n];
        cell.classList.toggle("changed",input.value!==r.original[key]);
        dirty();
      };
    }
  }
  $("comparison").replaceChildren(table);
  $("comparison").scrollTop=0;
}
$("filter").onchange=()=>{page=0; render();};
$("prev").onclick=()=>{page--; render();};
$("next").onclick=()=>{page++; render();};
const plan=()=>({edits,exclude:[...excluded]});
$("check").onclick=()=>run(async()=>{
  report=await request(base()+"/review",plan());
  page=0; render();
  $("save").disabled=!!report.blocked || !report.retained;
  return $("save").disabled?"Resolve blocking issues and retain at least one row.":"Review the comparison, then approve to save.";
});
$("save").onclick=()=>run(async()=>{
  const saved=await request(base()+"/clean-versions",{...plan(),token:report.token,confirmed:true});
  $("save").disabled=true;
  rememberRevision(saved.version_id);
  await versions();
  $("revision").value=activeRevision;
  return "Revision "+saved.revision+" saved · "+saved.retained+" results. CSV available above.";
});
run(async()=>{
  await datasets(sessionStorage.getItem("tracker.dataset") || "");
  if(location.hash==="#quality" && $("datasets").value) await openReview();
});
window.addEventListener("hashchange",()=>{
  if(location.hash==="#quality" && $("review").hidden && $("datasets").value) run(openReview);
});
window.addEventListener("pageshow",event=>{if(event.persisted)location.reload();});
