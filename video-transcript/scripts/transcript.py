#!/usr/bin/env python3
"""Usage: transcript.py <video-url> [lang|orig] [extra yt-dlp args...]

Fetches a video's captions from any site yt-dlp supports. lang defaults to "orig": the
language spoken in the video. Prints a header describing the track, then one "[m:ss] text"
line per caption ("[h:mm:ss]" past one hour).
"""
import glob
import html
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

# Subtitle "languages" that hold chat or comments, not speech.
NOT_SPEECH = {"live_chat", "rechat", "danmaku", "comments"}
# Formats parse() reads, most structured first; "best" is the track's best other format,
# which is converted to SRT if parse() can't read it.
SUB_FORMATS = "json3/vtt/srt/ttml/dfxp/ass/ssa/best"
PARSED = {"json3", "vtt", "srt", "ttml", "dfxp", "xml", "ass", "ssa"}


class Fail(Exception):
    """A message for the user; exits 1."""


def main(argv):
    if not argv:
        print(f"Usage: {os.path.basename(sys.argv[0])} <video-url> [lang|orig] [extra yt-dlp args...]",
              file=sys.stderr)
        return 2
    url, rest = argv[0], argv[1:]
    # A leading dash means yt-dlp args follow with no language given.
    lang = "orig"
    if rest and not rest[0].startswith("-"):
        lang = rest.pop(0)
    if not re.fullmatch(r"[\w-]+", lang):
        print(f"Invalid language code: {lang}", file=sys.stderr)
        return 2
    if not shutil.which("yt-dlp"):
        print("Missing dependency: yt-dlp", file=sys.stderr)
        return 1
    # SIGTERM (sent on timeouts) unwinds normally, so the private cookie copy is deleted.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    with tempfile.TemporaryDirectory() as tmp:
        try:
            print(fetch(url, lang, rest, tmp), end="")
        except Fail as e:
            print(e, file=sys.stderr)
            return 1
    return 0


def fetch(url, lang, extra, tmp):
    # yt-dlp takes one cookie file and rewrites it on exit, so hand it a private merge
    # of the user's files; the refreshed cookies go back to them only after a successful run.
    cookies = os.environ.get("VIDEO_TRANSCRIPT_COOKIES") or os.path.join(
        os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "video-transcript")
    jar = os.path.join(tmp, "cookies.txt")
    owners = merge_cookies(cookie_files(cookies), jar)
    common = ["-q", "--skip-download", "--ignore-no-formats-error"]
    if owners:
        common += ["--cookies", jar]
    # YouTube's JS challenges need a runtime; yt-dlp only enables deno by default.
    rt = next((r for r in ("deno", "node", "bun") if shutil.which(r)), None)
    if rt:
        common += ["--js-runtimes", rt]
    common += extra

    # 1. Extract metadata once and pick the track.
    # --no-playlist: a video URL that also names a playlist fetches only the video.
    # --flat-playlist: a playlist URL lists its entries without extracting each one.
    # Warnings are kept: a bot check can show up only as a warning, with stub metadata.
    info_path = os.path.join(tmp, "info.json")
    out, warnings = ytdlp(common + ["--no-playlist", "--flat-playlist", "-J", "--", url])
    try:
        info = json.loads(out or "null")
    except ValueError:
        info = None
    if not isinstance(info, dict):
        raise Fail("yt-dlp returned no metadata for this URL.")
    if info.get("_type") == "playlist":
        entries = info.get("entries") or []
        lines = [f"This is a playlist ({info.get('title') or 'untitled'}, {len(entries)} entries), "
                 "not a video. Pass a single video URL, e.g.:"]
        lines += [f"  {e.get('url') or e.get('webpage_url') or e.get('id')}  {e.get('title') or ''}".rstrip()
                  for e in entries[:5] if isinstance(e, dict)]
        raise Fail("\n".join(lines))
    with open(info_path, "w", encoding="utf-8") as f:
        f.write(out)

    bot = None
    if re.search(r"confirm you.re not a bot", warnings):
        bot = bot_check(cookies, owners)
    kind, track, orig = pick(info, lang, bot)

    # 2. Download only the chosen track, reusing the extracted metadata.
    path = download(common, info_path, kind, track, tmp, convert=False)
    ext = path.rsplit(".", 1)[-1].lower()
    if ext not in PARSED:
        if not shutil.which("ffmpeg"):
            raise Fail(f"The captions are in {ext} format, which needs ffmpeg on PATH to convert.")
        os.unlink(path)
        path = download(common, info_path, kind, track, tmp, convert=True)
        ext = "srt"
    with open(path, "rb") as f:
        cues = parse(ext, f.read(), auto=kind != "manual")

    code = track[:-5] if kind in ("auto", "dubbed") and track.endswith("-orig") else track
    if kind == "manual" and info.get("extractor_key") == "Youtube":
        code = re.sub(r"-[\w-]{11}$", "", code)  # named track: language plus an id
    if kind == "manual":
        name = (info["subtitles"][track][0] or {}).get("name") or ""
        desc = "manual subtitles" + (f' "{name}"' if name and name != track else "")
        desc += "" if orig else "; original language unknown"
    elif kind == "auto":
        desc = "auto-generated, original language" if orig else "auto-generated; original language unknown"
    elif kind == "dubbed":
        desc = f"auto-generated from AI-dubbed audio; original language: {orig}"
    else:
        desc = f"machine-translated from {orig} auto-captions"
    lines = [f"[Transcript language: {code} — {desc}]", ""]
    lines += [f"[{stamp(s)}] {t}" for s, t in cues]
    if len(lines) == 2:
        raise Fail(f"The '{code}' captions are empty.")

    if owners:
        write_back(owners, jar)
    return "\n".join(lines) + "\n"


def cookie_files(source):
    """The Netscape cookie files to use: source itself, or the *.txt files in a source directory."""
    if os.path.isdir(source):
        return sorted(glob.glob(os.path.join(glob.escape(source), "*.txt")))
    return [source] if os.path.isfile(source) else []


def cookie_key(line):
    """(domain, path, name) of a Netscape cookie line, or None for comments and blank lines."""
    f = line.split("\t")
    if len(f) != 7:
        return None
    domain = f[0]
    if domain.startswith("#HttpOnly_"):
        domain = domain[len("#HttpOnly_"):]
    elif domain.startswith("#"):
        return None
    return domain.lower(), f[2], f[5]


def merge_cookies(files, jar):
    """Write the cookies of all files to jar; return {file: its lines} for write_back,
    leaving out unreadable files and files with no cookies."""
    owners = {}
    with open(os.open(jar, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as out:
        out.write("# Netscape HTTP Cookie File\n")
        for path in files:
            try:
                with open(path, encoding="utf-8") as f:
                    lines = f.read().splitlines()
            except (OSError, UnicodeDecodeError):
                continue
            cookies = [l for l in lines if cookie_key(l)]
            if cookies:
                owners[path] = lines
                out.write("\n".join(cookies) + "\n")
    return owners


def write_back(owners, jar):
    """Persist cookies the sites refreshed during this run, so sessions last longer: each
    file gets its cookies' new values, loses those the site deleted, and gains new cookies
    for the domains it holds. Atomic replace: a concurrent run never reads a half-written
    file. Failure to write back (read-only file or directory) is not an error."""
    try:
        with open(jar, encoding="utf-8") as f:
            fresh = {k: l for l in f.read().splitlines() if (k := cookie_key(l))}
    except (OSError, UnicodeDecodeError):
        return
    if not fresh:
        return
    held = {path: {cookie_key(l) for l in lines} - {None} for path, lines in owners.items()}

    def owner(domain):
        """The file holding cookies for the closest domain to a new cookie's."""
        d = domain.lstrip(".")
        best, score = None, 0
        for path, keys in held.items():
            for k in keys:
                h = k[0].lstrip(".")
                if (d == h or d.endswith("." + h) or h.endswith("." + d)) and min(len(d), len(h)) > score:
                    best, score = path, min(len(d), len(h))
        return best

    known = set().union(*held.values())
    added = {}
    for k, l in fresh.items():
        if k not in known and (path := owner(k[0])):
            added.setdefault(path, []).append(l)
    for path, lines in owners.items():
        new = [fresh.get(k, "") if (k := cookie_key(l)) else l for l in lines]
        new = [l for l in new if l] + added.get(path, [])
        if new == [l for l in lines if l]:
            continue
        try:
            fd, tmp = tempfile.mkstemp(prefix=os.path.basename(path) + ".", dir=os.path.dirname(path))
        except OSError:
            continue
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write("\n".join(new) + "\n")
            os.replace(tmp, path)
        except OSError:
            os.unlink(tmp)


def bot_check(source, owners):
    """The message for YouTube's bot check, which only cookies of a logged-in session pass."""
    msg = "YouTube says \"Sign in to confirm you're not a bot\""
    held = [path for path, lines in owners.items()
            if any((k := cookie_key(l)) and re.search(r"(^|\.)youtube\.com$", k[0]) for l in lines)]
    if held:
        return f"{msg}: the YouTube session in {', '.join(held)} has expired. " \
               "Re-export cookies from a logged-in browser session."
    where = f"a .txt file in {source}" if os.path.isdir(source) or not os.path.splitext(source)[1] else source
    return f"{msg}, and there are no YouTube cookies. Export cookies from a logged-in browser session to {where}."


def ytdlp(args):
    """(stdout, stderr) of yt-dlp; on failure its error messages, without warnings, become a Fail."""
    p = subprocess.run(["yt-dlp"] + args, stdin=subprocess.DEVNULL, capture_output=True,
                       encoding="utf-8", errors="replace")
    if p.returncode != 0:
        errors = "\n".join(l for l in p.stderr.splitlines() if not l.startswith("WARNING:")).strip()
        raise Fail(errors or f"yt-dlp failed (exit {p.returncode}).")
    return p.stdout, p.stderr


def download(common, info_path, kind, track, tmp, convert):
    flag = "--write-subs" if kind == "manual" else "--write-auto-subs"
    # --sub-langs takes regular expressions.
    args = common + ["--no-warnings", "--load-info-json", info_path, flag, "--sub-langs", re.escape(track),
                     "--sub-format", SUB_FORMATS, "-o", os.path.join(tmp, "sub")]
    ytdlp(args + (["--convert-subs", "srt"] if convert else []))
    files = sorted(glob.glob(os.path.join(glob.escape(tmp), "sub.*")))
    if not files:
        raise Fail(f"yt-dlp did not write the '{track}' captions.")
    return files[0]


def base(code):
    return re.split(r"[-_]", code, maxsplit=1)[0].lower()


def pick(info, lang, bot=None):
    """(kind, track, original language or None); kind is manual | auto | dubbed | translated.
    bot: the bot-check message, reported if the video has no tracks."""
    subs = {k: v for k, v in (info.get("subtitles") or {}).items() if k not in NOT_SPEECH and v}
    auto = {k: v for k, v in (info.get("automatic_captions") or {}).items() if v}

    def best(want):
        """Best manual track for a language: exact code, then region variants (en-US), then
        other variants and named tracks (en-<id>), then the bare language for a regional
        request; a track named "Standard" wins ties."""
        w = want.lower()

        def rank(k):
            kl = k.lower()
            if kl == w:
                r = 0
            elif kl.startswith(w + "-") or kl.startswith(w + "_"):
                r = 1 if re.fullmatch(r"[a-z]{2,3}[-_][a-z]{2}", kl) else 2
            elif base(k) == base(w):
                r = 3
            else:
                return None
            name = (subs[k][0] or {}).get("name") or ""
            return r, not re.search("standard", name, re.I)

        ranked = sorted((rank(k), k) for k in subs if rank(k))
        return ranked[0][1] if ranked else None

    def find_auto(code):
        """Auto track with this code, ignoring case."""
        return next((k for k in auto if k.lower() == code.lower()), None)

    # YouTube: the auto track ending in "-orig" is speech recognition in the spoken
    # language; auto-dubbed videos have one per audio language, so pick the one
    # matching the original audio (language_preference 10), else the video language.
    audio = next((f.get("language") for f in info.get("formats") or []
                  if (f.get("language_preference") or 0) >= 10 and f.get("language")), None)
    audio = audio or info.get("language")
    origs = [k[:-5] for k in auto if k.endswith("-orig")]
    orig = None
    if origs:
        same = [o for o in origs if audio and base(o) == base(audio)]
        orig = sorted(same, key=lambda o: o != audio)[0] if same else origs[0]
    orig = orig or audio
    if not orig and len(auto) == 1:
        orig = next(iter(auto))  # elsewhere a lone auto track is in the spoken language
    # The video language often carries a region (fr-FR) that the tracks lack (fr):
    # report the base code when only it has tracks.
    codes = {k.lower() for k in subs} | {k.lower().removesuffix("-orig") for k in auto}
    if orig and orig.lower() not in codes and base(orig) in codes:
        orig = base(orig)

    if not subs and not auto:
        none(info, bot)
    want = orig if lang == "orig" else lang
    if want is None:
        # Original language unknown: a manual track (English if available), else an auto one.
        if subs:
            return "manual", best("en") or sorted(subs)[0], None
        return "auto", sorted(auto)[0], None
    if m := best(want):
        return "manual", m, orig
    if k := find_auto(want + "-orig"):
        return ("auto" if base(want) == base(orig or want) else "dubbed"), k, orig
    k = find_auto(want) or next((a for a in sorted(auto) if base(a) == base(want)), None)
    if k:
        return ("auto" if not orig or base(k) == base(orig) else "translated"), k, orig
    manual = ", ".join(sorted(subs)) or "none"
    if len(auto) > 15:
        autos = f"auto-generated captions can be machine-translated to {len(auto)} languages; pass a code or 'orig'"
    else:
        autos = "auto-generated captions: " + (", ".join(sorted(auto)) or "none")
    raise Fail(f"No '{lang}' captions. Original language: {orig or 'unknown'}. "
               f"Manual subtitles: {manual}; {autos}.")


def none(info, bot=None):
    """Explain why the video has no caption tracks."""
    if bot:
        raise Fail(bot)
    live = info.get("live_status")
    availability = info.get("availability")
    if live == "is_live":
        raise Fail("No captions: the video is a live stream. Captions, if any, only become "
                   "available after the stream ends.")
    if live == "is_upcoming":
        raise Fail("No captions: the video is an upcoming premiere or stream that hasn't started yet.")
    if live == "post_live":
        raise Fail("No captions yet: the stream just ended and is still being processed. Try again later.")
    if not info.get("formats") and availability in ("subscriber_only", "premium_only", "needs_auth", "private"):
        raise Fail(f"No captions available: video is restricted ({availability}). "
                   "The cookies' account must have access.")
    site = info.get("extractor_key") or info.get("extractor") or "this site"
    if site == "Youtube" and not info.get("channel_id"):
        # A removed or nonexistent YouTube video yields a stub with no channel.
        raise Fail("Video is unavailable or does not exist.")
    raise Fail(f"yt-dlp found no captions for this video ({site}): either it has none, "
               "or yt-dlp doesn't extract this site's captions.")


def parse(ext, data, auto=False):
    """[(start seconds, text)] in time order, one entry per non-empty caption.
    auto: the track is speech recognition (see parse_cues)."""
    text = data.decode("utf-8-sig", errors="replace")
    if ext == "json3":
        try:
            cues = [((e.get("tStartMs") or 0) / 1000, "".join(s.get("utf8", "") for s in e["segs"]))
                    for e in json.loads(text).get("events") or [] if e.get("segs")]
        except (ValueError, AttributeError, TypeError) as e:
            raise Fail(f"Could not parse the captions: {e}")
    elif ext in ("vtt", "srt"):
        cues = parse_cues(text, auto)
    elif ext in ("ass", "ssa"):
        cues = parse_ass(text)
    else:
        cues = parse_ttml(data)
    out = []
    for s, t in sorted(cues, key=lambda c: c[0]):
        t = " ".join(t.split())
        if t:
            out.append((s, t))
    return out


def clock(t):
    """Seconds in [h:]mm:ss[.,]fff."""
    parts = t.strip().replace(",", ".").split(":")
    return sum(float(p) * 60 ** i for i, p in enumerate(reversed(parts)))


def parse_cues(text, auto=False):
    """WebVTT and SRT cues, each cue's lines joined by newlines. Roll-up captions repeat
    the previous cue's last lines at the top of each cue; those are dropped. Auto-generated
    tracks also have cues that only repeat, so there any line of the previous cue is dropped;
    elsewhere a cue that repeats the previous one whole is kept: it was said twice."""
    # Line by line rather than by blank-line-separated blocks: some sites omit the blank
    # line or fill it with non-breaking spaces. A cue's text runs from its timing line
    # to the next blank or timing line; text outside cues (header, NOTE, STYLE) is skipped.
    timed = []  # [start, [raw lines]]
    reading = False
    for line in text.splitlines():
        if m := re.match(r"\s*((?:\d+:)?\d{1,2}:\d{2}(?:[.,]\d+)?)\s*-->", line):
            if reading and timed[-1][1] and timed[-1][1][-1].strip().isdigit():
                timed[-1][1].pop()  # an SRT cue number with no blank line before it
            timed.append([clock(m.group(1)), []])
            reading = True
        elif not line.strip():
            # A whitespace-only line opening a cue is padding (YouTube), not the cue's end.
            if line == "" or timed and timed[-1][1]:
                reading = False
        elif reading:
            timed[-1][1].append(line)
    cues, prev = [], []
    for start, lines in timed:
        body = [l for l in map(clean, lines) if l]
        if auto:
            kept = [l for l in body if l not in prev]
        else:
            n = next((n for n in range(len(body) - 1, 0, -1) if prev[-n:] == body[:n]), 0)
            kept = body[n:]
        cues.append((start, "\n".join(kept)))
        prev = body
    return cues


def clean(line):
    """Caption text without markup: a WebVTT voice span becomes "Name: "."""
    line = re.sub(r"<v(?:\.[\w.-]+)?\s+([^>]+)>", r"\1: ", line)
    # Only caption tags and inline timestamps: other "<...>" is text ("a < b and c > d").
    line = re.sub(r"</?(?:c|i|b|u|s|v|lang|ruby|rt|font|span|br)\b[^>]*>|<\d+:\d\d[^>]*>|\{\\[^}]*\}",
                  "", line, flags=re.I)
    return html.unescape(line).strip()


def parse_ass(text):
    cues, fmt, events = [], None, False
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("["):
            events = line.lower() == "[events]"
        elif events and line.lower().startswith("format:"):
            fmt = [f.strip().lower() for f in line[7:].split(",")]
        elif events and fmt and line.lower().startswith("dialogue:"):
            fields = line[9:].split(",", len(fmt) - 1)
            if len(fields) != len(fmt) or "start" not in fmt:
                continue
            t = re.sub(r"\{[^}]*\}", "", fields[-1])
            t = t.replace("\\N", "\n").replace("\\n", "\n").replace("\\h", " ")
            try:
                cues.append((clock(fields[fmt.index("start")]), t))
            except ValueError:
                pass
    return cues


def parse_ttml(data):
    """TTML / DFXP: one cue per <p>."""
    try:
        root = ET.fromstring(data)
    except ET.ParseError as e:
        raise Fail(f"Could not parse the captions: {e}")

    def attr(el, name):
        """An attribute by local name, in any namespace."""
        return next((v for k, v in el.attrib.items() if k.rsplit("}", 1)[-1] == name), None)

    ticks = float(attr(root, "tickRate") or 0) or None
    fps = float(attr(root, "frameRate") or 30)

    def seconds(t):
        t = t.strip()
        if m := re.fullmatch(r"([\d.]+)(h|ms|m|s|f|t)", t):
            n, unit = float(m.group(1)), m.group(2)
            return n * {"h": 3600, "m": 60, "s": 1, "ms": 0.001, "f": 1 / fps, "t": 1 / (ticks or 10_000_000)}[unit]
        parts = t.split(":")
        if len(parts) == 4:  # hh:mm:ss:frames
            return clock(":".join(parts[:3])) + float(parts[3]) / fps
        return clock(t)

    def text(el):
        out = el.text or ""
        for child in el:
            out += "\n" if child.tag.rsplit("}", 1)[-1] == "br" else text(child)
            out += child.tail or ""
        return out

    cues = []
    for p in root.iter():
        if p.tag.rsplit("}", 1)[-1] != "p":
            continue
        begin = attr(p, "begin") or next((attr(e, "begin") for e in p.iter() if attr(e, "begin")), None)
        if begin is None:
            continue
        try:
            cues.append((seconds(begin), text(p)))
        except ValueError:
            pass
    return cues


def stamp(seconds):
    s = int(seconds)
    if s >= 3600:
        return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"
    return f"{s // 60}:{s % 60:02d}"


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
