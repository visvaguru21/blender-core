# Repository Steward

Repository Steward is an on-demand audit and bounded maintenance procedure. It starts read-only. Installing it does not approve cleanup: the [repository policy](../.agents/skills/repo-maintain/references/policy.md) is a draft, and writes require explicit policy and exact-plan approval.

The reusable entry point is [the repo-maintain skill](../.agents/skills/repo-maintain/SKILL.md). An agent with supported collaboration tools can delegate the audit to a Repository Steward subagent after coordinating active paths. Otherwise the same procedure runs in the main agent. This repository does not register a native `/repo-maintain` slash command; hosts may interpret that phrase conversationally. Skill discovery may require reloading the host. The Python CLI works independently of skill discovery.

## Commands

For use in any agentic IDE, start with the [portable invocation prompt](REPOSITORY_STEWARD_PROMPT.md).
It asks the agent to read the procedure as ordinary Markdown and use the CLI;
native skill discovery, slash commands, plugins, and subagents are optional.
An IDE without terminal access can review a report you generate yourself.

From the repository root, inspect the current interface:

```sh
python3 scripts/repo_maintain.py --help
python3 scripts/repo_maintain.py
python3 scripts/repo_maintain.py audit
```

Bare invocation and `audit` write JSON to stdout. They do not execute cleanup scripts or run builds, create repository reports, or change Git state. A redirected output file is a shell write: keep reports outside the checkout in an agreed private location. Audit coverage can be bounded; excluded or truncated areas are not proven clean.

The mutation lifecycle uses concrete files rather than an implicit chat-only identifier:

```text
python3 scripts/repo_maintain.py plan --actions /external/actions.json
python3 scripts/repo_maintain.py apply /external/plan.json --approval /external/approval.json --store /external/steward-runs
python3 scripts/repo_maintain.py verify /external/steward-runs/RUN_ID
python3 scripts/repo_maintain.py undo /external/steward-runs/RUN_ID --approval /external/undo-approval.json
```

`/external/…` denotes user-selected paths, not a directory installed by this feature. Read each command's `--help` and the script's current JSON contract before preparing input. Save plan stdout externally; do not redirect into an existing valuable file. Review the plan before authoring approval from actual user consent. An approval file is a local workflow record, not cryptographic identity or proof that another process has stopped writing.

The engine supports edits to existing tracked `.md`, `.rst`, and `.txt` documentation in `docs/` or at the root, individually approved ignored untracked reproducible artifact files, and up to 21 ignored model folders moving from the root into `projects/<same-name>/`. Root `.rst`/`.txt` files must have recognized documentation names such as README or CONTRIBUTING; dependency/build manifests are excluded. Move plans inventory every tree entry, require same-device renames, preserve old paths with exact ignored symlinks, and record interruption progress for scoped undo. A move still requires a clean Git state, complete path/reference review, user confirmation that projects are idle, and a private recovery store. Symlinks maintain common old paths but cannot protect consumers that refuse symlinks; validation limits must be reported. Plans not moving directories contain one action. Empty plans and `leave unchanged` actions are report-only. Each edited file and replacement is limited to 8 MiB to bound recovery storage. Duplicate analysis separately considers eligible tracked files up to 1 MiB, excludes sensitive-looking paths and generated directories, and never reads untracked content for duplicates. It is neither a complete duplicate scan nor a secret detector. Arbitrary source/directory moves, tracked deletion, directory deletion, and history reduction remain unsupported. The engine does not execute commands embedded in a plan.

The CLI requires Python 3.11+ and Git. Read-only audit/plan commands do not require Unix `fcntl`; apply and recovery operations require supported Unix locking and filesystem semantics and refuse unsupported platforms. The implementation is tested on this macOS environment; native Windows execution and individual IDE integrations are not tested. All steward writers for a workspace must use the same agreed recovery store; its advisory lock cannot exclude editors or processes using another store. Filesystem access-time changes caused by reads depend on the operating system.

Use a clean isolated linked worktree for documentation edits. Creating that worktree/branch is an explicit separate Git action; the steward does not automatically stash work or delete worktrees. Clean original-workspace artifact cleanup requires separate approval and confirmation of exclusive access. No write should proceed while another agent, editor, build, watcher, server, or Blender process may be using its paths. Dirty state is an audit finding, never a problem the steward should “fix.”

## JSON contracts and reviewed execution

The following are illustrative inputs, not approval to run maintenance. Replace every example path, evidence statement, and check name with verified task-specific values. The policy is still awaiting approval. Do not fabricate consent, baseline passes, process ownership, or validation results to satisfy the schema.

`actions.json` is a JSON list. An edit supplies the **entire** reviewed UTF-8 replacement, not a patch. This short example is suitable only for a deliberately tiny fixture, not replacement of an existing substantive guide:

```json
[
  {
    "operation": "edit",
    "source": "docs/maintenance-fixture.md",
    "content": "# Maintenance fixture\n\nReviewed corrected wording.\n",
    "reason": "Correct the reviewed documentation wording",
    "evidence": ["Owner reviewed the exact replacement against current document"],
    "references": ["Known incoming links and anchors checked; no path changes"],
    "validation": ["documentation-links", "approved-scope"],
    "recovery": "Restore external run backup using conflict-checked undo"
  }
]
```

An artifact action uses a different plan and approval. The path must exist, be ignored and untracked, and have confirmed reproducibility. Ignoring alone is insufficient. This example's regeneration claim must be checked in the actual environment before use:

```json
[
  {
    "operation": "delete",
    "source": "frontend/dist/index.html",
    "reason": "Remove this individually approved reproducible build output",
    "evidence": ["Current Vite build configuration emits this path; source inputs preserved"],
    "references": ["Owner confirms no running preview/server consumes this file"],
    "validation": ["regeneration-inputs", "approved-scope"],
    "recovery": "Restore exact file from retained external run backup",
    "disposable_artifact": true,
    "regeneration": "Reviewed frontend/package.json build script; npm run build in frontend regenerates output using the installed toolchain"
  }
]
```

Planning generates the action `id`, `fingerprint`, `category`, `risk`, approval status, space estimates, `plan_id`, exact root/Git state, protected paths, and `policy_sha256`. Do not hand-edit the generated plan. Changing proposed content requires a new plan. Global options precede the subcommand:

```sh
python3 scripts/repo_maintain.py --root /absolute/clean-linked-worktree --protect src plan --actions /external/actions.json > /external/plan.json
```

Run each named baseline check independently and review the exact plan and policy. Only after the user authorizes that policy, plan, and recovery location may an approval record be completed. An `approval.json` has this shape; placeholder digests/IDs deliberately cannot authorize an actual plan:

```json
{
  "operation": "apply",
  "policy_approved": true,
  "policy_sha256": "COPY_EXACT_PLAN_POLICY_DIGEST_AFTER_APPROVAL",
  "plan_id": "COPY_EXACT_APPROVED_PLAN_ID",
  "action_ids": ["COPY_EXACT_APPROVED_ACTION_ID"],
  "exclusive_access": true,
  "coordinator": "Identified primary agent or owner who confirmed exclusive access",
  "active_paths": [],
  "recovery_acknowledged": true,
  "store": "/absolute/private/external/steward-runs",
  "baseline": {
    "documentation-links": "pass",
    "approved-scope": "pass"
  }
}
```

The `baseline` map must contain `pass` for every required action check; failed or unavailable baseline checks block this initial engine. Preserve the actual command/method and result evidence in the accompanying report. Artifact deletion additionally requires `"artifact_not_in_use": true` after process ownership is confirmed. Its baseline keys must match its own action's validation list. `active_paths: []` asserts exclusive access in the approved workspace; it does not authorize overriding active work elsewhere. `store` must exactly equal the resolved CLI `--store` path, be outside all Git repositories, avoid symlink traversal, and have private mode `700` if it already exists.

Apply only once, capture its returned run directory, inspect the resulting scoped diff, and perform the named checks:

```sh
python3 scripts/repo_maintain.py apply /external/plan.json --approval /external/approval.json --store /absolute/private/external/steward-runs
python3 scripts/repo_maintain.py verify /absolute/private/external/steward-runs/RUN_ID
```

Apply stops at `applied-awaiting-validation`; it is not a success claim for semantic checks. Resolve an outstanding run before applying further maintenance. The no-argument verification above inspects consistency without recording new external-check attestations. After actually running the checks, supply `validation.json`, whose exact shape is a flat check-name-to-status map:

```json
{
  "documentation-links": "pass",
  "approved-scope": "not-run"
}
```

Allowed check results are `pass`, `fail`, and `not-run`. Use a companion human report for each method, evidence, and reason, especially failures and checks not run; the flat map has no reason field. The example above intentionally leaves verification incomplete. Do not change it to `pass` without evidence. `verify --validation` records these attestations in the external manifest; it does not run the checks:

```sh
python3 scripts/repo_maintain.py verify /absolute/private/external/steward-runs/RUN_ID --validation /external/validation.json
```

For an explicitly approved undo, create a separate approval object with the same policy digest, plan ID, exact action IDs, coordination, and recovery acknowledgment, set `operation` to `undo`, and add `run_id` equal to the actual run directory name. Reconfirm exclusive access rather than blindly copying an old assertion. Then run:

```sh
python3 scripts/repo_maintain.py undo /absolute/private/external/steward-runs/RUN_ID --approval /external/undo-approval.json
```

Undo refuses subsequent edits and recreated deletion targets. A conflict or ambiguous interrupted write needs reviewed manual recovery; rerunning with fabricated approval does not resolve it.

## Existing repository map

These are observed conventions at implementation time, not a reorganization proposal. Rediscover them on each checkout; `docs/SCOPE.md` and current source/tests determine supported behavior when older descriptions conflict.

| Path | Existing role |
| --- | --- |
| `src/blender_core/` | Python package, Blender integration, runtime, and retained adapters |
| `frontend/` | Separate React/Vite dashboard package and its lockfile |
| `scripts/` | Standalone helpers and developer entry points |
| `tests/`, `tools/model_qa/` | Core tests and separately owned model QA tooling |
| `docs/`, root Markdown | Guides, current scope, and historical documentation |
| `.agents/`, `.github/` | Agent instructions/skills and CI |
| `assets/`, `examples/` | Reusable assets and examples |
| `optimizer/`, other retained modules | Historical/experimental code; not implicitly disposable |
| `artifacts/`, project slug directories | Task evidence and valuable local model work; protected by default |

The checkout combines Python and frontend packages; that fact alone does not establish a formal monorepo policy. Discover nested repositories, submodules, worktree metadata, and symlinks before traversing. `.gitignore` uses an allowlist and ignores much intentional local model work. Never equate ignored content with cache or trash. Root documentation, automation configuration, and framework entry points stay in place unless their exact move is separately approved.

## Validation choices

`pyproject.toml` declares Python 3.11+, setuptools packaging, pytest configuration, and optional development/dashboard/MCP dependencies. `.github/workflows/ci.yml` names supported-path pytest tests, model QA unittest discovery, skill checks, wheel smoke tests, frontend build, and Blender smoke checks. `frontend/package.json` exposes `dev`, `build`, and `preview`; it does not establish a lint command. Inspect current configuration before choosing checks.

Read-only auditing does not run these commands. Pytest may create caches; package builds generate outputs; Vite builds create `dist`; dependency installation modifies environments and may require a network; Blender smoke requires a suitable binary and can produce artifacts. Credentials, services, missing tools, and expensive checks must be reported as constraints. Do not install dependencies or regenerate lockfiles to make a cleanup report look complete. For a documentation-only batch, verify changed links/references and a bounded diff; use additional checks when their relevance warrants them. Record preexisting failures from a baseline where feasible.

`verify` establishes the run's filesystem consistency; the report must distinguish that from manually reviewed links, tests, builds, deployment conventions, or application semantics. A passed fingerprint check does not imply that every relevant test ran.

## Report contract

Each invocation returns these sections, in JSON and/or a concise human summary:

| Section | Required content |
| --- | --- |
| Summary | Audited/planned/applied/partially applied, inspected and excluded scope |
| Findings | Observed facts, hypotheses, unresolved questions, deliberately untouched files |
| Changes | Exact approved action IDs and paths, skipped actions/reasons, unexpected conditions |
| Storage | Logical/allocated measurements, gross removal, retained backups, net reclaimed or unknown, remaining large areas, Git separately |
| Validation | Passed, failed, not run with reasons; baseline versus new failures |
| Recovery | Run ID, approved plan, recovery location/method, limitations and conflicts |
| Decisions needed | Only unresolved decisions requiring user judgment |

An action record includes ID, source, destination when relevant, operation, reason, evidence, risk, references/dependencies, expected disk effect, required validation, recovery, and approval status. A finding such as “identical bytes” is factual; “one copy may be obsolete” is a hypothesis. Missing text references do not prove unusedness because dynamic loading, external consumers, or operational procedures may be invisible.

Audit output omits file contents. Exact edit plans and run manifests necessarily contain the reviewed replacement documentation, and recovery backups contain original bytes; inspect those documents for secrets before planning and keep their records private. Do not publish raw path inventories, plans, backups, or diffs without checking sensitivity. Operational storage is external and private. The proposed age review threshold is 30 days; the engine refuses a new run once the selected store contains 20 run directories. Neither threshold authorizes automatic deletion. Review and explicitly approve archival or removal without losing needed recovery records.

## Recovery and storage limits

Each applied run keeps a manifest and scoped recovery data, including pre-change fingerprints, permissions, operations, validation, and partial failures. Preserve the external run directory until recovery is no longer needed. Undo checks for subsequent edits and destination conflicts and refuses to overwrite them blindly. It restores only selected run paths; it never performs repository-wide reset. If a run is interrupted, inspect its manifest and actual files before deciding whether to verify or undo; do not rerun blindly.

A separate worktree contains tracked content, not a backup of the original checkout's ignored files, local databases, or untracked work. Artifact backup can preserve nearly all bytes deleted from the working tree. Report that retained space honestly: logical removal is not net disk reclamation, same-disk quarantine merely relocates data, ignore rules do not untrack files, and untracking does not shrink Git history.

Structural moves and automatic recurring workflow checks are deferred. Enable moves only after reference analysis and relevant validation are reliable; add report-only recurring checks only after the policy has proven useful. Actual cleanup stays command-driven.
