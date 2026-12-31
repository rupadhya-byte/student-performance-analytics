SwaggerUIBundle({
  url:"/openapi.json",dom_id:"#swagger-ui",validatorUrl:null,deepLinking:true,
  requestInterceptor:async req=>{
    if(new URL(req.url,location.href).origin!==location.origin)throw Error("Local requests only");
    if(!["GET","HEAD"].includes((req.method||"GET").toUpperCase())){
      const session=await (await facultyRequest("/auth/session")).json();
      req.headers["X-CSRF-Token"]=session.csrf;
    }
    return req;
  }
});
