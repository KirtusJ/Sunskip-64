// The complete physics model runs in Humboldt. Each trajectory is a
// measured series of X, Y, Z and orbit samples, beginning on takeoff.
(()=>{
  let motion, arc, length, cursor, turn, startClock, animation;
  const get=id=>document.getElementById(id);
  const mapPoint=(r,i)=>[112+r[i*4]*.04,298-r[i*4+2]*.04];
  function line(r,count){
    return "M"+Array.from({length:count},(_,i)=>mapPoint(r,i).map(x=>x.toFixed(2)).join(",")).join("L");
  }
  function step(i){
    cursor=Math.max(0,Math.min(length-1,Math.round(i)));
    get("moment").value=cursor;
    get("soFar").setAttribute("d",line(arc,cursor+1));
    const angle=arc[cursor*4+3]*360/1024;
    get("heading").setAttribute("transform","translate("+mapPoint(arc,cursor)+") rotate("+angle+")");
    get("windtime").textContent="Tick "+cursor+" / "+(length-1)+" · "+angle.toFixed(1)+"°";
  }
  function pause(){
    cancelAnimationFrame(animation);
    motion=false;
    get("fly").textContent="▶ Replay jump";
  }
  function refresh(){
    pause();
    const run=+get("approach").value, flap=+get("second").value;
    turn=get("turn").selectedIndex;
    const base=((run-6)*19+flap-18)*7;
    const [ok,n,samples]=tracks[base+turn];
    arc=samples;
    length=arc.length/4;
    get("moment").max=length-1;
    get("runLabel").textContent=run+" ticks";
    get("flapLabel").textContent=flap+" ticks";
    get("result").textContent=ok?"Landed":"Missed";
    get("result").style.color=ok?"var(--aqua)":"#ff9788";
    get("wins").textContent=n+" / 9";
    get("bars").replaceChildren(...Array.from({length:9},(_,i)=>{
      const el=document.createElement("i");
      if(i<n) el.className="lit";
      return el;
    }));
    const ref=tracks[base][2];
    get("straight").setAttribute("d",line(ref,ref.length/4));
    get("fullArc").setAttribute("d",line(arc,length));
    const [x,y]=mapPoint(arc,flap);
    get("wing").setAttribute("cx",x);
    get("wing").setAttribute("cy",y);
    get("summary").textContent=turn===0?"The wind pushes you east. Compare this with a tap of Q at the flap.":turn>=4?"Hold the turn longer and the bird can miss to the west. Try changing the run-up by one tick.":"The tap turns the camera 45°. Holding W now carries the bird north toward the ice.";
    step(length-1);
  }
  function advance(now){
    step((now-startClock)*.03);
    if(cursor===length-1) pause();
    else animation=requestAnimationFrame(advance);
  }
  get("moment").oninput=e=>{pause();step(+e.target.value)};
  get("fly").onclick=()=>{
    if(motion){pause();return}
    if(cursor===length-1) step(0);
    motion=true;
    get("fly").textContent="Ⅱ Pause";
    startClock=performance.now()-cursor/.03;
    animation=requestAnimationFrame(advance);
  };
  get("jumpDemo").onclick=()=>{
    pause();select(targets.findIndex(t=>t[0]==="rime11"));
    document.querySelector("h1").scrollIntoView({block:"start"});
  };
  get("windReset").onclick=()=>{
    get("approach").value=10;get("second").value=27;get("turn").selectedIndex=2;
    refresh();
  };
  ["approach","second","turn"].forEach(id=>get(id).oninput=refresh);
  refresh();
})();
