import assert from "node:assert/strict";
import {setTimeout as sleep} from "node:timers/promises";

export async function audit({js,wait,click,change,go,ready,fit,base}){
  const get=path=>js('(window.realFetch||window.fetch)('+JSON.stringify("/api/datasets/"+path)+').then(r=>{if(!r.ok)throw Error("API request failed");return r.json()})');
  const pct=n=>n==null?"—":Number(n.toFixed(2))+"%";
  const scope=async(field,value)=>{
    await change("#"+field,String(value));
    await wait('document.querySelector("#view").ariaBusy==="false"');
    assert.equal(await js('document.querySelector("#'+field+'").value'),String(value));
  };
  async function dashboard(dataset,query){
    await fit("Dashboard");
    const [c,s,r,a]=await Promise.all(["analytics/class","analytics/subjects","risk","analytics/attendance"]
      .map(path=>get(dataset+"/"+path+"?"+query)));
    const cards=await js('Array.from(document.querySelectorAll(".metric strong"),x=>x.textContent)');
    assert.deepEqual(cards,[String(c.students),pct(c.average_marks),pct(c.average_attendance),pct(c.pass_rate),String(r.requiring_support)]);
    assert.ok(await js('document.body.innerText.includes("Passing results")'));
    const graphs=await js('Array.from(document.querySelectorAll("canvas"),c=>{const data=Chart.getChart(c).data; return [data.labels,...data.datasets.map(d=>d.data)]})');
    assert.deepEqual(graphs[0],[s.subjects.map(x=>x.subject),s.subjects.map(x=>x.average_marks)]);
    assert.deepEqual(graphs[1],[Object.keys(r.distribution),Object.values(r.distribution)]);
    assert.deepEqual(graphs[2][1],a.scatter.map(p=>({x:p.attendance,y:p.score})));
    const params=new URLSearchParams(query);
    const ids=await js('Array.from(document.querySelector("#period_id").options).slice(1).map(o=>o.value)');
    const periods=[];
    for(const id of params.has("period_id")?[params.get("period_id")]:ids){
      params.set("period_id",id);
      periods.push(await get(dataset+"/analytics/class?"+params));
    }
    assert.deepEqual(graphs[3][1],periods.map(p=>p.average_marks));
    assert.deepEqual(graphs[3][2],periods.map(p=>p.average_attendance));
    const expected=r.students.filter(p=>["High Risk","Needs Attention"].includes(p.category))
      .sort((x,y)=>x.category.localeCompare(y.category)).slice(0,6).map(p=>"#risk/"+p.student_id);
    assert.deepEqual(await js('Array.from(document.querySelectorAll("#view tbody a"),a=>a.hash)'),expected);
  }
  await dashboard(3,"version_id=5");
  assert.equal(await js('document.querySelector("#subject_id").options.length'),2);
  await scope("version_id",4);
  assert.equal(await js('document.querySelector("#subject_id").options.length'),3);
  const options=(await get("3/workspace?version_id=4")).options;
  const id=options.subjects.find(s=>s.name==="Clay").id;
  await scope("subject_id",id);
  await scope("section_id",options.sections.find(s=>s.name==="X").id);
  await wait('document.body.innerText.includes("No matching results")');
  await scope("version_id",5);
  assert.equal(await js('document.querySelector("#subject_id").value'),"");
  assert.equal(await js('document.querySelector("#section_id").value'),"");
  await scope("version_id",4);
  await scope("subject_id",id);
  await go("class");
  assert.equal(await js('document.querySelector("tbody td").textContent'),"Clay");
  await go("reports");
  await change("#format","Subject");
  await wait('document.querySelector("#paper tbody td")?.textContent==="Clay"');
  await scope("dataset",1);
  await wait('document.querySelector("#paper tbody td")?.textContent==="Music"');
  assert.equal(await js('document.body.innerText.includes("Clay")'),false);
  await go("overview");
  await scope("version_id",1);
  await dashboard(1,"version_id=1");
  // Observe real fetches. Delay a completed response to simulate an out-of-order read.
  await js(`window.urls=[];window.realFetch=window.fetch;
    window.fetch=async (url,options)=>{
      urls.push(url);
      if(window.failNext){window.failNext=false;throw Error("offline");}
      const res=await realFetch(url,options);
      if(window.hold && url.includes("q=Alex")){
        const data=await res.text();
        await new Promise(resolve=>window.resumeOldRead=resolve);
        return new Response(data);
      }
      return res;
    };`);
  await scope("period_id",1);
  await dashboard(1,"version_id=1&period_id=1");
  const urls=await js("urls");
  assert.equal(new Set(urls).size,urls.length,JSON.stringify(urls));
  await go("students");
  await js("window.hold=true;window.urls=[]");
  await change("#search","A","input");
  await change("#search","Al","input");
  await change("#search","Alex","input");
  await wait("!!window.resumeOldRead");
  assert.equal(await js('urls.length'),1);
  await change("#search","003","input");
  await wait('document.querySelector("#directory").innerText.includes("Ren")');
  await js("window.resumeOldRead()");
  await sleep(130);
  assert.equal(await js('document.querySelector("#directory").innerText.includes("Alex")'),false);
  await js("window.failNext=true");
  await change("#search","Kim","input");
  await wait('document.querySelector("#directory .error button")');
  await click("#directory .error button");
  await wait('document.querySelector("#directory tbody")');
  await ready("students");
  assert.equal(await js('document.querySelector("#period_id").value'),"1");
  await go("quality");
  await wait('document.querySelector("#revision").value==="1"');
  await change("#revision","2");
  await wait('!document.querySelector("main").inert');
  await go("overview");
  await dashboard(1,"version_id=2");
  console.log("Dashboard API parity, filters, XLSX revision isolation, empty state, retry and stale response checks passed");
}
