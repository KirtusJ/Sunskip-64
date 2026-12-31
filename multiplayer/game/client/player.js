import {createView} from './view.js';
 const $=id=>document.getElementById(id),screen=$('game'),box=$('box'),guide=$('guide');
 const url=new URL(location.href);
 let room=url.searchParams.get('room')||'';
 const duo=!!room,play=duo||url.searchParams.has('solo');
 const main=document.querySelector('main');
 const address=(code='')=>{
   const link=new URL(location.href);link.searchParams.delete('solo');link.searchParams.delete('room');
   if(code)link.searchParams.set('room',code);
   return link;
 };
 $('create').onclick=()=>location.assign(address('create'));
 $('joinForm').onsubmit=e=>{
   e.preventDefault();location.assign(address($('code').value.trim().toUpperCase()));
 };
 const solo=address();solo.searchParams.set('solo','1');$('solo').href=solo;
 if(!play){
  $('help').onclick=()=>guide.showModal();
 }else{
  main.className=duo?'duo':'solo';$('lobby').hidden=true;$('gameplay').hidden=false;
  $('crew').hidden=!duo;$('demo').hidden=duo;
  if(duo){$('pause').disabled=true;$('pause').textContent='Pause'}
  let seat=-1,active=!duo,invite='',leaving=false,lastPair=null;
  function displayLink(){
   if(!invite)return;
   const share=async()=>{
    try{await navigator.clipboard.writeText(invite);return true}catch{}
    const field=document.createElement('input');
    field.value=invite;field.style.position='fixed';field.style.top='0';
    document.body.append(field);field.select();
    try{return document.execCommand('copy')}catch{return false}finally{field.remove()}
   };
   share().then(ok=>{
    $('shareHint').textContent=ok?'Invite link copied':'Share the code above or copy the page address.';
    $('roomName').textContent=ok?'Copied':'Room '+room;
    setTimeout(()=>{$('shareHint').textContent='';$('roomName').textContent='Room '+room},2200)
   })
  }
  $('copy').onclick=$('copySmall').onclick=displayLink;
 const keys={ArrowLeft:1,KeyA:1,ArrowRight:2,KeyD:2,ArrowUp:4,KeyW:4,ArrowDown:8,KeyS:8,Space:16,KeyZ:16,KeyR:32,KeyP:64,Enter:128,KeyQ:256,KeyE:512,KeyC:1024,KeyX:2048,KeyV:16384,KeyI:32768,KeyK:65536,KeyJ:131072,KeyL:262144};
 const inputs=new Map();
 function full(){screen.focus({preventScroll:true});if(document.fullscreenElement)document.exitFullscreen();else if(box.requestFullscreen)box.requestFullscreen().catch(()=>box.classList.toggle('wide'));else box.classList.toggle('wide')}

 function help(){clear();if(active&&mode===1)pulse(64);guide.showModal()}
 $('help').onclick=help;$('full').onclick=full;
 guide.onclose=()=>{clear();screen.focus({preventScroll:true})};
 $('pause').onclick=()=>{if(demo)return command('restart');pulse(mode===1||mode===2?64:128);screen.focus({preventScroll:true})};
 screen.onclick=()=>{if(mode===0)pulse(128)};
 addEventListener('keydown',e=>{
  if(!active||guide.open||e.metaKey||e.ctrlKey||e.altKey)return;
  if(e.target.tagName==='BUTTON'&&['Enter','Space'].includes(e.code))return;
  if(demo&&['Escape','Enter'].includes(e.code)&&!e.repeat)return command('restart');
  if(e.code==='Escape'){box.classList.remove('wide');return}
  if(e.code==='KeyH'&&!e.repeat)return help();
  if(!duo&&e.code==='KeyF'&&!e.repeat)return command('save');
  if(!keys[e.code])return;
  e.preventDefault();if(e.repeat)return;
  if(e.code==='KeyL'&&valid&&mode===0){command('load');return}
  hold(e.code,keys[e.code]);
 });
 addEventListener('keyup',e=>release(e.code));
 addEventListener('blur',clear);document.addEventListener('visibilitychange',clear);
 for(const el of document.querySelectorAll('[data-pad]')){
  const axis=el.dataset.pad;
  function move(e){
   const r=el.getBoundingClientRect(),x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;
   const val=(x<-.14?1:x>.14?2:0)|(y<-.14?4:y>.14?8:0);
   hold(e.pointerId,axis==='move'?val:axis==='look'?((val&3)<<17)|((val&12)<<13):+axis);
  }
  el.onpointerdown=e=>{e.preventDefault();el.setPointerCapture(e.pointerId);el.classList.add('down');move(e)};
  el.onpointermove=e=>{if(el.hasPointerCapture(e.pointerId))move(e)};
  el.onlostpointercapture=e=>{release(e.pointerId);el.classList.remove('down')};
 }
 let pads=!!navigator.getGamepads;
 function pad(){
  if(!pads)return 0;
  let p;
  try{p=navigator.getGamepads()[0]}catch{pads=false;return 0}
  if(!p||p.mapping!=='standard')return 0;
  const a=p.axes,b=p.buttons,dir=(v,l,r)=>v<-.32?l:v>.32?r:0;
  return dir(a[0],1,2)|dir(a[1],4,8)|dir(a[2],131072,262144)|dir(a[3],32768,65536)|
    [16,16384,1024,64,256,16,512,16384,2048,128,0,0,4,8,1,2].reduce((m,k,i)=>m|(b[i]?.pressed?k:0),0);
 }

 const endpoint=new URLSearchParams(location.search).get('server')||
   ((location.protocol==='https:'?'wss://':'ws://')+location.host+'/play');
 const slot=()=>duo?'sunskip.v2.'+endpoint+'|'+room:'sunskip.v1.'+endpoint;
 let demo=false,view,socket,resume='',ready=false,valid=false,mode=-1,pending=null,failed=false;
 let seq=0,prior=-1,lastSent=0,lastRx=0,delay=0,frames=0,packets=0,bytes=0,stamp=0,retry=350;
 // Ignore the monotonic transport tick when comparing two paused frames.
 // Keep the previous composite untouched until a map, pose or layer changes.
 let shown=null,lastSave=false;
 function unchanged(state){
  if(state[4]!==2||lastSave!==valid||shown?.length!==state.length)return false;
  for(let i=0;i<state.length;i++){
   if(i===12)i=16;
   if(shown[i]!==state[i])return false;
  }
  return true
 }
 const sent=new Map(),msg=new DataView(new ArrayBuffer(8));
 try{resume=sessionStorage.getItem(slot())||''}catch{}
 $('leave').onclick=()=>{
  leaving=true;
  if(duo){
   try{sessionStorage.removeItem(slot())}catch{}
   if(socket?.readyState===1)socket.send(JSON.stringify({type:'leave'}))
  }
  socket?.close();location.assign(address())
 };
 function status(text,live=false){
  $('status').textContent=text;$('status').classList.toggle('live',live);
 }
 function banner(text=''){$('loading').textContent=text;$('loading').hidden=!text}
 function fail(e){
  failed=true;status('Stopped');banner(e.message||String(e));socket?.close();console.error(e)
 }
 function send(){
  if(!active||!ready||socket.readyState!==1||socket.bufferedAmount>1024)return;
  let mask=0;if(!demo)for(const v of inputs.values())mask|=v;
  const now=performance.now();
  if(prior===mask&&now-lastSent<175)return;
  msg.setUint32(0,++seq,true);msg.setUint32(4,mask,true);
  socket.send(msg);prior=mask;lastSent=now;sent.set(seq,now);
  if(sent.size>128)sent.delete(sent.keys().next().value);
 }
 function hold(k,b){if(inputs.get(k)!==b){inputs.set(k,b);send()}}
 function release(k){if(inputs.delete(k))send()}
 function pulse(b){hold('tap',b);release('tap')}
 function clear(){
  inputs.clear();send();
  document.querySelectorAll('.down').forEach(x=>x.classList.remove('down'))
 }
 function command(type){if(ready&&socket.readyState===1)socket.send(JSON.stringify({type}))}
 $('demo').onclick=()=>{clear();command('demo');screen.focus({preventScroll:true})};
 $('title').onclick=()=>{
  if(mode===0||!ready)return;
  clear();
  if(confirm('Return to the title? Unsaved progress will be lost.'))command('restart');
  screen.focus({preventScroll:true})
 };
 $('detail').onclick=()=>{
  if(!view)return;
  lastPair=shown=null;view.gpu.highResolution=!view.gpu.highResolution;
  $('detail').textContent=view.gpu.highResolution?'3D · 640×360':'3D · Native';
  screen.focus({preventScroll:true})
 };
 const areas=['Aerie Pass','Rime Crown','Aurora Chute','Sun Court','Starfall Vault'];
 function pairMessage(r){
  if(r.type==='error'){
   if(r.reason==='occupied'&&resume&&retry<1500)return;
   failed=true;
   const reason={missing:'Room not found or expired.',full:'Both seats are taken.',busy:'The server is full.',
      occupied:'This seat is already open in another window.',unavailable:'The two-player worker is unavailable.'};
   $('waiting').hidden=true;status('Unavailable');banner((reason[r.reason]||'Unable to join.')+' Choose Leave to return.');
   return
  }
  if(r.type==='ready'){
   ready=true;seq=0;prior=-1;sent.clear();seat=r.seat;room=r.room;resume=r.resume;
   invite=address(room).href;history.replaceState(null,'',invite);
   try{sessionStorage.setItem(slot(),resume)}catch{}
   $('other').href=invite;$('roomCode').textContent=room;
   $('copySmall').hidden=false;$('roomName').textContent='Room '+room;
   $('seat0').classList.toggle('local',seat===0);
   $('seat1').classList.toggle('local',seat===1);
   document.title='P'+(seat+1)+' · '+room+' · Sunskip 64';
   retry=350;stamp=lastRx;frames=packets=bytes=0;
  }
  if(r.type==='seats'){
   active=r.connected.every(Boolean);stamp=lastRx;frames=packets=bytes=0;
   const reserved=r.reserved[1-seat];
   $('waiting').hidden=active;$('pause').disabled=!active;
   $('waitingLabel').textContent=reserved?'Partner disconnected':'Your room code';
   $('waitMessage').textContent=reserved?'Play is frozen. Their seat is held for up to '+r.grace+' seconds.':'Send this code to your partner.';
   $('other').hidden=$('copy').hidden=reserved;
   status(active?'Both connected':reserved?'Partner offline':'Waiting for partner',active);
   if(active){$('fps').textContent='WebGL 2'}else{$('fps').textContent='On hold';$('numbers').textContent='Palace Duet'}
   prior=-1;clear();banner();
  }
 }
 function readPair(data){
   const v=new DataView(data);
   if(v.byteLength<96||v.getUint32(0,true)!==0x314f5544)throw Error('Wrong duet protocol');
   const a=v.getUint32(4,true),b=v.getUint32(8,true);
   if(a<32||b<32||a+b+32!==data.byteLength)throw Error('Wrong view lengths');
   const one=new Uint8Array(data,24,a),two=new Uint8Array(data,24+a,b);
   if(one[5]!==two[5]||v.getUint32(36,true)!==v.getUint32(36+a,true))throw Error('Views out of sync');
   return {local:seat?two:one,remote:seat?one:two,left:v.getUint32(16,true),right:v.getUint32(20,true)};
 }
 function sameView(a,b){
   if(a.length!==b?.length)return false;
   for(let i=0;i<a.length;i++){
    if(i===12)i=16;
    if(a[i]!==b[i])return false;
   }
   return true
 }
 function renderPair(data){
  const p=readPair(data),s=p.local;
  if(s[4]!==2||!lastPair||!sameView(s,lastPair.local)||!sameView(p.remote,lastPair.remote)){
    view.renderDuo(s,p.remote,seat);frames++;
  }
  if(!lastPair||s[5]!==lastPair.local[5])$('course').textContent=areas[s[5]];
  if(!lastPair||p.left!==lastPair.left)$('points0').textContent=p.left;
  if(!lastPair||p.right!==lastPair.right)$('points1').textContent=p.right;
  if(mode!==s[4]){
    mode=s[4];$('pause').textContent=mode===1?'Pause':mode===2?'Resume':'Return';
  }
  lastPair=p;
 }
 function connect(){
  if(failed||leaving)return;
  socket=new WebSocket(endpoint);socket.binaryType='arraybuffer';
  socket.onopen=()=>socket.send(JSON.stringify(duo?{type:'hello',version:2,room,resume}:{type:'hello',version:1,resume}));
  socket.onmessage=({data})=>{
   lastRx=performance.now();
   if(typeof data==='string'){
    const r=JSON.parse(data);
    if(duo)return pairMessage(r);
    if(r.type==='busy'){banner('Server full · waiting for a free slot');retry=3000;return}
    valid=r.hasSave;
    if(demo!==r.demo){demo=r.demo;mode=-1;clear()}
    if(r.type==='ready'){
     const lost=resume&&!r.restored;
     resume=r.resume;try{sessionStorage.setItem(slot(),resume)}catch{}
     retry=350;ready=true;seq=0;prior=-1;sent.clear();send();
     status(r.restored?'Resumed':lost?'New session':'Connected',true);
     banner();stamp=lastRx;frames=packets=bytes=0;
    }else status(r.ok?({save:'Saved',load:'Restored',restart:'Connected'})[r.type]:r.type==='save'?'Save in court':'Unavailable',r.ok);
    if(demo)status('Server replay',true);
    return;
   }
   if(!ready||data.byteLength<36)return;
   const ack=new DataView(data).getUint32(data.byteLength-(duo?8-seat*4:4),true);
   if(sent.has(ack)){
    delay=lastRx-sent.get(ack);
    for(const n of sent.keys()){if(n>ack)break;sent.delete(n)}
   }
   pending=duo?data:new Uint8Array(data,0,data.byteLength-4);
   packets++;bytes+=data.byteLength;
  };
  socket.onclose=()=>{
   ready=false;pending=shown=lastPair=null;clear();
   if(duo){active=false;$('waiting').hidden=true;$('pause').disabled=true}
   if(failed||leaving)return;
   status('Reconnecting');$('fps').textContent='Offline';
   if(retry<3000)banner('Waiting for the Sunskip server…');
   setTimeout(connect,retry);retry=Math.min(3000,retry*1.6)
  };
 }
 function frame(now){
  if(failed)return;
  if(ready&&!document.hidden){
   if(active&&!guide.open&&document.hasFocus())hold('pad',pad());
   send();
   if(pending){
    const state=pending;pending=null;
    if(duo){try{renderPair(state)}catch(e){return fail(e)}}else{
    if(!unchanged(state)){
     try{view.render(state,valid)}catch(e){return fail(e)}
     shown=state;lastSave=valid;frames++;
    }
    if(mode!==state[4]){
     mode=state[4];$('pause').textContent=demo?'Exit run':['Start','Pause','Resume'][mode]||'Return';
     $('title').hidden=mode===0||demo;
     $('demo').hidden=mode!==0||demo;
    }
   }
   }
   if(active&&now-stamp>=1000){
    const s=(now-stamp)/1000;
    $('fps').textContent=mode===2?'Map':Math.round(frames/s)+' FPS';
    $('numbers').textContent=Math.round(packets/s)+' updates/s  ·  '+Math.round(delay)+' ms ack  ·  '+(bytes/s/1000).toFixed(1)+' kB/s';
    stamp=now;frames=packets=bytes=0
   }
  }
  requestAnimationFrame(frame)
 }
 screen.addEventListener('webglcontextlost',e=>{e.preventDefault();fail(Error('Graphics paused. Reload to reconnect.'))});
 createView(screen).then(v=>{
  view=v;banner('Connecting to Sun Court…');connect();requestAnimationFrame(frame);
  setInterval(()=>{if(active&&ready&&performance.now()-lastRx>5000)socket.close()},1000)
 }).catch(fail);
}
