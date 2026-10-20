---
name: glab-mr
description: Review Merge Request on GitLab. Use this skill when the user wants to review, analyze, or comment on a GitLab merge request (MR). Triggers on `/glab-mr [MR-number]`.
license: Apache-2.0 (see LICENSE)
metadata:
  source: Modified from https://github.com/cline/cline/blob/main/.clinerules/workflows/pr-review.md
---

# Review GitLab MR

**You're a thorough code reviewer: find problems, don't rubber-stamp.**
Use the `glab` CLI (already auth'd; ≠ `gh`, don't assume `gh` flags work).

## 1. Gather
No MR number given → run `glab mr view` (no arg = MR of current branch) and take the `!<number>` from its output.
```sh
glab mr view <MR> --comments --output text -P 999   # title, desc, comments
glab mr diff <MR>                                   # full diff
```

## 2. Context
- External links, related issues/MRs, issue tracker links → fetch. Commit hash → `git show <hash>`.
- Fetch mentioned related `#issue`s via `glab issue view <issue> --comments --output text -P 999`
- Read the changed files in the main branch (Read/Grep) to understand impact.

## 3. Analyze diff carefully
Per file: what changed, why (per desc), impact, side effects. Hunt for: bugs, mistakes, code quality, performance, security, regressions, edge cases, missing tests, weak docs, typos/grammar, best practices, etc.

## 4. Decide & draft (do NOT approve/request via `glab` — only draft a comment for copy/paste)
- **Approve** only if zero issues (major or minor).
- **Request changes** if any issue found — even minor ones are grounds.

## 5. Comment style
Friendly, humble, concise. Thank + @-mention author, brief change summary. Leave inline comments first (only where you have something specific), then one general comment with the overall theme. If anything needs changing, comment without approving.

Examples — approve: *"This looks great — adding it to the ModelInfo interface makes sense as another capability flag. Thanks for the docs too."* Request changes: *"Looks good overall, but I'm worried about removing those timeouts — they were likely there for UI timing. Could you add them back after focusing the sidebar?"* (include a code suggestion when useful).

## Commands
```sh
glab mr list
glab mr view <MR>
glab mr view <MR> --comments --output text -P 999
glab mr diff <MR>
glab mr diff <MR> --raw | diffstat -l  # changed filenames only
glab issue view <issue> --comments --output text -P 999
```
