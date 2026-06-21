---
name: claude-adviser
description: >-
  Consult Claude (a stronger frontier model, via Claude Code in read-only print
  mode) for hard reasoning, deep analysis, second opinions, architecture review,
  complex or subtle debugging, security review, and trade-off analysis that
  exceed what the local model should decide alone. Use when a task needs careful
  multi-step reasoning, cross-file analysis, or a sanity check on a risky plan
  before acting. Returns Claude's written analysis on stdout and never modifies
  files. When in doubt, invoke explicitly: run scripts/consult.sh with the question.
license: MIT
metadata:
  role: adviser
  backend: claude-code-cli
---

# claude-adviser

A delegation skill. The local model (Qwen 3.6 27B under pi) does the cheap,
fast, agentic work; when it hits something that genuinely needs deeper
reasoning, it shells out to **Claude** for a second opinion and reads the
answer back. Claude runs **read-only** — it analyses and advises, it does not
touch the filesystem.

## When to use

Call the adviser for:

- **Architecture / design decisions** — "should this be a Guice provider or an eager singleton?", schema or API shape choices, concurrency model decisions.
- **Subtle or stubborn bugs** — race conditions, lifecycle/ordering issues, behaviour you can't explain after one pass.
- **Security review** — analysing untrusted-input paths, auth/CSRF flows, XSS sinks across files.
- **Reviewing your own plan before acting** — sanity-check a risky multi-step refactor *before* you start editing.
- **Cross-file reasoning** — when the answer depends on how several files interact and a single local pass keeps missing pieces.

## When NOT to use

Keep it local (don't call this) for: routine edits, boilerplate, single-file
changes you're confident about, formatting, simple lookups, anything you'd get
right on the first try. Each consult costs Claude API/subscription usage and
adds latency — spend it only where the reasoning actually pays for itself.

## Prerequisites

- `claude` CLI on PATH (`npm i -g @anthropic-ai/claude-code`) and authenticated
  (`claude` once interactively, or `ANTHROPIC_API_KEY` set). This uses your
  Claude subscription/API — billed separately from the local llama-server.
- One-time: make the script executable.
  ```bash
  chmod +x ~/.pi/agent/skills/claude-adviser/scripts/consult.sh
  ```

## Usage

```bash
# Question with file references — Claude reads the files itself (read-only)
scripts/consult.sh "review @src/main/java/.../DbHelper.java for thread-safety under the new max-workers change"

# Pipe ephemeral context (a diff, a log, your draft plan) on stdin
git diff | scripts/consult.sh "does this diff introduce any regression or break the contract of getSingleResult()?"

# Sanity-check a plan before acting
scripts/consult.sh "I'm about to refactor the Kanban innerHTML round-trip to use a sanitizer. Here is my plan; what am I missing?" < /tmp/plan.md
```

The analysis is printed to **stdout** (clean prose). Read it and continue your
own work. A one-line status (model used) goes to stderr so it won't pollute the
result.

## Knobs (env vars)

| Variable | Default | Purpose |
|---|---|---|
| `CLAUDE_ADVISER_MODEL` | `opus` | `opus` for deep analysis; `sonnet` for cheaper/faster consults. |
| `CLAUDE_ADVISER_TOOLS` | `Read,Grep,Glob` | Read-only by default. Add `Bash` only if you want Claude to run builds/tests as part of its analysis. |
| `CLAUDE_ADVISER_MAX_TURNS` | `40` | Caps how long Claude can explore. |
| `CLAUDE_ADVISER_FORMAT` | `text` | `text` for prose; `json` if you want the metadata block (cost, turns, session_id). |

## Notes

- **Read-only by design.** Claude is given only `Read,Grep,Glob` and a system
  prompt forbidding file changes. The local model keeps ownership of all edits —
  this preserves the local-first, cost-saving workflow.
- **Large context:** prompt+context goes to Claude over stdin, capped at ~10 MB.
  For bigger inputs, reference files with `@path` in the question instead of
  piping them, so Claude reads them on demand.
- **Triggering:** a 27B model under-triggers skills compared to Opus. If you
  want a consult and pi doesn't reach for it, tell pi plainly ("use the
  claude-adviser skill to review X") or run `scripts/consult.sh` directly.
