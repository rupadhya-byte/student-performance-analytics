import {$,esc,pct,panel,pair,kpis,note,table,person,searchBox,empty,badge,failure,opt,bindSearch} from "./ui.js";
import {scatter,histogram,subjectChart,riskChart,timeline} from "./charts.js";

const none=()=>empty("No matching results","Try another assessment or clear the academic filters.",'<button id="clearEmpty">Clear filters</button>');
function summary(c,context=c){
  return [
    ["students","Students",c.students,c.observations+" academic results"],
    ["class","Average marks",pct(c.average_marks),c.valid_marks+" scored results"],
    ["attendance","Attendance",pct(c.average_attendance),c.valid_attendance+" observations"],
    ["quality","Passing results",pct(c.pass_rate),c.passed+" of "+c.valid_marks+" scored · ≥ "+context.pass_threshold+"%"+(context.threshold_source==="configured"?"":" (default)")]
  ];
}
export function subjects(list){
  return table(["Subject","Students","Valid scores","Avg. marks","Attendance","Passing results"],list.map(s=>[esc(s.subject),s.students,s.valid_marks,pct(s.average_marks),pct(s.average_attendance),pct(s.pass_rate)]));
}
export function studentRows(list,action){
  return table(["Student","Marks","Attendance","Status","Review"],list.map(p=>[person(p),pct(p.average_marks),pct(p.average_attendance),badge(p.category),action(p)]));
}
export async function overview(api){
  const [c,s,r,a,series]=await Promise.all([api.analytics("class"),api.analytics("subjects"),
    api.risk(),api.analytics("attendance"),api.analytics("trends")]);
  if(!c.students)return none();
  const urgent=r.students.filter(p=>["High Risk","Needs Attention"].includes(p.category))
    .sort((x,y)=>x.category.localeCompare(y.category));
  const review=studentRows(urgent.slice(0,6),p=>'<a href="#risk/'+p.student_id+'">Review →</a>');
  return kpis([...summary(c),["risk","Need support",r.requiring_support,"High risk or needs attention"]])+
    pair(subjectChart(s),riskChart(r))+
    panel("Students requiring attention",urgent.length?review:note("No students meet the support criteria. Check insufficient data separately."),'<a href="#risk">View all →</a>')+
    pair(scatter(a),timeline("Performance over time",series));
}
export async function classes(api){
  const [c,s]=await Promise.all([api.analytics("class"),api.analytics("subjects")]);
  if(!c.students)return none();
  return kpis(summary(c))+pair(subjectChart(s),histogram("Marks distribution · results",c.marks_distribution))+
    panel("Subject comparison",note("Highest score "+pct(c.highest_marks)+" · Lowest score "+pct(c.lowest_marks)+
      " · Strongest subjects: "+(s.strongest.join(", ")||"—")+" · Weakest subjects: "+(s.weakest.join(", ")||"—"))+subjects(s.subjects))+
    note("Each scored result has equal weight. Pass rate counts passing results divided by valid scores.");
}
export async function attendance(api){
  const [a,c]=await Promise.all([api.analytics("attendance"),api.analytics("class")]);
  if(!c.students)return none();
  return kpis([summary(c)[2],["trends","Pearson r",a.pearson_r??"—","Complete pairs only"],["class","Paired results",a.valid_pairs,c.observations+" total observations"]])+
    pair(scatter(a),histogram("Attendance distribution · results",a.attendance_distribution))+
    note("Attendance counts each recorded value. The plot includes only results with both attendance and marks.");
}
export function directory(list){
  return table(["Student","Identifier","Profile"],list.map(p=>[esc(p.name),esc(p.identifier),'<a href="#students/'+p.student_id+'">View profile →</a>']));
}
export async function students(api,student){
  if(student){
    const p=await api.analytics("students/"+student);
    return panel(p.student.name,note("ID "+p.student.identifier+" · Strengths: "+(p.strengths.join(", ")||"—")+" · Relative weaknesses: "+(p.weaknesses.join(", ")||"—")),
      '<a href="#students">All students</a>')+
      kpis(summary(p.summary,p).slice(1))+
      panel("Subject performance",subjects(p.subjects),'<a href="#risk/'+student+'">View screening →</a>')+
      panel("Academic history",historyTable(p)+note("Class means include this student and match class, subject and assessment. Differences are in percentage points."));
  }
  const {students:list}=await api.analytics("students");
  return panel("Student directory",'<div id="directory">'+directory(list)+'</div>',searchBox("Search name or ID"));
}
export function historyTable(p){
  return table(["Period","Subject","Result","Marks","Class mean","Difference","Attendance","Class attendance"],
    p.history.map(h=>[esc(h.period),esc(h.subject),(h.marks??"—")+" / "+(h.maximum??"—"),pct(h.score),pct(h.class_average_marks),h.difference_points==null?"—":Number(h.difference_points.toFixed(2))+" pp",pct(h.attendance),pct(h.class_average_attendance)]));
}
export function bindDirectory(api){
  bindSearch(api,$("directory"),async q=>directory((await api.analytics("students",{q})).students));
}
