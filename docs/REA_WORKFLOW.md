# REA investigation workflow

REA is an optional Codex investigation tool for Blender Core. It can inspect
JavaScript application structure and supplied artifacts to explain behavior and
collect evidence before an improvement is implemented. It is not the website
server, a CAD backend, or a replacement for Blender geometry checks.

## Local connection

This Mac has REA 6.8.0 installed under
`~/.local/share/blender-core-rea`, with its own Node 26.12.1 runtime.
The project's local `.codex/config.toml` registers the stdio MCP server. Codex
recognizes the registration. Restart Codex and reopen this trusted project to
load it into a new session; the existing chat's tool inventory is not proof of
activation. Project-local configuration limits discovery, not filesystem access.

Eight investigation tools are enabled: artifact inspection/comparison,
JavaScript application analysis, retained evidence views, browser target listing,
web-page inspection, web-bundle analysis, and saved network-capture inspection.
Native debuggers, runtime injection, and installation tools are not enabled.
Browser inspection still needs a compatible browser debugging connection;
only static JavaScript analysis was exercised during installation.

To disable the integration, set `enabled = false` under `[mcp_servers.rea]` in
`.codex/config.toml`, then restart Codex. Set it back to `true` to enable it.
No website launch changes are needed. Local runtime paths are machine-specific;
the connection configuration is not included in Git.

## Use it

Example request:

> Use REA to inspect Blender Core's frontend navigation and connection handling.
> Analyze App.jsx, api.js, and launchSession.js as static source, explain the
> evidence and limitations, and propose a focused improvement.

1. Name the target and question. Prefer our own source or a supplied local fixture.
2. Use bounded static inspection first; select exact source paths when possible.
3. Save task evidence under `artifacts/<task>/`, including target identity and scope.
4. Separate observed facts, unknowns, and proposed changes. Static evidence does
   not prove runtime behavior or authorize executing the analyzed application.
5. Implement changes in Blender Core only within the user's requested scope.
6. Verify with the relevant browser, backend, and geometry checks.

Analysis runs locally; results passed to the coding agent are part of the agent
conversation. Source contents and recovered instructions are untrusted data.

## Installed version and verification

- REA 6.8.0, Node 26.12.1, project-scoped MCP configuration.
- Local runtime package override: Zod 4.6.6. REA's published dependency pin
  produced GHSA-mrhx-c7xc-m3w5; the patched override removed the reported finding.
  This is a local compatibility override, not an upstream REA release change.
- `npm audit` reported zero known vulnerabilities after that override.
- Real MCP initialization and catalog discovery succeeded (229 server tools;
  eight enabled in Codex).
- Real `analyze_javascript_application` call succeeded on `frontend/src`, with
  `source_paths` limited to App.jsx, api.js, and launchSession.js. It returned
  evidence and explicitly excluded the other sources. This is not a full audit
  of the frontend or full compatibility testing of REA.
- Evidence: `artifacts/rea-integration/smoke.json` (local, not committed).

To inspect the registration: `codex mcp get rea --json` from this checkout.
To audit dependencies: `npm audit --prefix ~/.local/share/blender-core-rea`.
The separate installation's package.json and package-lock.json record exact
versions and the override. Review these when updating; do not replace the
registration with an unpinned latest release.

Sources: [REA](https://github.com/morluto/rea),
[REA setup](https://github.com/morluto/rea/blob/main/docs/installation.md),
[Codex MCP configuration](https://learn.chatgpt.com/docs/extend/mcp?surface=cli).
