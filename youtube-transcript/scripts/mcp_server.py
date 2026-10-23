#!/usr/bin/env python3
"""MCP stdio server exposing the youtube-transcript skill's transcript.sh as one tool: youtube_transcript."""
import json
import os
import signal
import subprocess
import sys

SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "transcript.sh")
TIMEOUT = 180

TOOL = {
    "name": "youtube_transcript",
    "description": (
        "Fetch a YouTube video's captions as timestamped text ('[m:ss] text' lines after a header line). "
        "The header says the source: manual subtitles are reliable; auto-generated or machine-translated "
        "tracks are not what was said verbatim, so tell the user. Fetch the original language (default) "
        "and translate yourself rather than asking for YouTube's translation. Fetch one video at a time. "
        "When quoting, link https://youtu.be/<id>?t=<seconds>."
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
    return out, False


def handle(method, params):
    if method == "initialize":
        return {"protocolVersion": params.get("protocolVersion", "2025-06-18"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "youtube-transcript", "version": "1.0"}}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call":
        if params.get("name") != TOOL["name"]:
            raise RpcError(-32602, "unknown tool")
        text, err = call(params.get("arguments") or {})
        return {"content": [{"type": "text", "text": text}], "isError": err}
    if method == "ping":
        return {}
    raise RpcError(-32601, f"no method {method}")


def main():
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
