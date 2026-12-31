"""Counterexample to aggressively expiring a held W key. Maintain intent throughout the outage."""
from release_key import *
if __name__=='__main__':
    folder=Path(sys.argv[1]).resolve()
    with sync_playwright() as p:
        bs=[p.chromium.launch(executable_path=os.environ.get('CHROME'),args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']) for _ in range(2)]
        try:
            for seed in map(int,sys.argv[2:]):
                for variant in [False,True]:
                    dest=folder/('lease' if variant else 'stock')
                    print(one(bs,dest,350,seed,variant,hold=1450),flush=True)
        finally:
            for b in bs:b.close()
