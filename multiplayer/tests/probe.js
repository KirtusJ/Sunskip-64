// Observe first application receipt and WebGL composite submission. No input changes.
(()=>{
 const clock=()=>Math.round(performance.now()*1000)/1000;
 const q=window.probe={joins:0,seat:-1,sends:[],arrivals:[],draws:[],closes:0};
 let state=null;
 window.WebSocket=class extends WebSocket{
   constructor(...a){
     super(...a);
     this.addEventListener('close',()=>q.closes++);
     this.addEventListener('message',({data})=>{
       if(typeof data==='string'){
         const m=JSON.parse(data);
         if(m.type==='ready'){q.joins++;q.seat=m.seat}
         return;
       }
       const v=new DataView(data);
       const tick=v.getUint32(36,true), ack=v.getUint32(v.byteLength-8+4*q.seat,true);
       const y=[44,44+v.getUint32(4,true)].map(k=>v.getInt32(k,true));
       state=[tick,ack,...y];
       q.arrivals.push([clock(),...state]);
     });
   }
   send(b){
     if(b instanceof DataView)q.sends.push([clock(),b.getUint32(0,true),b.getUint32(4,true)]);
     return super.send(b);
   }
 };
 const gl=WebGL2RenderingContext.prototype,draw=gl.drawArrays;
 gl.drawArrays=function(...a){
   const result=draw.apply(this,a);
   if(state)q.draws.push([clock(),...state]);
   return result;
 };
})();
