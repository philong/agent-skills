---
name: glab-issue
description: "Fetching and Analyzing GitLab Issues. Use this skill when the user wants to look at, analyze, understand, or investigate a GitLab issue. Triggers on mentions of GitLab issues, issue numbers prefixed with #, requests to review/analyze/summarize issues, or any question like 'what's going on with issue 1234'. Even partial references like 'check that issue' or 'look into #567' should trigger this skill."
---

# Fetching and Analyzing GitLab Issues

## Prerequisite

- GitLab CLI (`glab`) already installed and configured.

`glab` is different from GitHub CLI `gh` — don't assume options available with `gh` are also available with `glab`.

## The Process

### 1 - Get the details of the issue

Download all information about an issue, including its discussion:

```bash
glab issue view <issue-number> --comments --output text -P 999
```

### 2 - Get the details of any related merge requests

If the issue mentions any merge requests, get all their information:

```bash
glab mr view <mr-number> --comments --output text -P 999
```

Also, view the changes in a merge request:

```bash
glab mr diff <mr-number>
```

In case you need only names of changed files:

```bash
glab api projects/:id/merge_requests/<MR-number>/changes | jq '.changes[].new_path'
```

From the diff output, compile a list of changed files.

### 3 - Fetch any useful external resources

If issue/MR mentions any external resources you think might be useful for better understanding, fetch them using fetch MCP.
If a resource links to a commit hash, don't attempt fetch MCP, but use git MCP (if available) instead.
If a resource links to an external issue tracker, don't attempt fetch MCP, but use that tracker's MCP (if available) instead.

### 4 - Read current code base to understand the current state of the issue

From the issue(s) and the merge request(s), determine what files are involved and read them for better context.
Use tools like Read, Grep, Glob with any regex/pattern you require in order to get the information you need.

### 5 - Get any related issues

Does the original issue mention any related issues? If so, iterate through steps 1-4 for each related issue.

### 6 - Analyze the information

Review all the collected data to understand the full context. Focus on answering these questions:

- What is the issue about? (Read title, description, but also whole context as the title/description may or may not misidentify the issue).
- What is the discussion? (Scan comments for key arguments, proposed solutions, or concerns. Take notice of the resolved status of each discussion thread).
- What is the outcome? (Note if the issue is open or closed, and why).

### 7 - Form a conclusion

Based on your analysis, create a final summary that includes:

- **A brief summary** of the problem or proposal.
- **Key points** from the discussion.
- **An informed opinion** on the decision and the issue's merit.
- If the issue is not resolved: elaborate on what needs to be done.
- If there are any open merge requests: **review merge request** and say if it looks good or requires changes (review the MR diff very carefully and mention any major or minor issues/mistakes you can spot).
- If open merge request requires changes: **elaborate on exact code modifications and/or any other changes** you would require.
- If there are no merge requests: **broad outline of code modifications and/or any other changes** you would suggest.
