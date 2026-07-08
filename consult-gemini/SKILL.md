---
name: consult-gemini
description: >-
  Ask Gemini (an external model) for advice.
  Invoke the advisor when defining system architecture, resolving multi-file dependency conflicts,
  shifting design patterns, subtle bugs (races, ordering, lifecycle),
  security review, cross-file reasoning, or sanity-checking a risky plan before editing.
  Read-only — never changes files; prints analysis to stdout. Run `consult-gemini` with the question.
license: MIT
metadata:
  role: advisor
  backend: antigravity-cli
---

# consult-gemini

You do the normal work. When something needs deeper reasoning,
shell out to Gemini via Google Antigravity CLI (`agy`) for advice and read the answer.
Antigravity CLI is pre-configured with read-only permissions (by instructing the model via prompt context).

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

`consult-gemini` script is available on PATH.

```sh
# Question + file refs (The advisor reads them itself)
consult-gemini "Review @src/.../DbHelper.java for thread-safety"

# Pipe context (diff, log, plan) on stdin
git diff | consult "Does this diff break getSingleResult()?"
consult-gemini "Plan: refactor X to use a sanitizer. what am I missing? @/tmp/plan.md"
```

Analysis prints to stdout. Status line goes to stderr.

## Tool usage

When calling `consult-gemini` via the Bash/Shell tool, either pass a big timeout (e.g. 600 seconds) or no timeout at all.
Consults are long-running (model reads files, reasons, writes to stdout) and can take dozens of minutes.

## Notes

- Read-only by design: The advisor is instructed not to edit files. You own all edits.
- Use `@path` refs instead of big inputs.
- A local model under-triggers skills. If you want a consult, just run `consult-gemini` directly.
