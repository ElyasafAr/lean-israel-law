'use strict';
// All private requests are checked by Railway. Messages can clear the view, never grant access.
const draftLock=(()=>{
 let state,channel,leaving=false;
 const button=document.createElement('button');
 const t=(en,iw)=>document.documentElement.lang==='he'?iw:en;
 const input=(id,label)=>`<label>${label}<input type="password" id="${id}" dir="auto" required maxlength="128" autocomplete="off"></label>`;
 function refresh(){
  if(leaving)return;
  leaving=true;
  document.body.replaceChildren();
  location.reload();
 }
 async function check(){
  if(leaving)return;
  try{
   const response=await fetch('/mode',{cache:'no-store'});
   if(!response.ok)return;
   const mode=await response.json();
   if(mode.draftLock!==state)refresh();
   else if(state!=='locked'&&mode.session)button.hidden=false;
  }catch{} // A transient network failure must not erase work in progress.
 }
 async function request(path,options,readOnly=false){
  let response;
  // Two fresh tabs can otherwise start different guest sessions before
  // the first response sets its cookie.
  if(path==='/session'&&navigator.locks){
   response=await navigator.locks.request('legal-first-edit',()=>fetch(path,options));
  }else try{response=await fetch(path,options)}
  catch(error){
   // Several tabs can reopen at once. Retry interrupted reads, never actions.
   if(!(error instanceof TypeError)||(!readOnly&&options?.method&&options.method!=='GET'))throw error;
   await new Promise(resolve=>setTimeout(resolve,350));
   response=await fetch(path,options);
  }
  if(response.status===423)refresh();
  if(path==='/session'&&response.ok&&state)button.hidden=false;
  return response;
 }
 function language(){
  autosave.language();
  button.textContent=t('Lock drafts','נעילת טיוטות');
 }
 function prompt(action){
  const setup=action==='setup',unlock=action==='unlock';
  const box=document.createElement(unlock?'main':'dialog');
  box.className='draft-lock sheet pad';
  const title=unlock?t('Drafts locked','הטיוטות נעולות'):t('Lock drafts in all tabs','נעילת הטיוטות בכל הלשוניות');
  const submit=unlock?t('Unlock drafts','פתיחת הטיוטות'):t('Lock all tabs','נעילת כל הלשוניות');
  box.setAttribute('aria-labelledby','lock-title');
  box.innerHTML=`<form class="stack" autocomplete="off">
   <h1 id="lock-title">${title}</h1>
   <p>${unlock?t('Unlock once in this browser profile to resume in all tabs.','פתיחה אחת בפרופיל הדפדפן הזה תחזיר את הגישה בכל הלשוניות.'):
      t('Your unfinished edits will be saved privately before locking. Nothing is sent for review.','השינויים בכל הלשוניות יישמרו באופן פרטי לפני הנעילה. דבר לא יישלח לבדיקה.')}</p>
   ${setup?`<p class="note warn">${t('Choose a unique passphrase of 15–128 characters. Keep it somewhere private. There is no reset.','בחרו סיסמה ייחודית באורך 15–128 תווים ושמרו אותה במקום פרטי. אין אפשרות לאפס אותה.')}</p>`:''}
   ${action==='lock'?'':input('lock-phrase',setup?t('New passphrase','סיסמה חדשה'):t('Passphrase','סיסמה'))}
   ${setup?input('lock-confirm',t('Repeat the passphrase','הקלידו שוב את הסיסמה')):''}
   ${action==='lock'?'':`<small>${t('Use this same browser profile within the original 90 days. Do not save the passphrase in a shared browser or clear its cookies.','השתמשו באותו פרופיל דפדפן במהלך 90 הימים המקוריים. אל תשמרו את הסיסמה בדפדפן משותף ואל תמחקו את העוגיות שלו.')}</small>`}
   <p class="note warn" role="alert" hidden></p>
   <div class="row"><button class="primary" type="submit">${submit}</button>
   ${unlock?'':`<button type="button">${t('Cancel','ביטול')}</button>`}</div></form>`;
  document.body.append(box);
  const form=box.querySelector('form'),error=box.querySelector('[role=alert]');
  function fail(message){error.hidden=false;error.textContent=message}
  if(!unlock){
   box.onclose=()=>{form.reset();box.remove()};
   box.querySelector('button[type=button]').onclick=()=>box.close();
   box.showModal();
  }
  form.querySelector('input')?.focus();
  form.onsubmit=async event=>{
   event.preventDefault();event.stopPropagation();
   const input=form.querySelector('#lock-phrase');
   const payload={action};
   if(input)payload.passphrase=input.value;
   if(setup){
    if([...input.value.normalize().trim()].length<15)return fail(t('Use at least 15 characters.','יש להזין לפחות 15 תווים.'));
    if(input.value!==form.querySelector('#lock-confirm').value)return fail(t('Passphrases do not match.','הסיסמאות אינן זהות.'));
   }
   form.inert=true;
   box.oncancel=e=>e.preventDefault();
   try{
    const submitLock=()=>fetch('/legal/lock',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
    const response=unlock?await submitLock():await autosave.beforeLock(channel,submitLock);
    if(response.ok){
     form.reset();
     channel?.postMessage(unlock?'check':'locked');
     refresh();
    }else if(response.status===409)refresh();
    else if(response.status===403&&unlock){
     input.value='';
     fail(t('Incorrect passphrase. Try again.','הסיסמה אינה נכונה. נסו שוב.'));
    }else if(response.status===429)fail(t('Too many attempts. Try again in 10 minutes.','יותר מדי ניסיונות. נסו שוב בעוד 10 דקות.'));
    else throw Error();
   }catch{
    if(!unlock)fail(t('Could not confirm saving and locking. Keep your tabs open, check your connection and retry.','השמירה והנעילה לא אושרו. השאירו את הלשוניות פתוחות, בדקו את החיבור ונסו שוב.'));
    else fail(t('Could not confirm the change. Check your connection and retry.','לא ניתן לאשר את השינוי. בדקו את החיבור ונסו שוב.'));
   }finally{form.inert=false;box.oncancel=null}
  };
 }
 function start(mode,he){
  if(!mode.public||!mode.draftLock)return true;
  state=mode.draftLock;
  document.documentElement.lang=he?'he':'en';
  document.documentElement.dir=he?'rtl':'ltr';
  try{
   channel=new BroadcastChannel('legal-draft-lock');
   let thaw;
   channel.onmessage=({data})=>{
    if(data==='locked')return refresh();
    if(data==='flush'||data==='resume'){
     clearTimeout(thaw);
     autosave.pause(data==='flush');
     if(data==='flush')thaw=setTimeout(()=>autosave.pause(false),15000);
    }else check();
   };
  }catch{} // Recheck on return even if cross-tab messaging is unavailable.
  window.addEventListener('pageshow',event=>{if(event.persisted)refresh()});
  window.addEventListener('focus',check);
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)check()});
  if(state==='locked'){
   document.querySelector('main').remove();
   prompt('unlock');
   return false;
  }
  language();
  button.type='button';
  button.id='lock-drafts';
  button.hidden=!mode.session;
  button.onclick=()=>prompt(state==='off'?'setup':'lock');
  document.querySelector('header .brand').after(button);
  return true;
 }
 return {start,language,request,get leaving(){return leaving}};
})();
