// Drive only the test Chrome instance created by test_workspace.py.
import {writeFileSync,mkdirSync,existsSync,readFileSync} from "node:fs";
import {join} from "node:path";
import {setTimeout as sleep} from "node:timers/promises";
import assert from "node:assert/strict";
import {audit} from "./reliability.mjs";
const [base,port,mode]=process.argv.slice(2);
const targets=await (await fetch("http://127.0.0.1:"+port+"/json/list")).json();
const socket=new WebSocket(targets.find(t=>t.type==="page").webSocketDebuggerUrl);
await new Promise(resolve=>socket.onopen=resolve);
let next=0;
const pending=new Map(),errors=[];
socket.onmessage=e=>{
  const data=JSON.parse(e.data);
  if(data.method==="Runtime.exceptionThrown")errors.push(data.params.exceptionDetails.exception?.description);
  if(pending.has(data.id)){pending.get(data.id)(data);pending.delete(data.id);}
};
function send(method,params={}){
  return new Promise((resolve,reject)=>{
    pending.set(++next,m=>m.error?reject(Error(m.error.message)):resolve(m.result));
    socket.send(JSON.stringify({method,params,id:next}));
  });
}
async function js(expression){
  const r=await send("Runtime.evaluate",{expression,returnByValue:true,awaitPromise:true});
  if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||expression);
  return r.result.value;
}
async function wait(condition){
  for(let i=0;i<180;i++){
    try{if(await js(condition))return;}catch{}
    await sleep(70);
  }
  throw Error("Timeout "+condition+" "+await js("document.body.innerText.slice(0,900)")+" "+errors);
}
const el=selector=>"document.querySelector("+JSON.stringify(selector)+")";
const click=s=>js(el(s)+".click()");
async function change(selector,value,event="change"){
  await js(el(selector)+".value="+JSON.stringify(value)+";"+el(selector)+".dispatchEvent(new Event('"+event+"',{bubbles:true}))");
}
async function size(width,height){
  await send("Emulation.setDeviceMetricsOverride",{width,height,deviceScaleFactor:1,mobile:width<600});
  await sleep(140);
}
async function press(key,code){
  for(const type of ["keyDown","keyUp"])await send("Input.dispatchKeyEvent",{
    type,key,code:key,windowsVirtualKeyCode:code,text:type==="keyDown"&&key==="Enter"?"\r":""
  });
}
async function shot(name){
  if(!process.env.TRACKER_SCREENSHOTS)return;
  mkdirSync("verification",{recursive:true});
  const r=await send("Page.captureScreenshot",{format:"jpeg",quality:86});
  writeFileSync("verification/"+name+".jpg",Buffer.from(r.data,"base64"));
}
async function ready(key){
  await wait('document.querySelector("[aria-current=page]")?.dataset.page==="'+key+'" && !document.querySelector("main").inert && !document.querySelector("#view[aria-busy=true]")');
  await sleep(100);
  assert.equal(await js('document.querySelector(".notice.error")?.innerText||""'),"");
}
async function go(key){
  if(await js("innerWidth<=920"))await click("#toggle");
  const selector="[data-page="+key+"]";
  assert.ok(await js(el(selector)+".getBoundingClientRect().width>0"));
  await click(selector);
  await ready(key);
}
async function fit(name){
  await wait('Array.from(document.querySelectorAll("canvas")).every(c=>window.Chart?.getChart(c)&&c.getContext("2d").getImageData(0,0,c.width,c.height).data.some(v=>v>0))');
  const widths=await js("[innerWidth,document.documentElement.scrollWidth]");
  assert.ok(widths[1]<=widths[0]+1,name+" overflow "+widths);
  assert.ok(await js('Array.from(document.querySelectorAll("canvas")).every(c=>c.width>50&&c.height>50&&c.getAttribute("aria-label"))'));
}
await send("Runtime.enable");
await send("Page.enable");
try{
  const account=JSON.parse(readFileSync(0,"utf8"));
  await send("Network.clearBrowserCookies");
  for(const width of [390,820,1440]){
    await size(width,1000);
    if(width===390)await send("Page.navigate",{url:base+"/"});
    await wait('location.pathname==="/login" && document.querySelector("#signin") && document.readyState==="complete"');
    assert.ok(await js("document.documentElement.scrollWidth<=innerWidth"));
  }
  await change("#username",account.username);
  if(mode==="empty"){
    await change("#password",account.password+"x");
    await click("#submit");
    await wait('document.querySelector("#feedback")?.textContent.includes("Unable to sign in")');
    assert.equal(await js('document.querySelector("#password").value'),"");
  }
  await change("#password",account.password);
  await click("#show");
  assert.equal(await js('document.querySelector("#password").type'),"text");
  await click("#show");
  await click("#submit");
  await wait('location.pathname==="/" && document.getElementById("faculty")?.textContent');
  assert.equal(await js('document.getElementById("faculty").textContent'),account.username);
  assert.equal(await js('document.cookie.includes("tracker_")'),false);
  await ready("overview");
  if(mode==="page"){
    const path=process.argv[5];
    if(path!=="/")await send("Page.navigate",{url:base+path});
    if(path==="/docs")await wait('document.querySelectorAll(".opblock").length>=35');
    if(path==="/upload"){
      await wait('document.querySelector("#file") && document.readyState==="complete" && !document.querySelector("main").inert');
      const code=readFileSync("tests/upload_browser.js","utf8");
      await js("("+code.slice(code.indexOf("async()=>"),code.lastIndexOf("});")+1)+")()");
    }
    if(path==="/")await wait('document.querySelector("#result").textContent.includes("Chart.js loaded.")');
    process.stdout.write(await js("document.documentElement.outerHTML"));
    await send("Browser.close");
    process.exitCode=0;
  }else if(mode==="empty"){
    await wait('document.querySelector(".welcome")');
    await shot("empty");
    await go("quality");
    await wait('!document.querySelector("#noSources").hidden');
    await size(820,1100);
    await js('document.getElementById("toggle").focus()');
    await press("Enter",13);
    assert.deepEqual(await js('[document.body.classList.contains("open"),document.activeElement.dataset.page]'),[true,"quality"]);
    await press("Escape",27);
    assert.equal(await js("document.activeElement.id"),"toggle");
    await click("#logout");
    await wait('location.pathname==="/login" && document.querySelector("#signin")');
    assert.equal(await js('fetch("/api/datasets").then(r=>r.status)'),401);
    console.log("Empty state and quality upload action passed");
  }else if(mode==="files"){
    for(const [index,file] of process.argv.slice(5).entries()){
      await go("upload");
      const {root}=await send("DOM.getDocument");
      const {nodeId}=await send("DOM.querySelector",{nodeId:root.nodeId,selector:"#file"});
      const start=Date.now();
      await send("DOM.setFileInputFiles",{nodeId,files:[file]});
      await wait('!document.querySelector("#mapping").hidden && !document.querySelector("main").inert');
      await js('document.querySelectorAll("#fields select").forEach((s,i)=>{s.selectedIndex=i+1;s.dispatchEvent(new Event("change"))})');
      await click("#import");
      await wait('location.hash==="#quality" && !document.querySelector("#review").hidden && !document.querySelector("main").inert');
      await click("#check");
      await wait('!document.querySelector("#save").disabled && !document.querySelector("main").inert');
      await click("#save");
      await wait('document.querySelector("#exports a") && !document.querySelector("main").inert');
      const imported=Date.now();
      await go("overview");
      await wait('document.querySelectorAll("canvas").length===4');
      await fit("Imported overview");
      const cards=await js('Array.from(document.querySelectorAll(".metric strong"),x=>x.textContent)');
      assert.equal(cards[0],index===0?"1000":"60");
      assert.equal(cards[1],index===0?"50%":"72.07%");
      assert.equal(await js('Chart.getChart(document.querySelectorAll("canvas")[2]).data.datasets[0].data.length'),index===0?8000:900);
      console.log(index===0?"10,000-row CSV":"900-row XLSX","browser import through save",imported-start,"ms, navigation through chart verification",Date.now()-imported,"ms");
      await go("students");
      await wait('document.querySelector(".heat-cell")');
      const first=await js('document.querySelector(".heat-cell").title');
      await click('.heat [data-step="1"]');
      await wait('document.querySelector(".heat-cell")');
      assert.notEqual(await js('document.querySelector(".heat-cell").title'),first);
      if(index===1){
        await go("trends");
        await fit("three assessment history");
        const labels=await js('Chart.getChart(document.querySelector("#view canvas")).data.labels');
        assert.equal(labels.length,3);
        for(const pair of ["1","2"]){
          await change("#classPair",pair);
          await fit("updated comparison");
          const names=await js('Chart.getChart(document.querySelector("#classComparison canvas")).data.datasets.map(d=>d.label)');
          assert.ok(names.every((label,i)=>label.endsWith(labels[Number(pair)-1+i])));
        }
      }
    }
  }else{
    await audit({js,wait,click,change,go,ready,fit,base});
    await wait('document.querySelector("#version_id")?.value==="2" && document.querySelector("#view").ariaBusy==="false"');
    await change("#version_id","1");
    await wait('document.querySelector(".metric strong")?.textContent==="6" && document.querySelector("#view").ariaBusy==="false"');
    for(const [width,height] of [[1440,1000],[820,1100],[390,844]]){
      await size(width,height);
      if(width<=820){
        await js('document.getElementById("toggle").focus()');
        await press("Enter",13);
        await wait('document.activeElement.matches("#sidebar a[aria-current=page]")');
        await press("Escape",27);
        await wait('document.activeElement.id==="toggle"&&document.getElementById("sidebar").inert');
      }
      for(const key of ["overview","class","attendance","students","risk","trends","reports","settings","upload","quality"]){
        await go(key);
        if(["class","overview","attendance","trends"].includes(key)){
          await wait('document.querySelector(".findings")?.innerText.includes("Academic support")');
        }
        if(["students","class","attendance"].includes(key)){
          await wait('document.querySelector(".heat-cell")');
          await js('document.querySelector(".heat-cell").focus()');
          await press("Enter",13);
          assert.ok(await js('document.querySelector(".heat-detail").textContent.includes("n =")'));
          await click("[data-image]");
          await wait('document.querySelector(".heat-preview img")?.naturalWidth>800');
          assert.ok(await js('document.querySelector(".heat a[download]").href===document.querySelector(".heat-preview img").src'));
          await fit(key+" heatmap");
          await click("[data-image]");
        }
        if(key==="overview"){
          await wait('document.querySelectorAll("canvas").length===4 && Array.from(document.querySelectorAll("canvas")).every(c=>Chart.getChart(c))');
          await fit(key);
          await shot("overview-"+width);
          if(width===1440){
            await click("#toggle");await wait("document.body.classList.contains('compact')");
            await click("#toggle");
            await change("#section_id","1");
            await wait('document.querySelector(".metric strong")?.textContent==="2"');
            await click("#reset");
            await wait('document.querySelector(".metric strong")?.textContent==="6"');
          }
        }
        if(key==="students"){
          await change("#search","001","input");
          await wait('document.querySelectorAll("#directory tbody tr").length===1');
          await click("#directory a");
          await wait('document.body.innerText.includes("Academic history")');
          const hint=await js('document.querySelector(".metrics .metric:last-child small").textContent');
          assert.equal(hint,"1 of 2 scored · ≥ "+(width===1440?"40% (default)":"51%"));
        }
        if(key==="risk"){
          await change("#category","High Risk");
          await wait('document.querySelectorAll("#matches tbody tr").length===1');
          await click("#matches a");
          await wait('document.querySelector("#intervene")');
          if(width!==1440)await wait('document.querySelector("#history form")');
          if(width===1440){
            await change("[name=notes]","Fictional review");
            await change("[name=recommended_action]","=Practice <b>fictional</b>");
            await change("[name=follow_up]","2028-01-02");
            await click("#intervene button");
            await wait('document.querySelector("#history form")');
            await change("#history select","closed");
            await click("#history button");
            await wait('document.body.innerText.includes("Follow-up updated.")');
          }
          assert.deepEqual(await js('Array.from(document.querySelectorAll("#history .entry p"),p=>p.textContent)'),
            ["Fictional review","=Practice <b>fictional</b>"]);
        }
        if(key==="trends"){
          await wait('document.querySelector("#classComparison canvas")');
          await fit("class comparison");
          assert.deepEqual(await js('Chart.getChart(document.querySelector("#classComparison canvas")).data.datasets.map(d=>d.data[0])'),[28,70]);
          if(width===1440){
            await change("#period_id","1");
            await wait('document.querySelector("#showHistory")');
            assert.equal(await js('document.querySelector("#classPair")===null'),true);
            await click("#showHistory");
            await wait('document.querySelector("#classComparison canvas")');
          }
          await change("#trendPerson","1");
          await wait('document.querySelector("#individual canvas")');
          await fit("student history");
          assert.deepEqual(await js('Chart.getChart(document.querySelector("#individual canvas")).data.datasets.map(d=>d.data)'),[[0,80],[0,80]]);
        }
        if(key==="reports"){
          if(width===1440){
            await change("#period_id","1");
            await wait('document.querySelector("#view").ariaBusy==="false"&&document.querySelector("#format")');
            await send("Browser.setDownloadBehavior",{behavior:"allow",downloadPath:process.argv[5]});
            const cells=await js(`import("/static/report-export.js").then(m=>["=1","+2"," -3","@x","\\t=1","safe"].map(m.csvCell))`);
            assert.ok(cells.slice(0,5).every(x=>x.startsWith("\"'")));
            assert.equal(cells[5],'"safe"');
          }
          for(const v of ["Class","Subject","Individual","Intervention","Risk","Data quality"]){
            await change("#format",v);
            if(["Individual","Intervention"].includes(v))await change("#reportStudent","1");
            await wait('document.querySelector("#paper h2")?.textContent==="'+v+' report" && document.querySelector("#paper table")');
            await wait('document.querySelector("#printReport")?.disabled===false');
            if(width===1440){
              await fit(v+" report");
              if(["Class","Subject","Risk"].includes(v))assert.ok(await js('document.querySelector("#paper img")?.naturalWidth>0'));
              await click("#csvReport");
              const path=join(process.argv[5],"student-tracker-"+v.toLowerCase().replaceAll(" ","-")+".csv");
              for(let i=0;i<100&&!existsSync(path);i++)await sleep(50);
              const csv=readFileSync(path,"utf8");
              assert.ok(csv.includes(v+" report")&&csv.includes("Dataset"));
              assert.ok(csv.includes(v==="Data quality"?"Original rows":"Academic Insights"));
              if(v==="Intervention"){
                assert.ok(csv.includes("Fictional review")&&csv.includes("'=Practice <b>fictional</b>"));
                assert.equal(await js('document.querySelector("#paper td b")'),null);
              }
              if(v!=="Data quality")assert.ok(csv.includes("Assessment · May"));
              if(v==="Class"){
                const c=await js('fetch("/api/datasets/1/analytics/class?version_id=1&period_id=1").then(r=>r.json())');
                assert.equal(c.average_marks,28);
                assert.ok(csv.includes('"Average normalized marks","'+c.average_marks+'%"'));
                assert.ok(csv.includes('"Average attendance","44.8%"'));
              }
              if(v==="Subject")assert.ok(csv.includes('"Music","5","4","35%"')&&!csv.includes('"Design"'));
              if(v==="Individual")assert.ok(csv.includes('"May","Music","0 / 20","0%"')&&!csv.includes('"June"'));
              if(v==="Risk"){
                const risk=await js('fetch("/api/datasets/1/risk?version_id=1&period_id=1").then(r=>r.json())');
                // May alone flags both 001 (0%, 0%) and 004 (40%, 70%).
                assert.equal(risk.distribution["High Risk"],2);
                assert.ok(csv.includes('"Students","6"')&&csv.includes('"High Risk","2"'));
              }
              if(v==="Data quality")assert.ok(csv.includes('"Original rows","8"'));
              await send("Emulation.setEmulatedMedia",{media:"print"});
              assert.ok(await js('["header","#sidebar","#scope","#csvReport","#format"].every(s=>!document.querySelector(s).getClientRects().length)&&document.querySelector("#paper table").offsetWidth>0'));
              try{
                const pdf=await send("Page.printToPDF",{landscape:true,printBackground:true});
                assert.ok(Buffer.from(pdf.data,"base64").subarray(0,5).toString()==="%PDF-");
                console.log(v,"PDF rendered");
              }catch(error){
                if(error.message!=="Printing is not available"||!await js('navigator.userAgent.includes("Edg/")'))throw error;
                console.log(v,"Edge PDF output unavailable, print CSS checked");
              }
              await send("Emulation.setEmulatedMedia",{media:"screen"});
            }
          }
          if(width===1440){
            console.log("Six CSV files and print layouts verified");
            await click("#reset");
            await ready("reports");
          }
        }
        if(key==="settings"&&width===1440){
          await change(".setting input","101");
          await click(".setting button");
          assert.ok(await js('document.querySelector(".setting input").validationMessage.length>0'));
          await change(".setting input","51");
          await click(".setting button");
          await wait('document.body.innerText.includes("Saved 51%")');
        }
        if(key==="quality"){
          await wait('document.querySelector("#comparison table")');
          if(width===390)await shot("review-mobile");
        }
        await fit(key);
      }
      console.log(width,"px: 10 pages, charts, navigation, reports and overflow checks passed");
    }
  }
  assert.deepEqual(errors,[]);
  // The last scenario owns the private browser. Let it flush and release the profile.
  if(mode==="files")await send("Browser.close");
}finally{socket.close();}
