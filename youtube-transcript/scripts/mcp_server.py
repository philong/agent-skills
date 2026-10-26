#!/usr/bin/env python3
"""MCP stdio server exposing the youtube-transcript skill's transcript.sh as two tools:
youtube_transcript, and youtube_transcript_read to page through transcripts too long for one result."""
import atexit
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "transcript.sh")
TIMEOUT = 180
# Longest text one result may carry; MCP clients truncate or reject larger results.
MAX_CHARS = int(os.environ.get("YT_TRANSCRIPT_MAX_CHARS") or 50000)

# Transcripts over MAX_CHARS are saved here until the server exits, keyed by (video, lang);
# youtube_transcript_read serves only these files.
spill_dir = None
spilled = {}

TOOL = {
    "name": "youtube_transcript",
    "description": (
        "Fetch a YouTube video's captions as timestamped text ('[m:ss] text' lines after a header line). "
        "The header says the source: manual subtitles are reliable; auto-generated or machine-translated "
        "tracks are not what was said verbatim, so tell the user. Fetch the original language (default) "
        "and translate yourself rather than asking for YouTube's translation. Fetch one video at a time. "
        "When quoting, link https://youtu.be/<id>?t=<seconds>. A transcript too long for one result is "
        "saved to a file and returned in pages: page on with youtube_transcript_read, or read/grep the "
        "file directly if you have file access."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "youtube.com or youtu.be link, or a video id"},
            "lang": {"type": "string", "description": "'orig' (default, spoken language) or a language code "
                                                      "only when the user explicitly wants that track"},
        },
        "required": ["url"],
    },
}

READ_TOOL = {
    "name": "youtube_transcript_read",
    "description": "Read lines of a long transcript that youtube_transcript saved to a file.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "video": {"type": "string", "description": "the video id (or url) passed to youtube_transcript"},
            "lang": {"type": "string", "description": "the lang passed to youtube_transcript (default 'orig')"},
            "offset": {"type": "integer", "minimum": 1, "description": "first line to read (default 1)"},
            "limit": {"type": "integer", "minimum": 1,
                      "description": "maximum number of lines (default: as many as fit in one result)"},
        },
        "required": ["video"],
    },
}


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
    # transcript.sh forwards a dash-led second argument to yt-dlp as options;
    # it validates the language code itself.
    if lang.startswith("-"):
        return f"error: invalid language code: {lang}", True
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
    if len(out) <= MAX_CHARS:
        return out, False
    return spill(video_id(url), lang, out), False


def video_id(url):
    """The 11-character id in a YouTube link, or the input itself if none is found."""
    m = (re.search(r"(?:[?&]v=|youtu\.be/|/(?:shorts|embed|live|v)/)([\w-]{11})(?![\w-])", url)
         or re.fullmatch(r"([\w-]{11})", url))
    return m.group(1) if m else url


def spill(video, lang, text):
    global spill_dir
    if spill_dir is None:
        spill_dir = tempfile.mkdtemp(prefix="youtube-transcript-")
        atexit.register(shutil.rmtree, spill_dir, True)
    path = spilled.get((video, lang))
    if path is None:  # a refetch overwrites the earlier file
        prefix = f"{video}.{lang}." if re.fullmatch(r"[\w-]{11}", video) else None
        fd, path = tempfile.mkstemp(prefix=prefix, suffix=".txt", dir=spill_dir)
        os.close(fd)
        spilled[video, lang] = path
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return page(video, lang, text.splitlines(), 1, None,
                f"Transcript too long for one result ({len(text)} chars); saved to {path}.")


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


def read(args):
    if not isinstance(args, dict):
        return "error: arguments must be an object", True
    video, lang = args.get("video"), args.get("lang") or "orig"
    offset, limit = args.get("offset", 1), args.get("limit")
    if not isinstance(video, str) or not isinstance(lang, str):
        return "error: video and lang must be strings", True
    video, lang = video_id(video.strip()), lang.strip() or "orig"
    path = spilled.get((video, lang))
    if path is None:
        saved = ", ".join(f"{v} (lang {l})" for v, l in spilled) or "none"
        return f"error: no saved transcript for {video} (lang {lang}) in this session; saved: {saved}", True
    for name, v in (("offset", offset), ("limit", limit)):
        if v is not None and (type(v) is not int or v < 1):
            return f"error: {name} must be a positive integer", True
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()
    if offset > len(lines):
        return f"error: offset {offset} is past the end ({len(lines)} lines)", True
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
        return {"content": [{"type": "text", "text": text}], "isError": err}
    if method == "ping":
        return {}
    raise RpcError(-32601, f"no method {method}")


def main():
    # Exit through atexit on SIGTERM too, so spilled transcripts are deleted.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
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
            resp = {"error": {"code": -32603, "message": f"{type(e).__name__}: {e}"}}
        send({"jsonrpc": "2.0", "id": rid, **resp})


if __name__ == "__main__":
    main()
