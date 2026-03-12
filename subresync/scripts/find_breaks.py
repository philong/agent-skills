#!/usr/bin/env python3
import sys
import re


def get_gaps(path, threshold=10.0):
    with open(path, "r", encoding="utf-8") as f:
        blocks = f.read().strip().split("\n\n")
    times = []
    for b in blocks:
        lines = b.split("\n")
        if len(lines) >= 3:
            m = re.match(
                r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", lines[1]
            )
            if m:
                h, m_s, s, ms = m.groups()[:4]
                start_sec = int(h) * 3600 + int(m_s) * 60 + int(s) + int(ms) / 1000.0
                times.append(
                    (
                        start_sec,
                        lines[1].split(" --> ")[0],
                        " ".join(lines[2:]).replace("\n", " "),
                    )
                )
    gaps = []
    for i in range(1, len(times)):
        gap = times[i][0] - times[i - 1][0]
        if gap > threshold:
            gaps.append((gap, times[i][1], times[i][2][:50]))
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
