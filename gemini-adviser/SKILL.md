---
name: gemini-adviser
description: >-
  Ask Gemini (stronger model, read-only) for a second opinion on hard problems:
  architecture/design choices, subtle bugs (races, ordering, lifecycle),
  security review, cross-file reasoning, or sanity-checking a risky plan before
  editing. Read-only — never changes files; prints analysis to stdout. Run
  scripts/consult.sh with the question.
license: MIT
metadata:
  role: adviser
  backend: antigravity-cli
---

# gemini-adviser

You (local model) do the normal work. When something needs deeper reasoning,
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

```bash
# question + file refs (Gemini reads them itself)
scripts/consult.sh "review @src/.../DbHelper.java for thread-safety"

# pipe context (diff, log, plan) on stdin
git diff | scripts/consult.sh "does this diff break getSingleResult()?"
scripts/consult.sh "plan: refactor X to use a sanitizer. what am I missing?" < /tmp/plan.md
```

Analysis prints to stdout. Status line goes to stderr.

## Notes

- Read-only by design: The adviser is instructed not to edit files. You own all edits.
- A local model under-triggers skills. If you want a consult, just run
  `scripts/consult.sh` directly.
