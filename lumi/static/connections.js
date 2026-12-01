const notice = document.getElementById('notice');
async function request(url, options) {
  const response = await fetch(url, {...options, signal: AbortSignal.timeout(10000)});
  if (response.status === 401) { location.assign('/login'); throw new Error('Please sign in.'); }
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Request failed.');
  return data;
}
async function refresh() {
  try {
    const data = await request('/api/imports');
    for (const source of data.sources) {
      const element = document.getElementById(source.provider + '-status');
      element.textContent = source.state.replaceAll('_', ' ') + ' · ' + source.item_count + ' items' + (source.last_success ? ' · Last imported ' + new Date(source.last_success * 1000).toLocaleString('en-US', {timeZone:'America/Chicago'}) : '') + (source.next_sync && source.state !== 'needs_reauth' ? ' · Next check ' + new Date(source.next_sync * 1000).toLocaleString('en-US',{timeZone:'America/Chicago'}) : '') + (source.error ? ' · ' + source.error : '') + (source.last_success && Date.now()/1000-source.last_success>source.interval_seconds+300 ? ' · STALE' : '');
    }
    const alerts=await request('/api/notifications');
    document.getElementById('discord-status').textContent=(alerts.enabled?'Enabled':(alerts.configured?'Disabled':'Not configured')) + (alerts.recent.length?' · Last alert: '+alerts.recent[0].discord_state+(alerts.recent[0].error?' · '+alerts.recent[0].error:''):' · No alerts yet');
  } catch { notice.textContent = 'Cannot reach Lumi. Connection status may be stale.'; }
}
for (const provider of ['canvas', 'linkedin']) document.getElementById(provider + '-form').addEventListener('submit', async event => {
  event.preventDefault();
  const field = document.getElementById(provider + '-token');
  const button = event.submitter; button.disabled = true;
  try {
    const result = await request('/api/connections/' + provider, {method:'POST', headers:{'Content-Type':'application/json'},body:JSON.stringify({token:field.value.trim()})});
    field.value = ''; notice.textContent = result.message; await refresh();
  } catch (error) { notice.textContent = error.message; }
  finally { button.disabled = false; }
});
for (const button of document.querySelectorAll('[data-sync]')) button.addEventListener('click', async () => {
  button.disabled = true;
  try { await request('/api/connections/' + button.dataset.sync + '/sync', {method:'POST'}); notice.textContent = 'Import queued for the worker.'; await refresh(); }
  catch (error) { notice.textContent = error.message; }
  finally { button.disabled = false; }
});
refresh(); setInterval(refresh, 5000);

document.getElementById('discord-form').addEventListener('submit',async event=>{
  event.preventDefault(); const input=document.getElementById('discord-webhook'); const button=event.submitter; button.disabled=true;
  try { const result=await request('/api/notifications/discord',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({webhook_url:input.value.trim(),enabled:true})}); input.value='';notice.textContent=result.message;await refresh(); }
  catch(error){notice.textContent=error.message;} finally{button.disabled=false;}
});
for(const action of ['test','disable'])document.getElementById('discord-'+action).addEventListener('click',async event=>{
  event.target.disabled=true;
  try{const result=await request('/api/notifications/discord/'+action,{method:'POST'});notice.textContent=result.message||'Discord alerts disabled.';await refresh();}
  catch(error){notice.textContent=error.message;}finally{event.target.disabled=false;}
});
