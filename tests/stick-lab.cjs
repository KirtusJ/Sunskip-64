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
const shown=keys.reduce((mask,[el,bit])=>mask|bit,0);
for(const [i,row] of samples.entries()){
 seek(i);
 const k=Number(row[1]);
 assert.equal(k&~shown,0,"Input not shown on frame "+i);
 assert.equal(Math.floor(elements.get('v').currentTime*60),i);
 for(const [el,bit] of keys)assert.equal(el.className.endsWith(' on'),!!(k&bit));
 assert.equal(elements.get('ang').textContent,Math.round(row[6]*360/1024)%360+'° / '+Math.round(row[7]*360/1024)+'°');
}
for(const [i,b] of buttons.entries()){
 b.onclick();
 for(const edge of [0,100]){
  elements.get('chart').onclick({clientX:edge,currentTarget:{getBoundingClientRect:()=>({width:100,left:0})}});
  assert.equal(run('clip'),i);
  assert.equal(run('at'),run(edge?'starts[clip+1]-1':'starts[clip]'));
 }
}
console.log('PASS six runs, step, seek, play, jump navigation and',samples.length,'key and camera states in a simulated DOM');

// The flight viewer uses a different timeline. Exercise every landing,
// including the approach to the first painting after each return.
{
 function control(){
  return {
   children:[], readyState:2, style:{}, currentTime:0,
   append(child){this.children.push(child)},
   add(child){this.append(child)},
   replaceChildren(...children){this.children=children},
   setAttribute(name,value){this[name]=value},
   classList:{toggle(name,value){this[name]=value}},
   pause(){},scrollIntoView(){}
  }
 }
 const controls=new Map();
 for(const match of file('Flight-School.html').matchAll(/\bid=["']?([\w-]+)/g))controls.set(match[1],control());
 const el=id=>controls.get(id);
 const context=vm.createContext({
  document:{getElementById:el,createElement:control,querySelector:control},
  Option:function(text,value){this.text=text;this.value=value},
  cancelAnimationFrame(){}
 });
 const view=code=>vm.runInContext(code,context);
 for(const name of ['tape','studio','wind'])view(file(name+'.js'));
 const cues=view('targets'),trace=view('frames'),inputs=view('keys');
 assert.equal(cues.length,54);
 assert.equal(trace.length,6000);
 const displayed=inputs.reduce((bits,[mask])=>bits|mask,0);
 assert(trace.every(row=>(row[0]&~displayed)===0));
 let hits=0;
 for(const [i,[name,frame]] of cues.entries()){
  view('select('+i+')');
  const a=Number(el('meter').min),b=Number(el('meter').max);
  assert(a<b && b===frame,'invalid range '+name);
  assert(!/NaN|undefined/.test(el('curve').d+el('name').textContent+el('why').textContent));
  for(const button of el('events').children){
   button.onclick();
   const at=Math.floor(el('film').currentTime*60);
   assert(at>=a && at<=b && at===el('meter').value);
   assert.equal(el('height').textContent,trace[at][5]+' u');
   for(const [j,[bit]] of inputs.entries())
    assert.equal(el('keys').children[j].classList.on,!!(trace[at][0]&bit));
   hits++;
  }
  assert.equal(el('meter').value,b);
 }
 el('approach').value=10;el('second').value=27;el('turn').selectedIndex=2;
 view(file('crosswind.js'));
 const trials=view('tracks');
 assert.equal(trials.length,1197);
 for(const [i,[landed,hits,path]] of trials.entries()){
  el('approach').value=6+Math.floor(i/133);el('second').value=18+Math.floor(i/7)%19;el('turn').selectedIndex=i%7;
  el('turn').oninput();
  assert.equal(el('moment').max,path.length/4-1);
  assert.equal(el('result').textContent,landed?'Landed':'Missed');
  assert.equal(el('bars').children.filter(b=>b.className==='lit').length,hits);
  assert(!/undefined|NaN/.test(el('fullArc').d));
  assert(Number.isFinite(el('wing').cx));
 }
 el('windReset').onclick();el('jumpDemo').onclick();
 assert.equal(view('targets[which][0]'),'rime11');
 console.log('PASS',cues.length,'flight chapters,',hits,'cues and',trials.length,'wind overlays in a simulated DOM');
}
