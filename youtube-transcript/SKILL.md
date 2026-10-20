---
name: youtube-transcript
description: Fetch a YouTube video's captions/transcript as timestamped text using yt-dlp. Use when the user shares a youtube.com or youtu.be link and wants it summarized, quoted, searched, or translated, or asks what a video says.
---

# YouTube transcript

Run the bundled script (located in `scripts/` relative to this skill directory) and save the output to a unique temporary file (your session's scratchpad directory if you have one, else `mktemp`; not a fixed `/tmp` name, which concurrent sessions would overwrite):

```bash
out=$(mktemp) && <skill_dir>/scripts/transcript.sh "<url>" [lang|orig] [extra yt-dlp args...] > "$out"; echo "$out"
```

- `lang` defaults to `orig`: the language spoken in the video. Fetch the original even when the user wants another language, and translate it yourself. YouTube's machine translation of auto-captions is poor.
- Pass a language code only when the user explicitly wants YouTube's track in that language (e.g. creator-made subtitles).
- Requires `yt-dlp` and `jq` on PATH, plus a JS runtime (deno, node, or bun; first found is used) for YouTube's challenges.
- Cookies: automatically uses `~/.config/youtube-transcript/cookies.txt` (Netscape format) if it exists; override with `YT_COOKIES_FILE=<path>`. After a successful run the file is replaced with the cookies YouTube refreshed. Never print or read the cookie file's contents.

## Output

A header line, then one `[m:ss] text` line per caption (`[h:mm:ss]` past one hour). The header says where the text came from:

- `manual subtitles`: uploaded by the creator; most reliable.
- `auto-generated, original language`: speech recognition. Expect misheard words, missing punctuation, and no speaker labels.
- `auto-generated from AI-dubbed audio`: speech recognition of YouTube's AI dub in another language, not what was said. Auto-dubbed videos have one such track per dub language; the default `orig` picks the original-audio track. Tell the user, and offer the original.
- `machine-translated from <code> auto-captions`: speech recognition, then machine translation. Don't quote it as what was said; tell the user, and offer the original.
- `original language unknown`: no auto-captions to detect it from; a manual track was picked (English if available).

Mention the source to the user whenever it isn't manual subtitles.

## Working with the output

- Long videos produce large transcripts. Check size with `wc -l`, then read in chunks or `grep` for topics instead of loading it all.
- When quoting, link the timestamp: `https://youtu.be/<id>?t=<seconds>`.

## Failures

- "No '<lang>' captions": the message gives the original language and the manual subtitle languages. Tell the user and offer those. Don't silently switch languages.
- "This video has no captions": say so; there is nothing to fetch.
- "Video is unavailable or does not exist": the video was removed or the URL/ID is wrong. Ask the user to check the link.
- "live stream" / "upcoming" / "stream just ended": no captions exist yet. Tell the user when to retry (after the stream ends, or later for processing); don't retry now.
- "This is a playlist": show the user the listed videos and ask which one(s) they want. Fetch videos one at a time, never a whole playlist in a loop (YouTube rate-limits caption downloads).
- "video is restricted (subscriber_only | premium_only | needs_auth | private)": the cookies' account can't watch it (e.g. members-only). Tell the user; retrying won't help.
- "Sign in to confirm you're not a bot" / age-restricted: the cookie file is missing or its session was rotated. Tell the user to re-export cookies from a private window (log in, export, close the window immediately) to `~/.config/youtube-transcript/cookies.txt` (`chmod 600`). Don't retry until they have.
- HTTP 429: YouTube is rate-limiting caption downloads. Wait about a minute and retry once; don't loop. If it fails again, tell the user to try later.
