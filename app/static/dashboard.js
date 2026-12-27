import {$,el,call,focusText,ICON,plural} from "./common.js";
let bills=[],stock=[],last="";
document.querySelectorAll("h2").forEach((h,i)=>focusText(h,h.textContent,150+i*90));
const td=(t,num)=>el("td",{textContent:t??"",className:num?"num":""});
const hit=(q,...v)=>v.join(" ").toLowerCase().includes(q);
function draw(){
  const q=$("q").value.trim().toLowerCase(),waiting=bills.reduce((n,b)=>n+b.waiting,0),open=bills.filter(b=>b.waiting);
  focusText($("title"),waiting?`${plural(waiting,"row needs","rows need")} checking`:bills.length?"Everything is checked":"Add your first bill");
  $("sub").textContent=waiting?`From ${plural(open.length,"bill")}. They join your stock once you have looked at them.`:bills.length?"Every row you accepted is in stock.":"Photograph a distributor's bill. Rows that pass every check go straight into stock.";
  $("check").hidden=!waiting;if(waiting)$("check").href=`/bills/${open.at(-1).id}`;
  const shown=bills.filter(b=>hit(q,b.supplier,b.invoice_no,b.date));
  $("events").replaceChildren(...(shown.length?shown.map(b=>el("li",{},el("span",{className:"dot"+(b.waiting?" wait":"")},b.waiting?ICON.eye():ICON.bill()),
    el("div",{},el("a",{href:`/bills/${b.id}`,textContent:b.supplier||`Bill ${b.id}`}),el("div",{className:"soft small",textContent:[b.invoice_no&&`Bill ${b.invoice_no}`,b.date,`${b.posted} in stock`,b.rejected&&`${b.rejected} left out`].filter(Boolean).join("  ·  ")})),
    el("span",{className:"tag"+(b.waiting?" wait":""),textContent:b.waiting?`${b.waiting} to check`:"Done"}))):[el("p",{className:"soft",textContent:q?"No bill matches your search.":"Bills you add will be listed here."})]));
  const rows=stock.filter(s=>hit(q,s.name,s.batch));
  $("rows").replaceChildren(...rows.map(s=>el("tr",{},el("td",{},el("a",{href:`/bills/${s.bills.at(-1)}`,textContent:s.name,style:"text-decoration:none;font-weight:500"})),td(s.batch),td(s.expiry.slice(5)+"/"+s.expiry.slice(0,4)),td(s.mrp.toFixed(2),1),td(s.strips,1),
    el("td",{},el("span",{className:"tag "+s.expiry_state,textContent:{good:"Good",soon:"Expires soon",expired:"Expired"}[s.expiry_state]})))));
  $("table").hidden=!rows.length;$("none").hidden=!!rows.length;$("none").textContent=q&&stock.length?"No medicine matches your search.":"Nothing in stock yet.";
  $("count").textContent=stock.length?plural(stock.length,"batch","batches"):"";
  const n=s=>stock.filter(x=>x.expiry_state===s).length;
  $("facts").replaceChildren(...[["Batches",stock.length],["Strips",stock.reduce((a,s)=>a+s.strips,0)],["Expire within 3 months",n("soon")],["Expired",n("expired")]].map(([k,v])=>el("li",{},el("span",{className:"soft",textContent:k}),el("b",{textContent:v}))))}
async function load(){
  try{const r=await Promise.all([call("/api/bills"),call("/api/stock"+($("asof").value?`?as_of=${$("asof").value}`:""))]),now=JSON.stringify(r);
    if(now!==last){last=now;[bills,stock]=r;draw()}}
  catch(e){$("sub").textContent="The app is not answering. Is it still running?";if(!last)focusText($("title"),"Not connected")}}
$("q").oninput=draw;$("asof").onchange=load;
document.querySelectorAll("nav a").forEach(a=>a.onclick=e=>{e.preventDefault();document.querySelectorAll("nav a").forEach(x=>x.classList.toggle("on",x===a));const t=document.querySelector(a.hash);(t||document.body).scrollIntoView({behavior:matchMedia("(prefers-reduced-motion:reduce)").matches?"auto":"smooth",block:"start"})});
call("/api/mode").then(m=>$("replay").hidden=!m.replay).catch(()=>{});
load();setInterval(()=>document.hidden||load(),4000);addEventListener("pageshow",load);
