#!/usr/bin/env bash
# claude-adviser: delegate a hard reasoning / deep-analysis task to Claude Code
# in READ-ONLY print mode, returning the analysis on stdout.
#
# Usage:
#   ./consult.sh "your question, optionally with @path/to/file references"
#   some-command | ./consult.sh "analyse the piped context"
#   ./consult.sh "review this plan" < plan.md
#
# Env overrides:
#   CLAUDE_ADVISER_MODEL      default: opus      (opus = deep analysis, sonnet = cheaper)
#   CLAUDE_ADVISER_TOOLS      default: Read,Grep,Glob   (add Bash to let Claude run cmds)
#   CLAUDE_ADVISER_MAX_TURNS  default: 40
#   CLAUDE_ADVISER_FORMAT     default: text      (text | json)

set -euo pipefail

MODEL="${CLAUDE_ADVISER_MODEL:-opus}"
TOOLS="${CLAUDE_ADVISER_TOOLS:-Read,Grep,Glob,WebFetch,WebSearch}"
MAX_TURNS="${CLAUDE_ADVISER_MAX_TURNS:-40}"
FORMAT="${CLAUDE_ADVISER_FORMAT:-text}"

if ! command -v claude >/dev/null 2>&1; then
  echo "claude-adviser: 'claude' (Claude Code CLI) not found on PATH." >&2
  echo "  install: curl -fsSL https://claude.ai/install.sh | bash" >&2
  echo "  verify with: claude --version" >&2
  exit 127
fi

QUESTION="$*"
if [ -z "${QUESTION// /}" ]; then
  echo "claude-adviser: no question provided." >&2
  echo "  usage: consult.sh \"<question> [@file ...]\"   (optionally pipe context on stdin)" >&2
  exit 2
fi

# Capture piped context if stdin is not an interactive terminal.
# In agent/pi bash contexts stdin is /dev/null, so this returns immediately.
CONTEXT=""
if [ ! -t 0 ]; then
  CONTEXT="$(cat || true)"
fi

# Compose the prompt.
PROMPT="$QUESTION"
if [ -n "$CONTEXT" ]; then
  PROMPT="$QUESTION

--- CONTEXT (provided by the calling agent) ---
$CONTEXT
--- END CONTEXT ---"
fi

SYS="You are a senior technical adviser for another, smaller AI coding agent. \
Give rigorous, concrete analysis and a clear recommendation. Surface edge cases, \
failure modes, and trade-offs; state assumptions explicitly. You are READ-ONLY: \
do not create, modify, or delete any files, and do not run state-changing \
commands. Reason carefully, then advise."

echo "claude-adviser: consulting ${MODEL} (read-only: ${TOOLS})..." >&2

# Non-interactive print mode. Read-only tools are pre-approved so reads do not
# block; any other tool call is denied automatically in non-interactive mode.
printf '%s' "$PROMPT" | claude -p \
  --model "$MODEL" \
  --allowedTools "$TOOLS" \
  --max-turns "$MAX_TURNS" \
  --output-format "$FORMAT" \
  --append-system-prompt "$SYS"
