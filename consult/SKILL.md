---
name: consult
description: >-
  Ask an external model (Gemini by default) for advice.
  Invoke the advisor when defining system architecture, resolving multi-file dependency conflicts,
  shifting design patterns, subtle bugs (races, ordering, lifecycle),
  security review, cross-file reasoning, or sanity-checking a risky plan before editing.
  Advice only — told not to change files (enforced by a tool allowlist for Claude, by prompt only for Gemini); prints analysis to stdout.
license: MIT
metadata:
  role: advisor
  backend: antigravity-cli or claude-code-cli
---

# consult

You do the normal work. When something needs deeper reasoning,
shell out to the frontier model for advice and read the answer.
The advisor is told not to change anything. Only the Claude backend enforces it, with a tool allowlist; Gemini relies on the prompt.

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

`consult` script is located at `scripts/consult` in this skill dir.

```sh
# Question + file refs (the advisor reads them itself)
consult "Review @src/.../DbHelper.java for thread-safety"

# Pipe context (diff, log, plan) on stdin
git diff | consult "Does this diff break getSingleResult()?"
consult "Plan: refactor X to use a sanitizer. what am I missing? @/tmp/plan.md"

# Default model is `gemini`; use `--model claude` to use claude
consult --model claude "Why this test failing?"
```

Analysis prints to stdout. Status line goes to stderr.

## Tool usage

Consults are long-running (model reads files, reasons, writes to stdout) — often several minutes, sometimes more.
When calling via the Bash tool, run in the background (`run_in_background: true`) and check the output when it finishes;
a foreground call with the default timeout will be killed mid-consult.

## Notes

- Read-only by design: The advisor is instructed not to edit files. You own all edits.
- Use `@path` refs instead of big inputs.
- Backends: `gemini` needs the `agy` CLI, `claude` needs the `claude` CLI. If one is missing (exit 127), retry with the other via `--model`.
- Requires `consult-gemini` and/or `consult-claude` (sibling skills in this repo) to be installed alongside `consult` or available on `PATH`.
- Env overrides: `GEMINI_ADVISOR_MODEL`; `CLAUDE_ADVISOR_MODEL` (default `opus`), `CLAUDE_ADVISOR_TOOLS` (default `Read,Grep,Glob,WebFetch,WebSearch`), `CLAUDE_ADVISOR_MAX_TURNS` (default 40).
- A local model under-triggers skills. If you want a consult, just run `consult` directly.
