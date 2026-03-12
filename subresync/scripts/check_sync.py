#!/usr/bin/env python3
import sys
import re


def parse_srt(path):
    with open(path, "r", encoding="utf-8") as f:
        blocks = f.read().strip().split("\n\n")
    res = []
    for b in blocks:
        lines = b.split("\n")
        if len(lines) >= 3:
            m = re.match(r"(\d+:\d+:\d+,\d+) --> (\d+:\d+:\d+,\d+)", lines[1])
            if m:
                start_raw = m.group(1)
                h, m_s, s, ms = re.split("[:,]", start_raw)
                start_sec = int(h) * 3600 + int(m_s) * 60 + int(s) + int(ms) / 1000.0
                res.append(
                    (start_sec, lines[1], " ".join(lines[2:]).replace("\n", " "))
                )
    return res


def format_sec(s):
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}"


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print(
            "Usage: check_sync.py <ref_srt> <work_srt> <time_in_seconds_or_MM:SS>",
            file=sys.stderr,
        )
        sys.exit(1)

    ref = parse_srt(sys.argv[1])
    work = parse_srt(sys.argv[2])

    t_str = sys.argv[3]
    if ":" in t_str:
        parts = t_str.split(":")
        if len(parts) == 2:
            target_t = int(parts[0]) * 60 + float(parts[1].replace(",", "."))
        else:
            target_t = (
                int(parts[0]) * 3600
                + int(parts[1]) * 60
                + float(parts[2].replace(",", "."))
            )
    else:
        target_t = float(t_str)

    print(f"--- Checking sync near {format_sec(target_t)} (t={target_t:.3f}s) ---")

    def print_lines(srt_data, name, target, window=3):
        print(f"\n{name} lines:")
        if not srt_data:
            print("  (No data)")
            return
        idx = min(range(len(srt_data)), key=lambda i: abs(srt_data[i][0] - target))
        start = max(0, idx - window)
        end = min(len(srt_data), idx + window + 1)
        for i in range(start, end):
            marker = "->" if i == idx else "  "
            print(f"{marker} [{srt_data[i][1]}] {srt_data[i][2][:60]}")

    print_lines(ref, "REFERENCE", target_t)
    print_lines(work, "WORKING", target_t)
