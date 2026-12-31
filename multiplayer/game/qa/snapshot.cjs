// Offline WASM replay. Run after qa/state.py. No browser or graphics context.
// Checks the actual inputs to WebGL. GPU rasterization is tested separately.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const crypto = require('node:crypto')
const client = name => fs.readFileSync(path.join(__dirname,'..','client',name))
const read = (...names) => fs.readFileSync(path.join(process.argv[2],...names))
const sha = b => crypto.createHash('sha256').update(b).digest('hex')

function frames(name,fixture) {
  const raw = read(name,'stream')
  assert.equal(sha(raw),fixture.stream)
  const packets = []
  for (let k=0;k<raw.length;) {
    const n = raw.readUInt32LE(k)
    const next = k+4+n
    assert(n>=32 && n<=1316 && next<=raw.length)
    packets.push(raw.subarray(k+4,next))
    k = next
  }
  assert.equal(packets.length,fixture.records)
  return packets
}

async function test() {
  const wasm = client('view.wasm')
  const report = { wasm:sha(wasm), traces:{} }
  const groups = []
  let digest, submissions=0
  const {instance:{exports:w}} = await WebAssembly.instantiate(wasm,{heliograph:{
    mesh(_,cache,model,size) {
      if (!digest) return
      submissions++
      const data = buffer(model,size)
      // Every Palace normal lies on the Y axis. Verify this on every submission
      // before hashing only column 63, the entire sampled part of the capture.
      const end = 12 + 9*data.readUInt32LE(0)
      assert(end<=size)
      for (let i=18;i<end;i+=9) assert(!(data[i] || data[i+2]))
      digest.update(buffer(cache,44))
      const mat = buffer(cache+128,65536)
      for (let row=0;row<128;row++) mat.copy(strip,row*4,252+row*512,256+row*512)
      digest.update(strip).update(data)
    }
  }})
  const strip = Buffer.alloc(512)
  const buffer = (ptr,n) => Buffer.from(w.memory.buffer,ptr,n)
  const asset = client('heliograph.pack')
  asset.copy(buffer(w.pack(),asset.length))
  const wire = buffer(w.wire(),8192)
  const layers = [Buffer.alloc(921600),Buffer.alloc(921600)]
  function layer(sky,pixels) {
    // Simulate the GPU texture upload from WASM strip bits, then verify the
    // reconstructed texture against all active pixels, including skipped strips.
    const dest = layers[sky].subarray(0,pixels.length)
    const mask = w.dirty(sky)
    const n = pixels.length/30
    for (let i=0;i<30;i++) if(mask & (1<<i)) pixels.copy(dest,i*n,i*n,(i+1)*n)
    assert(dest.equals(pixels))
    digest.update(dest)
  }
  function draw(packet) {
    packet.copy(wire)
    digest = crypto.createHash('sha256')
    const hud = w.render(packet.length,0)
    assert(hud)
    layer(1,buffer(w.background(),921600/(w.skyScale()**2)))
    layer(0,buffer(hud,921600))
    return digest.digest('hex')
  }
  for (const [name,fixture] of Object.entries(JSON.parse(read('state.json')).traces)) {
    const packets = frames(name,fixture)
    groups.push(packets)
    const before = submissions
    w.init()
    const expected = packets.map(draw)
    // Start with a fresh view at the very last frame and traverse backwards.
    w.init()
    let rejected = 0
    for (let i=packets.length-1;i>=0;i--) {
      const packet = packets[i]
      if (i%71===0 || i===packets.length-1 || i>0 &&
          (packet[4]!==packets[i-1][4] || packet[5]!==packets[i-1][5])) {
        const reject = len => { assert.equal(w.render(len,0),0); rejected++ }
        packet.copy(wire)
        for (let len=0;len<packet.length;len++) reject(len)
        reject(packet.length+1)
        wire[0] ^= 1
        reject(packet.length)
        packet.copy(wire)
        wire[5] = 5
        reject(packet.length)
        packet.copy(wire)
        wire.fill(0x80,32,38)
        reject(packet.length)
      }
      assert.equal(draw(packet),expected[i],name+' seek to '+i)
    }
    const result = {forward:packets.length,reverse:packets.length,rejected,
                    meshes_both_passes:submissions-before,sequence_sha256:sha(expected.join(''))}
    console.error(name,result.forward,'forward + reverse OK')
    report.traces[name] = result
  }
  // Check the room mesh construction high-water mark under arbitrary first
  // entry order and repeated replay. Keep the view live across whole traces.
  digest = null
  let peak=0
  const render = packet => {
    packet.copy(wire)
    assert(w.render(packet.length,0))
    peak = Math.max(peak,w.usage())
  }
  const first = []
  for (const packet of groups.flat()) first[packet[5]] ??= packet
  assert.equal(first.filter(Boolean).length,5)
  function* permutations(ids) {
    if (!ids.length) yield []
    for (const id of ids) for (const rest of permutations(ids.filter(k=>k!==id))) yield [id,...rest]
  }
  let orders = 0
  for (const ids of permutations([0,1,2,3,4])) {
    w.init()
    for (const id of ids) render(first[id])
    orders++
  }
  report.first_entry = {orders,peak_used_bytes:peak}
  peak = 0
  w.init()
  for (let i=0;i<4;i++) {
    for (const packets of groups) {
      if(i===2) packets.reverse()
      for (const packet of packets) render(packet)
    }
  }
  report.continuous = {frames:4*groups.reduce((n,g)=>n+g.length,0),
                       peak_used_bytes:peak,collections:w.cycles(),wasm_memory_bytes:w.memory.buffer.byteLength}
  console.log(JSON.stringify(report,null,2))
}
test()
