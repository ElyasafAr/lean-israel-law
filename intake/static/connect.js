'use strict';
// This first-party window alone uses the original Strict, HttpOnly session.
// Reply over the requesting document's port, even if the opener navigates away.
const pages='https://matanpaul.github.io';
const he=new URLSearchParams(location.search).get('lang')!=='en';
const t=(en,iw)=>he?iw:en, el=id=>document.getElementById(id);
document.documentElement.lang=he?'he':'en';
document.documentElement.dir=he?'rtl':'ltr';
el('title').textContent=t('Connect your private drafts','חיבור הטיוטות הפרטיות');
el('access').textContent=t('Allow this project tab to read and edit your legal drafts for up to one hour. Sending a draft for review takes a separate confirmation.',
 'אפשרו ללשונית המיזם לקרוא ולערוך טיוטות משפטיות למשך שעה לכל היותר. שליחה לבדיקה דורשת אישור נפרד.');
el('cancel').textContent=t('Cancel','ביטול');
el('cancel').onclick=()=>window.close();
let port,existing;
function failed(){
 el('status').textContent=t('Could not connect. Allow cookies and retry from the project site.','החיבור נכשל. אפשרו עוגיות ונסו שוב מאתר המיזם.');
}
async function call(path,post=false){
 const response=await fetch(path,post?{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}:{});
 if(!response.ok)throw Error();
 return response;
}
async function ready(event){
 if(event.origin!==pages||event.source!==opener||event.data!=='legal-port'||event.ports.length!==1)return;
 window.removeEventListener('message',ready);
 port=event.ports[0];
 try{
  existing=(await (await call('/mode')).json()).session;
  el('status').textContent=existing?t('Your existing workspace was found.','נמצא המרחב הפרטי הקיים בדפדפן זה.'):
   t('No active workspace found. If you already have drafts, use the original browser and profile.','לא נמצא מרחב פעיל. אם כבר יש לכם טיוטות, חזרו לדפדפן ולפרופיל שבהם נשמרו.');
  el('approve').textContent=existing?t('Connect existing workspace','חיבור המרחב הקיים'):t('Create private workspace','יצירת מרחב פרטי');
  el('approve').disabled=false;
 }catch{failed()}
}
el('approve').onclick=async()=>{
 el('approve').disabled=true;
 try{
  if(!existing)await call('/session',true);
  const grant=(await call('/legal/access',true)).headers.get('X-Legal-Access');
  if(!grant)throw Error();
  port.postMessage(grant);
 }catch{failed()}
};
if(opener){
 window.addEventListener('message',ready);
 opener.postMessage('legal-ready',pages);
}else failed();
