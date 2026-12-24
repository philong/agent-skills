# agent-skills

Personal collection of agent skills compatible with [skills.sh](https://skills.sh/).

## Install

Install all skills:

```bash
npx skills add philong/agent-skills
```

Install a specific skill:

```bash
npx skills add philong/agent-skills --skill <name>
```

## Skills

- `consult` — Ask an external model (Gemini by default, or Claude) for read-only advice (requires `consult-gemini` and/or `consult-claude`).
- `consult-claude` — Ask Claude for read-only architectural/debugging advice.
- `consult-gemini` — Ask Gemini for read-only architectural/debugging advice.
- `dependency-updates` — Update project dependencies in any ecosystem (npm, Gradle, Maven, Python, Cargo, Go, ...), one confirmed commit at a time.
- `glab-issue` — Fetch and analyze GitLab issues.
- `glab-mr` — Review and analyze GitLab merge requests. Adapted from [Cline's PR review workflow](https://github.com/cline/cline/blob/main/.clinerules/workflows/pr-review.md) (Apache 2.0).
- `i-have-adhd` — Shape responses for ADHD-friendly actionability. Rules copied from the "Output style" snippet in [ayghri/i-have-adhd](https://github.com/ayghri/i-have-adhd/blob/main/INSTALL.md) (MIT).
- `ketch` — Web search, URL scraping, public-code search, and library docs via `ketch`. A short cheat sheet; for the full research guide, use [ketch's own skill](https://github.com/1broseidon/ketch/tree/main/skills/ketch) instead (same name, so install only one).
- `resolving-merge-conflicts` — Resolve in-progress git merge/rebase conflicts. Copied from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT), where it has since been removed; set to manual invocation only.
- `review-code` — Comprehensive code review (security, performance, quality, architecture, tests). Adapted from the [GitHub Docs "Review code" prompt](https://github.com/github/docs/blob/main/content/copilot/tutorials/customization-library/prompt-files/review-code.md) (CC BY 4.0).
- `subfpsfix` — Detect and fix FPS-related timing drift in SRT subtitles.
- `subrename` — Rename SRT subtitle files to match MKV video files.
- `subresync` — Resync SRT subtitle timings with iterative offset adjustments.
- `video-transcript` — Fetch timestamped video captions/subtitles via `yt-dlp`.

## Requirements

Install only what the skills you use need:

| Skill | Needs on `PATH` |
| --- | --- |
| `consult-claude` | [`claude`](https://code.claude.com/docs) |
| `consult-gemini` | [`agy`](https://antigravity.google) (Antigravity CLI) |
| `dependency-updates` | your project's package manager |
| `glab-issue`, `glab-mr` | [`glab`](https://gitlab.com/gitlab-org/cli), authenticated |
| `ketch` | [`ketch`](https://github.com/1broseidon/ketch); `jq` for Reddit threads |
| `subfpsfix`, `subrename`, `subresync` | `python3` |
| `video-transcript` | `python3`, [`yt-dlp`](https://github.com/yt-dlp/yt-dlp) |

## License

[MIT](LICENSE), except these skills, which carry their upstream license in their own folder:

- `glab-mr`: Apache 2.0
- `i-have-adhd`, `resolving-merge-conflicts`: MIT
- `review-code`: CC BY 4.0
