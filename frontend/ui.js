import {icon} from "./shell.js";
export const $=id=>document.getElementById(id);
export const esc=value=>String(value??"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&#39;");
export const pct=n=>n==null?"—":Number(n.toFixed(2))+"%";
export const opt=(value,text,chosen)=>'<option value="'+esc(value)+'" '+(String(chosen)===String(value)?"selected":"")+'>'+esc(text)+'</option>';
export const note=text=>'<p class="muted">'+esc(text)+'</p>';
export const panel=(title,body,extra="")=>'<section class="panel"><div class="row"><h2>'+esc(title)+'</h2>'+extra+'</div>'+body+'</section>';
export const pair=(a,b)=>'<div class="pair">'+a+b+'</div>';
export const kpis=items=>'<div class="metrics">'+items.map(([k,title,value,hint])=>'<article class="metric"><i>'+icon(k)+'</i><span>'+esc(title)+'</span><strong>'+esc(value)+'</strong><small>'+esc(hint)+'</small></article>').join("")+'</div>';
export const table=(cols,rows)=>rows.length?'<div class="sheet" tabindex="0"><table><thead><tr>'+cols.map(x=>'<th scope="col">'+esc(x)+'</th>').join("")+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>':note("No matching records in this selection.");
export const categories=["High Risk","Needs Attention","On Track","Insufficient Data"];
export const badge=category=>'<span class="badge state'+categories.indexOf(category)+'">'+esc(category)+'</span>';
export function empty(title,detail,action=""){
  return '<section class="panel empty"><b>'+icon("mark")+'</b><h2>'+esc(title)+'</h2>'+note(detail)+action+'</section>';
}
export function failure(el,error){
  if(error.name==="AbortError" || !el.isConnected)return;
  el.innerHTML='<div class="notice error" role="alert">'+esc(error.message)+' <button class="secondary">Retry page</button></div>';
  el.querySelector("button").onclick=()=>location.reload();
}
export function searchBox(placeholder){
  return '<input type="search" id="search" maxlength="200" aria-label="'+placeholder+'" placeholder="'+placeholder+'">';
}
export function bindSearch(api,el,load){
  let ticket=0,timer;
  const input=$("search"), category=$("category");
  function refresh(){
    const current=++ticket;
    clearTimeout(timer);
    el.innerHTML=note("Searching…");
    timer=setTimeout(async()=>{
      try{
        const html=await load(input.value,category?.value);
        if(current===ticket&&el.isConnected)el.innerHTML=html;
      }catch(error){if(current===ticket)failure(el,error);}
    },200);
  }
  input.oninput=refresh;
  if(category)category.onchange=refresh;
  api.signal.addEventListener("abort",()=>clearTimeout(timer),{once:true});
}
export const person=p=>esc(p.name)+' <span class="sub">'+esc(p.identifier)+'</span>';
