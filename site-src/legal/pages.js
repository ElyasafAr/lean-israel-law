'use strict';
// Per-document grants stay in memory. Only the connection exchange uses cookies.
window.legalPages=(()=>{
 const backend='https://volunteer-production-9d45eae4.up.railway.app';
 const project='https://matanpaul.github.io';
 let english=new URLSearchParams(location.search).get('lang')==='en';
 const t=(en,iw)=>english?en:iw;
 const fallback=document.getElementById('direct');
 const disconnect=document.createElement('button');
 disconnect.id='disconnect';
 disconnect.hidden=true;
 document.querySelector('header .brand').after(disconnect);
 const overlay=location.pathname.endsWith('/overlay.html');
 function language(he){
  english=!he;
  disconnect.textContent=t('Disconnect all tabs','ניתוק כל הלשוניות');
  const address=new URL(overlay?'/legal/overlay':'/legal',backend);
  const params=new URLSearchParams(location.search);
  for(const key of ['track','section','case','decision','view','cites','follow','input']){
   if(params.has(key))address.searchParams.set(key,params.get(key));
  }
  address.searchParams.set('lang',he?'he':'en');
  fallback.href=address.href;
  fallback.textContent=t('Open the original workspace','לפתיחת המרחב המקורי');
 }
 language(!english);
 let grant='',until=0,waiting;
 const trusted=window===top&&location.origin===project;
 const valid=value=>typeof value==='string'&&/^[A-Za-z0-9_-]{43}$/.test(value);
 function connected(){return !!grant && Date.now()<until}
 function setGrant(value,seconds){
  grant=value;
  until=Date.now()+1000*Math.min(3600,Number(seconds)||0);
  disconnect.hidden=!connected();
 }
 async function exchange(data,headers={}){
  const response=await fetch(backend+'/legal/connection',{
   method:'POST',credentials:'include',redirect:'error',referrerPolicy:'no-referrer',
   headers:{'Content-Type':'application/json',...headers},body:JSON.stringify(data),
   signal:AbortSignal.timeout?.(5000)
  });
  if(!response.ok)throw Error();
  return response.headers;
 }
 async function restore(){
  if(!trusted)return;
  try{
   const headers=await exchange({});
   const value=headers.get('X-Legal-Access');
   if(valid(value))setGrant(value,headers.get('X-Legal-Seconds'));
  }catch{} // Cookies may be blocked. Keep public browsing and explicit approval available.
 }
 const ready=restore();
 let tabs;
 try{if(trusted&&window.BroadcastChannel)tabs=new BroadcastChannel('legal-disconnect')}
 catch{} // Server revocation also works when cross-tab messaging is unavailable.
 function leave(){
  setGrant('',0);
  location.reload();
 }
 if(tabs)tabs.onmessage=event=>{if(event.data==='disconnect'&&grant)leave()};
 window.addEventListener('pageshow',event=>{if(event.persisted&&grant)leave()});
 disconnect.onclick=async()=>{
  if(!confirm(t('Disconnect all project tabs in this browser? Unsaved edits may be lost. Saved drafts stay in the original workspace.',
                'לנתק את כל לשוניות המיזם בדפדפן הזה? שינויים שלא נשמרו עלולים להימחק. הטיוטות השמורות יישארו במרחב המקורי.')))return;
  disconnect.disabled=true;
  try{
   await exchange({disconnect:true},{'X-Legal-Access':grant});
   tabs?.postMessage('disconnect');
   leave();
  }catch{
   disconnect.disabled=false;
   if(!connected())leave();
   else alert(t('Could not disconnect. Please retry.','הניתוק נכשל. נסו שוב.'));
  }
 };
 async function connect(){
  await ready;
  if(connected())return;
  if(waiting)return waiting;
  if(!trusted)throw Error(t('Open the project in its own tab.','פתחו את האתר בלשונית נפרדת.'));
  waiting=new Promise((resolve,reject)=>{
   const popup=window.open(backend+'/legal/connect?scope=browser&lang='+(english?'en':'he'),'_blank','popup,width=510,height=660');
   const channel=new MessageChannel(),deadline=Date.now()+120000;
   const timer=setInterval(()=>{if(!popup||popup.closed||Date.now()>deadline)finish()},350);
   async function finish(value){
    clearInterval(timer);
    window.removeEventListener('message',onReady);
    channel.port1.close();
    popup?.close();
    // During rollout the older popup still returns a tab-only string.
    const result=typeof value==='string'?{grant:value,seconds:3550}:value;
    if(!valid(result?.grant)){
     reject(Error(t('No connection. Allow the pop-up and retry, or open the original workspace below.',
                    'לא נוצר חיבור. אפשרו חלון קופץ ונסו שוב או פתחו את המרחב המקורי למטה.')));
     return;
    }
    if(valid(result.pair)){
     try{await exchange({pair:result.pair})}catch{} // Still approved for this document.
    }
    setGrant(result.grant,result.seconds);
    resolve();
   }
   function onReady(event){
    if(!popup||event.source!==popup||event.origin!==backend||event.data!=='legal-ready')return;
    window.removeEventListener('message',onReady);
    channel.port1.onmessage=e=>finish(e.data);
    popup.postMessage('legal-port',backend,[channel.port2]);
   }
   window.addEventListener('message',onReady);
  }).finally(()=>{waiting=null});
  return waiting;
 }
 async function request(path,options={}){
  await ready;
  if(path==='/session'){
   await connect();
   return Response.json({session:true});
  }
  const target=new URL(path,backend);
  if(target.origin!==backend||options.headers?.Authorization)throw Error('Unsupported request');
  const headers=new Headers(options.headers);
  if(target.pathname.startsWith('/opinions')){
   const preview=target.pathname.startsWith('/opinions/overlay')&&!options.method&&!connected();
   if(!preview){
    if(!connected()&&navigator.userActivation.isActive)await connect();
    if(!connected())throw Error(t('Connect your drafts first.','תחילה חברו את הטיוטות.'));
    headers.set('X-Legal-Access',grant);
   }
  }
  const response=await fetch(target,{...options,headers,credentials:'omit',redirect:'error',referrerPolicy:'no-referrer'});
  if(response.status===401){
   setGrant('',0);
   throw Error(t('The connection expired. Repeat your action to reconnect.','פג תוקף החיבור. חזרו על הפעולה כדי להתחבר מחדש.'));
  }
  return response;
 }
 return {request,connect,connected,language};
})();
