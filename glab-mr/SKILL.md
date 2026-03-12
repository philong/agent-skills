---
name: glab-mr
description: "Review Merge Request on GitLab. Use this skill when the user wants to review, analyze, or comment on a GitLab merge request (MR). Triggers on mentions of MR review, merge request numbers prefixed with !, requests to check/review/look at MRs on GitLab, or phrases like 'review MR 123', 'check !456', 'what does this MR do'. Even casual references like 'look at that merge request' should trigger this skill."
license: Apache-2.0 (see LICENSE)
metadata:
  source: Modified from https://github.com/cline/cline/blob/main/.clinerules/workflows/pr-review.md
---

# GitLab MR Review Process

You have access to the `glab` terminal command, already authenticated. `glab` is different from GitHub CLI `gh` — don't assume options available with `gh` are also available with `glab`.

## 1. Gather MR Information

1. Get the MR title, description, and comments:

   ```sh
   glab mr view <MR-number> --comments --output text -P 999
   ```

2. Get the full diff of the MR:
   ```sh
   glab mr diff <MR-number>
   ```

## 2. Understand the Context

### Fetch Any Related Issues

If the merge request mentions any #issue-number(s), read them:

```bash
glab issue view <issue-number> --comments --output text -P 999
```

### Fetch Any Useful External Resources

If issue or merge request mentions any external resources you think might be useful for better understanding, fetch them using fetch MCP.
If a resource links to a commit hash, don't attempt fetch MCP, but use git MCP (if available) instead.
If a resource links to an external issue tracker, don't attempt fetch MCP, but use that tracker's MCP (if available) instead.

### Read Files

1. From `glab mr view` command earlier, identify which files were modified in the MR.

2. Examine the original files in the main branch to understand the context using Read tool.

3. For specific sections, use Grep to search for relevant patterns.

## 3. Analyze the Changes

1. For each modified file, understand:
   - What was changed
   - Why it was changed (based on MR description)
   - How it affects the codebase
   - Potential side effects

2. Look for:
   - Code quality issues
   - Potential bugs
   - Potential mistakes
   - Performance implications
   - Security concerns
   - Test coverage
   - Documentation quality
   - Grammar mistakes or typos

Review the MR diff very carefully and try to identify any potential issues/mistakes.

## 4. Approve or Request Changes

Provide your assessment and justification:

```
Based on my review of MR !<MR-number>, I recommend [approving/requesting changes]. Here's my justification:

[Detailed justification with key points about the MR quality, implementation, and any concerns]
```

## 5. Draft a Comment

Draft a well-structured comment the user can copy and paste.

## 6. Make a Decision

1. **Approve** if it meets quality standards and you couldn't identify any major or minor issues/mistakes from the MR diff. Do not use `glab` for approval — only draft a comment.

2. **Request changes** if any issues found. Do not use `glab` for requesting changes — only draft a comment. Any issues/mistakes identified (even minor) in the MR diff should be mentioned and be ground for requesting changes.

## Comment Guidelines

Talk normally and like a friendly reviewer. Keep it short, start by thanking the author and @-mentioning them. Give a quick summary of the changes without being too verbose, staying humble. If you have suggestions or things that need to change, add a comment without approving instead of approving it.

Leaving inline comments in code is good, but only if you have something specific to say. Leave those first, then add a general comment with a short explanation of the overall theme of changes requested.

### Example Comments

**Brief approve:**
> Looks good, though we should make this generic for all providers & models at some point

**Approve with detail:**
> This looks great! I like how you've handled the global endpoint support - adding it to the ModelInfo interface makes total sense since it's just another capability flag.
>
> The filtered model list approach is clean and will be easier to maintain than hardcoding which models work with global endpoints.
>
> Thanks for adding the docs about the limitations too.

**Request changes:**
> This is awesome. Thanks @scottsus.
>
> My main concern though - does this work for all the possible VS Code themes? We struggled with this initially which is why it's not super styled currently. Please test and share screenshots with the different themes to make sure before we can merge

**Request changes with code suggestion:**
> Hey, the MR looks good overall but I'm concerned about removing those timeouts. Those were probably there for a reason - VSCode's UI can be finicky with timing.
>
> Could you add back the timeouts after focusing the sidebar? Something like:
>
> ```typescript
> await vscode.commands.executeCommand("claude-dev.SidebarProvider.focus");
> await setTimeoutPromise(100); // Give UI time to update
> visibleWebview = WebviewProvider.getSidebarInstance();
> ```

## Common glab Commands

```bash
# List open MRs
glab mr list

# View a specific MR
glab mr view <MR-number>

# View MR with comments
glab mr view <MR-number> --comments --output text -P 999

# Get the full diff of an MR
glab mr diff <MR-number>

# Get only names of changed files
glab api projects/:id/merge_requests/<MR-number>/changes | jq '.changes[].new_path'

# View an issue with comments
glab issue view <issue-number> --comments --output text -P 999
```
