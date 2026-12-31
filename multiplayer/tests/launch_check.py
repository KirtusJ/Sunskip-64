"""Smoke-test both actual launcher options with two browser contexts and stock WebGL."""
import subprocess,sys,tempfile,os,signal,struct,json
from pathlib import Path
from playwright.sync_api import sync_playwright
from scenarios import ROOT
from analyze_runs import analyze,expected
def check(browser,enabled):
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)/'saved test'
        args=[sys.executable,ROOT/'lab.py','--no-browser']
        if enabled:args+=['--record',dest]
        with subprocess.Popen(args,stdout=subprocess.PIPE,text=True) as lab:
            try:
                urls=[lab.stdout.readline().split()[1] for _ in range(2)]
                assert len(set(urls))==2
                a,b=[browser.new_page() for _ in range(2)]
                received=[{},{}]
                for i,page in enumerate([a,b]):
                    def incoming(packet,i=i):
                        if isinstance(packet,bytes):received[i][struct.unpack_from('<I',packet,36)[0]]=packet[:-8]
                    page.on('websocket',lambda ws,callback=incoming:ws.on('framereceived',callback))
                    page.set_default_timeout(8000)
                a.goto(urls[0]);a.click('#create');a.wait_for_selector('#roomCode')
                code=a.inner_text('#roomCode')
                b.goto(urls[1]);b.fill('#code',code);b.click('#join')
                for p in [a,b]:p.wait_for_selector('#status.live')
                b.keyboard.press('Space',delay=80);b.wait_for_timeout(1000)
                a.keyboard.press('Space',delay=80);a.wait_for_timeout(1100)
                common=sorted(received[0].keys()&received[1].keys())
                assert len(common)>40 and all(received[0][i]==received[1][i] for i in common)
                a.close();b.close()
            finally:
                lab.terminate();lab.wait(timeout=10)
        assert lab.returncode==0
        row=dict(recorded=enabled,common=len(common))
        if enabled:
            assert all(analyze(dest/(n+'.jsonl'))['flows']==1 for n in ('Gold','Teal'))
            import gzip
            path=dest/'saved.gz'
            path.write_bytes(gzip.compress(next((dest/'rooms').glob('*.jsonl')).read_bytes()))
            states=expected(path)
            assert all(states[t].packet==received[0][t] for t in common)
            assert any(x.first.y>0 for x in states) and any(x.second.y>0 for x in states)
            row['states']=len(states)
        return row
if __name__=='__main__':
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path=os.environ.get('CHROME'),args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
        print(json.dumps([check(b,e) for e in [False,True]],indent=2))
        b.close()
