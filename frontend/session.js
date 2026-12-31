// The session cookie stays HttpOnly. The per-session CSRF value lives only in memory.
(()=>{
  let csrf, timer, leaving=false;
  const tabs="BroadcastChannel" in window?new BroadcastChannel("faculty-signout"):null;
  function leave(){
    if(leaving)return;
    leaving=true;
    clearTimeout(timer);
    document.documentElement.hidden=true;
    sessionStorage.clear();
    location.replace("/login");
  }
  async function identify(){
    try{
      const response=await fetch("/auth/session",{cache:"no-store",signal:AbortSignal.timeout(15000)});
      if(!response.ok)return leave();
      const data=await response.json();
      if(csrf&&csrf!==data.csrf)return leave();
      csrf=data.csrf;
      clearTimeout(timer);
      timer=setTimeout(identify,Math.min(data.remaining*1000,2147483647));
      return data.name;
    }catch{leave();}
  }
  const identity=identify();
  window.facultyRequest=async(url,options={})=>{
    if(new URL(url,location.href).origin!==location.origin)throw Error("Local requests only");
    if(!["GET","HEAD"].includes(options.method||"GET")){
      await identity;
      if(!csrf||leaving)throw Error("Sign in required");
      options={...options,headers:{...options.headers,"X-CSRF-Token":csrf}};
    }
    const response=await fetch(url,options);
    if(response.status===401)leave();
    return response;
  };
  window.bindFaculty=async()=>{
    const name=await identity;
    if(!name)return;
    const label=document.getElementById("faculty");
    label.textContent=name;
    label.title=name;
    const logout=document.getElementById("logout");
    logout.onclick=async()=>{
      logout.disabled=true;
      try{
        const response=await window.facultyRequest("/auth/logout",{method:"POST",body:"",signal:AbortSignal.timeout(10000)});
        if(response.ok||response.status===401){
          tabs?.postMessage("signed-out");
          return leave();
        }
      }catch{}
      logout.textContent="Retry logout";
      logout.disabled=false;
    };
  };
  if(tabs)tabs.onmessage=()=>leave();
  window.addEventListener("pagehide",()=>{document.documentElement.hidden=true;});
  window.addEventListener("pageshow",event=>{if(event.persisted)location.reload();});
  document.addEventListener("visibilitychange",()=>{if(!document.hidden)identify();});
})();
