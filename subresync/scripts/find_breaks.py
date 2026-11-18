#!/usr/bin/env python3
import os
import sys

# Prefer bundled subtitle_utils (standalone installs) and fall back to repo shared/
_script_dir = os.path.dirname(os.path.abspath(__file__))
for _p in (_script_dir, os.path.abspath(os.path.join(_script_dir, "..", "..", "shared"))):
    if _p not in sys.path:
        sys.path.append(_p)
try:
    import subtitle_utils
except ImportError:
    print("ERROR: Could not import subtitle_utils.", file=sys.stderr)
    sys.exit(1)


def get_gaps(path, threshold=10.0):
    """Parses subtitle blocks and returns gaps between them larger than the threshold."""
    if not os.path.exists(path):
        print(f"ERROR: File not found: {path}", file=sys.stderr)
        sys.exit(1)
        
    blocks = subtitle_utils.parse_srt(path)
    gaps = []
    for i in range(1, len(blocks)):
        gap = blocks[i]["start_sec"] - blocks[i - 1]["start_sec"]
        if gap > threshold:
            gaps.append((gap, blocks[i]["start_raw"], blocks[i]["text"][:50]))
    return gaps


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: find_breaks.py <srt_file> [threshold_seconds]", file=sys.stderr)
        sys.exit(1)

    path = sys.argv[1]
    threshold = float(sys.argv[2]) if len(sys.argv) > 2 else 10.0

    gaps = get_gaps(path, threshold)
    print(f"Large gaps (>{threshold}s) in {path}:")
    for g, ts, text in gaps:
        print(f"Gap {g:.2f}s at {ts} | {text}")
