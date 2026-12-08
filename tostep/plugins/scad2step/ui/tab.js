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
  $('f-scad').textContent=j.name;$('b-scad').disabled=false;$('b-sc-bodies').disabled=false;scBClear('');$('b-sc-live').disabled=!j.local;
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
function scOpts(){return{formats:$('sc-fmt').value,stl_quality:$('sc-stlq').value,units:$('sc-units').value,faceted_fn:$('sc-ffn').value,where:$('sc-where').value,verify:$('sc-verify').checked,smooth_outlines:$('sc-smooth').checked,find_related:$('sc-related').checked}}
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
function scRun(){const o=Object.assign(scOpts(),{values:scValues()});
  if(SC.bodies){if(scSig()!==SC.bsig){scBClear('The settings changed after the bodies were listed, so the list is out of date. List them again, or convert everything.');return}
   o.exclude=SC.bodies.filter(b=>!b.keep).map(b=>b.n)}
  start('scad','scad',o)}
function scFmtChanged(){const f=$('sc-fmt').value;$('sc-stlq-l').classList.toggle('hide',f==='step');
  $('b-scad').textContent=f==='stl'?'Convert to STL':f==='both'?'Convert to STEP + STL':'Convert to STEP'}
// ---- choose bodies
function scSig(){return JSON.stringify([SC.cur&&SC.cur.id,scValues(),$('sc-units').value,$('sc-ffn').value,$('sc-smooth').checked,$('sc-related').checked])}
function scBClear(msg){SC.bodies=null;$('sc-bgrid').innerHTML='';$('sc-bbar').classList.add('hide');$('sc-bstate').textContent=msg||''}
async function scBodies(){if(!SC.cur)return;scBClear('');const st=$('sc-bstate'),btn=$('b-sc-bodies');btn.disabled=true;st.textContent='Building the model to find its bodies…';
  const sig=scSig();
  try{await api('/api/scad/bodies',{file:SC.cur.id,opts:scOpts(),values:scValues()});let since=0;
   for(;;){await new Promise(r=>setTimeout(r,900));const j=await api('/api/scad/bodies-state',{since});since=j.next;
    if(j.lines&&j.lines.length)st.textContent=j.lines[j.lines.length-1].slice(0,120)+' ('+Math.round(100*(j.frac||0))+'%)';
    if(j.done){if(j.error){st.textContent=j.error;break}
     SC.bodies=j.bodies.map(b=>Object.assign(b,{keep:true}));SC.bsig=sig;scBDraw();break}}}
  catch(e){st.textContent=e.message}btn.disabled=!SC.cur}
function scB64(b){const s=atob(b),u=new Uint8Array(s.length);for(let i=0;i<s.length;i++)u[i]=s.charCodeAt(i);return new Float32Array(u.buffer)}
function scThumb(cv,b64){const T=scB64(b64),n=T.length/9,W=cv.width,H=cv.height,c=cv.getContext('2d');c.clearRect(0,0,W,H);
  const cz=Math.cos(-0.6),sz=Math.sin(-0.6),cx=Math.cos(-1.0),sx=Math.sin(-1.0),P=new Float32Array(T.length),D=[];
  for(let i=0;i<T.length;i+=3){let x=T[i],y=T[i+1],z=T[i+2];let x1=x*cz-y*sz,y1=x*sz+y*cz;let y2=y1*cx-z*sx,z2=y1*sx+z*cx;P[i]=x1;P[i+1]=z2;P[i+2]=y2}
  let mnx=1e9,mxx=-1e9,mny=1e9,mxy=-1e9;for(let i=0;i<T.length;i+=3){mnx=Math.min(mnx,P[i]);mxx=Math.max(mxx,P[i]);mny=Math.min(mny,P[i+1]);mxy=Math.max(mxy,P[i+1])}
  const k=0.9*Math.min(W/(mxx-mnx||1),H/(mxy-mny||1)),ox=W/2-k*(mnx+mxx)/2,oy=H/2+k*(mny+mxy)/2;
  for(let t=0;t<n;t++){const a=t*9,ax=P[a],ay=P[a+1],az=P[a+2],bx=P[a+3],by=P[a+4],bz=P[a+5],qx=P[a+6],qy=P[a+7],qz=P[a+8];
   let nx=(by-ay)*(qz-az)-(bz-az)*(qy-ay),ny=(bz-az)*(qx-ax)-(bx-ax)*(qz-az),nz=(bx-ax)*(qy-ay)-(by-ay)*(qx-ax);const l=Math.hypot(nx,ny,nz)||1;
   D.push([(az+bz+qz)/3,t,(nx*0.35+ny*0.6+nz*0.7)/l])}
  D.sort((p,q)=>p[0]-q[0]);
  for(const[,t,sh]of D){const a=t*9,v=Math.max(0.25,Math.min(1,0.45+0.55*Math.abs(sh)));c.fillStyle='rgb('+Math.round(70*v)+','+Math.round(120*v)+','+Math.round(215*v)+')';c.strokeStyle=c.fillStyle;c.lineWidth=0.6;
   c.beginPath();c.moveTo(ox+k*P[a],oy-k*P[a+1]);c.lineTo(ox+k*P[a+3],oy-k*P[a+4]);c.lineTo(ox+k*P[a+6],oy-k*P[a+7]);c.closePath();c.fill();c.stroke()}}
function scBDraw(){const g=$('sc-bgrid');g.innerHTML='';const B=SC.bodies;
  $('sc-bbar').classList.toggle('hide',!B.length);
  if(B.length===1)$('sc-bstate').textContent='This model is one single body, so there is nothing to leave out.';else $('sc-bstate').textContent=B.length+' separate bodies. Untick the ones to leave out.';
  B.forEach((b,i)=>{const d=document.createElement('label');d.style.cssText='display:block;border:1px solid var(--line);border-radius:8px;padding:6px;cursor:pointer;text-align:center';
   const cv=document.createElement('canvas');cv.width=150;cv.height=100;cv.style.cssText='width:100%;height:auto;background:var(--bg);border-radius:5px';
   const sz=b.size.map(x=>+x.toFixed(x<10?2:1)).join(' × ');
   d.innerHTML='<div><input type="checkbox" '+(b.keep?'checked':'')+'> <b>Body '+b.n+'</b></div>';d.insertBefore(cv,d.firstChild);
   d.insertAdjacentHTML('beforeend','<div class="hint">'+sz+' mm<br>'+(b.volume>=1000?(b.volume/1000).toFixed(2)+' cm³':b.volume.toFixed(1)+' mm³')+' · '+b.faces+' faces</div>');
   const cb=d.querySelector('input');cb.onchange=()=>{b.keep=cb.checked;d.style.opacity=b.keep?1:0.4;scBCount()};d.style.opacity=b.keep?1:0.4;
   if(b.tris)scThumb(cv,b.tris);g.appendChild(d)});scBCount()}
function scBSet(m){if(!SC.bodies)return;SC.bodies.forEach(b=>b.keep=m==='all'?true:m==='none'?false:!b.keep);scBDraw()}
function scBCount(){const B=SC.bodies||[],k=B.filter(b=>b.keep).length;$('sc-bcount').textContent=k+' of '+B.length+' kept'+(k===0?' — keep at least one':'')}

async function scLive(){try{if(SC.liveOn){await api('/api/scad/watch/stop',{})}else{const j=await api('/api/scad/watch/start',{file:SC.cur.id,opts:scOpts(),values:{}});$('sc-lout').textContent=j.out;$('log-scad').textContent='';$('res-scad').style.display='none';SC.liveSince=0}}catch(e){alert(e.message)}scPollLive()}
async function scPollLive(){clearTimeout(SC.liveTimer);let j;try{j=await api('/api/scad/watch?since='+SC.liveSince)}catch(e){return}
  SC.liveOn=j.on;$('b-sc-live').textContent=j.on?'Stop live link':'Live link';$('sc-livebox').classList.toggle('hide',!j.on);
  if(j.on){const l=$('log-scad');if(j.log.length){l.textContent+=j.log.join('\n')+'\n';l.scrollTop=l.scrollHeight}SC.liveSince=j.next;
    $('sc-lstate').textContent=j.runs?('Last update '+j.when+(j.ok?': closed solid.':': check the log.')):'Converting…';SC.liveTimer=setTimeout(scPollLive,800)}}
scStatus();scPollLive();
