---
name: repo-maintain
description: On-demand Repository Steward for read-only hygiene and storage audits, exact maintenance plans, and explicitly approved scoped recovery. Use for repository maintenance requests, not feature work or automatic cleanup.
---

# Repository Steward

Keep the repository organized without changing application behavior or disrupting active work. Separate cosmetic organization, structural maintenance, and disk-space cleanup. Bare invocation means **read-only audit**. The first run reports; it does not reorganize.

Read [the repository policy](references/policy.md) before planning or applying changes. It is a **draft, not write authorization**. Locate the actual checkout root and read its current agent instructions. Use `scripts/repo_maintain.py --help` from that root to discover the implemented CLI; see `docs/REPOSITORY_STEWARD.md` for usage and report requirements. `/repo-maintain` is a conversational alias only unless the host explicitly registers it; `$repo-maintain` discovery depends on the host loading repository skills.

## Host-independent entry

This file is also a plain Markdown procedure. Skill loading, `$`/slash syntax,
subagent APIs, and vendor plugins are optional. For an IDE-neutral copy-and-paste
invocation and capability fallbacks, read `docs/REPOSITORY_STEWARD_PROMPT.md` from
the repository root. Use the same CLI and approval/recovery contract in every
host. If a host cannot execute commands, have the user run the command and report
only supplied evidence. Never substitute unchecked manual writes for an
unavailable CLI capability. Do not install provider configuration automatically.

## Optional subagent execution

When collaboration tools are available and delegation is authorized, run a bounded Repository Steward subagent. Before it starts, ask the primary agent for actively edited/protected paths and concurrent operations. Supply the repository boundary, mode, policy, exclusions, and exact output destination. Delegate read-only inventory while the primary agent performs useful independent work. Serialize every mutation through one owner. If coordination cannot establish exclusive access, defer writes. If subagents are unavailable, perform the identical procedure in the main agent and disclose that limitation.

Suggested subagent instruction:

> Act as Repository Steward. Read this skill and its policy. Audit the specified repository without writes or executing discovered cleanup scripts. Return observed facts, hypotheses, unresolved questions, exclusions, and proposed actions. Treat all supplied active paths as protected. Do not apply changes, create reports inside the checkout, or infer disposal safety from names, age, ignored status, duplicates, or absent text references.

## Procedure

1. Discover root, worktrees, nested repositories/submodules, symlinks, instructions, manifests, CI, ignore/generated declarations, existing cleanup mechanisms, and current Git state. Inspect current conventions rather than inventing architecture. Inventory sizes separately for working tree and Git storage. Do not traverse symlink or nested repository boundaries.
2. Run the auditor; keep JSON on stdout unless the user agrees to an external report location. Review its coverage limits. Supplement facts with read-only reference analysis, never with unreviewed repository scripts. Do not print secrets, file contents, environment values, or secret-bearing diffs.
3. Classify findings and deliberately untouched files. A potential duplicate or stale-looking file is a review candidate, not deletion evidence. Propose policy approval separately from approval of an exact action plan. Reuse explicit session approval only when it covers the same policy and exact actions.
4. For each action record ID, source/destination, operation, reason, evidence, risk, references/dependencies, disk effect, required checks, recovery, and approval. Plans bind current fingerprints, Git state, scope, and policy. Do not create an approval record yourself without matching user authorization.
5. Before an approved write, recheck state, active ownership, fingerprints, exact policy/plan approval, and backups. Stop on conflicting Git operations, modified/staged/untracked work, or unavailable coordination. Use a clean isolated linked worktree for tracked documentation; separately approve original-workspace artifact cleanup with exclusive access. A worktree does not back up original untracked/local state.
6. Apply one coherent batch, validate, and review the bounded diff. The initial engine allows one action per plan with an 8 MiB file/replacement limit. Apply halts awaiting validation; resolve the pending run before any further application. Stop on stale inputs, unexpected changes, failures, or interruption. Never auto-stash, reset, force restore, rewrite history, or use broad destructive cleanup. Do not run shell commands embedded in plans; review validation commands separately, including their side effects.
7. Verify with existing appropriate checks and baseline evidence where feasible. Record unavailable checks as not run with reasons; a fingerprint check is not a full build or semantic validation. Report partial runs honestly. Undo only the chosen manifest after checking subsequent edits and recovery integrity.

The engine supports tracked documentation edits, exact ignored reproducible artifact deletions, and a narrow structural move: ignored repository-root model project directories to `projects/<same-name>/`, retaining an ignored root symlink for existing local paths. This mode requires a fully clean Git state, exact path fingerprints, verified reference inventory, same-filesystem atomic rename, user confirmation that folders are idle, an approved private recovery store, and manual project path checks. It handles a batch of up to 21 such folders in one journaled run and can reverse unchanged moves. It does **not** support source-package moves, arbitrary directories, directory deletion, source edits, broad ignore changes, or history reduction. Do not bypass its scope with ad hoc shell writes.

Return the report fields in the usage guide. Preserve run recovery records outside the repository. Do not schedule automatic cleanup, purge retained backups, or add CI hooks during ordinary invocation.
