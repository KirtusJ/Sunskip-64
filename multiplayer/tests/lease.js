// Optional lab wire format. Apply to both views before any client socket is created.
(()=>{
 const Base=window.WebSocket;
 window.WebSocket=class extends Base{
  constructor(...args){
   super(...args);
   this.observed=0;
   this.addEventListener('message',({data})=>{
     if(data instanceof ArrayBuffer)this.observed=new DataView(data).getUint32(36,true);
   });
  }
  send(payload){
   if(payload instanceof DataView && payload.byteLength===8){
    const frame=new DataView(new ArrayBuffer(12));
    frame.setUint32(0,payload.getUint32(0,true),true);
    frame.setUint32(4,payload.getUint32(4,true),true);
    frame.setUint32(8,this.observed,true);
    payload=frame;
   }
   return super.send(payload);
  }
 }
})();
