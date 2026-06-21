#!/usr/bin/env bash
# gemini-adviser: delegate a hard reasoning / deep-analysis task to Gemini via Antigravity CLI (agy)
# in READ-ONLY print mode, returning the analysis on stdout.
#
# Usage:
#   ./consult.sh "your question, optionally with @path/to/file references"
#   some-command | ./consult.sh "analyse the piped context"
#   ./consult.sh "review this plan" < plan.md
#
# Env overrides:
#   GEMINI_ADVISER_MODEL  default: Gemini 3.5 Flash (High)

set -euo pipefail

MODEL="${GEMINI_ADVISER_MODEL:-Gemini 3.5 Flash (High)}"

if ! command -v agy >/dev/null 2>&1; then
  echo "gemini-adviser: 'agy' (Antigravity CLI) not found on PATH." >&2
  echo "  install/configure the Antigravity CLI and ensure 'agy' is on PATH, then retry." >&2
  echo "  verify with: agy --version" >&2
  exit 127
fi

QUESTION="$*"
if [ -z "${QUESTION// /}" ]; then
  echo "gemini-adviser: no question provided." >&2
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
SYS="You are a senior technical adviser for another, smaller AI coding agent. \
Give rigorous, concrete analysis and a clear recommendation. Surface edge cases, \
failure modes, and trade-offs; state assumptions explicitly. You are READ-ONLY: \
do not create, modify, or delete any files, and do not run state-changing \
commands. Reason carefully, then advise."

PROMPT="$SYS

User Question:
$QUESTION"

if [ -n "$CONTEXT" ]; then
  PROMPT="$PROMPT

--- CONTEXT (provided by the calling agent) ---
$CONTEXT
--- END CONTEXT ---"
fi

echo "gemini-adviser: consulting ${MODEL} (read-only)..." >&2

# Run in print mode (non-interactive) using agy
agy --model "$MODEL" -p "$PROMPT"
