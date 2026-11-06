---
name: video-transcript
description: Fetch a video's captions/subtitles as timestamped text from any site yt-dlp supports (Vimeo, TED, Dailymotion, PeerTube, broadcaster and news sites, pages with embedded video, ...). Use when the user shares a video link and wants it summarized, quoted, searched, or translated, or asks what a video says. For YouTube links, prefer the youtube-transcript skill if it is installed.
---

# Video transcript

Run the bundled script (located in `scripts/` relative to this skill directory) and save the output to a unique temporary file (your session's scratchpad directory if you have one, else `mktemp`; not a fixed `/tmp` name, which concurrent sessions would overwrite):

```bash
out=$(mktemp) && <skill_dir>/scripts/transcript.py "<url>" [lang|orig] [extra yt-dlp args...] > "$out"; echo "$out"
```

- `lang` defaults to `orig`: the language spoken in the video. Fetch the original even when the user wants another language, and translate it yourself; machine-translated caption tracks are poor.
- Pass a language code only when the user explicitly wants the site's track in that language (e.g. creator-made subtitles). Codes match case-insensitively and by base language (`pt` finds `pt-br`).
- Only captions the site publishes are fetched; there is no speech-to-text. Most sites have captions on some videos only, and many have none.
- Requires `python3` and `yt-dlp` on PATH. `ffmpeg` is needed only for rare caption formats (the error says so). A JS runtime (deno, node, or bun) is used for YouTube's challenges if found.
- Cookies: automatically uses every `*.txt` Netscape cookie file in `~/.config/video-transcript/` (e.g. one export per site); override with `VIDEO_TRANSCRIPT_COOKIES=<file or directory>`. After a successful run, each file is updated with the cookies its sites refreshed. Never print or read the cookie files' contents.

## Output

A header line, then one `[m:ss] text` line per caption (`[h:mm:ss]` past one hour). The header says where the text came from:

- `manual subtitles`: published by the creator or site; most reliable.
- `auto-generated, original language`: speech recognition. Expect misheard words, missing punctuation, and no speaker labels.
- `auto-generated from AI-dubbed audio`: speech recognition of an AI dub in another language, not what was said (YouTube). Tell the user, and offer the original.
- `machine-translated from <code> auto-captions`: speech recognition, then machine translation. Don't quote it as what was said; tell the user, and offer the original.
- `original language unknown`: the site doesn't say what language is spoken; a manual track was picked (English if available), else an auto-generated one.

Mention the source to the user whenever it isn't manual subtitles.

## Working with the output

- Long videos produce large transcripts. Check size with `wc -l`, then read in chunks or `grep` for topics instead of loading it all.
- When quoting, give the timestamp. Link it only where the site supports that: YouTube `?t=<seconds>`, Vimeo `#t=<seconds>s`.

## Failures

- "No '<lang>' captions": the message gives the original language and the available tracks. Tell the user and offer those. Don't silently switch languages.
- "yt-dlp found no captions for this video": the video has none, or yt-dlp doesn't extract that site's captions. Say so; there is nothing to fetch.
- "Unsupported URL" / "Unable to download webpage" / HTTP 404: yt-dlp can't find a video at that link. Ask the user to check it, or for the direct video page rather than a listing or home page.
- "live stream" / "upcoming" / "stream just ended": no captions exist yet. Tell the user when to retry (after the stream ends, or later for processing); don't retry now.
- "This is a playlist": show the user the listed entries and ask which one(s) they want. Fetch videos one at a time, never a whole playlist in a loop (sites rate-limit caption downloads).
- "video is restricted" / "only works when logged-in" / "Use --cookies": the site needs an account that can watch the video. Tell the user to export that site's cookies from a private window (log in, export, close the window immediately) into a `.txt` file in `~/.config/video-transcript/` (e.g. `vimeo.txt`, `chmod 600`). Don't retry until they have.
- "Sign in to confirm you're not a bot" (YouTube): there are no YouTube cookies, or their session was rotated. Tell the user to re-export youtube.com cookies from a private window (log in, export, close the window immediately) into a `.txt` file in `~/.config/video-transcript/` (e.g. `youtube.txt`, `chmod 600`). Don't retry until they have.
- Geo-restriction ("not available in your country"): tell the user; retrying won't help.
- HTTP 429: the site is rate-limiting. Wait about a minute and retry once; don't loop. If it fails again, tell the user to try later.

## MCP server

`scripts/mcp_server.py` is an MCP stdio server exposing the script as one tool, `video_transcript`, which caches transcripts (`~/.cache/video-transcript`, 7 days) and pages or searches those too long for one result. Settings: `VIDEO_TRANSCRIPT_MAX_CHARS`, `VIDEO_TRANSCRIPT_CACHE_DIR`, `VIDEO_TRANSCRIPT_CACHE_DAYS`.
