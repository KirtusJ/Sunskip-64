"use strict";
const ui = id => document.getElementById(id);
const video = ui("film"), dial = ui("meter"), route = ui("route");
const groups = ["Aerie Pass","Rime Crown","Aurora Chute","Starfall Vault","West bell","East bell"];
const group = i => {
  const [id,t] = targets[i], stage=frames[t][1];
  return stage===3 ? (frames[t][2]<28?4:5) : stage===4?3:stage;
};
groups.forEach((name,g)=>route.add(new Option(name,g)));
// Derive arrivals in the court from this exact pilot. A longer approach
// can move every later chapter even when the film keeps the same length.
const openings = [];
frames.forEach((f,i)=>{
  const prev=frames[i-1];
  if(f[1]===3 && f[9]===1 && (!prev || prev[9]!==1 || prev[1]!==3 || f[3]<prev[3])) openings.push(i);
});
const keys = [[256,"Q"],[512,"E"],[1,"A"],[4,"W"],[8,"S"],[2,"D"],[16384,"V"],[16,"Space"],[128,"Enter"],[2048,"X"]];
keys.forEach(([b,label])=>{
  const node=document.createElement("span");
  node.className="key"; node.textContent=label; ui("keys").append(node);
});
function add(parent,text,fn) {
  const b=document.createElement("button"); b.textContent=text; b.onclick=fn;
  ui(parent).append(b); return b;
}
let which=1,start=0,end=0,pose=0,points=[],playing=false,epoch=0;
function draw(n) {
  pose=Math.max(start,Math.min(end,n));
  const [mask,stage,floor,tick,x,y,z,yaw,air,mode,flap,spring]=frames[pose];
  dial.value=pose;
  ui("counter").textContent="+"+(pose-start)+" / "+(end-start);
  ui("height").textContent=y+" u";
  const point=points[pose-start];
  ui("dot").setAttribute("cx",point[0]);ui("dot").setAttribute("cy",point[1]);
  ui("status").textContent=(stage===2 ? frames[pose][15]+" u/tick" : ["","Sprint","Long jump","Somersault","Dive","Wall kick"][frames[pose][13]] || (floor>=0?"On ground":air?"Flap ready":"Flap spent"))+" · "+(yaw*360/1024).toFixed(1)+"°";
  keys.forEach(([bit],k)=>{
    const el=ui("keys").children[k];
    el.classList.toggle("on",!!(mask&bit));
    el.setAttribute("aria-label",el.textContent+((mask&bit)?" held":" released"));
  });
}
function stop() {
  playing=false;epoch++;video.pause();ui("toggle").textContent="▶ Play";
}
function seek(t) {
  stop();draw(t);
  video.currentTime=(pose+0.25)/60;
}
function play() {
  if(playing){stop();return}
  if(pose>=end)seek(start);
  playing=true;ui("toggle").textContent="Ⅱ Pause";
  const current=++epoch;
  video.playbackRate=+ui("speed").value;
  video.play().catch(()=>{
    if(epoch===current){stop();ui("status").textContent="Open lesson.mp4 to play";}
  });
  function next(time,info) {
    if(epoch!==current)return;
    const n=info?Math.round(info.mediaTime*60):Math.floor(video.currentTime*60);
    if(n>=end && !video.seeking) {
      if(ui("loop").checked){seek(start);play()}
      else seek(end);
      return;
    }
    if(!video.seeking)draw(n);
    request();
  }
  function request() {
    if(video.requestVideoFrameCallback)video.requestVideoFrameCallback(next);
    else requestAnimationFrame(next);
  }
  request();
}
const notes={
 aerie01:"Run the length of the grass ramp to the first crystal. The pilot takes a shortcut with a jump and a wingbeat as the camera tips toward the ground.",
 aerie03:"Watch the heading turn 45 degrees as the bird approaches the ferry. Adjust your approach to its movement.",
 aerie07:"Jump from the red spring and look toward the striped wall. The other side of that wall hides the Cliff Kick route.",
 rime01:"Ice carries momentum. Watch the pilot ease off the direction keys just before touchdown.",
 rime11:"Set up with Enter. Hold W and V, then jump. At the apex, tap Q and Space together to turn across the wind. Hold your line to the shelf.",
 chute05:"Take off just before the missing section. Tap Q as you launch and hold your line through the full twist.",
 chute11:"This is the second break in the slide. The pilot spins the other way. A clean landing earns the second star.",
 chute10:"Look for the high path above the next break. Slow down early and steer toward the sun-coloured bridge.",
 vault06:"The ferry crosses above the starting island. Its centre is 3,980 units higher than the launch pad.",
 vault08:"One last spring from the high platform. Aim at the ring and hold your line past the rise."
};
function select(i) {
  if(i<0||i>=targets.length)return;
  stop();
  which=i;
  const [id,t,surface,role]=targets[i],g=group(i),tile=frames[t][2];
  const opening=i===0||group(i-1)!==g;
  start=opening?openings[g]:targets[i-1][1];
  end=t;
  route.value=g;
  dial.min=start;dial.max=end;
  ui("stops").replaceChildren();
  targets.forEach(([tag,arrival],j)=>{
    if(group(j)===g) {
      const b=add("stops",tag.slice(-2),()=>select(j));
      b.setAttribute("aria-pressed",i===j);b.setAttribute("aria-label",groups[g]+" landing "+tag.slice(-2));
    }
  });
  ui("prev").disabled=i===0;ui("next").disabled=i===targets.length-1;
  const type=g===2?(tile===0?"Start gate":tile===14?"Finish":tile===7?"Checkpoint":"Slalom gate"):role===1?"Through the painting":role===3?"Sun ring":role===2?"Checkpoint":g>=4?(tile%3===0?"Bell tower":"Balcony"):["Island","Moving ferry","Spring pad","Ice"][surface];
  ui("name").textContent=id.slice(-2)+"  /  "+type;
  ui("why").textContent=notes[id]||(g===2?"V tucks the wings for speed. Read the next curve and start leaning before the crystal reaches you.":role===1?"Follow the carpet, approach the frame and jump into the picture. Let go of the direction keys as you cross.":role===2?"Land on the flagged island to set the checkpoint. A fall now returns you here.":role===3?"Get your feet onto the last island to bank your crystals. The ring marks the goal.":g>=4?(opening?"Run toward the lawn. Line up under the first red platform, then jump through it.":tile%3===0?"This step rises 900 units. Keep your flap for the climb to the bell.":"Stay on the line between the three red balconies. Check the shadow as you land."):[
    "Watch the shadow and the pilot’s steering corrections as the bird descends.",
    "Aim for the moving deck. It will carry you until you jump again.",
    "Land on the sunburst to power your next jump. Select the next landing to see the boost.",
    "Ice makes it harder to stop. Release the direction key early and use the opposite key to brake."
  ][surface]);
  const ys=frames.slice(start,end+1).map(f=>f[5]),lo=Math.min(...ys),hi=Math.max(...ys);
  points=ys.map((v,j)=>[6+328*j/(end-start),75-68*(v-lo)/Math.max(1,hi-lo)]);
  ui("curve").setAttribute("d","M"+points.map(p=>p.join(",")).join(" L"));
  ui("events").replaceChildren();
  add("events","Start",()=>seek(start));
  for(let j=start+1;j<=end;j++) {
    const f=frames[j];
    if(f[1]===2 && (f[0]&16) && !(frames[j-1][0]&16)){
      add("events","Trick +"+(j-start),()=>seek(j));
    } else if(f[1]===2 && f[14]>frames[j-1][14]){
      add("events","Star +"+(j-start),()=>seek(j));
    } else if(f[1]!==2 && f[10]===16) {
      const label=f[11]===33?"Spring":f[8]?"Jump":"Flap";
      add("events",label+" +"+(j-start),()=>seek(j));
    }
  }
  add("events",g===2?"Gate":role===1?"Enter":"Land",()=>seek(end));
  seek(start);
}
ui("prev").onclick=()=>select(which-1);ui("next").onclick=()=>select(which+1);
route.onchange=()=>select(targets.findIndex((_,i)=>group(i)===+route.value));
ui("speed").onchange=()=>video.playbackRate=+ui("speed").value;
ui("toggle").onclick=video.onclick=play;
ui("back").onclick=()=>seek(pose-1);ui("forward").onclick=()=>seek(pose+1);
dial.oninput=()=>seek(+dial.value);
function init(){video.controls=false;select(1)}
if(video.readyState>=1)init();else video.addEventListener("loadedmetadata",init,{once:true});
video.onerror=()=>{ui("status").textContent="H.264 playback unavailable"};

