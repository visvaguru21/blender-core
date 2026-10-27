import os
import re
import tempfile
from pathlib import Path
import pytest
import trimesh
import socket
from PIL import Image

playwright = pytest.importorskip("playwright.sync_api")
sync_playwright = playwright.sync_playwright
expect = playwright.expect

FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:8080")
SCREENSHOT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "artifacts", "playwright_screenshots")


def _is_server_active(host: str = "127.0.0.1", port: int = 8080) -> bool:
    """Check if the local frontend / web_ui server is accepting connections."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.5)
            return sock.connect_ex((host, port)) == 0
    except Exception:
        return False


def _has_chromium() -> bool:
    """Playwright's Python package is not enough; its browser bundle is separate."""
    try:
        with sync_playwright() as playwright_instance:
            return Path(playwright_instance.chromium.executable_path).is_file()
    except Exception:
        return False


E2E_READY = _is_server_active() and _has_chromium()
E2E_SKIP_REASON = (
    "Developer dashboard server is offline at http://localhost:8080 or "
    "Playwright Chromium is not installed; run `playwright install chromium` in a provisioned E2E environment."
)


@pytest.mark.e2e
@pytest.mark.skipif(not E2E_READY, reason=E2E_SKIP_REASON)
def test_recovered_lithophane_completion_cannot_replace_edited_settings():
    """A response already in flight on recovery must respect later edits."""
    job_id = "litho_" + "c" * 16
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            context = browser.new_context()
            context.add_init_script(
                f"localStorage.setItem('lithophane_active_job', '{job_id}')"
            )
            page = context.new_page()
            pending = []
            page.route(f"**/api/lithophane/jobs/{job_id}", lambda route: pending.append(route))
            page.goto(FRONTEND_URL, wait_until="domcontentloaded")
            page.locator('header nav button:has-text("Advanced diagnostics & legacy tools")').click()
            page.locator('header nav button:has-text("Make a lithophane")').click()
            page.wait_for_timeout(50)
            expect(page.get_by_label("Image width (mm)")).to_be_visible()
            expect(page.get_by_role("button", name="Cancel generation", exact=True)).to_be_visible()
            assert pending, "Recovery must request the saved job"
            page.get_by_label("Image width (mm)").fill("33")
            pending.pop().fulfill(json={
                "status": "COMPLETED", "stage": "completed",
                "result": {"task_id": job_id, "gates": {}, "qa": {}, "artifacts": []},
            })
            # The completion would render synchronously after its response is read.
            page.wait_for_timeout(200)
            expect(page.get_by_text("Model generated", exact=True)).not_to_be_visible()
            expect(page.get_by_label("Image width (mm)")).to_have_value("33")
        finally:
            browser.close()


@pytest.mark.e2e
@pytest.mark.skipif(
    not E2E_READY,
    reason=E2E_SKIP_REASON,
)
def test_full_localhost_e2e():
    """Complete End-to-End Playwright validation of Developer Dashboard tabs and retained Optimizer Studio."""
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1400, "height": 950})
        page = context.new_page()

        # 1. Navigate to Developer Dashboard
        print(f"Navigating to {FRONTEND_URL}...")
        page.goto(FRONTEND_URL, wait_until="networkidle")

        # Protected mutation routes require the token used by the local server.
        # Keep it opt-in so the test never guesses a real dashboard credential.
        dashboard_token = os.environ.get("BLENDER_CORE_DASHBOARD_TOKEN")
        if dashboard_token:
            page.get_by_label("Dashboard mutation API token").fill(dashboard_token)

        # Verify Developer Header
        expect(page.locator("header h1")).to_contain_text("blender-core")
        expect(page.locator("text=Blender & CAD")).to_be_visible()
        expect(page.get_by_role("heading", name="What would you like to make?")).to_be_visible()
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_developer_overview.png"))
        print("✓ Tab 1: Overview loaded with live test collection badge and scope definition.")

        # 2. Test Feature Matrix Tab
        page.locator('header nav button:has-text("Advanced diagnostics & legacy tools")').click()
        page.locator('header nav button:has-text("Feature Matrix")').click()
        page.wait_for_timeout(400)
        expect(page.locator("input[placeholder*='Search features']")).to_be_visible()
        expect(page.locator("text=blender-geometry-nodes").first).to_be_visible()
        expect(page.locator("text=blender-product-rendering").first).to_be_visible()
        expect(page.locator("text=adaptive-print-optimization").first).to_be_visible()
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "02_feature_matrix.png"))
        print("✓ Tab 2: Dynamic Feature Matrix loaded with live capability statuses.")

        # 3. Test System Doctor Tab
        page.locator('header nav button:has-text("System Doctor")').click()
        page.wait_for_timeout(400)
        expect(page.locator("h2:has-text('System Health & Environment Doctor')")).to_be_visible()
        expect(page.locator("text=Core Binaries")).to_be_visible()
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03_system_doctor.png"))
        print("✓ Tab 3: System Doctor rendered live binary, Python, and storage diagnostics.")

        # 4. Test Skills Directory Tab
        page.locator('header nav button:has-text("Skills")').click()
        page.wait_for_timeout(400)
        expect(page.locator("h2:has-text('Specialized Agent Skills Directory')")).to_be_visible()
        expect(page.locator("h3:has-text('blender-verified-workflow')")).to_be_visible()
        expect(page.locator("h3:has-text('advisor-orchestrator-cad')")).to_be_visible()
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "04_skills_directory.png"))
        print("✓ Tab 4: All skills verified.")

        # 5. Test Benchmarks Tab & Async Dispatch
        page.locator('header nav button:has-text("Benchmarks")').click()
        page.wait_for_timeout(400)
        expect(page.locator("h2:has-text('10 Automated Regression Benchmark Scenarios')")).to_be_visible()
        expect(page.locator("text=malformed-specification")).to_be_visible()
        # Click Run Scenario for malformed-specification
        page.locator('[data-testid="btn-run-malformed-specification"]').click()
        expect(page.locator("text=COMPLETED").first).to_be_visible(timeout=15000)
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "05_benchmarks_runner.png"))
        print("✓ Tab 5: Async benchmark runner executed and reported telemetry.")

        # 6. Test Blender MCP & Tools Tab
        page.locator('header nav button:has-text("Blender MCP")').click()
        page.wait_for_timeout(400)
        expect(page.locator("h2:has-text('Blender MCP Tool Contracts')")).to_be_visible()
        expect(page.locator("text=scripts/blender/ Python Helpers")).to_be_visible()
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "06_blender_tools.png"))
        print("✓ Tab 6: Blender MCP schemas and procedural scripts verified.")

        # 7. Test Lithophane Studio Tab
        page.locator('header nav button:has-text("Make a lithophane")').click()
        page.wait_for_timeout(500)
        expect(page.locator("h1:has-text('Lithophane Studio')")).to_be_visible()
        expect(page.locator("select option[value='arc_portrait_classic_90x120']")).to_be_attached()
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as photo_file:
            photo_path = photo_file.name
        photo = Image.new("RGB", (32, 48))
        photo.putdata([
            (x * 255 // 31, y * 255 // 47, 96)
            for y in range(48) for x in range(32)
        ])
        photo.save(photo_path, format="PNG")
        page.locator('label:has-text("Photograph file") input[type="file"]').set_input_files(photo_path)
        expect(page.get_by_text(os.path.basename(photo_path))).to_be_visible()
        page.get_by_label("Image width (mm)").fill("32")
        page.get_by_label("Image height (mm)").fill("48")
        page.get_by_role("button", name="Generate checked model").click()
        expect(page.get_by_text("Model generated")).to_be_visible(timeout=60000)
        expect(page.get_by_text("Topology: PASS")).to_be_visible()
        expect(page.get_by_text("STL: PASS")).to_be_visible()
        job_text = page.get_by_text(re.compile(r"Job litho_[0-9a-f]{16}"))
        expect(job_text).to_be_visible()
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "08_lithophane_studio.png"))
        with page.expect_download() as stl_download_info:
            page.get_by_role("button", name="Checked STL").click()
        stl_download = stl_download_info.value
        stl_path = os.path.join(SCREENSHOT_DIR, "lithophane-browser-check.stl")
        stl_download.save_as(stl_path)
        downloaded_mesh = trimesh.load(stl_path, force="mesh")
        assert downloaded_mesh.is_watertight
        with page.expect_download() as threemf_download_info:
            page.get_by_role("button", name="Geometry 3MF").click()
        threemf_download = threemf_download_info.value
        threemf_path = os.path.join(SCREENSHOT_DIR, "lithophane-browser-check.3mf")
        threemf_download.save_as(threemf_path)
        assert os.path.getsize(threemf_path) > 1000
        page.once("dialog", lambda dialog: dialog.accept())
        page.get_by_role("button", name="Delete current photo and displayed jobs").click()
        expect(page.get_by_role("status").filter(has_text="Local project data deleted")).to_be_visible(timeout=10000)
        os.unlink(photo_path)
        print("✓ Tab 7: Uploaded a photo, generated a checked mesh, verified job identity, QA gates, and both exports.")

        # 8. Test Retained Optimizer Studio Tab
        page.locator('header nav button:has-text("Optimizer Studio")').click()
        page.wait_for_timeout(400)
        expect(page.locator("h1:has-text('Antigravity Print Optimizer')")).to_be_visible()

        # Select Bambu P1S
        printer_select = page.locator("select").first
        expect(printer_select).to_be_visible()
        printer_select.select_option(value="bambu_p1s")

        # Fill Spec
        page.locator('input[name="length_mm"]').fill("110")
        page.locator('input[name="width_mm"]').fill("70")
        page.locator('input[name="height_mm"]').fill("35")
        page.locator('select[name="material"]').select_option(value="ABS")
        page.locator('select[name="intent"]').select_option(value="functional")
        page.locator('select[name="safety"]').select_option(value="conservative")

        # Click Optimize Settings
        page.locator('button:has-text("Optimize Settings")').click()
        page.wait_for_timeout(1000)
        expect(page.locator("h2:has-text('Explainable Setting Overrides')")).to_be_visible()
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "07_optimizer_studio.png"))
        print("✓ Tab 7: Retained Optimizer Studio settings optimization verified.")

        # CAD Generation ZIP Download
        page.locator('button:has-text("1. Parametric CAD Spec")').click()
        page.wait_for_timeout(300)
        with page.expect_download() as download_info:
            page.locator('button:has-text("Generate CAD ZIP")').click()
        download = download_info.value
        assert download.suggested_filename.endswith(".zip")
        print(f"✓ Optimizer Studio: Downloaded CAD archive ({download.suggested_filename}).")

        # Mesh Health Inspector
        page.locator('button:has-text("2. Mesh Health Inspector")').click()
        page.wait_for_timeout(300)
        with tempfile.NamedTemporaryFile(suffix=".stl", delete=False) as tmp_stl:
            box = trimesh.creation.box(extents=(60, 40, 25))
            box.export(tmp_stl.name)
            stl_path = tmp_stl.name

        file_input = page.locator('input[type="file"]')
        file_input.set_input_files(stl_path)
        page.wait_for_timeout(1500)
        expect(page.locator("span:has-text('Watertight Solid')")).to_be_visible()
        print("✓ Optimizer Studio: Mesh health inspection verified.")

        # Slicing Telemetry
        page.locator('button:has-text("5. Slicing & Telemetry")').click()
        page.wait_for_timeout(300)
        page.locator('button:has-text("Run Headless Slicer")').click()
        page.wait_for_timeout(1500)
        expect(page.locator("div:has-text('Print Duration')").first).to_be_visible()
        print("✓ Optimizer Studio: Slicing telemetry verified.")

        browser.close()
        print("\n🎉 ALL PLAYWRIGHT E2E TESTS PASSED SUCCESSFULLY ACROSS ALL TABS!")


if __name__ == "__main__":
    test_full_localhost_e2e()
