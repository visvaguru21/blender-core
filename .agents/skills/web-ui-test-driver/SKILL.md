---
name: web-ui-test-driver
description: >-
  Use for browser-level React/Three.js workflows, uploads, stale regeneration jobs,
  settings persistence, and blank previews. Verify visible state and backend job
  identity; an HTTP success or canvas element alone is not a passing UI test.
---

# Web UI Test Driver

Follow repository-root `AGENTS.md`. Inspect actual frontend/backend contracts before selecting actions or assertions.

## Discover and Scope

Review relevant files such as `frontend/src/App.jsx`, `web/app.js`, and `scripts/web_ui.py`.

Discover installed browser automation and actual schemas. `.playwright-mcp` is a candidate integration, not proof that tools exist. Use an existing approved test runner if available; otherwise provide a reproducible manual test and mark automated execution `BLOCKED`.

Verify the intended local application and safe test data before navigation. Start services only when requested or already authorized; inspect their side effects and bind addresses.

## Test Real User Flows

1. Define initial state, user actions, expected visible result, backend identity, and cleanup.
2. Prefer stable existing accessible selectors or verified test IDs; do not invent selectors.
3. Wait for meaningful readiness or job completion with timeouts, not arbitrary long sleeps.
4. Verify parameter edits update actual geometry and that displayed controls match the active model.
5. Exercise rapid changes with out-of-order completion: an older job must not overwrite the latest accepted result.
6. Verify supported upload content survives transfer, is assigned to the right job, and produces the intended viewport object. Test invalid/unsupported uploads with safe fixtures.
7. Assert rendered content using appropriate scene/object evidence and inspected screenshots; canvas existence or a nonblank background is insufficient.
8. Inspect console/network failures and UI error/retry states. Do not treat a 200 response as proof of correct geometry.
9. Check state recovery after reload/navigation only when persistence is part of the contract.
10. Clean up only task-owned data/processes and preserve user sessions/settings.

## Output

Return a test-case table containing fixture, actions, expected result, observed UI/backend evidence, job identity, status, and screenshots/logs where available.

Separate UI success, geometry correctness, slicing, and physical qualification. Report race conditions with reproducible action/order evidence, not an unsupported root cause.

### Examples

- Input: “Changing sliders quickly sometimes shows the old model.”
  Output: Out-of-order job test proving whether stale completion overwrites the latest request.
- Input: “Uploads return 200, but the viewport is empty.”
  Output: Trace upload integrity and job identity to actual rendered geometry; fail the UI check despite HTTP success.
