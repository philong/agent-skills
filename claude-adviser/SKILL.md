---
name: claude-adviser
description: >-
  Ask Claude (stronger model, read-only) for a second opinion on hard problems:
  architecture/design choices, subtle bugs (races, ordering, lifecycle),
  security review, cross-file reasoning, or sanity-checking a risky plan before
  editing. Read-only — never changes files; prints analysis to stdout. Run
  scripts/consult.sh with the question.
license: MIT
metadata:
  role: adviser
  backend: claude-code-cli
---

# claude-adviser

You (local model) do the normal work. When something needs deeper reasoning,
shell out to Claude for advice and read the answer. Claude is configured with read-only permissions.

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

```bash
# question + file refs (Claude reads them itself)
scripts/consult.sh "review @src/.../DbHelper.java for thread-safety"

# pipe context (diff, log, plan) on stdin
git diff | scripts/consult.sh "does this diff break getSingleResult()?"
scripts/consult.sh "plan: refactor X to use a sanitizer. what am I missing?" < /tmp/plan.md
```

Analysis prints to stdout. Status line goes to stderr.

## Setup (once)

- `claude` CLI installed (`npm i -g @anthropic-ai/claude-code`) + authenticated
  (run `claude` once, or set `ANTHROPIC_API_KEY`). Billed separately.
- `chmod +x ~/.pi/agent/skills/claude-adviser/scripts/consult.sh`

## Env knobs

| Var                        | Default          | Use                                 |
| -------------------------- | ---------------- | ----------------------------------- |
| `CLAUDE_ADVISER_MODEL`     | `opus`           | `sonnet` = cheaper/faster           |
| `CLAUDE_ADVISER_TOOLS`     | `Read,Grep,Glob` | add `Bash` to let Claude run cmds   |
| `CLAUDE_ADVISER_MAX_TURNS` | `40`             | exploration cap                     |
| `CLAUDE_ADVISER_FORMAT`    | `text`           | `json` = metadata (cost, turns, id) |

## Notes

- Read-only by design: Claude only gets Read/Grep/Glob. You own all edits.
- For big inputs, use `@path` refs instead of piping (stdin capped ~10 MB).
- A local model under-triggers skills. If you want a consult, just run
  `scripts/consult.sh` directly.
