#!/usr/bin/env python3
import os
import sys

# Add shared directory to path to import subtitle_utils
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "shared")))
try:
    import subtitle_utils
except ImportError:
    print("ERROR: Could not import shared subtitle_utils. Ensure it is at '../../shared/subtitle_utils.py' relative to this script.", file=sys.stderr)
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
