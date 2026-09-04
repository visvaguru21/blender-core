import os
import tempfile
import pytest
import trimesh
from playwright.sync_api import sync_playwright, expect


import socket

FRONTEND_URL = "http://localhost:5173"
SCREENSHOT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "artifacts", "playwright_screenshots")


def _is_server_active(host: str = "127.0.0.1", port: int = 5173) -> bool:
    """Check if the local frontend development server is accepting connections."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.5)
            return sock.connect_ex((host, port)) == 0
    except Exception:
        return False


@pytest.mark.e2e
@pytest.mark.skipif(
    not _is_server_active(),
    reason="Frontend development server is offline at http://localhost:5173"
)
def test_full_localhost_e2e():
    """Complete End-to-End Playwright validation across all 6 tabs of the localhost web application."""
    os.makedirs(SCREENSHOT_DIR, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()

        # 1. Navigate to Frontend
        print(f"Navigating to {FRONTEND_URL}...")
        page.goto(FRONTEND_URL, wait_until="networkidle")

        # Verify page header
        expect(page.locator("h1")).to_contain_text("Antigravity Print Optimizer")

        # Verify printer dropdown options dynamically fetched from backend
        printer_select = page.locator("header select")
        expect(printer_select).to_be_visible()
        options_count = printer_select.locator("option").count()
        assert options_count >= 2, f"Expected at least 2 printer options, got {options_count}"
        
        # Select Bambu P1S
        printer_select.select_option(value="bambu_p1s")
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_tab_spec.png"))
        print("✓ Tab 1 loaded & dynamic printer profiles populated.")

        # 2. Modify Spec & Optimize Settings
        page.locator('input[name="length_mm"]').fill("110")
        page.locator('input[name="width_mm"]').fill("70")
        page.locator('input[name="height_mm"]').fill("35")
        page.locator('select[name="material"]').select_option(value="ABS")
        page.locator('select[name="intent"]').select_option(value="functional")
        page.locator('select[name="safety"]').select_option(value="conservative")

        # Click Optimize Settings
        page.locator('button:has-text("Optimize Settings")').click()
        page.wait_for_timeout(1000)

        # Tab 4 should become active with explainability table
        expect(page.locator("h2:has-text('Explainable Setting Overrides')")).to_be_visible()
        expect(page.locator("table").first).to_be_visible()
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "02_tab_slicer_overrides.png"))
        print("✓ Tab 4: Slicer overrides and maker rationale rendered.")

        # 3. Test CAD Generation ZIP Download
        page.locator('button:has-text("1. Parametric CAD Spec")').click()
        page.wait_for_timeout(300)
        with page.expect_download() as download_info:
            page.locator('button:has-text("Generate CAD ZIP")').click()
        download = download_info.value
        assert download.suggested_filename.endswith(".zip")
        print(f"✓ Tab 1: Downloaded CAD archive ({download.suggested_filename}).")

        # 4. Test Mesh Health Inspector Tab
        page.locator('button:has-text("2. Mesh Health Inspector")').click()
        page.wait_for_timeout(300)

        # Create temporary synthetic STL
        with tempfile.NamedTemporaryFile(suffix=".stl", delete=False) as tmp_stl:
            box = trimesh.creation.box(extents=(60, 40, 25))
            box.export(tmp_stl.name)
            stl_path = tmp_stl.name

        # Upload STL
        file_input = page.locator('input[type="file"]')
        file_input.set_input_files(stl_path)
        page.wait_for_timeout(1500)

        # Verify watertight and build volume badges
        expect(page.locator("span:has-text('Watertight Solid')")).to_be_visible()
        expect(page.locator("span:has-text('Fits Build Plate')")).to_be_visible()
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "03_tab_mesh_health.png"))
        print("✓ Tab 2: Mesh health, topology, and watertight validation verified.")

        # 5. Test 3D Orientation Advisor Tab
        page.locator('button:has-text("3. 3D Orientation Advisor")').click()
        page.wait_for_timeout(600)
        expect(page.locator("canvas")).to_be_visible()
        expect(page.locator("h2:has-text('3D Interactive Orientation Viewport')")).to_be_visible()
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "04_tab_orientation.png"))
        print("✓ Tab 3: 3D interactive orientation viewport and support reduction verified.")

        # 6. Test Automated Slicing & Telemetry Tab
        page.locator('button:has-text("5. Slicing & Telemetry")').click()
        page.wait_for_timeout(300)
        page.locator('button:has-text("Run Headless Slicer")').click()
        page.wait_for_timeout(1500)

        # Verify telemetry metrics
        expect(page.locator("div:has-text('Print Duration')").first).to_be_visible()
        expect(page.locator("div:has-text('Filament Mass')").first).to_be_visible()
        expect(page.locator("h2:has-text('Feature Time Breakdown')")).to_be_visible()
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "05_tab_slicing_telemetry.png"))
        print("✓ Tab 5: Automated slicing telemetry and kinematic metrics verified.")

        # 7. Test Print Feedback Loop Tab
        page.locator('button:has-text("6. Print Feedback Loop")').click()
        page.wait_for_timeout(300)
        
        # Select failure mode in Tab 6 form
        page.locator('form select').select_option(value="warping_lifting")
        page.locator('form textarea').fill("Playwright E2E: Left corner lifted after 25 min.")
        page.locator('button:has-text("Record Print Feedback")').click()
        page.wait_for_timeout(800)

        # Verify feedback entry in history
        expect(page.locator("div:has-text('warping_lifting')").first).to_be_visible()
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "06_tab_feedback_history.png"))
        print("✓ Tab 6: Print feedback recorded and adaptive history verified.")


        browser.close()
        print("\n🎉 ALL PLAYWRIGHT E2E TESTS PASSED SUCCESSFULLY!")


if __name__ == "__main__":
    test_full_localhost_e2e()
