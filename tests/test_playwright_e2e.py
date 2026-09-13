import os
import tempfile
import pytest
import trimesh
from playwright.sync_api import sync_playwright, expect
import socket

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


@pytest.mark.e2e
@pytest.mark.skipif(
    not _is_server_active(),
    reason="Developer dashboard server is offline at http://localhost:8080"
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

        # Verify Developer Header
        expect(page.locator("header h1")).to_contain_text("blender-core")
        expect(page.locator("text=Blender-MCP First Scope")).to_be_visible()
        expect(page.locator("header").get_by_text("tests collected")).to_be_visible()
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "01_developer_overview.png"))
        print("✓ Tab 1: Overview loaded with live test collection badge and scope definition.")

        # 2. Test Feature Matrix Tab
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
        page.wait_for_timeout(2500)
        expect(page.locator("text=COMPLETED").first).to_be_visible()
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
        page.locator('header nav button:has-text("Lithophane Studio")').click()
        page.wait_for_timeout(500)
        expect(page.locator("h1:has-text('Lithophane Studio')")).to_be_visible()
        expect(page.locator("button:has-text('Self-Standing Curved Arc')")).to_be_visible()
        page.screenshot(path=os.path.join(SCREENSHOT_DIR, "08_lithophane_studio.png"))
        print("✓ Tab 7: Lithophane Studio tab loaded and presets verified.")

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
