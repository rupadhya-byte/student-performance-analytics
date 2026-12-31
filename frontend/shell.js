export const pages = {
  overview:"Overview", upload:"Upload Dataset", quality:"Data Quality",
  class:"Class Analytics", students:"Student Analytics", attendance:"Attendance Analysis",
  risk:"Risk Monitoring", trends:"Performance Trends", reports:"Reports", settings:"Settings"
};
const paths={
  overview:"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  upload:"M12 16V3m-5 5 5-5 5 5M4 14v6h16v-6",
  quality:"M6 3h12v18H6z M9 11l2 2 4-5M9 17h6",
  class:"M3 21V11h4v10z M10 21V3h4v18z M17 21V7h4v14z",
  students:"M13 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M2 21v-2a7 5 0 0 1 14 0v2M17 5q6 3 0 7M18 15q4 1 4 6",
  attendance:"M2 12h5l3-9 4 18 3-9h5",
  risk:"M12 2 3 6v6q0 6 9 10 9-4 9-10V6z M12 8v5m0 3v.1",
  trends:"M3 18l7-7 4 4 7-9M15 6h6v6",
  reports:"M5 2h9l5 5v15H5z M14 2v6h5M9 12h6m-6 4h6",
  settings:"M3 6h7m4 0h7M3 12h12m4 0h2M3 18h2m4 0h12M14 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M19 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0M9 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0",
  menu:"M3 4h18v16H3z M9 4v16", close:"M6 6l12 12M6 18 18 6",
  mark:"M2 9l10-5 10 5-10 5zM6 12v5q6 5 12 0v-5M22 9v7"
};
export const icon=k=>'<svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+paths[k]+'"/></svg>';
export const link=k=>k==="upload"?"/upload":k==="quality"?"/upload#quality":"/#"+k;
export function shell(){
  const sidebar=document.getElementById("sidebar");
  const groups={overview:"Workspace",class:"Analysis",reports:"Tools"};
  sidebar.innerHTML='<div class="brand"><b>'+icon("mark")+'</b><span>Student Tracker</span></div><nav aria-label="Workspace">'+
    Object.entries(pages).map(([key,title])=>(groups[key]?'<div class="group">'+groups[key]+'</div>':'')+
      '<a href="'+link(key)+'" data-page="'+key+'" title="'+title+'" aria-label="'+title+'">'+icon(key)+'<span>'+title+'</span></a>').join("")+
    '</nav><div class="sidefoot">'+icon("mark")+'<span>Faculty workspace</span></div>';
  document.body.insertAdjacentHTML("afterbegin",'<header><button id="toggle" aria-label="Toggle navigation" aria-controls="sidebar">'+icon("menu")+'</button><span>Faculty workspace</span><span aria-hidden="true">/</span><strong id="breadcrumb"></strong><a class="action" href="/upload">'+icon("upload")+'Upload dataset</a></header><div id="shade"></div>');
  document.querySelector("header").insertAdjacentHTML("beforeend",'<span id="faculty"></span><button class="secondary" id="logout" type="button">Log out</button>');
  bindFaculty();
  const toggle=document.getElementById("toggle"), mobile=matchMedia("(max-width: 920px)");
  function sync(){
    const expanded=mobile.matches?document.body.classList.contains("open"):!document.body.classList.contains("compact");
    toggle.setAttribute("aria-expanded",expanded);
    sidebar.inert=mobile.matches&&!expanded;
    toggle.innerHTML=icon(mobile.matches&&expanded?"close":"menu");
  }
  const close=()=>{
    const restore=mobile.matches && sidebar.contains(document.activeElement);
    document.body.classList.remove("open");
    sync();
    if(restore)toggle.focus();
  };
  toggle.onclick=()=>{
    document.body.classList.toggle(mobile.matches?"open":"compact");
    sync();
    if(mobile.matches&&!sidebar.inert)(sidebar.querySelector('[aria-current="page"]')||sidebar.querySelector("a")).focus();
  };
  sidebar.addEventListener("focusout",event=>{
    if(mobile.matches&&event.relatedTarget&&!sidebar.contains(event.relatedTarget)&&event.relatedTarget!==toggle)close();
  });
  sidebar.onclick=close;
  document.getElementById("shade").onclick=close;
  window.addEventListener("keydown",e=>{if(e.key==="Escape"){close();toggle.focus();}});
  mobile.addEventListener("change",close);
  sync();
}
export function activate(key){
  document.querySelectorAll("[data-page]").forEach(a=>{
    if(a.dataset.page===key) a.setAttribute("aria-current","page");
    else a.removeAttribute("aria-current");
  });
  document.title=pages[key]+" | Student Tracker";
  document.getElementById("breadcrumb").textContent=pages[key];
  window.scrollTo(0,0);
}
