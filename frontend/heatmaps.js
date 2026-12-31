import {esc, note, panel} from "./ui.js";

const pages = {
  students: ["student-subject","Student × subject"],
  class: ["subject-period","Subject × assessment"],
  attendance: ["correlation","Academic correlation"]
};

function tint(data,value){
  if(value==null)return "#e1e5ec";
  const ratio=data.unit==="pearson"?(1+value)/2:value/100;
  const x=Math.min(4,Math.max(0,ratio*4));
  const i=Math.min(3,Math.floor(x));
  const channel=(j,k)=>parseInt(data.palette[j].slice(k,k+2),16);
  return "rgb("+[1,3,5].map(k=>Math.round(channel(i,k)*(1-x+i)+channel(i+1,k)*(x-i))).join(",")+")";
}

function grid(data){
  const corr=data.unit==="pearson";
  const head=data.columns.map(x=>'<th scope="col">'+esc(x)+'</th>').join("");
  const rows=data.rows.map((title,i)=>{
    const cells=data.cells[i].map(({value,count,reason},j)=>{
      const score=value==null?"—":corr?value.toFixed(3):Number(value.toFixed(2))+"%";
      const dark=value!=null&&(corr?Math.abs(value)>.65:value>=72);
      const detail=[title,data.columns[j],reason||(corr?"Pearson r = "+value:value+"%"),"n = "+count].join(" · ");
      return '<td><button class="heat-cell" type="button" title="'+esc(detail)+'" aria-label="'+esc(detail)+
        '" style="background:'+tint(data,value)+';color:'+(dark?"white":"#102542")+'">'+score+
        '<span>n='+count+'</span></button></td>';
    }).join("");
    return '<tr><th scope="row">'+esc(title)+'</th>'+cells+'</tr>';
  }).join("");
  const legend=corr?["−1","−0.5","0","+0.5","+1"]:["0%","25%","50%","75%","100%"];
  return '<div class="heat-scale"><b>'+(corr?"Pearson r":"Mean marks")+'</b>'+
    legend.map((v,i)=>'<span><i style="background:'+data.palette[i]+'"></i>'+v+'</span>').join("")+
    '<span><i></i>— Unavailable</span></div>'+
    note("n = valid "+(corr?"paired observations":"scores")+" per cell. Select a cell for details.")+
    '<div class="sheet"><table class="heat-grid" aria-label="'+esc(data.title)+'"><thead><tr><th scope="col">'+
    (corr?"Variable":data.title.split(" × ")[0])+'</th>'+head+'</tr></thead><tbody>'+rows+'</tbody></table></div>'+
    '<output class="heat-detail" aria-live="polite"></output>';
}

function controls(axis,current,total){
  if(total<=1)return "";
  return '<div class="controls"><button class="secondary" data-axis="'+axis+'" data-step="-1" '+(current===1?"disabled":"")+'>Previous '+axis+'</button>'+
    '<span>'+current+" / "+total+'</span><button class="secondary" data-axis="'+axis+'" data-step="1" '+(current===total?"disabled":"")+'>Next '+axis+'</button></div>';
}

export function attachHeatmap(view,key,api){
  if(!Object.hasOwn(pages,key)||view.querySelector(".empty"))return;
  const [kind,title]=pages[key];
  view.insertAdjacentHTML("beforeend",panel(title+' heatmap','<div class="heat"></div>'));
  const root=view.querySelector(".heat");
  let row_page=1,column_page=1;
  async function load(){
    root.innerHTML=note("Loading heatmap…");
    try{
      const page={row_page,column_page};
      const data=await api.heatmap(kind,page);
      if(!root.isConnected||api.signal.aborted)return;
      root.innerHTML=note(data.description+" · "+data.observations+" selected records");
      if(!data.rows.length)return;
      const url=esc(api.heatmapURL(kind,page));
      root.insertAdjacentHTML("beforeend",grid(data)+
        controls("rows",row_page,data.row_pages)+controls("columns",column_page,data.column_pages)+
        '<div class="controls"><button class="secondary" data-image aria-expanded="false">Show Seaborn image</button>'+
        '<a download href="'+url+'">Download this page · PNG</a></div><div class="heat-preview" hidden></div>');
      const detail=root.querySelector("output");
      for(const button of root.querySelectorAll(".heat-cell")){
        button.onclick=button.onfocus=()=>{detail.textContent=button.title;};
      }
      for(const button of root.querySelectorAll("[data-axis]")){
        button.onclick=()=>{
          if(button.dataset.axis==="rows")row_page+=Number(button.dataset.step);
          else column_page+=Number(button.dataset.step);
          load();
        };
      }
      const toggle=root.querySelector("[data-image]"), preview=root.querySelector(".heat-preview");
      toggle.onclick=()=>{
        preview.hidden=!preview.hidden;
        toggle.setAttribute("aria-expanded",!preview.hidden);
        toggle.textContent=preview.hidden?"Show Seaborn image":"Hide Seaborn image";
        if(preview.hidden||preview.querySelector("img"))return;
        const img=new Image();
        img.alt=title+" heatmap with cell counts, corresponding to the table above";
        preview.innerHTML=note("Rendering image…");
        img.onload=()=>preview.replaceChildren(img);
        img.onerror=()=>{preview.innerHTML=note("Image unavailable. Hide and reopen to retry.");};
        img.src=api.heatmapURL(kind,page);
        preview.append(img);
      };
    }catch(error){
      if(api.signal.aborted)return;
      root.innerHTML=note(error.message)+'<button class="secondary">Retry heatmap</button>';
      root.querySelector("button").onclick=load;
    }
  }
  load();
}
