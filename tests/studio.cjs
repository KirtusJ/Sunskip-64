// Offline logic test. This small DOM stand-in does not validate browser layout.
const vm=require('node:vm'), fs=require('node:fs'), assert=require('node:assert/strict')
const html=fs.readFileSync(__dirname+'/../review/Sunskip-64-Studio.html','utf8')
const elements={}
function el(id) {
  if(!elements[id]) elements[id]={value:0,setAttribute(name,value){this[name]=value},
      insertAdjacentHTML(_,text){this.innerHTML=(this.innerHTML||'')+text}}
  return elements[id]
}
const sandbox=vm.createContext({document:{getElementById:el}})
vm.runInContext(html.split('<script>')[1].split('</script>')[0],sandbox)
let views=new Set()
for (const [id,w] of [['small',320],['big',640]]){
 el(id).onclick()
 for(let level=0;level<3;level++){
   el('lod0').value=level
   el('lod0').onchange()
   for(let a=0;a<12;a++){
    assert.equal(el('deg').textContent,30*a+'°')
    const frame=Buffer.from(el('shot0').src.split(',')[1],'base64')
    assert.equal(frame.readUInt32BE(16),w)
    assert.equal(frame.readUInt32BE(20),w*9/16)
    views.add(el('shot0').src)
    el('next').onclick()
   }
 }
}
assert.equal(views.size,72)
el('prev').onclick()
assert.equal(el('deg').textContent,'330°')
const count=id=>el(id).innerHTML.split('<tr>').length-1
for(const id of ['idle','run']){
 el(id).onclick()
 assert.equal(count('pilot'),6)
}
assert.equal(count('host'),12)
assert.equal(count('variants'),6)
assert.equal(count('finals'),7)
assert.match(el('finals').innerHTML,/46\.01/)
assert.equal(el('disk').textContent,fs.readFileSync(__dirname+'/../os/evidence/SHA256SUMS','utf8').split(' ')[0])
console.log('PASS 72 distinct PNG views, both sizes, wraparound, 12 host and 23 guest runs in simulated DOM')
