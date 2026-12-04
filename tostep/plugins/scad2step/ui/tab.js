// ---- SCAD → STEP tab
let SC={cur:null,params:[],liveOn:false,liveSince:0,liveTimer:null};
async function scStatus(){try{const j=await api('/api/scad/status');scShowOs(j.openscad);if(j.preselect&&!SC.cur){scSetFile(j.preselect);tab('scad')}
  $('sc-recent').innerHTML=j.recent.map(p=>'<button class="btn2" title="'+esc(p)+'" data-p="'+esc(p)+'">'+esc(p.split(/[\\/]/).pop())+'</button>').join('');
  for(const b of $('sc-recent').children)b.onclick=()=>scOpenPath(b.dataset.p)}catch(e){}}
function scShowOs(o){$('sc-os').innerHTML=o.found?('OpenSCAD found: <code>'+esc(o.cmd)+'</code> '+esc(o.version||'')):'<b>OpenSCAD not found.</b> Install it from openscad.org, or enter its location below. (.csg files still convert without it.)';
  $('sc-oscfg').classList.toggle('hide',!!o.found);$('sc-ask').classList.toggle('hide',!!o.found);
  if(!o.found)scInstOptions();
  if(!o.found&&!SC.askInfo){api('/api/scad/app-folder',{}).then(i=>{SC.askInfo=i;$('sc-askfolder').textContent=i.folder;$('sc-askwhat').textContent=i.what}).catch(()=>{})}}
async function scInstOptions(){const box=$('sc-inst');if(box.dataset.done)return;box.dataset.done='1';
  try{const j=await api('/api/scad/install-options',{});box.innerHTML=j.options.map(o=>'<div class="row" style="margin:0;align-items:center"><button class="btn2" '+(o.available?'':'disabled ')+'data-m="'+o.id+'">'+esc(o.title)+'</button><span class="hint">'+(o.needs_admin?'<b>asks for your admin password</b> · ':'')+esc(o.text)+(o.available?'':' (not available on this computer)')+'</span></div>').join('');
   for(const b of box.querySelectorAll('button'))b.onclick=()=>scInstall(b.dataset.m)}catch(e){box.textContent='Could not list install options: '+e.message}}
async function scInstall(m){const log=$('sc-instlog'),res=$('sc-askres');log.textContent='';log.classList.remove('hide');for(const b of $('sc-inst').querySelectorAll('button'))b.disabled=true;
  try{let j=await api('/api/scad/install-openscad',{method:m});if(m==='link'){res.textContent='Opened the download page. Install OpenSCAD, then click "I have it" (or just reload this page).';scInstOptions2();return}
   let since=0;for(;;){await new Promise(r=>setTimeout(r,1200));j=await api('/api/scad/install-state',{since});since=j.next;if(j.lines.length){log.textContent+=j.lines.join('\n')+'\n';log.scrollTop=log.scrollHeight}
    if(j.done){res.innerHTML=(j.ok?'<b>Done.</b> ':'<b>Not installed.</b> ')+esc(j.message);if(j.ok)scShowOs(j.openscad);break}}}
  catch(e){res.textContent=e.message}scInstOptions2()}
function scInstOptions2(){const box=$('sc-inst');delete box.dataset.done;for(const b of box.querySelectorAll('button'))b.disabled=false}
async function scOpenAppFolder(){try{await api('/api/scad/open-app-folder',{})}catch(e){alert(e.message)}}
async function scIHaveIt(){const r=$('sc-askres');r.textContent='Looking through the Twoo STEP folder and the folders in it…';
  try{const j=await api('/api/scad/search-openscad',{});
   if(j.found){r.innerHTML='<b>Found it:</b> <code>'+esc(j.path)+'</code>';scShowOs(j.status)}
   else{r.innerHTML='<b>Not found</b> in <code>'+esc(j.root)+'</code> or its folders ('+j.scanned+' items looked at). '+j.hints.map(esc).join(' ')}}
  catch(e){r.textContent='Search failed: '+e.message}}
async function scSaveOs(){try{scShowOs((await api('/api/scad/settings',{openscad:$('sc-ospath').value})).openscad)}catch(e){alert(e.message)}}
async function scFindOs(){try{scShowOs((await api('/api/scad/find-openscad',{})).openscad)}catch(e){alert(e.message)}}
function scSetFile(j){SC.cur=j;sel.scad=j.id;$('sc-chosen').classList.remove('hide');$('sc-name').textContent=j.name;
  $('sc-wpath').textContent=j.path||'(dropped in: the STEP goes to the Files folder)';$('sc-open').style.display=j.local?'':'none';
  $('f-scad').textContent=j.name;$('b-scad').disabled=false;$('b-sc-live').disabled=!j.local;
  if(!j.local)$('sc-where').value='output';
  SC.params=j.params||[];scDrawParams();scRelated()}
async function scBrowse(){try{const j=await api('/api/scad/browse',{start:SC.cur&&SC.cur.path?SC.cur.path.replace(/[^\\/]*$/,''):''});
  if(j.cancelled){$('sc-path').focus();return}scSetFile(j);scStatus()}catch(e){alert(e.message)}}
async function scOpenPath(p){try{scSetFile(await api('/api/scad/open-path',{path:p}));scStatus()}catch(e){alert(e.message)}}
$('sc-path').onkeydown=e=>{if(e.key==='Enter'&&$('sc-path').value.trim())scOpenPath($('sc-path').value)};
async function scRescan(){if(SC.cur){try{const j=await api('/api/scad/rescan',{file:SC.cur.id});const old=scValues();SC.params=j.params;scDrawParams(old)}catch(e){alert(e.message)}}}
async function scOpenIn(){if(SC.cur)api('/api/scad/open-in-openscad',{file:SC.cur.id})}
function scUnq(v){return String(v).replace(/^"|"$/g,'').replace(/\\"/g,'"')}
function scDrawParams(keep){keep=keep||{};const g=$('sc-params');g.innerHTML='';$('sc-pcard').classList.toggle('hide',!SC.params.length);let grp=null;
  SC.params.forEach((p,i)=>{if(p.group&&p.group!==grp){grp=p.group;g.insertAdjacentHTML('beforeend','<div class="grp" style="grid-column:1/-1">'+esc(grp)+'</div>')}
    const v=keep[p.name]!==undefined?keep[p.name]:(p.kind==='string'?scUnq(p.value):p.value);let inp;
    if(p.options){inp='<select id="scp'+i+'" style="width:150px">'+p.options.map((o,k)=>{const ov=p.kind==='string'?scUnq(o):o;return '<option value="'+esc(ov)+'"'+(ov==v?' selected':'')+'>'+esc(scUnq(p.labels[k]))+'</option>'}).join('')+'</select>'}
    else if(p.kind==='bool'){inp='<input type="checkbox" id="scp'+i+'"'+(String(v)==='true'?' checked':'')+'>'}
    else if(p.kind==='number'){inp='<input type="number" id="scp'+i+'" value="'+esc(v)+'"'+(p.min!==undefined?' min="'+p.min+'" max="'+p.max+'"':'')+' step="'+(p.step||'any')+'">'}
    else inp='<input type="text" id="scp'+i+'" value="'+esc(v)+'" style="width:150px;padding:5px 7px;border:1px solid var(--line);border-radius:7px;background:var(--bg);color:var(--ink);font:inherit">';
    g.insertAdjacentHTML('beforeend','<label><span>'+esc(p.name)+(p.desc?'<br><small class="hint">'+esc(p.desc)+'</small>':'')+'</span>'+inp+'</label>')})}
function scValues(){const o={};SC.params.forEach((p,i)=>{const e=$('scp'+i);if(e)o[p.name]=e.type==='checkbox'?(e.checked?'true':'false'):e.value});return o}
function scOpts(){return{units:$('sc-units').value,faceted_fn:$('sc-ffn').value,where:$('sc-where').value,verify:$('sc-verify').checked,smooth_outlines:$('sc-smooth').checked,find_related:$('sc-related').checked}}
{const d=$('d-scad');d.onclick=()=>{const p=$('pick');p.accept='.scad,.csg';p.multiple=true;p.onchange=()=>{if(p.files.length)scUploadMany([...p.files]);p.value='';p.multiple=false};p.click()};
 d.ondragover=e=>{e.preventDefault();d.classList.add('hot')};d.ondragleave=()=>d.classList.remove('hot');
 d.ondrop=e=>{e.preventDefault();d.classList.remove('hot');if(e.dataTransfer.files.length)scUploadMany([...e.dataTransfer.files])}}
// several files dropped together land in one folder, so a model finds the files it uses
async function scUploadMany(files){const grp=Math.random().toString(36).slice(2,10);const ids=[];
  try{for(const file of files){const r=await fetch('/api/scad/upload?group='+grp+'&name='+encodeURIComponent(file.name),{method:'POST',headers:{'X-Token':TOKEN},body:file});const j=await r.json();if(!r.ok)throw new Error(j.error);ids.push(j.id)}
   scSetFile(ids.length>1?await api('/api/scad/pick-main',{files:ids}):await api('/api/scad/rescan',{file:ids[0]}))}catch(e){alert('Upload failed: '+e.message)}}
async function scRelated(){const b=$('sc-rel');if(!SC.cur){b.classList.add('hide');return}
  try{const j=await api('/api/scad/related',{file:SC.cur.id});const L=[];
   if(j.uses.length)L.push('✓ Uses '+j.uses.map(esc).join(', ')+' (found)');
   for(const m of j.missing)L.push(m.found.length?'✓ Needs <code>'+esc(m.name)+'</code>: found it at <code>'+esc(m.found[0])+'</code> and will use it':'<b>✗ Needs <code>'+esc(m.name)+'</code> and it is not anywhere nearby.</b> '+(j.local?'Put it in the same folder as the model, or in a folder next to it.':'Drop it here together with the model (you can drop several files at once).'));
   for(const r of j.related)L.push('✓ Also calls <code>'+esc(r.provides.join(', '))+'</code>, which is in <code>'+esc(r.name)+'</code> (not declared with use&lt;&gt;): it will be loaded too');
   b.innerHTML=L.join('<br>');b.classList.toggle('hide',!L.length)}catch(e){b.classList.add('hide')}}
function scRun(){start('scad','scad',Object.assign(scOpts(),{values:scValues()}))}
async function scLive(){try{if(SC.liveOn){await api('/api/scad/watch/stop',{})}else{const j=await api('/api/scad/watch/start',{file:SC.cur.id,opts:scOpts(),values:{}});$('sc-lout').textContent=j.out;$('log-scad').textContent='';$('res-scad').style.display='none';SC.liveSince=0}}catch(e){alert(e.message)}scPollLive()}
async function scPollLive(){clearTimeout(SC.liveTimer);let j;try{j=await api('/api/scad/watch?since='+SC.liveSince)}catch(e){return}
  SC.liveOn=j.on;$('b-sc-live').textContent=j.on?'Stop live link':'Live link';$('sc-livebox').classList.toggle('hide',!j.on);
  if(j.on){const l=$('log-scad');if(j.log.length){l.textContent+=j.log.join('\n')+'\n';l.scrollTop=l.scrollHeight}SC.liveSince=j.next;
    $('sc-lstate').textContent=j.runs?('Last update '+j.when+(j.ok?': closed solid.':': check the log.')):'Converting…';SC.liveTimer=setTimeout(scPollLive,800)}}
scStatus();scPollLive();
