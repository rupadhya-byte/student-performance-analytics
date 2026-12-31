window.addEventListener("load",async()=>{
  const get=id=>document.getElementById(id);
  async function ready() {
    while(document.querySelector("main").inert) await new Promise(resolve=>setTimeout(resolve,50));
  }
  try {
    await ready();
    const transfer=new DataTransfer();
    transfer.items.add(new File(["Roll,Name,student_name,attendance_percentage,Attendance\n01,Alex,Ali,85,9"],"first.csv"));
    get("file").files=transfer.files;
    get("file").dispatchEvent(new Event("change"));
    await ready();
    if(!get("title").textContent.includes("first.csv")) throw Error("selection");
    if(get("map-name").value||get("map-attendance").value)throw Error("ambiguous mapping");
    get("import").click();
    await ready();
    if(!get("message").textContent.includes("Map Student ID"))throw Error("required validation");
    const drop=new DataTransfer();
    drop.items.add(new File(["Student ID,student_name,Marks,Maximum,Department,class_name,Section,Subject,Period,attendance_percentage,Preferred\n001,Robin,110,100,Arts,One,A,Drama,May,89,Alex"],"second.csv"));
    get("drop").dispatchEvent(new DragEvent("drop",{dataTransfer:drop}));
    await ready();
    if(!get("title").textContent.includes("second.csv")) throw Error("drop");
    for(const [field,header] of Object.entries({name:"student_name",class:"class_name",attendance:"attendance_percentage"})){
      if(get("map-"+field).value!==header)throw Error("auto mapping "+field);
    }
    get("map-name").value="Preferred";
    get("map-name").dispatchEvent(new Event("change"));
    get("import").click();
    await ready();
    const input=get("edit-1-marks");
    input.value="70";
    input.dispatchEvent(new Event("input"));
    get("check").click();
    await ready();
    get("save").click();
    await ready();
    const response=await fetch(get("exports").querySelector("a").href);
    if(!(await response.text()).includes("001,Alex,Arts,One,A,Drama,May,70.0,100.0,89.0")) throw Error("manual override or export");
    for(const [index,mark] of [[0,"110"],[1,"70"]]){
      get("revision").selectedIndex=index;
      get("revision").dispatchEvent(new Event("change"));
      await ready();
      if(get("edit-1-marks").value!==mark) throw Error("comparison");
    }
    document.body.textContent="BROWSER_PASS";
  } catch(error) { document.body.textContent=String(error)+" "+get("message").textContent; }
});
