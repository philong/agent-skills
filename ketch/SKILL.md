---
name: ketch
description: >-
  CLI tool for web search, scraping URLs to markdown, public-code search, and library docs.
  Trigger on any web research or when given a URL to read.
  Basic usage: `ketch search "<query>" --minimal`, `ketch scrape <url> --max-chars 6000 --trim`, `ketch scrape <reddit_url>.json --raw`
  **Always** read the skill before attempting to call ketch
---

# ketch — web search/scrape CLI

`ketch` command is configured and available on PATH.

`ketch --help` lists every command, including `crawl` for reading a whole site. `ketch <cmd> --help` lists its flags.

## Usage

```sh
# web search, compact url\ttitle\tsnippet
ketch search "<query>" --minimal --limit 20

# URL → text, capped: an uncapped page can cost ~25k tokens
ketch scrape <url> --max-chars 6000 --trim

# Reddit threads: **always** fetch the raw JSON. The regular URL looks fine but can silently leave out the comments
# Blocked or "Prove your humanity" → ketch needs logged-in Reddit cookies (`cookie_file` in `ketch config`)
# jq keeps the post, then each comment as [depth] author (score): text; without jq, drop the pipe
ketch scrape <reddit_url>.json --raw | jq -r '.. | objects | select(.kind == "t3" or .kind == "t1") | .data |
  if .title then "# \(.title)\n\(.author) (\(.score)) \(.url)\n\(.selftext)\n" else "[\(.depth)] \(.author) (\(.score)): \(.body)\n" end'

# search + read top hits in one shot (the cap is per page)
ketch search "<query>" --scrape --limit 3 --max-chars 6000 --trim

# real usage across public repos
ketch code "<query>" --lang c

# current library docs
ketch docs "<query>"
```

Workflow: `search --minimal --limit 20` to triage, then `scrape` only the URLs that matter.

Cap every page you haven't seen (`--max-chars` 4000–8000). If the part you need was cut, raise the cap or
extract it with `--select "<css selector>"`. Drop `--trim` when you need links or code formatting.

Other flags: `--json` (parse), `--minimal` (triage). Pages cached 72h.
