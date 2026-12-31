// Export the rendered snapshot. Never re-query changed thresholds during download.
export function csvCell(value){
  let text=String(value);
  if(/^[\s\p{Cf}\p{Cc}]*[=+@＝＋＠－-]|^[\t\r\n]/u.test(text))text="'"+text;
  return '"'+text.replaceAll('"','""')+'"';
}

export function reportCSV(paper){
  const rows=[];
  for(const node of paper.querySelectorAll("h2,h3,p,tr,.chart-summary li,figcaption")){
    if(node.closest(".no-print"))continue;
    rows.push(node.matches("tr")?Array.from(node.cells,c=>c.textContent):[node.textContent]);
  }
  return "\uFEFF"+rows.map(row=>row.map(csvCell).join(",")).join("\r\n")+"\r\n";
}

export function download(paper,type){
  const url=URL.createObjectURL(new Blob([reportCSV(paper)],{type:"text/csv;charset=utf-8"}));
  const link=document.createElement("a");
  link.href=url;
  link.download="student-tracker-"+type.toLowerCase().replaceAll(" ","-")+".csv";
  link.click();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
}
