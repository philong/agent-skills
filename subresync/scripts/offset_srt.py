#!/usr/bin/env python3

import os
import sys
import re
import argparse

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


def compute_delay_step(start_sec, offsets):
    """Step function: use the last offset whose threshold <= start_sec."""
    current_delay = 0
    for threshold, delay in offsets:
        if start_sec >= threshold:
            current_delay = delay
        else:
            break
    return current_delay


def compute_delay_lerp(start_sec, offsets):
    """Linear interpolation: offsets are anchor points, interpolate between them."""
    if not offsets:
        return 0

    # Before first anchor: constant at first anchor's offset
    if start_sec <= offsets[0][0]:
        return offsets[0][1]

    # After last anchor: constant at last anchor's offset
    if start_sec >= offsets[-1][0]:
        return offsets[-1][1]

    # Between anchors: linear interpolation
    for i in range(len(offsets) - 1):
        t0, d0 = offsets[i]
        t1, d1 = offsets[i + 1]
        if t0 <= start_sec <= t1:
            if abs(t1 - t0) < 0.001:
                return d0
            frac = (start_sec - t0) / (t1 - t0)
            return d0 + frac * (d1 - d0)

    return offsets[-1][1]


def process_srt(input_path, output_path, offsets, use_lerp=False):
    """
    offsets: list of (threshold_seconds, delay_seconds)
    """
    if not os.path.exists(input_path):
        print(f"ERROR: Input file not found: {input_path}", file=sys.stderr)
        sys.exit(1)

    content = subtitle_utils.read_srt_file(input_path)

    # Sort offsets by threshold
    offsets.sort()

    delay_fn = compute_delay_lerp if use_lerp else compute_delay_step

    def adjust_match(match):
        start_str = match.group(1)
        end_str = match.group(2)
        try:
            start_sec = subtitle_utils.time_to_seconds(start_str)
            end_sec = subtitle_utils.time_to_seconds(end_str)

            current_delay = delay_fn(start_sec, offsets)

            return f"{subtitle_utils.seconds_to_time(start_sec + current_delay)} --> {subtitle_utils.seconds_to_time(end_sec + current_delay)}"
        except Exception:
            return match.group(0)

    pattern = r"(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})"
    new_content = re.sub(pattern, adjust_match, content)

    try:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(new_content)
    except Exception as e:
        print(f"ERROR: Failed to write output file: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Apply timing delays to SRT files.")
    parser.add_argument("input", help="Input SRT file")
    parser.add_argument(
        "output", nargs="?", help="Output SRT file (required unless --inplace is used)"
    )
    parser.add_argument(
        "--offsets",
        help="Delay rules as 'time,delay;time,delay' (time in seconds or MM:SS)",
        required=True,
    )
    parser.add_argument(
        "-i",
        "--inplace",
        action="store_true",
        help="Operate in-place on the input file",
    )
    parser.add_argument(
        "--lerp",
        action="store_true",
        help="Linearly interpolate between anchor points instead of step function",
    )

    args = parser.parse_args()

    if not args.inplace and not args.output:
        parser.error(
            "the following arguments are required: output (unless --inplace is used)"
        )

    parsed_offsets = []
    for pair in args.offsets.split(";"):
        if not pair.strip():
            continue
        t_str, d_str = pair.split(",")

        if ":" in t_str:
            parts = t_str.split(":")
            if len(parts) == 2:
                t = int(parts[0]) * 60 + float(parts[1].replace(",", "."))
            else:
                t = int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2].replace(",", "."))
        else:
            t = float(t_str)

        parsed_offsets.append((t, float(d_str)))

    out_path = args.input if args.inplace else args.output
    process_srt(args.input, out_path, parsed_offsets, use_lerp=args.lerp)
    mode = "lerp" if args.lerp else "step"
    print(f"Done ({mode} mode). Saved to {out_path}")
