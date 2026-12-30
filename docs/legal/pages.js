'use strict';
// No private data in URLs, local storage or third-party cookies.
window.legalPages=(()=>{
 const backend='https://volunteer-production-9d45eae4.up.railway.app';
 const project='https://matanpaul.github.io';
 let english=new URLSearchParams(location.search).get('lang')==='en';
 const t=(en,iw)=>english?en:iw;
 const fallback=document.getElementById('direct');
 const overlay=location.pathname.endsWith('/overlay.html');
 function language(he){
  english=!he;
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
 function connected(){return !!grant && Date.now()<until}
 function connect(){
  if(connected())return Promise.resolve();
  if(waiting)return waiting;
  if(window!==top||location.origin!==project)throw Error(t('Open the project in its own tab.','פתחו את האתר בלשונית נפרדת.'));
  waiting=new Promise((resolve,reject)=>{
   const popup=window.open(backend+'/legal/connect?lang='+(english?'en':'he'),'_blank','popup,width=510,height=520');
   const channel=new MessageChannel(),deadline=Date.now()+120000;
   const timer=setInterval(()=>{if(!popup||popup.closed||Date.now()>deadline)finish()},350);
   function finish(value){
    clearInterval(timer);
    window.removeEventListener('message',onReady);
    channel.port1.close();
    popup?.close();
    if(!/^[A-Za-z0-9_-]{43}$/.test(value||'')){
     reject(Error(t('No connection. Allow the pop-up and retry, or open the original workspace below.',
                    'לא נוצר חיבור. אפשרו חלון קופץ ונסו שוב או פתחו את המרחב המקורי למטה.')));
     return;
    }
    grant=value;until=Date.now()+3550000;resolve();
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
  if(path==='/session'){
   await connect();
   return Response.json({session:true});
  }
  const target=new URL(path,backend);
  if(target.origin!==backend||options.headers?.Authorization)throw Error('Unsupported request');
  const headers=new Headers(options.headers);
  if(target.pathname.startsWith('/opinions')){
   const preview=target.pathname.startsWith('/opinions/overlay')&&!options.method&&!grant;
   if(!preview){
    if(!connected()&&navigator.userActivation.isActive)await connect();
    if(!grant)throw Error(t('Connect your drafts first.','תחילה חברו את הטיוטות.'));
    headers.set('X-Legal-Access',grant);
   }
  }
  const response=await fetch(target,{...options,headers,credentials:'omit',redirect:'error',referrerPolicy:'no-referrer'});
  if(response.status===401){
   grant='';until=0;
   throw Error(t('The connection expired. Repeat your action to reconnect.','פג תוקף החיבור. חזרו על הפעולה כדי להתחבר מחדש.'));
  }
  return response;
 }
 return {request,connect,connected,language};
})();
