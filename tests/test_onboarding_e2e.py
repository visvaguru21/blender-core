"""Real launcher → connected home → measured example → downloaded STL."""
import json
from pathlib import Path
import re
import signal
import shutil
import socket
import subprocess
import sys
import time

import numpy as np
import pytest
import trimesh

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.e2e
def test_first_part_from_launcher(tmp_path):
    playwright = pytest.importorskip('playwright.sync_api')
    from scripts.launch import environment_python
    if not environment_python(ROOT).is_file() or not (ROOT / 'frontend/node_modules/vite').is_dir():
        pytest.skip('Onboarding requires the launcher environment; run scripts/launch.py --setup first')
    if not shutil.which('node') or not shutil.which('npm'):
        pytest.skip('Onboarding requires Node.js and npm')
    with playwright.sync_playwright() as p:
        if not Path(p.chromium.executable_path).is_file():
            pytest.skip('Install Playwright Chromium to run the onboarding journey')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    output = tmp_path / 'launcher.log'
    with output.open('w') as stream:
        process = subprocess.Popen(
            [sys.executable, 'scripts/launch.py', '--no-browser', '--port', str(port)],
            cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + 90
            url = None
            while time.monotonic() < deadline:
                match = re.search(r'http://127\.0\.0\.1:\d+/#access_token=\S+', output.read_text())
                if match:
                    url = match.group()
                    break
                assert process.poll() is None, output.read_text()
                time.sleep(.2)
            assert url, 'Launcher did not produce a connection link'
            evidence = ROOT / 'artifacts' / 'onboarding-review'
            evidence.mkdir(parents=True, exist_ok=True)
            with playwright.sync_playwright() as p:
                browser = p.chromium.launch()
                page = browser.new_page(viewport={'width': 1280, 'height': 960})
                errors = []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(url)
                playwright.expect(page.get_by_text('Connected to the local app', exact=True)).to_be_visible()
                assert '#' not in page.url
                assert page.evaluate("Boolean(localStorage.getItem('blender_core_token'))")
                playwright.expect(page.get_by_role('heading', name='What would you like to make?')).to_be_visible()
                assert page.get_by_role('button', name='System Doctor', exact=True).count() == 0
                page.screenshot(path=str(evidence / 'home.png'), full_page=True)
                page.set_viewport_size({'width': 390, 'height': 844})
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                page.screenshot(path=str(evidence / 'home-mobile.png'), full_page=True)
                page.set_viewport_size({'width': 1280, 'height': 960})
                page.get_by_role('button', name='Try the beginner example').click()
                for label, value in [('X / diameter (mm)', '40'), ('Y / diameter (mm)', '30'), ('Z / height (mm)', '10')]:
                    playwright.expect(page.get_by_label(label, exact=True)).to_have_value(value)
                with page.expect_response('**/api/build123d/build', timeout=60000) as response:
                    page.get_by_role('button', name='Generate part', exact=True).click()
                result = response.value.json()
                assert response.value.ok and result['task_id'] and result['scene']['revision']
                playwright.expect(page.get_by_text('Your part is ready.', exact=False)).to_be_visible()
                with page.expect_download() as download:
                    page.get_by_role('link', name='Download STL', exact=True).click()
                target = tmp_path / 'first-part.stl'
                download.value.save_as(target)
                mesh = trimesh.load(target)
                assert mesh.is_watertight
                np.testing.assert_allclose(mesh.extents, [40, 30, 10], atol=1e-5)
                page.screenshot(path=str(evidence / 'first-part.png'), full_page=True)
                (evidence / 'result.json').write_text(json.dumps({
                    'task_id': result['task_id'], 'revision': result['scene']['revision'],
                    'artifact': result['scene']['artifact'], 'extents_mm': mesh.extents.tolist(),
                    'watertight': bool(mesh.is_watertight), 'browser_errors': errors,
                }, indent=2))
                page.route('**/api/session', lambda route: route.fulfill(json={}))
                page.reload()
                playwright.expect(page.get_by_text('Open the connection link printed by the launcher, or enter its connection key below.', exact=True)).to_be_visible()
                page.unroute('**/api/session')
                page.reload()
                playwright.expect(page.get_by_text('Connected to the local app', exact=True)).to_be_visible()
                assert not errors
                browser.close()
        finally:
            if process.poll() is None:
                process.send_signal(signal.SIGINT)
                process.wait(timeout=15)
