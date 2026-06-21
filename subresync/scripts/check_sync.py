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

    ref_path = sys.argv[1]
    work_path = sys.argv[2]
    
    if not os.path.exists(ref_path):
        print(f"ERROR: Reference file not found: {ref_path}", file=sys.stderr)
        sys.exit(1)
    if not os.path.exists(work_path):
        print(f"ERROR: Working file not found: {work_path}", file=sys.stderr)
        sys.exit(1)

    ref = subtitle_utils.parse_srt(ref_path)
    work = subtitle_utils.parse_srt(work_path)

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
        idx = min(range(len(srt_data)), key=lambda i: abs(srt_data[i]["start_sec"] - target))
        start = max(0, idx - window)
        end = min(len(srt_data), idx + window + 1)
        for i in range(start, end):
            marker = "->" if i == idx else "  "
            print(f"{marker} [{srt_data[i]['raw_time_line']}] {srt_data[i]['text'][:60]}")

    print_lines(ref, "REFERENCE", target_t)
    print_lines(work, "WORKING", target_t)
