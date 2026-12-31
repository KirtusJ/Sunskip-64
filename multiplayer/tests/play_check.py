"""Test the public launcher from outside its folder in two independent Chromium processes."""
import os, signal, struct, subprocess, sys, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'game/proof'))
from world import decode

def check():
    with tempfile.TemporaryDirectory() as scratch, sync_playwright() as p:
        process = subprocess.Popen(['sh', ROOT/'Play.sh', '--no-browser', '--port', '18765'],
            cwd=scratch, stdout=subprocess.PIPE, text=True)
        browsers = []
        try:
            url = next(line.split()[1] for line in process.stdout if line.startswith('Open http://127.0.0.1:'))
            frames = [{}, {}]
            errors = []
            def setup(seat):
                browser = p.chromium.launch(executable_path=os.environ.get('CHROME'),
                    args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'])
                browsers.append(browser)
                page = browser.new_page(viewport={'width': 1000, 'height': 790})
                page.set_default_timeout(10000)
                def observe(data):
                    if isinstance(data, bytes):
                        tick = struct.unpack_from('<I', data, 36)[0]
                        frames[seat][tick] = data[:-8]
                page.on('websocket', lambda ws: ws.on('framereceived', observe))
                page.on('pageerror', lambda exc: errors.append(str(exc)))
                page.on('crash', lambda _: errors.append('browser crash'))
                page.goto(url)
                return page
            a, b = setup(0), setup(1)
            a.click('#create')
            a.wait_for_selector('#roomCode')
            code = a.inner_text('#roomCode')
            assert len(code) == 6
            b.fill('#code', code)
            b.click('#join')
            for page in (a, b):
                page.wait_for_selector('#status.live')
            for page in (a, b):
                page.keyboard.press('Space', delay=80)
                page.wait_for_timeout(1100)
            common = sorted(frames[0].keys() & frames[1].keys())
            assert not errors and len(common) > 50
            assert all(frames[0][t] == frames[1][t] for t in common)
            states = [decode(frames[0][t], t) for t in common]
            assert any(s.first.y > 0 and s.second.y == 0 for s in states)
            assert any(s.second.y > 0 and s.first.y == 0 for s in states)
            print('Both birds jumped independently.', len(common), 'common snapshots matched.')
        finally:
            for browser in reversed(browsers):
                browser.close()
            process.terminate()
            process.wait(timeout=10)
if __name__ == '__main__':
    if not __debug__:
        sys.exit('Keep assertions enabled')
    check()
