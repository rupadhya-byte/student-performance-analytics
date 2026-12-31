// Each navigation gets an immutable dataset scope and its own cancellation signal.
export async function request(path,signal,method="GET",body){
  const timeout=AbortSignal.timeout(60000);
  let response,data;
  try{
    response=await facultyRequest("/api/datasets"+path,{
      method,signal:signal?AbortSignal.any([timeout,signal]):timeout,cache:"no-store",
      headers:body?{"Content-Type":"application/json"}:{},
      body:body?JSON.stringify(body):undefined
    });
    data=await response.json();
  }catch(error){
    if(signal?.aborted)throw error;
    throw Error(method==="GET"?"Unable to load data. Check the Student Tracker server and retry.":
      "Save could not be confirmed. Reload and check the record before submitting again.");
  }
  if(!response.ok) throw Error(Array.isArray(data.detail)?data.detail.map(x=>x.msg).join(". "):data.detail||"Request failed");
  return data;
}
const writes=new Set();
export const waitForWrites=()=>Promise.allSettled([...writes]);

export function client(dataset,filters,signal){
  const base="/"+dataset;
  const pending=new Map();
  function load(path){
    if(!pending.has(path)){
      pending.set(path,request(base+path,signal).finally(()=>pending.delete(path)));
    }
    return pending.get(path);
  }
  const read=(path,extra={})=>load(path+"?"+new URLSearchParams({...filters,...extra}));
  return {
    signal, filters,
    analytics:(kind,extra)=>read("/analytics/"+kind,extra),
    heatmap:(kind,page)=>read("/heatmaps/"+kind,page),
    heatmapURL:(kind,page)=>"/api/datasets"+base+"/heatmaps/"+kind+"/image?"+new URLSearchParams({...filters,...page}),
    risk:(suffix="",extra)=>read("/risk"+suffix,extra),
    list:key=>load("/"+key),
    save(key,method,body){
      const action=request(base+"/"+key,undefined,method,body).finally(()=>writes.delete(action));
      writes.add(action);
      return action;
    }
  };
}
