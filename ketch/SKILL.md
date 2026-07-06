---
name: ketch
description: >-
  CLI tool for web search, scraping URLs to markdown, public-code search, and library docs.
  Trigger on any web research or when given a URL to read.
  Basic usage: `ketch search "<query>" --scrape`, `ketch scrape <reddit_url>.json --raw`
  **Always** read the skill before attempting to call ketch
---

# ketch — web search/scrape CLI

`ketch` command is configured and available on PATH.

```sh
❯ ketch --help
ketch is a blazing fast CLI for agentic search and scrape workflows. Search the web, scrape pages to clean markdown, or do both in one shot.

Usage:
  ketch [command] <flags> [arguments...]

Available Commands:
  code        Search code across open-source repositories
  crawl       Crawl a site and extract pages
  docs        Search library documentation
  scrape      Scrape URLs and extract clean markdown
  search      Search the web and return results

Use "ketch [command] --help" for more information about a command.
```

## Usage

```sh
# web search, compact url\ttitle\tsnippet
ketch search "<query>" --minimal --limit 20

# URL → clean markdown
ketch scrape <url>

# In case of Reddit, **always** fetch raw JSON
# **Never** attempt regular Reddit URL. Otherwise, you'll get cookie consent text instead of actual content
ketch scrape <reddit_url>.json --raw

# search + read top hits in one shot
ketch search "<query>" --scrape

# real usage across public repos
ketch code "<query>" --lang c

# current library docs
ketch docs "<query>"
```

Workflow: `search --minimal --limit 20` to triage, then `scrape` only the URLs that matter.

Flags: `--limit N`, `--max-chars N` (cap output), `--json` (parse), `--minimal`
(triage). Pages cached 72h. `ketch <cmd> --help` for more.
