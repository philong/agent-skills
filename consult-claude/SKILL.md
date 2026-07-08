---
name: consult-claude
description: >-
  Ask Claude (an external model) for advice.
  Invoke the advisor when defining system architecture, resolving multi-file dependency conflicts,
  shifting design patterns, subtle bugs (races, ordering, lifecycle),
  security review, cross-file reasoning, or sanity-checking a risky plan before editing.
  Read-only — never changes files; prints analysis to stdout. Run `consult-claude` with the question.
license: MIT
metadata:
  role: advisor
  backend: claude-code-cli
---

# consult-claude

You do the normal work. When something needs deeper reasoning,
shell out to Claude (via the Claude Code CLI) for advice and read the answer.
The advisor is pre-configured with read-only permissions (enforced via tool allowlist).

## Use it for

- Architecture/design decisions, API/schema/concurrency choices
- Subtle bugs: races, ordering, lifecycle, unexplained behavior
- Security review (untrusted input, auth, XSS)
- Cross-file reasoning where one pass keeps missing things
- Sanity-checking a risky plan BEFORE you edit

## Don't use it for

Routine edits, boilerplate, single-file changes you're sure about, formatting,
lookups. Each call costs money + time — only use when reasoning pays off.

## Run

`consult-claude` script is available on PATH (fallback: `scripts/consult-claude` in this skill dir).

```sh
# Question + file refs (the advisor reads them itself)
consult-claude "Review @src/.../DbHelper.java for thread-safety"

# Pipe context (diff, log, plan) on stdin
git diff | consult-claude "Does this diff break getSingleResult()?"
consult-claude "Plan: refactor X to use a sanitizer. what am I missing? @/tmp/plan.md"
```

Analysis prints to stdout. Status line goes to stderr.

## Tool usage

Consults are long-running (model reads files, reasons, writes to stdout) — often several minutes, sometimes more.
When calling via the Bash tool, run in the background (`run_in_background: true`) and check the output when it finishes;
a foreground call with the default timeout will be killed mid-consult.

## Env knobs

| Var                        | Default                             | Use                                 |
| -------------------------- | ----------------------------------- | ----------------------------------- |
| `CLAUDE_ADVISOR_MODEL`     | `opus`                              | `sonnet` = cheaper                  |
| `CLAUDE_ADVISOR_TOOLS`     | `Read,Grep,Glob,WebFetch,WebSearch` | add `Bash` to let Claude run cmds   |
| `CLAUDE_ADVISOR_MAX_TURNS` | `40`                                | exploration cap                     |
| `CLAUDE_ADVISOR_FORMAT`    | `text`                              | `json` = metadata (cost, turns, id) |

## Notes

- Read-only by design: The advisor is instructed not to edit files. You own all edits.
- Use `@path` refs instead of big inputs.
- Requires the `claude` CLI on PATH (exit 127 if missing).
- A local model under-triggers skills. If you want a consult, just run `consult-claude` directly.
