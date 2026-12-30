// Exercise report data and controls with a minimal simulated DOM. No claim
// about actual browser layout or cross-browser canvas rendering follows.
const vm = require('node:vm'), fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const html = fs.readFileSync(path.join(__dirname,'../review/load/Flight-Recorder.html'),'utf8');
const elements = {}, context = new Proxy({}, {get:()=>()=>{}});
for (const [,id] of html.matchAll(/ id=([a-z]+)/g)) {
  elements[id] = {value:0,selectedOptions:[{text:'Metric'}],getContext:()=>context,add(){},getBoundingClientRect:()=>({left:0,width:960})};
}
elements.res.value=320;
elements.metric.value=3;
const box = vm.createContext({document:{getElementById:id=>elements[id]}, Option:class {}});
const run=code=>vm.runInContext(code,box);
run(html.split('<script>')[1].split('</script>')[0]);
let cases=0;
for (const width of [320,640]) for(let i=0;i<9;i++) for(let j=3;j<=6;j++){
  elements.run.value=i;
  elements.res.value=width;
  elements.metric.value=j;
  elements.metric.onchange();
  elements.peak.onclick();
  assert.equal(run("active.series[Number(seek.value)][col]"),run("high"));
  assert.equal(run("active.width"),width);
  assert(fs.existsSync(path.join(__dirname,'../review/load',elements.raw.href)));
  elements.plot.onpointerdown({clientX:480});
  assert(Math.abs(elements.seek.value-elements.seek.max/2)<1);
  cases++;
}
console.log('PASS',cases,'counter selections, peak seeks, midpoint clicks and file targets in a simulated DOM');
