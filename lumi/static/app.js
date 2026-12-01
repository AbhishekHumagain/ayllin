const el=id=>document.getElementById(id);
let data=null, busy=false;
const central=(stamp,options={dateStyle:'medium',timeStyle:'short'})=>stamp?new Intl.DateTimeFormat('en-US',{timeZone:'America/Chicago',...options}).format(new Date(stamp*1000)):'Not yet synced';
function add(parent,tag,text,cls){const node=document.createElement(tag);if(text!==undefined)node.textContent=text;if(cls)node.className=cls;parent.append(node);return node;}
function link(parent,url,label,cls){
  if(!url)return;
  try{const parsed=new URL(url,location.origin);if(parsed.origin!==location.origin&&(parsed.protocol!=='https:'||!['mail.google.com','canvas.msstate.edu','outlook.office.com','outlook.live.com','outlook.office365.com'].includes(parsed.hostname)))return;
    const node=add(parent,'a',label,cls);node.href=parsed.href;if(parsed.origin!==location.origin){node.target='_blank';node.rel='noreferrer';}return node;
  }catch{}
}
function empty(parent,text){add(parent,'p',text,'empty');}
function renderJobs(){
  if(!data)return;const query=el('job-filter').value.toLowerCase().trim();el('job-list').replaceChildren();
  const jobs=data.jobs.filter(job=>[job.subject,job.role_title,job.sender,...job.reasons].join(' ').toLowerCase().includes(query));
  for(const job of jobs){
    const card=add(el('job-list'),'div',undefined,'job-preview');const top=add(card,'div',undefined,'job-preview-top');
    add(top,'span',job.match_band,'state-badge');add(top,'small',job.relevance_score+' relevance points','muted');
    add(card,'h3',job.role_title||job.subject);add(card,'p',job.sender,'muted');
    add(card,'p',job.reasons[0]||'Review the original email for details.','match-reason');
    if(job.gaps.length)add(card,'p','Review: '+job.gaps[0],'job-gap');
    const bottom=add(card,'div',undefined,'job-preview-bottom');add(bottom,'small',job.evidence,'muted');link(bottom,job.url,'Read email ↗');
  }
  if(!jobs.length)empty(el('job-list'),query?'No displayed matches contain that search. View all job emails for the complete list.':'No vacancy emails yet. Connect Gmail to get started.');
}
function render(){
  el('today').textContent=central(data.generated_at,{weekday:'long',month:'long',day:'numeric'});
  el('connection').className=data.worker_healthy?'workspace-health':'workspace-health error';
  el('connection').textContent=data.worker_healthy?'● Workspace online · Refreshes automatically':'Worker offline or stale · Displayed data may be out of date';
  el('email-count').textContent=data.job_count;el('email-detail').textContent=data.job_groups+' grouped entries · Ranked by résumé overlap';
  el('priority-count').textContent=data.priorities.length;
  el('next-sync').textContent=data.gmail.state==='needs_reauth'?'Paused':data.gmail.next_sync?central(data.gmail.next_sync,{hour:'numeric',minute:'2-digit'}):'Not scheduled';
  el('discord-state').textContent=data.notifications.enabled?'Enabled':'Not enabled';
  const sent=data.notifications.recent.find(alert=>alert.discord_state==='sent');
  el('discord-detail').textContent=sent?'Last delivery '+central(sent.created_at,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}):'No confirmed delivery yet';
  el('priority-list').replaceChildren();
  for(const [index,item] of data.priorities.entries()){
    const row=add(el('priority-list'),'div',undefined,'priority-row');add(row,'span',String(index+1).padStart(2,'0'),'priority-index');const detail=add(row,'div',undefined,'detail');
    link(detail,item.url,item.title,'priority-title')||add(detail,'strong',item.title);
    add(detail,'small',item.reason+(item.timestamp?' · '+central(item.timestamp):''));add(row,'span',item.urgency,'state-badge');
  }
  if(!data.priorities.length)empty(el('priority-list'),'You’re caught up with the data available to Lumi. Connect Canvas or Outlook to include deadlines and events.');
  renderJobs();
  el('job-coverage').textContent='Automatic Gmail check: '+central(data.gmail.last_success)+'. Latest 50 inbox headers only. Broader job-email search: '+(data.search_snapshot_at?central(Date.parse(data.search_snapshot_at)/1000):'not run')+'. Scores indicate overlap, not verified eligibility or opening status.';
  el('resume-summary').textContent=data.resume.summary;
  el('resume-skills').replaceChildren();for(const skill of data.resume.skills.slice(0,14))add(el('resume-skills'),'span',skill,'skill');
  el('resume-files').replaceChildren();for(const [index,file] of data.resume.documents.entries()){
    const row=add(el('resume-files'),'div',undefined,'document-row');add(row,'span','PDF','document-icon');const detail=add(row,'div',undefined,'detail');add(detail,'strong',index===0?'Primary résumé':'Supporting résumé');add(detail,'small',file.name);
    if(file.available){const a=link(row,file.url,'Open ↗');if(a){a.target='_blank';a.rel='noreferrer';}}else add(row,'small','Unavailable');
  }
  if(!data.resume.documents.length)empty(el('resume-files'),'No résumé documents configured.');
  el('resume-preferences').replaceChildren();for(const pref of data.resume.preferences_unconfirmed)add(el('resume-preferences'),'li',pref);
  const linkedin=data.sources.find(source=>source.provider==='linkedin');el('linkedin-state').textContent=linkedin.stale?'Stale':linkedin.state.replaceAll('_',' ');el('linkedin-name').textContent=data.linkedin.name||'No profile imported yet';
  el('source-list').replaceChildren();for(const source of data.sources){const row=add(el('source-list'),'div',undefined,'source-row');const detail=add(row,'div',undefined,'detail');add(detail,'strong',source.provider==='linkedin'?'LinkedIn':source.provider[0].toUpperCase()+source.provider.slice(1));add(detail,'small',source.last_success?'Synced '+central(source.last_success,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}):'Not connected');add(row,'span',source.stale?'stale':source.state.replaceAll('_',' '),'state-badge'+(source.stale||['error','needs_reauth'].includes(source.state)?' caution':''));}
  const latest=data.notifications.recent[0];el('alert-status').textContent=latest?'Latest Discord alert: '+latest.discord_state+(latest.error?' · '+latest.error:''):'Discord stays quiet until new vacancy emails are found.';
  el('timeline').replaceChildren();for(const item of data.timeline.sort((a,b)=>a.starts_at-b.starts_at)){
    const row=add(el('timeline'),'div',undefined,'row');const detail=add(row,'div',undefined,'detail');link(detail,item.source_url,item.title)||add(detail,'strong',item.title);add(detail,'small',central(item.starts_at)+(item.all_day?' · All day':'')+' · '+(item.context||item.provider));add(row,'span',item.kind==='assignment'?'Coursework':'Calendar','state-badge');}
  if(!data.timeline.length)empty(el('timeline'),'No pending deadlines or calendar events in the connected data. Authorize Canvas or Outlook in Connections to include them.');
  el('updated').textContent='Updated '+central(data.generated_at,{hour:'numeric',minute:'2-digit',second:'2-digit'})+' Central Time';
}
async function refresh(){
  if(busy)return;busy=true;el('refresh').disabled=true;
  try{const response=await fetch('/api/dashboard',{signal:AbortSignal.timeout(10000)});if(response.status===401){location.assign('/login');return;}if(!response.ok)throw new Error('Unavailable');data=await response.json();render();}
  catch{el('connection').className='workspace-health error';el('connection').textContent='Connection interrupted · Displayed data may be stale. Retrying automatically.';}
  finally{busy=false;el('refresh').disabled=false;}
}
for(const [id,cls] of [['privacy','private'],['tv','tv']])el(id).addEventListener('click',()=>{const on=document.body.classList.toggle(cls);el(id).setAttribute('aria-pressed',String(on));});
el('refresh').addEventListener('click',refresh);el('job-filter').addEventListener('input',renderJobs);
el('logout').addEventListener('click',async()=>{try{const response=await fetch('/api/logout',{method:'POST'});if(response.ok)location.assign('/login');else throw new Error('Unavailable');}catch{el('connection').textContent='Could not sign out. Please retry.';}});
refresh();setInterval(refresh,15000);
