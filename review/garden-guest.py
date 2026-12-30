"""Drive each shortcut in Tailorbird with key events, observing standard telemetry."""
import sys, os, subprocess, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
out=Path(sys.argv[1]).resolve()
out.mkdir()
os.environ['OVMF']=str(root/'firmware')
os.environ['SUNSKIP_DISPLAY']='1280x800'
driver=(root/'os/tests/guest.py').read_text()
call='            bells()\n'
if driver.count(call)!=1: raise RuntimeError('Check guest harness')
procedure="""            for side,side_key,ledge in ((-1,'a',27),(1,'d',30)):
                if side==1: reset_hub()
                change(side_key,'v')
                expect('edge',lambda t:side*t['x']>=8800,6)
                change('v','w')
                expect('approach',lambda t:t['z']>=1450,4)
                change('ret')
                expect('face',lambda t:t['mask']==128)
                change()
                shot('west' if side<0 else 'east')
                time.sleep(.26)
                change('w','v')
                expect('run',lambda t:t['mask']==16388 and side*t['vx']<=-52,3)
                change('w','v','spc')
                launch_state=expect('launch',lambda t:t['floor']==-1 and t['mask']==16404,3)
                change('w','v')
                expect('released',lambda t:t['mask']==16388 and t['tick']>=launch_state['tick']+16,3)
                change('w','v','spc')
                expect('flap',lambda t:t['floor']==-1 and not t['air'],3)
                change('w','v')
                landing_state=expect('touchdown',lambda t:t['floor']>=0,4)
                change()
                if landing_state['floor']!=ledge or not (landing_state['bells'] & (1 if side<0 else 2)):
                    raise ValueError(('wrong platform',landing_state))
                shot('bell-'+str(ledge))
            print('PASS two guest lawn shortcuts')
"""
with tempfile.TemporaryDirectory() as scratch:
    work=Path(scratch)/'drive.py'
    work.write_text(driver.replace(call,procedure))
    subprocess.run([sys.executable,'-Bu',work,root/'Sunskip-64.iso',out/'guest','bells'],check=True)
