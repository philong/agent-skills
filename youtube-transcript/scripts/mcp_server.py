#!/usr/bin/env python3
"""MCP stdio server exposing the youtube-transcript skill's transcript.sh as two tools:
youtube_transcript, and youtube_transcript_read to page through transcripts too long for one result."""
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "transcript.sh")
TIMEOUT = 180
# Longest text one result may carry; MCP clients truncate or reject larger results.
MAX_CHARS = int(os.environ.get("YT_TRANSCRIPT_MAX_CHARS") or 50000)

# Every fetched transcript is saved here as <video>.<lang>.txt, shared by all server instances:
# a repeated request is answered from the file, and youtube_transcript_read pages through it.
CACHE_DIR = os.environ.get("YT_TRANSCRIPT_CACHE_DIR") or os.path.join(
    os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "youtube-transcript")
# Files older than this are refetched instead of served, and deleted on the next fetch.
CACHE_TTL = float(os.environ.get("YT_TRANSCRIPT_CACHE_DAYS") or 7) * 86400

TOOL = {
    "name": "youtube_transcript",
    "description": (
        "Fetch a YouTube video's captions as timestamped text ('[m:ss] text' lines after a header line). "
        "The header says the source: manual subtitles are reliable; auto-generated or machine-translated "
        "tracks are not what was said verbatim, so tell the user. Fetch the original language (default) "
        "and translate yourself rather than asking for YouTube's translation. Fetch one video at a time. "
        "When quoting, link https://youtu.be/<id>?t=<seconds>. Transcripts are cached for a few days, so "
        "fetching the same video again is cheap. A transcript too long for one result is returned in "
        "pages: page on or search it with youtube_transcript_read."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "youtube.com or youtu.be link, or a video id"},
            "lang": {"type": "string", "description": "'orig' (default, spoken language) or a language code "
                                                      "only when the user explicitly wants that track"},
            "refresh": {"type": "boolean", "description": "refetch even if a cached copy exists "
                                                          "(e.g. captions were added or fixed since)"},
        },
        "required": ["url"],
    },
}

READ_TOOL = {
    "name": "youtube_transcript_read",
    "description": "Read lines of a transcript fetched with youtube_transcript, or search it for a pattern.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "video": {"type": "string", "description": "the video id (or url) passed to youtube_transcript"},
            "lang": {"type": "string", "description": "the lang passed to youtube_transcript (default 'orig')"},
            "offset": {"type": "integer", "minimum": 1, "description": "first line to read (default 1)"},
            "limit": {"type": "integer", "minimum": 1,
                      "description": "maximum number of lines, or of matches with pattern "
                                     "(default: as many as fit in one result)"},
            "pattern": {"type": "string",
                        "description": "case-insensitive regular expression: return only matching lines, "
                                       "from offset on, prefixed with their line numbers"},
        },
        "required": ["video"],
    },
}


def redact(text):
    """Hide the user's home directory (and so their user name) in paths quoted by error messages."""
    home = os.path.expanduser("~")
    return text.replace(home, "~") if len(home) > 1 else text


def send(msg):
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()


class RpcError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def call(args):
    if not isinstance(args, dict):
        return "error: arguments must be an object", True
    url, lang = args.get("url"), args.get("lang") or "orig"
    if not isinstance(url, str) or not url.strip():
        return "error: a YouTube url is required", True
    if not isinstance(lang, str):
        return "error: lang must be a string", True
    url, lang = url.strip(), lang.strip() or "orig"
    # transcript.sh would forward a dash-led second argument to yt-dlp as options.
    if lang.startswith("-") or not re.fullmatch(r"[A-Za-z0-9-]+", lang):
        return f"error: invalid language code: {lang}", True
    video = video_id(url)
    path = cache_path(video, lang)
    if not args.get("refresh"):
        try:
            with open(path, encoding="utf-8") as f:
                age = time.time() - os.fstat(f.fileno()).st_mtime
                if age < CACHE_TTL:
                    return answer(video, lang, f.read(), cached=f"cached copy fetched {ago(age)} ago")
        except OSError:
            pass
    # Own process group so a timeout can stop yt-dlp too; SIGTERM (not SIGKILL)
    # lets transcript.sh's EXIT trap delete its private cookie copy.
    p = subprocess.Popen([SCRIPT, url, lang], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
                         start_new_session=True)
    try:
        out, err = p.communicate(timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGTERM)
        try:
            p.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.communicate()
        return f"error: timed out after {TIMEOUT} s", True
    if p.returncode != 0:
        return (err or out or f"exit {p.returncode}").strip(), True
    prune()
    try:
        save(path, out)
        unsaved = ""
    except OSError as e:
        unsaved = f"it could not be cached ({e.strerror}), so later pages are unavailable"
    return answer(video, lang, out, unsaved)


def answer(video, lang, text, unsaved="", cached=""):
    """The transcript, or its first page when too long for one result."""
    if len(text) <= MAX_CHARS:
        note = f"({cached}; pass refresh=true to refetch)\n" if cached else ""
        return note + text, False
    note = f"Transcript too long for one result ({len(text)} chars)"
    note += f"; {unsaved}." if unsaved else "."
    if cached:
        note += f" This is a {cached}; pass refresh=true to refetch."
    return page(video, lang, text.splitlines(), 1, None, note), False


def ago(seconds):
    if seconds < 3600:
        return f"{seconds // 60:.0f} min"
    if seconds < 86400:
        return f"{seconds // 3600:.0f} h"
    return f"{seconds // 86400:.0f} d"


def video_id(url):
    """The 11-character id in a YouTube link, or the input itself if none is found."""
    m = (re.search(r"(?:[?&]v=|youtu\.be/|/(?:shorts|embed|live|v)/)([\w-]{11})(?![\w-])", url)
         or re.fullmatch(r"([\w-]{11})", url))
    return m.group(1) if m else url


def cache_path(video, lang):
    """The cache file for a video id (or, when no id was found, the url) and a validated lang."""
    if not re.fullmatch(r"[\w-]{11}", video):
        video = "url-" + hashlib.sha256(video.encode()).hexdigest()[:16]
    return os.path.join(CACHE_DIR, f"{video}.{lang}.txt")


def save(path, text):
    """Write atomically, so another server instance never reads a half-written file."""
    os.makedirs(CACHE_DIR, mode=0o700, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".", suffix=".tmp", dir=CACHE_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise


def prune():
    """Delete cached transcripts (and leftover temp files) older than CACHE_TTL."""
    cutoff = time.time() - CACHE_TTL
    try:
        entries = list(os.scandir(CACHE_DIR))
    except OSError:
        return
    for e in entries:
        try:
            if e.is_file(follow_symlinks=False) and e.stat(follow_symlinks=False).st_mtime < cutoff:
                os.unlink(e.path)
        except OSError:
            pass


def page(video, lang, lines, offset, limit, note=""):
    """Lines offset.. of a spilled transcript, as many as fit in MAX_CHARS, between a note and a footer."""
    head = f"{note}\n" if note else ""
    budget = MAX_CHARS - len(head) - 200  # room for the footer
    end = len(lines) if limit is None else min(len(lines), offset - 1 + limit)
    body, i = [], offset - 1
    while i < end and (not body or budget >= len(lines[i]) + 1):
        body.append(lines[i])
        budget -= len(lines[i]) + 1
        i += 1
    foot = f"[lines {offset}-{i} of {len(lines)}"
    if i < len(lines):
        foot += f"; continue with youtube_transcript_read video={video}"
        foot += f" lang={lang}" if lang != "orig" else ""
        foot += f" offset={i + 1}"
    foot += "]" if i < len(lines) else "; end]"
    return head + "\n".join(body) + "\n" + foot


def search(video, lang, lines, offset, limit, rx):
    """Numbered lines offset.. matching rx, as many as fit in MAX_CHARS, then a footer."""
    hits = [n for n in range(offset, len(lines) + 1) if rx.search(lines[n - 1])]
    if not hits:
        return f"[no lines from {offset} on match {json.dumps(rx.pattern)}]"
    budget = MAX_CHARS - 300  # room for the footer
    body = []
    for n in hits[:limit]:
        row = f"{n}: {lines[n - 1]}"
        if body and budget < len(row) + 1:
            break
        body.append(row)
        budget -= len(row) + 1
    foot = f"[{len(body)} of {len(hits)} matching lines from line {offset} on"
    if len(body) < len(hits):
        foot += f"; continue with youtube_transcript_read video={video}"
        foot += f" lang={lang}" if lang != "orig" else ""
        foot += f" pattern={json.dumps(rx.pattern)} offset={hits[len(body)]}"
    foot += "]" if len(body) < len(hits) else "; end]"
    return "\n".join(body) + "\n" + foot


def read(args):
    if not isinstance(args, dict):
        return "error: arguments must be an object", True
    video, lang = args.get("video"), args.get("lang") or "orig"
    offset, limit, pattern = args.get("offset", 1), args.get("limit"), args.get("pattern")
    if not isinstance(video, str) or not isinstance(lang, str):
        return "error: video and lang must be strings", True
    if pattern is not None and not isinstance(pattern, str):
        return "error: pattern must be a string", True
    video, lang = video_id(video.strip()), lang.strip() or "orig"
    if not re.fullmatch(r"[A-Za-z0-9-]+", lang):
        return f"error: invalid language code: {lang}", True
    for name, v in (("offset", offset), ("limit", limit)):
        if v is not None and (type(v) is not int or v < 1):
            return f"error: {name} must be a positive integer", True
    try:
        rx = re.compile(pattern, re.IGNORECASE) if pattern else None
    except re.error as e:
        return f"error: invalid pattern: {e}", True
    try:
        with open(cache_path(video, lang), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        return f"error: no saved transcript for {video} (lang {lang}); fetch it with youtube_transcript", True
    if offset > len(lines):
        return f"error: offset {offset} is past the end ({len(lines)} lines)", True
    if rx:
        return search(video, lang, lines, offset, limit, rx), False
    return page(video, lang, lines, offset, limit), False


def handle(method, params):
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "youtube-transcript", "version": "1.0"}}
    if method == "tools/list":
        return {"tools": [TOOL, READ_TOOL]}
    if method == "tools/call":
        tools = {TOOL["name"]: call, READ_TOOL["name"]: read}
        if params.get("name") not in tools:
            raise RpcError(-32602, "unknown tool")
        text, err = tools[params["name"]](params.get("arguments") or {})
        return {"content": [{"type": "text", "text": redact(text)}], "isError": err}
    if method == "ping":
        return {}
    raise RpcError(-32601, f"no method {method}")


def main():
    prune()
    for line in sys.stdin:
        try:
            req = json.loads(line)
        except ValueError:
            continue
        if not isinstance(req, dict):
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}})
            continue
        rid = req.get("id")
        if rid is None:  # notification
            continue
        try:
            resp = {"result": handle(req.get("method"), req.get("params") or {})}
        except RpcError as e:
            resp = {"error": {"code": e.code, "message": str(e)}}
        except Exception as e:  # keep serving after a bad request or a failed launch
            resp = {"error": {"code": -32603, "message": redact(f"{type(e).__name__}: {e}")}}
        send({"jsonrpc": "2.0", "id": rid, **resp})


if __name__ == "__main__":
    main()
