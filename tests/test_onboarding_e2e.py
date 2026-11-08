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
            evidence = tmp_path / 'onboarding-evidence'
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
                for label, value in [('Width (X, mm)', '40'), ('Depth (Y, mm)', '30'), ('Height (Z, mm)', '10')]:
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
                shape = page.get_by_label('Shape', exact=True)
                shape.select_option('cylinder')
                playwright.expect(page.get_by_label('Diameter (mm)', exact=True)).to_have_value('40')
                playwright.expect(page.get_by_label('Height (mm)', exact=True)).to_have_value('10')
                playwright.expect(page.get_by_text('The preview and download show the last generated part', exact=False)).to_be_visible()
                page.get_by_label('Diameter (mm)', exact=True).fill('24')
                page.get_by_label('Height (mm)', exact=True).fill('35')
                with page.expect_response('**/api/build123d/build', timeout=60000) as response:
                    page.get_by_role('button', name='Generate part', exact=True).click()
                cylinder = response.value.json()
                assert response.value.ok and cylinder['task_id'] != result['task_id']
                np.testing.assert_allclose(np.diff(cylinder['scene']['artifact']['bounds_mm'], axis=0)[0], [24, 24, 35], atol=.1)
                with page.expect_download() as download:
                    page.get_by_role('link', name='Download STL', exact=True).click()
                cylinder_path = tmp_path / 'cylinder.stl'
                download.value.save_as(cylinder_path)
                np.testing.assert_allclose(trimesh.load(cylinder_path).extents, [24, 24, 35], atol=.1)
                shape.select_option('sphere')
                assert page.get_by_label('Height (mm)', exact=True).count() == 0
                diameter = page.get_by_label('Diameter (mm)', exact=True)
                diameter.fill('')
                playwright.expect(page.get_by_role('button', name='Generate part', exact=True)).to_be_disabled()
                playwright.expect(page.get_by_text('Enter a number greater than 0', exact=False)).to_be_visible()
                diameter.fill('0')
                playwright.expect(page.get_by_role('button', name='Generate part', exact=True)).to_be_disabled()
                diameter.fill('-2')
                playwright.expect(page.get_by_role('button', name='Generate part', exact=True)).to_be_disabled()
                diameter.fill('1000001')
                playwright.expect(page.get_by_role('button', name='Generate part', exact=True)).to_be_disabled()
                diameter.fill('18')
                with page.expect_response('**/api/build123d/build', timeout=60000) as response:
                    page.get_by_role('button', name='Generate part', exact=True).click()
                sphere = response.value.json()
                assert response.value.ok and sphere['task_id'] != cylinder['task_id']
                with page.expect_download() as download:
                    page.get_by_role('link', name='Download STL', exact=True).click()
                sphere_path = tmp_path / 'sphere.stl'
                download.value.save_as(sphere_path)
                sphere_mesh = trimesh.load(sphere_path)
                assert sphere_mesh.is_watertight and sphere_mesh.is_winding_consistent
                assert sphere['scene']['artifact']['topology_status'] == 'PASS'
                playwright.expect(page.get_by_text('The exported mesh needs review:', exact=False)).not_to_be_visible()
                np.testing.assert_allclose(sphere_mesh.extents, [18, 18, 18], atol=.1)
                page.screenshot(path=str(evidence / 'sphere.png'), full_page=True)
                (evidence / 'shape-results.json').write_text(json.dumps({
                    'box': {'task_id': result['task_id'], 'revision': result['scene']['revision'], 'artifact': result['scene']['artifact'], 'extents_mm': mesh.extents.tolist()},
                    'cylinder': {'task_id': cylinder['task_id'], 'revision': cylinder['scene']['revision'], 'artifact': cylinder['scene']['artifact'], 'extents_mm': trimesh.load(cylinder_path).extents.tolist()},
                    'sphere': {'task_id': sphere['task_id'], 'revision': sphere['scene']['revision'], 'artifact': sphere['scene']['artifact'], 'extents_mm': sphere_mesh.extents.tolist(), 'watertight': bool(sphere_mesh.is_watertight)},
                }, indent=2))
                shape.select_option('box')
                playwright.expect(page.get_by_label('Width (X, mm)', exact=True)).to_have_value('18')
                playwright.expect(page.get_by_label('Depth (Y, mm)', exact=True)).to_have_value('30')
                playwright.expect(page.get_by_label('Height (Z, mm)', exact=True)).to_have_value('35')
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
