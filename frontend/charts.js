import {esc,note,panel,pct} from "./ui.js";
const blue="#2962d4", teal="#09887e", colors=["#d4555c","#e6a12d","#149771","#a1aec1"];
const charts=new Map();
let counter=0;
export function cleanup(){
  for(const [canvas,chart] of charts)if(!canvas.isConnected){chart.destroy();charts.delete(canvas);}
}
function plot(type,labels,sets,description,axes={},legend=false,unit="%"){
  if(!window.Chart)return note("Chart.js unavailable. Reload to try again.");
  const id="plot"+(++counter);
  requestAnimationFrame(()=>{
    const el=document.getElementById(id);
    if(!el)return;
    cleanup();
    const config={responsive:true,maintainAspectRatio:false,animation:false,
      plugins:{legend:{display:legend,position:"bottom",labels:{usePointStyle:true,boxHeight:7,padding:18}},
        tooltip:{padding:10,callbacks:{label:c=>{
          if(type==="scatter")return "Attendance "+pct(c.raw.x)+" · Marks "+pct(c.raw.y);
          if(type==="doughnut")return c.label+": "+c.raw+" students";
          const n=c.dataset.counts?.[c.dataIndex];
          const value=unit==="%"?pct(c.raw):c.raw+" "+unit;
          return c.dataset.label+": "+value+(n==null?"":" · n="+n);
        }}}}};
    if(type==="doughnut")config.cutout="73%";
    else config.scales={x:{grid:{display:false},ticks:{maxRotation:25,autoSkip:true},...axes.x},
      y:{beginAtZero:true,grid:{color:"#edf1f6"},...axes.y}};
    charts.set(el,new Chart(el,{type,data:{labels,datasets:sets},options:config}));
  });
  return '<div class="chart"><canvas role="img" aria-label="'+esc(description)+'" id="'+id+'"></canvas></div>';
}
const scale={min:0,max:100,ticks:{callback:v=>v+"%"}};
function textSummary(lines){
  return '<details class="chart-summary"><summary>View chart values</summary><ul>'+
    lines.map(line=>'<li>'+esc(line)+'</li>').join("")+'</ul></details>';
}
export function bars(title,labels,data,percent=false,counts){
  const lines=labels.map((k,i)=>k+": "+(percent?pct(data[i]):data[i]+" results")+(counts?" · n="+counts[i]:""));
  const y=percent?{...scale,title:{display:true,text:"Normalized marks (%)"}}:
    {ticks:{precision:0},title:{display:true,text:"Recorded results"}};
  return panel(title,data.some(v=>v!=null)?plot("bar",labels,[{label:title,data,counts,backgroundColor:percent?blue:teal,borderRadius:5,maxBarThickness:40}],title,{y},false,percent?"%":"results")+textSummary(lines):note("No valid results for this chart."));
}
export function histogram(title,counts){
  const labels=Object.keys(counts).map(key=>key.replace("[","").replace(",",key.endsWith(")")?"–<":"–").slice(0,-1)+"%");
  return Object.values(counts).some(Boolean)?bars(title,labels,Object.values(counts)):panel(title,note("No valid observations."));
}
export function subjectChart(data){
  return bars("Average marks by subject",data.subjects.map(s=>s.subject),data.subjects.map(s=>s.average_marks),true,data.subjects.map(s=>s.valid_marks));
}
export function riskChart(data){
  const entries=Object.entries(data.distribution);
  const graph=plot("doughnut",entries.map(x=>x[0]),[{data:entries.map(x=>x[1]),backgroundColor:colors,borderWidth:3}],"Students by risk category");
  return panel("Risk distribution",'<div class="donut"><div>'+graph+'<strong>'+data.total_students+'<small>Students</small></strong></div><ul>'+entries.map(([k,n],i)=>'<li><i style="background:'+colors[i]+'"></i>'+esc(k)+'<b>'+n+'</b></li>').join("")+'</ul></div>');
}
export function scatter(a){
  const points=a.scatter.map(p=>({x:p.attendance,y:p.score}));
  const axis=text=>({...scale,title:{display:true,text:text+" (%)"}});
  const range=key=>{
    const values=points.map(p=>p[key]);
    return pct(Math.min(...values))+" to "+pct(Math.max(...values));
  };
  return panel("Attendance vs. marks",(points.length?plot("scatter",[],[{data:points,backgroundColor:"#127f998f",pointRadius:3.8}],"Attendance and marks for "+points.length+" results",{x:axis("Attendance"),y:axis("Normalized marks")}):"")+
    note((a.pearson_r==null?a.undefined_reason:"Pearson r = "+a.pearson_r)+" · "+points.length+" pairs. Correlation does not establish causation.")+
    (points.length?note("Paired attendance: "+range("x")+" · Paired marks: "+range("y")):""));
}
export function timeline(title,series){
  const rows=series.periods;
  const sets=["Marks","Attendance"].map((label,i)=>({
    label,data:rows.map(r=>i?r.average_attendance:r.average_marks),
    counts:rows.map(r=>i?r.valid_attendance:r.valid_marks),
    spanGaps:false,pointRadius:4,borderWidth:2.5,borderDash:i?[6,3]:[],pointStyle:i?"rectRot":"circle",
    backgroundColor:i?teal:blue,borderColor:i?teal:blue
  }));
  const scope=series.mode==="single_assessment"?"Selected assessment only. Clear the assessment filter for history.":
    rows.length===1?"Only one recorded period. No previous comparison is available.":"Ordered assessment history. Gaps indicate missing evidence.";
  return panel(title,rows.some(r=>r.average_marks!=null||r.average_attendance!=null)?
    plot("line",rows.map(r=>r.period),sets,title+" by assessment period, percentages",{y:scale},true)+note(scope)+
    textSummary(rows.map(r=>r.period+": marks "+pct(r.average_marks)+" (n="+r.valid_marks+"), attendance "+pct(r.average_attendance)+" (n="+r.valid_attendance+")")):
    note("No valid marks or attendance in this selection."));
}
export function comparison(previous,current){
  const sets=[previous,current].map((r,i)=>({
    label:(i?"Current · ":"Previous · ")+r.period,
    data:[r.average_marks,r.average_attendance,r.pass_rate],
    counts:[r.valid_marks,r.valid_attendance,r.valid_marks],
    backgroundColor:i?teal:blue,maxBarThickness:45,borderRadius:4
  }));
  return plot("bar",["Marks","Attendance","Passing results"],sets,
    "Previous and current percentages. See comparison table.",{y:scale},true);
}
