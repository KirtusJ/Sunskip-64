// Verify the viewer timeline against all input rows without a display.
// The DOM below models only the operations used by the lab.
const fs=require('fs'),path=require('path'),vm=require('vm'),assert=require('assert');
const file=n=>fs.readFileSync(path.join(__dirname,'../school',n),'utf8');
const html=file('Stick-Lab.html');
const elements=new Map();
const context=new Proxy({},{get:()=>()=>({})});
function element(){
 return {children:[],paused:true,currentTime:0,
   getContext(){return context},
   append(child){this.children.push(child)},
   setAttribute(name,val){this[name]=val},
   pause(){this.paused=true;this.onpause()},
   play(){this.paused=false;this.onplay()}}
}
for(const m of html.matchAll(/\bid=["']?([\w-]+)/g))elements.set(m[1],element());
const document={getElementById:id=>elements.get(id),createElement:element,addEventListener(){}};
const sandbox=vm.createContext({document});
const run=code=>vm.runInContext(code,sandbox);
run(file('sticks.js')+'\n'+html.split('<script>').pop().split('</script>')[0]);
const samples=['flight.tsv','slide.tsv'].flatMap(n=>file(n).trim().split('\n').slice(1).map(row=>row.split(' ')));
assert.equal(run('T.length'),samples.length);
const buttons=elements.get('runs').children;
assert.equal(buttons.length,6);
for(let i=0;i<6;i++){
 buttons[i].onclick();
 assert.equal(run('clip'),i);
 assert.equal(run('at'),run('starts[clip]'));
 elements.get('next').onclick();
 assert.equal(run('at'),run('starts[clip]+1'));
 elements.get('prev').onclick();
}
buttons[0].onclick();elements.get('jump').onclick();assert.equal(run('at'),66);
elements.get('play').onclick();assert(!run('v.paused'));elements.get('play').onclick();
const seek=run('seek'),keys=run('keys');
for(const [i,row] of samples.entries()){
 seek(i);
 const k=Number(row[1]);
 assert.equal(Math.floor(elements.get('v').currentTime*60),i);
 for(const [el,bit] of keys)assert.equal(el.className.endsWith(' on'),!!(k&bit));
 assert.equal(elements.get('ang').textContent,Math.round(row[6]*360/1024)%360+'° / '+Math.round(row[7]*360/1024)+'°');
}
console.log('PASS six runs, step, seek, play, jump navigation and',samples.length,'key and camera states in a simulated DOM');
