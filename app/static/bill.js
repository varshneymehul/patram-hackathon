import {$,el,call,focusText,rise,plural} from "./common.js";
let file=null,run=0,scale=1,x=0,y=0,replay=false;
const body=$("body"),next=$("next"),say=t=>$("status").textContent=t;
const pause=ms=>new Promise(r=>setTimeout(r,ms));

function step(n,title){focusText($("title"),title);[...$("steps").children].forEach((li,i)=>{li.className=i===n?"on":i<n?"past":"";i===n?li.setAttribute("aria-current","step"):li.removeAttribute("aria-current")})}
function show(...nodes){body.replaceChildren(...nodes.filter(Boolean).map((n,i)=>rise(n,120+i*90)));body.scrollTop=0;body.querySelectorAll("h2").forEach((h,i)=>focusText(h,h.textContent,200+i*110))}
const group=(title,...kids)=>el("section",{className:"card group"},el("h2",{textContent:title}),el("div",{className:"in"},...kids));
const banner=(title,text,...buttons)=>{const b=el("b",{textContent:title});focusText(b,title,250);return el("div",{className:"banner",role:"alert"},b,el("span",{textContent:text}),buttons.length?el("div",{className:"bar"},...buttons):null)};
const go=(label,fn,off=false)=>{next.textContent=label;next.onclick=fn;next.disabled=off};

/* Photo: trim scanner bars and empty paper for display only. The file that is read is never changed. */
async function setPhoto(src,name){
  const im=new Image();im.src=src;await im.decode();
  const k=Math.min(1,700/Math.max(im.width,im.height)),c=el("canvas",{width:Math.round(im.width*k),height:Math.round(im.height*k)}),g=c.getContext("2d",{willReadFrequently:true});g.drawImage(im,0,0,c.width,c.height);
  const d=g.getImageData(0,0,c.width,c.height).data,W=c.width,H=c.height,grey=(i,j)=>d[(j*W+i)*4]*.3+d[(j*W+i)*4+1]*.59+d[(j*W+i)*4+2]*.11;
  const span=(n,m,at,ok)=>{let a=0,b=n-1;while(a<b&&!ok(a,m,at))a++;while(b>a&&!ok(b,m,at))b--;return[a,b+1]};
  const light=(i,m,at)=>{let s=0;for(let j=0;j<m;j++)s+=at(i,j);return s/m>=24},[x0,x1]=span(W,H,grey,light),[y0,y1]=span(H,W,(j,i)=>grey(i,j),light);
  const ink=(lo,hi,at)=>i=>{let n=0;for(let j=lo;j<hi;j++)if(at(i,j)<170&&++n>=4)return true;return false};
  let L=x0,R=x1,T=y0,B=y1;const col=ink(y0,y1,grey),row=ink(x0,x1,(j,i)=>grey(i,j));while(L<R&&!col(L))L++;while(R>L&&!col(R-1))R--;while(T<B&&!row(T))T++;while(B>T&&!row(B-1))B--;
  if(R-L<40||B-T<40)[L,R,T,B]=[0,W,0,H];const p=10;L=Math.max(x0,L-p);R=Math.min(x1,R+p);T=Math.max(y0,T-p);B=Math.min(y1,B+p);
  const out=el("canvas",{width:(R-L)/k,height:(B-T)/k});out.getContext("2d").drawImage(im,L/k,T/k,out.width,out.height,0,0,out.width,out.height);
  $("photo").src=out.toDataURL("image/jpeg",.92);$("save").href=src;$("save").download=name;$("drop").hidden=true;$("sheet").hidden=false;$("tools").hidden=false;zoom(1)}
function place(){$("sheet").style.transform=`translate(${x}px,${y}px) scale(${scale})`;$("view").classList.toggle("big",scale>1)}
function zoom(s){scale=Math.min(5,Math.max(1,s));if(scale===1)x=y=0;place()}
$("in").onclick=()=>zoom(scale*1.4);$("out").onclick=()=>zoom(scale/1.4);$("fit").onclick=()=>zoom(1);
$("view").onpointerdown=e=>{if(scale===1||e.target.closest("label"))return;const a=e.clientX-x,b=e.clientY-y;$("view").setPointerCapture(e.pointerId);$("view").classList.add("drag");$("view").onpointermove=m=>{x=m.clientX-a;y=m.clientY-b;place()}};
$("view").onpointerup=$("view").onpointercancel=()=>{$("view").onpointermove=null;$("view").classList.remove("drag")};

/* 1. Photo */
function choose(problem){
  file=null;$("sheet").hidden=true;$("tools").hidden=true;$("drop").hidden=false;step(0,"Add a bill");focusText($("droptitle"),"Drop a bill here",250);
  show(problem?banner("That photo did not work",problem):null,
    group("What happens next",el("div",{className:"box"},el("h3",{textContent:"Patram reads the photo"}),el("p",{className:"why",textContent:"It copies the printed table: medicine, batch, expiry, quantity, MRP and amounts."})),
      el("div",{className:"box"},el("h3",{textContent:"Every row is checked"}),el("p",{className:"why",textContent:"Rows that add up go into stock. Anything doubtful waits for you, with the reason."})),
      el("div",{className:"box"},el("h3",{textContent:"Nothing leaves this computer"}),el("p",{className:"why",textContent:replay?"Sample mode is on, so only the sample bills will work.":"A clear, straight photo of the whole bill works best."}))));
  go("Choose photo",()=>$("file").click())}
async function picked(f){if(!f)return;file=f;try{await setPhoto(URL.createObjectURL(f),f.name)}catch{return choose("It could not be opened as an image.")}read(false)}
$("file").onchange=e=>{const f=e.target.files[0];e.target.value="";picked(f)};
for(const t of["dragover","dragleave","drop"])$("view").addEventListener(t,e=>{e.preventDefault();$("drop").classList.toggle("over",t==="dragover");if(t==="drop"&&!$("drop").hidden)picked(e.dataTransfer.files[0])});

/* 2. Reading: Patram's answer, laid out as it arrives */
function live(){
  const facts={},dl=el("dl",{className:"pair"});for(const k of["Supplier","Invoice no","Date","Total"])dl.append(el("div",{},el("dt",{textContent:k}),facts[k.toLowerCase()]=el("dd")));
  const head=el("tr"),rows=el("tbody"),note=el("p",{className:"soft"}),clock=el("span",{textContent:"Looking at the page"});
  const put=(node,t)=>{if(node.textContent!==t)node.firstChild&&t.startsWith(node.textContent)?node.firstChild.textContent=t:node.replaceChildren(el("span",{textContent:t}))};
  show(el("div",{className:"bar"},el("span",{className:"pulse"}),clock),group("Bill",el("div",{className:"box"},dl)),group("Rows as printed",note,el("div",{className:"scroll"},el("table",{className:"live"},el("thead",{},head),rows))));
  note.textContent=replay?"Playing back Patram's earlier answer, faster than it reads.":"Patram writes the table cell by cell. This can take a minute or two.";
  return{clock,text(t){let n=-1;for(const raw of t.split("\n")){const line=raw.trim(),m=line.match(/^\W*(supplier|invoice no|date|total)\W*:\W*(.*)/i);
      if(m&&n<0){put(facts[m[1].toLowerCase()],m[2]);continue}
      if(!line.startsWith("|")||/^[|\s:-]+$/.test(line)&&line.includes("-"))continue;
      const cells=line.slice(1).replace(/\|$/,"").split("|").map(c=>c.trim()),tr=n<0?head:rows.children[n]||rows.appendChild(el("tr"));
      cells.forEach((c,i)=>put(tr.children[i]||tr.appendChild(el(n<0?"th":"td")),c));n++}}}}
async function read(force){
  const mine=++run,started=Date.now();step(1,"Reading the bill");say("Reading the bill.");$("sheet").classList.add("reading");go("Reading",null,true);const ui=live();
  try{
    const form=new FormData();form.append("file",file);if(force)form.append("allow_same_number","true");
    const{job}=await call("/api/bills",{method:"POST",body:form});
    for(;;){const j=await call(`/api/jobs/${job}`);if(mine!==run)return;ui.text(j.text);
      if(j.stage==="failed")throw Object.assign(new Error(j.error),{of:j.duplicate_of});
      if(j.stage==="done"){await pause(700);history.replaceState(null,"",`/bills/${j.bill_id}`);return review(j.bill_id,j.seconds)}
      const s=Math.round((Date.now()-started)/1000);ui.clock.textContent=j.stage==="queued"?"Waiting for the bill before this one":j.text?`Writing the table, ${s} s`:`Looking at the page, ${s} s`;await pause(300)}
  }catch(e){if(mine!==run)return;say(e.message);step(0,"Add a bill");const again=el("button",{className:"btn sm",textContent:"Choose another photo",onclick:()=>choose()});
    show(banner(e.of||e.status===409?"This bill is already here":"The bill was not added",e.message,...(e.of&&!force?[el("button",{className:"btn dark sm",textContent:"It is a different bill, add it",onclick:()=>read(true)})]:[]),again));go("Choose photo",()=>choose())}
  finally{if(mine===run)$("sheet").classList.remove("reading")}}

/* 3. Check */
const FIELDS=[["name","Medicine","w6"],["batch","Batch","w3"],["expiry","Expiry","w3"],["qty","Quantity",""],["free","Free",""],["mrp","MRP",""]];
const value=(r,k)=>k==="mrp"&&r[k]!=null?r[k].toFixed(2):r[k]??"";
function rowForm(l,done){
  const r=l.as_read,inputs={},why=l.reasons.join(" "),err=el("p",{className:"err",role:"alert",hidden:true}),title=el("h3",{textContent:r.name||"Unnamed row"});
  const doubt=k=>r.unsure.includes(k)||{name:/^Medicine|medicine name/,batch:/^Batch|batch number/,expiry:/Expiry|an expiry/,qty:/Quantity|a quantity/,mrp:/MRP/}[k]?.test(why);
  const fold=el("div",{className:"fold"}),act=async(path,values)=>{buttons.forEach(b=>b.disabled=true);
    try{await call(`/api/lines/${l.id}/${path}`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(values?{values}:{})});fold.classList.add("gone");await pause(560);fold.remove();done()}
    catch(e){err.textContent=e.message;err.hidden=false;buttons.forEach(b=>b.disabled=false)}};
  const hints={},looks=el("p",{className:"looks",hidden:true});
  const similar=el("div",{className:"similar",hidden:true});let offered="";
  fold.suggest=list=>{const now=JSON.stringify(list||[]);if(now===offered||!list?.length)return;offered=now;similar.hidden=false;
    similar.replaceChildren(el("span",{textContent:"Similar names on the medicine list. A close name can be a different medicine, so check the bill."}),
      el("span",{className:"picks"},...list.map(m=>el("button",{type:"button",onclick:()=>{inputs.name.value=m.name.toUpperCase();inputs.name.dispatchEvent(new Event("input"))}},m.name,el("i",{textContent:`${Math.round(m.similarity*100)}% similar`})))))};
  fold.compare=(second,looking)=>{looks.hidden=!(second||looking);
    if(!second)return looks.replaceChildren(el("span",{className:"pulse"})," Patram is taking a second look");
    looks.textContent=second.differs.length?"Patram's two readings differ. Pick what is printed, or type it.":"Both of Patram's readings agree. Still compare them with the bill.";
    for(const k of second.differs){const first=String(value(r,k)),other=second[k];if(hints[k]?.childNodes.length)continue;inputs[k].parentNode.classList.add("doubt");
      const picks=[first,other].map((v,i)=>el("button",{type:"button",textContent:v||"unclear",disabled:!v,title:i?"Second reading":"First reading",onclick:()=>{inputs[k].value=v;mark()}}));
      const mark=()=>picks.forEach((p,i)=>p.setAttribute("aria-pressed",!!p.textContent&&!p.disabled&&inputs[k].value===[first,other][i]));
      inputs[k].addEventListener("input",mark);hints[k].append(...picks);mark()}};
  const buttons=[el("button",{type:"submit",className:"btn dark sm",textContent:"Add to stock"}),el("button",{type:"button",className:"btn sm",textContent:"Leave out",onclick:()=>act("reject")})];
  fold.append(el("div",{},el("form",{className:"box",onsubmit:e=>{e.preventDefault();act("confirm",{rate:r.rate,...Object.fromEntries(FIELDS.map(([k])=>[k,inputs[k].value]))})}},title,el("p",{className:"why",textContent:why}),looks,
    el("div",{className:"form"},...FIELDS.map(([k,label,w])=>el("label",{className:w+(doubt(k)?" doubt":"")},label,inputs[k]=el("input",{value:value(r,k),autocomplete:"off"}),hints[k]=el("span",{className:"picks"}))).flatMap((n,i)=>i?[n]:[n,similar])),err,el("div",{className:"bar"},...buttons))));
  return fold}
async function review(id,seconds){
  let b=await call(`/api/bills/${id}`);const waiting=b.lines.filter(l=>l.state==="WAITING");document.title=b.supplier||`Bill ${id}`;
  if(!waiting.length)return finish(b);
  step(2,"Check the rows");say(`${plural(waiting.length,"row needs","rows need")} checking.`);
  const forms=el("div",{style:"display:grid;gap:14px"}),passed=el("ul",{className:"passed"}),passedGroup=group("In stock from this bill",passed),alert=banner("","");
  const paint=()=>{const left=b.lines.filter(l=>l.state==="WAITING").length,posted=b.lines.filter(l=>l.state==="POSTED");
    focusText(alert.firstChild,`${plural(left,"row needs","rows need")} a look`);alert.lastChild.textContent="Compare the yellow fields with the bill, then add or leave out each row.";
    passedGroup.hidden=!posted.length;passed.replaceChildren(...posted.map(l=>el("li",{},el("div",{},el("div",{textContent:l.name,style:"font-weight:500"}),el("div",{className:"soft small",textContent:`Batch ${l.batch}  ·  ${l.expiry.slice(5)}/${l.expiry.slice(0,4)}  ·  MRP ${l.mrp.toFixed(2)}  ·  ${plural(l.strips,"strip")}`})),el("span",{className:"tag",textContent:l.posted_by==="person"?"Checked by you":"Passed"}))))};
  const done=async()=>{b=await call(`/api/bills/${id}`);if(!b.lines.some(l=>l.state==="WAITING"))return finish(b);paint();say("Saved.")};
  const cards=new Map(waiting.map(l=>[l.id,rowForm(l,done)]));forms.append(...cards.values());
  const compare=()=>b.lines.forEach(l=>{if(l.state==="WAITING"){const c=cards.get(l.id);c?.compare(l.as_read.second,b.looking_again);c?.suggest(l.suggestions)}});compare();
  show(alert,...b.warnings.map(w=>el("p",{className:"box small",textContent:w})),group("Needs checking",forms),passedGroup,group("Bill",el("div",{className:"box"},facts(b,seconds))));paint();
  go("Finish later →",()=>location.href="/");
  (async()=>{while(b.looking_again){await pause(1500);try{b=await call(`/api/bills/${id}`)}catch{continue}compare();if(!b.looking_again)say("The second look is finished.")}})()}
const facts=(b,s)=>el("dl",{className:"pair"},...[["Supplier",b.supplier],["Invoice no",b.invoice_no],["Date",b.date],["Total",b.total?.toFixed(2)],...(s?[["Patram's reading time",`${s} s`]]:[])].map(([k,v])=>el("div",{},el("dt",{textContent:k}),el("dd",{textContent:v||"Not read"}))));

/* 4. Stock */
function finish(b){
  const n=s=>b.lines.filter(l=>l.state===s).length,mine=b.lines.filter(l=>l.posted_by==="person").length;step(3,n("POSTED")?"In stock":"Nothing added");say("This bill is finished.");
  const tile=(v,t)=>el("div",{className:"box"},el("b",{textContent:v}),el("span",{className:"soft",textContent:t}));
  show(el("div",{className:"sum"},tile(n("POSTED")-mine,"passed the checks"),tile(mine,"checked by you"),tile(n("REJECTED"),"left out")),
    group("Rows",el("ul",{className:"passed"},...b.lines.map(l=>{const ok=l.state==="POSTED";return el("li",{},el("div",{},el("div",{textContent:ok?l.name:l.as_read.name,style:"font-weight:500"}),ok?el("div",{className:"soft small",textContent:`Batch ${l.batch}  ·  ${l.expiry.slice(5)}/${l.expiry.slice(0,4)}  ·  MRP ${l.mrp.toFixed(2)}  ·  ${plural(l.strips,"strip")}`}):null),
      el("span",{className:"tag"+(ok?"":" out"),textContent:ok?(l.posted_by==="person"?"Checked by you":"Passed"):"Left out"}))}))),group("Bill",el("div",{className:"box"},facts(b))));
  go("Add another bill →",()=>location.href="/add")}

replay=await call("/api/mode").then(m=>m.replay).catch(()=>false);
const id=location.pathname.match(/^\/bills\/(\d+)/)?.[1];
if(id)try{$("drop").hidden=true;await review(id);await setPhoto(`/api/bills/${id}/photo`,`bill-${id}.jpg`)}catch(e){if(e.status===404){choose();body.prepend(banner("No such bill","It may be in a different stock file."))}else throw e}
else choose();
