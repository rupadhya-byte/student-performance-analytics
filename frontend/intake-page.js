import {shell,activate} from "./shell.js";
shell();
function route(){
  const quality=location.hash==="#quality";
  document.getElementById("uploadPane").hidden=quality;
  document.getElementById("qualityPane").hidden=!quality;
  activate(quality?"quality":"upload");
}
window.addEventListener("hashchange",route);
route();
