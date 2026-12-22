'use strict';
(()=>{
 if(document.getElementById('guppy-screen-addon'))return;
 const mount=()=>{
  if(document.getElementById('guppy-screen-addon'))return;
  const btn=document.createElement('button');btn.id='guppy-screen-addon';btn.type='button';btn.textContent='Sick Fish Barracuda';
  const dlg=document.createElement('dialog');dlg.id='guppy-screen-dialog';
  const bar=document.createElement('div');bar.className='guppy-screen-dialog-bar';
  const title=document.createElement('strong');title.textContent='Sick Fish Barracuda';
  const close=document.createElement('button');close.type='button';close.textContent='Close';bar.append(title,close);
  const wrap=document.createElement('div');wrap.className='guppy-screen-frame';
  dlg.append(bar,wrap);document.body.append(btn,dlg);
  function shutdown(){wrap.replaceChildren();if(dlg.open)dlg.close();}
  close.addEventListener('click',shutdown);dlg.addEventListener('cancel',e=>{e.preventDefault();shutdown();});
  btn.addEventListener('click',()=>{if(dlg.open)return;const frame=document.createElement('iframe');frame.title='Live Sick Fish Barracuda';frame.src='/guppy-screen/';wrap.replaceChildren(frame);dlg.showModal();});
 };
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount,{once:true});else mount();
})();

/* BEGIN ALLIANCE_HEADER_BUTTON_V2 */
(()=>{
  // Keep the ORIGINAL button and its click handler; do not clone or recreate.
  let button=null, scheduled=false;
  function place(){
    scheduled=false;
    if(!button){
      button=document.getElementById('guppy-screen-addon');
      if(!button)return;
      button.setAttribute('aria-label','Sick Fish Barracuda');
      button.title='Sick Fish Barracuda';
    }
    const title=document.querySelector('.toolbar-title > .printer-title');
    if(title && title.querySelector('a')){
      if(button.parentElement!==title.parentElement ||
          button.previousElementSibling!==title){
        title.insertAdjacentElement('afterend',button);
      }
    }else if(button.parentElement!==document.body){
      // A missing or replaced Fluidd toolbar must not disable the mirror.
      document.body.appendChild(button);
    }
  }
  function schedule(){
    if(!scheduled){scheduled=true;requestAnimationFrame(place);}
  }
  function start(){
    const observer=new MutationObserver(()=>{
      const title=document.querySelector('.toolbar-title > .printer-title');
      if(!button || !button.isConnected ||
          (title && title.querySelector('a') &&
            (button.parentElement!==title.parentElement ||
             button.previousElementSibling!==title)) ||
          ((!title || !title.querySelector('a')) &&
              button.parentElement!==document.body))schedule();
    });
    observer.observe(document.body,{childList:true,subtree:true});
    place();
  }
  if(document.readyState==='loading'){
    document.addEventListener('DOMContentLoaded',start,{once:true});
  }else start();
})();
/* END ALLIANCE_HEADER_BUTTON_V2 */
