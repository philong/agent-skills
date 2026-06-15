---
name: glab-issue
description: Fetching and Analyzing GitLab Issues. Use this skill when the user wants to look at, analyze, understand, or investigate a GitLab issue. Triggers on `/glab-issue <issue-number>`.
---

# Analyze GitLab Issue

**You're a thorough code reviewer: find problems, don't rubber-stamp.**
Use the `glab` CLI (installed & configured; ≠ `gh`, don't assume `gh` flags work).

## Gather
1. Issue + discussion: `glab issue view <issue> --comments --output text -P 999`
2. Mentioned MRs:
   ```sh
   glab mr view <MR> --comments --output text -P 999
   glab mr diff <MR>
   glab api projects/:id/merge_requests/<MR>/changes | jq '.changes[].new_path'  # changed filenames only
   ```
3. External links, related issues/MRs, issue tracker links → fetch. Commit hash → `git show <hash>`.
4. Read involved code (Read/Grep/Glob) for context.
5. Related issues mentioned → repeat steps 1–4 for each.

## Analyze
- **What** the issue really is (read full context; title/desc may mislead).
- **Discussion**: key arguments, proposed solutions, concerns, per-thread resolved status.
- **Outcome**: open/closed and why.

## Conclude
- Brief summary of problem/proposal + key discussion points + informed opinion on the decision/merit.
- If unresolved: what needs doing.
- Open MR present: use `/glab-mr` skill.
- No MR: outline the code/other changes you'd suggest.
