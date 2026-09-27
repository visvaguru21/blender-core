# Repository Steward policy — proposed, not approved

Policy version: 1. Approval of this document is separate from approval of a plan. No maintenance write is enabled by installing the skill or by a generic “tidy up” request. Each application needs approval bound to the current policy hash, exact plan, action IDs, repository scope, and coordination assertions. A changed policy or affected input requires renewed review.

## Scope and existing conventions

The boundary is the discovered `blender-core` Git working tree, not its parent directory. Do not modify Git internals, nested repositories, submodules, other worktrees, symlink targets, or external directories through repository paths. External report/recovery storage is separately agreed and scoped.

The checkout contains Python packaging in `pyproject.toml`, a React/Vite frontend under `frontend/`, CI under `.github/`, and repository skills under `.agents/`. Root documentation and automation files can have intentional placement. Preserve the existing directory conventions summarized in `docs/REPOSITORY_STEWARD.md`; reconfirm against the current checkout.

The whitelist-style `.gitignore` ignores many project directories, Blender scenes, exports, renders, and local work. **Ignored status is not evidence of disposability.** Protect user models, photos, source images, `.blend` files, task manifests, databases, uploads, persistent runtime state, `.env`/credentials, and all active development paths by default. Historical/retired product scope is not deletion authorization.

## Risk and authority

| Risk | Examples | Initial authority |
| --- | --- | --- |
| Low | Read-only inventories, classification, proposed plans | Allowed on demand; no repository writes |
| Moderate | Documentation edits, narrow ignore adjustments, approved reproducible artifacts | Exact approval and recovery required; engine supports only tracked documentation edits and exact ignored untracked file deletion |
| High | Source or directory moves, tracked deletion, any untracked deletion, build/CI/package paths, local data | Never implicitly authorized; untracked artifact deletion and directory moves require exact plan approval and recovery; engine supports only the narrow local project move described below |

Do not refactor application logic, develop features, upgrade dependencies, regenerate lockfiles, migrate frameworks, broadly format files, change public APIs, rewrite Git history, delete branches/stashes/worktrees, or impose a new architecture. An audit may suggest a narrow ignore improvement; adding a pattern requires a future separately reviewed capability.

## Action contract

Every action has a unique identifier; exact source path and destination if applicable; operation (`move`, `edit`, `delete`, or `leave unchanged`); category; reason; observed supporting evidence; risk; known references/dependencies and uncertainty; expected byte effect; required validation; recovery method; and approval status. The executable schema and accepted operation subset are defined by the CLI. Do not disguise unsupported moves or deletes as documentation edits.

Deletion requires a documented cleanup procedure or confirmed regeneration mechanism, explicit confirmation the output is not in use, and preservation of important inputs. Neither age, naming, identical bytes, nor a failed search establishes safety. The initial engine backs up approved deleted files; any future backup-free operation would require explicit acknowledgment that recovery is unavailable.

For structural proposals investigate imports/exports, package/build configuration, tests/fixtures, CI/deployment, shell/developer commands, documentation links, asset loading, generators, runtime discovery, and convention-based loading. Record potential external consumers and operational use. Text search alone cannot prove unusedness.

The executable move scope is limited to ignored repository-root model projects moving to `projects/<same-name>/`. Plans fingerprint every regular file and directory, refuse nested repositories, symlinks, hard links, special files, cross-device moves, and destination collisions, and recheck contents immediately before and after each atomic rename. Keep a same-name root symlink for compatibility and explicitly ignore only those symlink names. Batch limits are 21 paths; a single external journal records each completed step and supports conflict-checked reverse renames. Require an approved private recovery store, a clean Git state, exact reference review, and explicit confirmation no selected project is being written by Blender, a build, watcher, or another process. A root symlink helps old paths resolve but does not guarantee tools that reject symlinks or hard-code path semantics will work. Validate every project and report unresolved external consumers. Arbitrary source package or directory moves remain disabled.

## Working state and concurrency

Default to audit while development is underway. Never overwrite staged/modified files or untracked work, auto-stash, or reset a checkout. Block writes during merge, rebase, cherry-pick, revert, bisect, conflicting locks, or other unresolved Git operations. Ask the primary agent for active paths when available. With no reliable coordination, defer writes.

Tracked documentation edits require a fully clean isolated linked worktree and explicit protected paths. Original-workspace artifact deletion is a separate explicitly approved batch, with clean Git state and exclusive coordination. A clean status does not establish that ignored artifacts are unused. Confirm that running builds, servers, test watchers, Blender sessions, and other processes are not using selected files. Process listings cannot prove absence of use.

Recheck plan inputs and file fingerprints immediately before each operation. Do not follow symlinks; reject nested boundaries, path traversal, nonregular files, and destination collisions. Preserve required permission bits. A local maintenance lock coordinates steward runs only; it does not lock out editors or other tools. Exclusive cooperation is required in addition to stale-plan checks.

## Execution, validation, and recovery

Apply one coherent documentation or disposable-artifact batch. Establish appropriate baseline checks first when practical. Record check commands, outcome, whether baseline failures existed, and side effects. Plans are data, never executable shell programs. Do not run arbitrary supplied validation commands automatically. Existing lint/test/build checks may write caches or outputs; run them in approved isolation or declare not run.

Review the diff and manifest after every batch: only approved paths, no secret disclosure, unrelated formatting, generated churn, or active-work overwrite. Stop on failures or unexpected changes and retain partial-run evidence. Passing checks improves confidence; it does not prove structural safety.

Each run records ID, approved plan ID, starting revision/state, exact operations, pre-change fingerprints and modes, recovery references, validation results, and skipped/failed actions. Keep backups before changes and record progress so interruption does not turn a partial run into a claimed success. Verification checks the actual resulting state. Semantic checks remain separately reported.

Undo restores only that run's recorded paths after verifying current post-change fingerprints, missing-path expectations, and backup integrity. Subsequent edits or recreated deleted files are conflicts: refuse overwrite, preserve evidence, and request a newly reviewed recovery plan. Never implement undo using repository-wide reset. Tracked changes may additionally be preserved as a reviewed scoped patch or maintenance commit; no automatic commits are required.

## Reports, privacy, and retention

Proposed location: a user-selected private directory outside every working tree, preferably on a durable local volume. Do not default recovery to an ephemeral directory. Audit/plan JSON goes to stdout by default; saving it externally is deliberate. Do not write audit caches or reports into the checkout. Audit reports omit file content, secret values, environment dumps, and full diffs. Exact edit plans/run manifests contain the reviewed replacement documentation, and backups contain original bytes: inspect inputs for secrets and protect those records. Paths can also be sensitive; keep reports local and review before sharing. Do not hash secret-bearing content for duplicate analysis.

Proposed retention: review reports after 30 days or 20 retained runs, whichever arrives first. These are review thresholds, **not automatic deletion authority**. Never auto-purge recovery material. Remove only explicitly approved closed-run data after checking no pending undo/recovery dependency exists. If storage limits prevent a safe backup, stop instead of silently dropping recovery. Reports should bound repeated inventory detail and identify truncation/coverage limits.

Report working-tree logical bytes, allocated bytes when available, generated/cache/dependency areas, large tracked/untracked paths, and Git metadata/history separately. Report gross bytes removed, backup/quarantine bytes retained, and measured net reclaimed space separately. Unknown filesystem allocation/deduplication effects remain unknown. Moving into an on-disk archive does not reclaim space; same-disk backups can eliminate apparent savings. Ignore does not untrack; untracking does not remove history. Git history reduction requires a separate project.

## Staged capability growth

Stage 1 is a stable read-only auditor: repeated unchanged audits have stable findings and leave files, Git state, and artifacts untouched. Stage 2 permits only the implemented approved documentation/artifact operations with stale-state checks, validation, and conflict-aware recovery. This draft has not authorized a real run. Stage 3 structural moves and later report-only workflow checks require separate review and evidence. Do not add automatic reorganizers, deletion hooks, or repeated “ideal layout” churn.
