# Portable Repository Steward invocation

Paste this request into an agentic IDE with access to this checkout. It does not
depend on slash commands, skill discovery, a particular model, or subagents:

> Act as Repository Steward for this checkout. Read
> `.agents/skills/repo-maintain/SKILL.md`, its `references/policy.md`, and
> `docs/REPOSITORY_STEWARD.md` as ordinary files. Locate the repository root and
> follow applicable repository instructions. Start with a read-only audit using
> `python3 scripts/repo_maintain.py audit` from the root (use the available
> Python 3.11+ interpreter if named differently). Summarize confirmed findings,
> possible issues, exclusions, storage usage, and checks not run in plain
> language. Do not clean up, save reports inside the repository, run discovered
> cleanup scripts, or create approval records. Protect active work and local
> artifacts. If terminal execution is unavailable, tell me the exact command
> to run and summarize its output when I supply it. Do not claim checks ran
> unless you have their results.

For a later invocation, change only the requested mode and supply the exact
plan/run and any actual authorization. Policy approval does not approve an
individual action. Follow the same safeguards regardless of the IDE's own
automatic command-approval settings.

## Capability fallback

| Available capability | Use |
| --- | --- |
| Read repository files and run terminal commands | Read the procedure as Markdown and invoke the Python CLI |
| Native reusable skills | Optionally invoke `repo-maintain` using that host's supported mechanism |
| Subagents and reliable coordination | Optionally delegate a bounded read-only audit; one owner handles writes |
| No subagents | The main agent performs the same procedure |
| No terminal access | User runs the command; agent reviews the supplied report |
| No access to repository files | User must supply the procedure/report; the agent cannot independently audit the checkout |

No host-specific configuration or native slash command is installed by this
file. If you want a shortcut, use that IDE's documented custom-command mechanism
to point to this prompt; do not duplicate or weaken the maintenance rules.
Changing IDEs does not change repository scope, policy approval, exact-plan
approval, recovery requirements, or active-work protection. Carry run records
and approval evidence forward; if the new session cannot verify them, audit only.

The automated CLI needs Git and Python 3.11+. Read-only auditing does not depend
on `fcntl`. Apply/recovery currently require Unix locking and filesystem
semantics; unsupported platforms must remain read-only. Native Windows execution
has not been tested. This is an IDE-independent interface, not a claim that every
IDE or operating system has been tested or grants the necessary access.
