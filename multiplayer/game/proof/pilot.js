// Only this seat's button masks are given to this test worker.
// The service selects the clock rate and consumes at most one mask per tick.
onmessage=({data:{room,keys,endpoint,timed}})=>{
 const ws=new WebSocket(endpoint);
 ws.binaryType='arraybuffer';
 let active=false,last=-1,late=0,sent=0,horizon=0;
 ws.onopen=()=>ws.send(JSON.stringify({type:'hello',version:2,room,controls:timed?'timed':'live'}));
 ws.onmessage=({data})=>{
  if(typeof data==='string'){
   const m=JSON.parse(data);
   if(m.type==='seats')active=m.connected.every(Boolean);
   if(m.type==='ready'){
    horizon=m.horizon||0;
    postMessage({room:m.room,seat:m.seat,horizon});
   }
   return
  }
  if(!active)return;
  const v=new DataView(data),t=v.getUint32(36,true);
  if(t<=last)return;
  if(t!==last+1)late++;
  last=t;
  sent=Math.max(sent,t);
  while(sent<Math.min(t+(horizon||1),keys.length)){
   const k=new DataView(new ArrayBuffer(8));
   k.setUint32(0,sent+1,true);k.setUint32(4,keys[sent],true);
   ws.send(k);sent++;
  }
  if(t<=keys.length)postMessage({t,data,late},[data]);
 };
};
