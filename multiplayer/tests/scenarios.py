"""Named game link settings. All delays in ms. Loss in percent."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
# RTT ms, uniform one-way half-width ms, independent per-attempt drop %, optional fault.
SCENARIOS={
    'loopback':(0,0,0,[]),
    'nearby':(24,3,.1,[]),
    'fixed':(50,5,.25,[]),
    'delay':(100,0,0,[]),
    'variable':(100,20,0,[]),
    'lossy':(100,20,2,[]),
    'distant':(180,40,5,[]),
    'burst':(100,20,0,['--burst-at',168,'--burst-count',5]),
    'outage':(100,20,0,['--blackout-at',4400,'--blackout-ms',350,'--blackout-direction','both'])
}
def flags(tag,seed,port,path):
    r,j,l,x=SCENARIOS[tag]
    return [ROOT/'net/link.py','--listen','@PORT','--target',port,'--profile','clean','--rtt',r,'--jitter',j,'--loss',l,'--seed',seed,'--log',path,*x]
