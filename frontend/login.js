const form=document.getElementById("signin"), password=form.elements.password;
const show=document.getElementById("show"), button=document.getElementById("submit");
const feedback=document.getElementById("feedback");
show.onclick=()=>{
  const visible=password.type==="password";
  password.type=visible?"text":"password";
  show.textContent=visible?"Hide":"Show";
  show.setAttribute("aria-label",show.textContent+" password");
};
form.onsubmit=async event=>{
  event.preventDefault();
  if(button.disabled)return;
  button.disabled=true;
  button.textContent="Signing in…";
  feedback.textContent="";
  try{
    const response=await fetch("/auth/login",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({username:form.elements.username.value.trim(),password:password.value}),
      signal:AbortSignal.timeout(20000)});
    if(response.ok){
      sessionStorage.clear();
      location.replace("/");
      return;
    }
    feedback.textContent=response.status===429?"Too many attempts. Try again in a few minutes.":"Unable to sign in. Check your credentials.";
  }catch{
    feedback.textContent="Unable to reach Student Tracker. Please try again.";
  }finally{
    password.value="";
    button.disabled=false;
    button.textContent="Sign in";
  }
};
