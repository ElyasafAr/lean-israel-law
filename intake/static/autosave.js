'use strict';
// Only a random lookup id goes into tab history. Reading it still requires the
// original guest session and an unlocked workspace on Railway.
const autosave=(()=>{
 const gate='legal-editor-writes';
 const t=(en,iw)=>document.documentElement.lang==='he'?iw:en;
 const status=document.createElement('small');
 status.id='autosave';
 status.setAttribute('role','status');
 status.hidden=true;
 let slot,revision=0,active=false,pending=false,wake,queued,failed=false,hasSession=false;
 let capture,restore,record,field,paused=false,discarding=false;
 const uuid=()=>crypto.randomUUID().replaceAll('-','');
 function remember(){
  history.replaceState({...history.state,editSlot:slot},'');
 }
 function report(message,error=false){
  status.hidden=!message;status.textContent=message;
  status.classList.toggle('warn',error);
 }
 function withLock(name,options,work){
  return navigator.locks?navigator.locks.request(name,options,work):work();
 }
 async function ensureSession(){
  if(hasSession)return;
  const response=await draftLock.request('/session',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
  if(!response.ok)throw Error();
  hasSession=true;resume.hidden=false;
 }
 async function post(data){
  const response=await draftLock.request('/legal/autosave',{method:'POST',
   headers:{'Content-Type':'application/json'},body:JSON.stringify(data),signal:AbortSignal.timeout(10000)},!('state' in data));
  if(response.status===409)return null;
  if(!response.ok)throw Error();
  return response.json();
 }
 async function persist(state){
  if(!state&&!slot)return;
  await ensureSession();
  if(!slot){slot=uuid();remember()}
  let result=await post({slot,revision,state});
  // Duplicating a tab also duplicates history. Branch on a conflicting edit.
  if(!result&&state){
   slot=uuid();revision=0;remember();
   result=await post({slot,revision,state});
   if(!result)throw Error();
  }
  revision=result?.revision||0;
  if(!state){slot=null;remember()}
 }
 function delay(ms){
  return new Promise(resolve=>{
   const timer=setTimeout(resolve,ms);
   wake=()=>{clearTimeout(timer);resolve()};
  });
 }
 async function drain(){
  // Hold shared access through the debounce and retries. A lock in any tab
  // waits for the last acknowledged write, including a final keystroke.
  while(pending&&!draftLock.leaving){
   if(!paused)await delay(failed?5000:550);
   const snapshot=queued;
   try{
    await persist(snapshot);
    failed=false;
    if(queued===snapshot){
     pending=false;
     report(snapshot?t('Saved privately','נשמר באופן פרטי'):'');
    }
   }catch{
    failed=true;
    report(t('Not saved yet. Keep this tab open. Retrying…','טרם נשמר. השאירו לשונית זו פתוחה. מנסים שוב…'),true);
    if(paused)await delay(1500);
   }
  }
 }
 function queue(snapshot){
  if(!active||draftLock.leaving)return;
  queued=snapshot;
  if(pending){if(failed)wake?.();return}
  pending=true;
  report(t('Saving privately…','שמירה פרטית…'));
  withLock(gate,{mode:'shared'},drain);
 }
 function changed(event){
  if(!active||paused||draftLock.leaving||(!event.isTrusted&&event.type==='change'))return;
  const el=event.target;
  if(!el.matches('#opinionForm [name],#judgmentURL [name],form[data-relations] [name],form[data-effects] [name=why],#feedback [name]'))return;
  if(['password','hidden'].includes(el.type)||el.name==='sharePassage')return;
  field=el;
  save();
 }
 function save(){
  if(!active)return;
  const snapshot=capture();
  if(!snapshot)return;
  const fields=[...document.querySelectorAll('main textarea,main input:not([type=password]),main select')];
  if(field?.isConnected){
   snapshot.focus={index:fields.indexOf(field),name:field.name,start:field.selectionStart,end:field.selectionEnd,scroll:field.scrollTop};
  }
  snapshot.scroll=window.scrollY;
  record=snapshot;
  queue(snapshot);
 }
 function clear(){
  if(!active||!record)return;
  field=null;record=null;
  queue(null);
 }
 function pause(value){
  paused=value;
  const main=document.querySelector('main');
  if(main)main.inert=value;
  if(value)wake?.();
 }
 async function beforeLock(channel,submit){
  if(!active)return submit();
  pause(true);
  channel?.postMessage('flush');
  try{
   const options={mode:'exclusive',signal:AbortSignal.timeout(8000)};
   return await withLock(gate,options,async()=>{
    if(!navigator.locks){
     const until=Date.now()+7500;
     while(pending&&Date.now()<until)await new Promise(resolve=>setTimeout(resolve,50));
    }
    if(pending)throw Error();
    return submit();
   });
  }finally{
   pause(false);
   channel?.postMessage('resume');
  }
 }
 const resume=document.createElement('button');
 resume.type='button';
 resume.id='resume-edits';
 function language(){
  resume.textContent=t('Unfinished edits','טיוטות בעבודה');
 }
 async function resumeEdit(key){
  const saved=await post({slot:key});
  if(!saved.state)throw Error();
  const draft=saved.state;
  const target=new URL(draft.editor==='overlay'?'/legal/overlay':'/legal',location.origin);
  const query=target.searchParams;
  query.set('lang',document.documentElement.lang);
  if(/^R\d+L\d+$/.test(draft.section))query.set('section',draft.section);
  if(draft.editor==='overlay'){
   if(/^[a-f0-9]{64}$/.test(draft.decision))query.set('decision',draft.decision);
   if(/^[א-ת״"׳' ]+\d+\/\d+$/.test(draft.cites))query.set('cites',draft.cites);
  }else{
   if(['opinion','link','statute','judgment'].includes(draft.track))query.set('track',draft.track);
   if(draft.track==='judgment')query.set('input',draft.ai?'ai':'manual');
  }
  history.replaceState({editSlot:key},'',target);
  location.reload();
 }
 resume.onclick=async()=>{
  const box=document.createElement('dialog');
  box.className='draft-lock sheet pad';
  box.innerHTML=`<div class="stack"><div class="spread"><h2>${resume.textContent}</h2>
   <button type="button">${t('Close','סגירה')}</button></div><div class="stack" data-edits></div><p role="status"></p></div>`;
  document.body.append(box);
  box.onclose=()=>box.remove();
  box.querySelector('button').onclick=()=>box.close();
  box.showModal();
  const list=box.querySelector('[data-edits]'),message=box.querySelector('p');
  function error(){message.textContent=t('Could not open this edit. Reopen the list to try again.','לא ניתן לפתוח את הטיוטה. פתחו מחדש את הרשימה ונסו שוב.')}
  try{
   const {edits}=await post({list:true});
   if(!edits.length)message.textContent=t('No unfinished edits yet.','עדיין אין טיוטות בעבודה.');
   for(const item of edits){
    const row=document.createElement('div');
    row.className='spread rule';
    const name=document.createElement('b');
    name.textContent=item.label||(item.editor==='overlay'?t('Court review','בדיקת פסיקה'):t('Opinion','חוות דעת'));
    const date=document.createElement('small');
    date.textContent=new Date(item.updated*1000).toLocaleString(document.documentElement.lang);
    const open=document.createElement('button');
    open.textContent=item.slot===slot?t('Current tab','בלשונית זו'):t('Resume','המשך עריכה');
    open.onclick=()=>{
     if(item.slot===slot)return box.close();
     if(pending){message.textContent=t('Wait for saving to finish.','המתינו לסיום השמירה.');return}
     resumeEdit(item.slot).catch(error);
    };
    const discard=document.createElement('button');
    discard.textContent=t('Discard','מחיקה');
    discard.onclick=async()=>{
     if(!confirm(t('Delete only these unfinished edits?','למחוק רק את השינויים שטרם הושלמו?')))return;
     try{
      if(pending&&item.slot===slot)throw Error();
      if(!await post({slot:item.slot,revision:item.revision,state:null}))throw Error();
      if(item.slot===slot){record=null;slot=null;remember();discarding=true;location.reload()}
      row.remove();
     }catch{error()}
    };
    row.append(name,date,open,discard);list.append(row);
   }
  }catch{error()}
 };
 async function start(mode,editor,get,apply){
  if(!mode.autosave||!mode.public)return;
  capture=get;restore=apply;hasSession=mode.session;
  const key=history.state?.editSlot;
  const header=document.querySelector('header .wrap');
  language();resume.hidden=!mode.session;header.append(resume,status);
  report(t('Private autosave on','שמירה פרטית אוטומטית'));
  if(hasSession&&typeof key==='string'&&/^[a-f0-9]{32}$/.test(key)){
   const saved=await post({slot:key});
   if(saved?.state?.editor===editor){
    record=saved.state;slot=key;revision=saved.revision;
    await restore(record);
   }
  }
  active=true;
  document.addEventListener('input',changed);
  document.addEventListener('change',changed);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)wake?.()});
  window.addEventListener('beforeunload',e=>{
   if(pending&&!draftLock.leaving){e.preventDefault();e.returnValue=''}
  });
 }
 function position(){
  if(!record)return;
  const saved=record;
  requestAnimationFrame(()=>{
   const f=saved.focus;
   const el=f&&document.querySelectorAll('main textarea,main input:not([type=password]),main select')[f.index];
   if(el&&el.name===f.name){
    field=el;el.focus({preventScroll:true});
    if(Number.isInteger(f.start))el.setSelectionRange(f.start,f.end);
    el.scrollTop=f.scroll;
   }
   window.scrollTo(0,saved.scroll||0);
  });
  report(t('Private edits restored','השינויים הפרטיים שוחזרו'));
 }
 return {start,save,clear,position,pause,beforeLock,language,get editing(){return !!record},get slot(){return slot},get saved(){return discarding||(active&&record&&!pending)}};
})();
