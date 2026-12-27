export const $=id=>document.getElementById(id);
export const el=(tag,props={},...kids)=>{const e=Object.assign(document.createElement(tag),props);e.append(...kids.filter(k=>k!=null));return e};
export async function call(url,opt){const r=await fetch(url,opt),d=await r.json().catch(()=>({}));if(!r.ok)throw Object.assign(new Error(typeof d.detail==="string"?d.detail:"Something went wrong."),{status:r.status});return d}
/** Set a heading so that its words come into focus one after another. */
export function focusText(node,text=node.textContent,delay=0){
  if(node.dataset.shown===text)return;node.dataset.shown=text;node.classList.add("focus");node.style.setProperty("--d",delay+"ms");
  node.replaceChildren(...text.trim().split(/\s+/).flatMap((w,i)=>{const s=el("span",{className:"w",textContent:w});s.style.setProperty("--i",i);return i?[" ",s]:[s]}))}
export const rise=(node,ms=0)=>{node.classList.add("rise");node.style.setProperty("--d",ms+"ms");return node};
const icon=d=>{const s=document.createElementNS("http://www.w3.org/2000/svg","svg");for(const[k,v]of Object.entries({width:20,height:20,viewBox:"0 0 24 24",fill:"none",stroke:"currentColor","stroke-width":1.7,"stroke-linecap":"round","stroke-linejoin":"round","aria-hidden":"true"}))s.setAttribute(k,v);const p=document.createElementNS(s.namespaceURI,"path");p.setAttribute("d",d);s.append(p);return s};
export const ICON={bill:()=>icon("M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6"),eye:()=>icon("M12 8v5M12 16.5v.01M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z")};
export const plural=(n,one,many=one+"s")=>`${n} ${n===1?one:many}`;
