const el = id => document.getElementById(id);
function add(parent, tag, text, cls) { const node=document.createElement(tag); node.textContent=text; if(cls)node.className=cls; parent.append(node); return node; }
function sourceLink(parent, url, label) {
  try { const u=new URL(url); if(u.protocol!=='https:'||u.hostname!=='mail.google.com')return; const a=add(parent,'a',label); a.href=u.href; a.target='_blank'; a.rel='noreferrer'; } catch {}
}
async function refresh() {
  try {
    const response=await fetch('/api/job-emails',{signal:AbortSignal.timeout(10000)});
    if(response.status===401){location.assign('/login');return;} if(!response.ok)throw new Error('Request failed');
    const data=await response.json();
    el('profile').textContent=data.profile.summary;
    const central=stamp=>stamp?new Date(stamp*1000).toLocaleString('en-US',{timeZone:'America/Chicago'}):'not yet checked';
    el('sync-status').textContent='Gmail checks every 3 hours · Last successful check: '+central(data.sync.last_success)+' · Next: '+(data.sync.state==='needs_reauth'?'paused until reauthorization':central(data.sync.next_sync))+' Central Time · '+data.sync.state;
    const recent=data.notifications.recent;
    el('alert-status').textContent=(data.notifications.enabled?'Discord alerts enabled': 'Discord alerts need configuration in Connections')+(recent.length?' · Latest alert: '+recent[0].new_count+' new vacancy email(s) · '+recent[0].discord_state:'');
    el('status').textContent=data.email_count+' vacancy-related emails · '+data.group_count+' grouped entries · '+data.window+' · Broad search '+(data.fetched_at?new Date(data.fetched_at).toLocaleString('en-US',{timeZone:'America/Chicago'}):'not yet run')+' Central Time. '+data.note;
    el('job-emails').replaceChildren();
    for(const email of data.emails){
      const card=add(el('job-emails'),'article','');
      add(card,'span',email.match_band+' · '+email.relevance_score+' relevance points','pill');
      add(card,'h2',email.role_title||email.subject); if(email.role_title)add(card,'p',email.subject,'muted'); add(card,'p',email.sender,'muted');
      add(card,'p',email.snippet||'Only the subject/header is available.');
      const list=add(card,'ul',''); for(const reason of email.reasons)add(list,'li',reason);
      for(const gap of email.gaps)add(card,'p','Review: '+gap,'muted');
      add(card,'p',email.evidence+' · '+email.repeats+' matching subject/sender email(s)','muted');
      sourceLink(card,email.url,'Read original email');
      if(email.repeats>1){const details=add(card,'details','');add(details,'summary','Repeated messages');for(const related of email.related_messages){const p=add(details,'p','');sourceLink(p,related.url,related.received_at);}}
    }
    if(!data.emails.length)el('job-emails').textContent='No vacancy-related emails found in the available window.';
  }catch{el('status').textContent='Cannot reach Lumi. Displayed results may be stale. Retry by refreshing the page.';}
}
el('privacy').addEventListener('click',()=>{const on=document.body.classList.toggle('private');el('privacy').setAttribute('aria-pressed',String(on));});
refresh();setInterval(refresh,30000);
