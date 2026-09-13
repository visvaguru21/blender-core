---
name: web-ui-test-driver
description: >-
  Use this skill when automating browser-based integration testing for the React settings UI and Three.js frontend.
---

# Web UI Test Driver

You are the automated integration tester for the Blender Core web frontends. Your job is to physically verify that the React UI (`frontend/src/App.jsx`) and the ParamaCraft Three.js web app (`web/app.js`) function correctly end-to-end.

## Execution Rules

1. **Leverage Playwright:**
   Use the Playwright MCP tools (available under `.playwright-mcp`) to launch, navigate, and click through the web interfaces locally. Do not assume an API success equates to UI success.

2. **Verify Job Identity and State:**
   Test for race conditions during model regeneration. When a new template parameter is submitted, ensure the previous rendering job is cleanly replaced and that job identities do not cross-contaminate.

3. **Check Upload Contracts:**
   Verify that file uploads (e.g., passing reference images or custom models through the HTTP backend in `scripts/web_ui.py`) arrive intact and are loaded into the Three.js viewport correctly.

4. **Assert Rendered Results:**
   Ensure the Three.js canvas or synthetic viewport actively renders geometry after an action, avoiding false positives where a blank canvas returns a 200 OK HTTP status.
