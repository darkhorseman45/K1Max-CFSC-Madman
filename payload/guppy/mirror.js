'use strict';
const $=id=>document.getElementById(id);
const img=$('screen'), surface=$('touch-surface'), status=$('status');
const store='guppyMirrorAccessCode';
const client=Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('');
let key='', generation=0, lastFrame=0, imageURL=null, gesture=null, busy=false;
let note='';
function remembered(){try{return localStorage.getItem(store)||'';}catch(e){return '';}}
function remember(value){try{value?localStorage.setItem(store,value):localStorage.removeItem(store);}catch(e){}}
function valid(value){return /^[0-9a-f]{32}$/.test(value);}
function live(){return !!key&&lastFrame>0&&performance.now()-lastFrame<5000&&!document.hidden;}
function render(){
  surface.classList.toggle('active',live());
  $('mode').textContent=live()?'Mouse control active':'Reconnecting automatically…';
  status.textContent=note||(live()?'Live':key?'Waiting for Sick Fish Barracuda…':'Enter access code');
}
function reset(clear){
  gesture=null;busy=false;generation++;lastFrame=0;key='';note='';
  if(clear)remember('');
  $('login').hidden=false;$('toolbar').hidden=true;$('empty').hidden=false;
  $('empty').textContent='Connect to view the printer screen';
  img.removeAttribute('src');if(imageURL)URL.revokeObjectURL(imageURL);imageURL=null;
  render();
}
async function poll(g){
  if(g!==generation||!key)return;
  const controller=new AbortController(), timeout=setTimeout(()=>controller.abort(),5000);
  try{
    const r=await fetch('frame.png',{headers:{'X-Guppy-Key':key},cache:'no-store',signal:controller.signal});
    if(g!==generation)return;
    if(r.status===401){reset(true);note='Incorrect access code';render();return;}
    if(!r.ok)throw Error('Frame unavailable');
    const blob=await r.blob();
    if(g!==generation)return;
    const next=URL.createObjectURL(blob),prev=imageURL;imageURL=next;
    img.onload=()=>{
      if(g!==generation)return;
      lastFrame=performance.now();remember(key);$('empty').hidden=true;
      if(prev)URL.revokeObjectURL(prev);render();
    };
    img.src=next;
  }catch(e){if(g===generation)render();}
  finally{clearTimeout(timeout);if(g===generation&&key)setTimeout(()=>poll(g),400);}
}
function connect(value){
  if(!valid(value)){note='Enter the 32-character code';render();return;}
  key=value;note='';generation++;lastFrame=0;
  $('login').hidden=true;$('toolbar').hidden=false;$('key').value='';
  render();poll(generation);
}
$('login').addEventListener('submit',e=>{e.preventDefault();connect($('key').value.trim());});
$('disconnect').addEventListener('click',()=>reset(true));
function xy(e){
  const r=img.getBoundingClientRect(),scale=Math.min(r.width/800,r.height/480);
  const left=r.left+(r.width-800*scale)/2,top=r.top+(r.height-480*scale)/2;
  return {x:Math.max(0,Math.min(799,Math.floor((e.clientX-left)/scale))),
          y:Math.max(0,Math.min(479,Math.floor((e.clientY-top)/scale)))};
}
async function send(start,end){
  if(busy||!live())return;
  const g=generation;
  const drag=Math.hypot(end.x-start.x,end.y-start.y)>12;
  const payload={action:drag?'drag':'tap',client,x:start.x,y:start.y};
  if(drag){payload.end_x=end.x;payload.end_y=end.y;}
  busy=true;note=drag?'Sending swipe…':'Sending click…';render();
  const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),4000);
  try{
    const r=await fetch('pointer',{method:'POST',headers:{'Content-Type':'application/json','X-Guppy-Key':key},body:JSON.stringify(payload),cache:'no-store',signal:controller.signal});
    if(g!==generation)return;
    const result=await r.json();
    if(!r.ok)throw Error(result.error||'Touch unavailable');
    note=drag?'Swipe sent':'Click sent';
  }catch(e){if(g===generation)note='Mouse: '+e.message;}
  finally{
    clearTimeout(timeout);
    if(g===generation){busy=false;render();setTimeout(()=>{if(g===generation&&!busy){note='';render();}},2500);}
  }
}
surface.addEventListener('pointerdown',e=>{
  if(!live()||busy||gesture||e.button!==0)return;
  e.preventDefault();gesture={id:e.pointerId,start:xy(e)};
  surface.setPointerCapture(e.pointerId);
});
surface.addEventListener('pointerup',e=>{
  if(!gesture||gesture.id!==e.pointerId)return;
  e.preventDefault();const start=gesture.start;gesture=null;
  send(start,xy(e));
});
surface.addEventListener('pointercancel',()=>{gesture=null;});
surface.addEventListener('lostpointercapture',()=>{gesture=null;});
document.addEventListener('visibilitychange',()=>{if(document.hidden)gesture=null;render();});
setInterval(render,250);
const saved=remembered();if(valid(saved))connect(saved);else reset(false);
