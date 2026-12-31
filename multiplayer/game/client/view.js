import {HeliographGL} from './gl.js';
async function asset(name) {
 const r=await fetch(new URL(name,import.meta.url));
 if(!r.ok)throw Error(name+' failed to load ('+r.status+')');
 return r.arrayBuffer();
}
export async function createView(canvas){
 const [binary,pack]=await Promise.all([asset('view.wasm'),asset('heliograph.pack')]);
 if(pack.byteLength!==791400)throw Error('Wrong asset pack');
 const gpu=new HeliographGL(canvas);
 const {instance:{exports:w}}=await WebAssembly.instantiate(binary,{heliograph:{mesh:(...args)=>gpu.draw(...args)}});
 new Uint8Array(w.memory.buffer,w.pack(),pack.byteLength).set(new Uint8Array(pack));
 w.init();
 const input=new Uint8Array(w.memory.buffer,w.wire(),8192);
 function present(packet,hasSave,partner,seat){
    if(packet.byteLength>1316||partner?.byteLength>1316)throw Error('Oversized snapshot');
    input.set(packet);
    if(partner)input.set(partner,4096);
    gpu.begin(w.memory);
    const overlay=seat===undefined?w.render(packet.byteLength,+hasSave)
       :w.renderDuo(packet.byteLength,partner?.byteLength||0,seat);
    if(!overlay)throw Error('Unsupported server snapshot');
    gpu.end(w.background(),overlay,w.skyScale(),w.dirty(1),w.dirty(0));
    return gpu.stats;
 }
 return {gpu,gl:gpu.gl,get stats(){return gpu.stats},
  render(packet,hasSave=false){return present(packet,hasSave)},
  renderDuo(local,partner,seat){
    if(partner!=null&&!partner.byteLength)throw Error('Empty partner snapshot');
    if(seat!==0&&seat!==1)throw Error('Unsupported seat');
    return present(local,false,partner,seat)
  },
  memory(){return {live:w.usage(),collections:w.cycles()}},
  readPixels(){return gpu.readPixels()}
 };
}
