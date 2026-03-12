#!/usr/bin/env python3
import sys
import re
import argparse
from itertools import combinations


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
                text = " ".join(lines[2:])
                res.append((start_sec, start_raw.replace(",", "."), text))
    return res


def theil_sen(times, offsets):
    """Theil-Sen estimator on (time, offset) pairs.
    Returns (intercept, slope, median_abs_residual)."""
    n = len(times)
    if n < 2:
        return 0, 0, float("inf")

    slopes = []
    if n <= 500:
        for i, j in combinations(range(n), 2):
            dx = times[j] - times[i]
            if abs(dx) > 0.01:
                slopes.append((offsets[j] - offsets[i]) / dx)
    else:
        import random

        random.seed(42)
        indices = list(range(n))
        for _ in range(50000):
            i, j = random.sample(indices, 2)
            dx = times[j] - times[i]
            if abs(dx) > 0.01:
                slopes.append((offsets[j] - offsets[i]) / dx)

    if not slopes:
        return sum(offsets) / n, 0, float("inf")

    slopes.sort()
    slope = slopes[len(slopes) // 2]

    intercepts = [offsets[i] - slope * times[i] for i in range(n)]
    intercepts.sort()
    intercept = intercepts[n // 2]

    residuals = sorted(
        abs(offsets[i] - (intercept + slope * times[i])) for i in range(n)
    )
    med_abs_res = residuals[n // 2]

    return intercept, slope, med_abs_res


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Suggest offset rules between two SRT files."
    )
    parser.add_argument("ref_srt", help="Reference SRT file")
    parser.add_argument("work_srt", help="Working SRT file")
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.35,
        help="Minimum shift size to report (default: 0.35s)",
    )
    parser.add_argument(
        "--detrend",
        action="store_true",
        help="Subtract linear drift trend before detecting shifts",
    )
    args = parser.parse_args()

    ref = parse_srt(args.ref_srt)
    work = parse_srt(args.work_srt)

    # Greedy matching
    pairs = []
    j = 0
    last_diff = 0
    for i, (et, ets, etxt) in enumerate(ref):
        best_diff = None
        best_val = None
        for k in range(j, min(j + 10, len(work))):
            if abs(work[k][0] - et) < 8.0:
                diff = et - work[k][0]
                if best_diff is None or abs(diff - last_diff) < abs(
                    best_diff - last_diff
                ):
                    best_diff = diff
                    best_val = (work[k][0], work[k][1], work[k][2], k)
        if best_diff is not None:
            pairs.append((et, ets, best_diff, etxt, best_val[2]))
            j = best_val[3] + 1
            last_diff = best_diff

    if len(pairs) < 5:
        print(f"ERROR: Only matched {len(pairs)} pairs, need at least 5.")
        sys.exit(1)

    # --- Drift analysis ---
    times = [p[0] for p in pairs]
    offsets = [p[2] for p in pairs]
    intercept, slope, med_res = theil_sen(times, offsets)
    duration = times[-1] - times[0]
    total_drift = slope * duration

    drift_detected = abs(slope) > 0.0003 and med_res < 1.0

    print("=== Drift Analysis ===")
    print(
        f"Theil-Sen fit: offset = {intercept:.3f} + {slope:.6f}*t  (median |residual| = {med_res:.4f}s)"
    )
    print(
        f"Drift rate: {slope:.6f}/s  ({slope*60:.4f}/min)  Total drift: {total_drift:.2f}s over {duration:.0f}s"
    )
    if drift_detected:
        print(
            f"WARNING: Significant linear drift detected! Consider running /subfpsfix first."
        )
        print(
            f"  (slope={slope:.6f}/s > 0.0003/s, median residual={med_res:.4f}s < 1.0s)"
        )
    else:
        print("No significant linear drift detected.")
    print()

    # --- Detrend if requested ---
    working_offsets = offsets
    if args.detrend:
        print("Detrending: subtracting linear drift before shift detection.")
        working_offsets = [
            offsets[i] - (intercept + slope * times[i]) for i in range(len(pairs))
        ]
        print()

    # --- Shift detection ---
    accumulated = 0.0
    shifts = []
    for i in range(1, len(pairs)):
        diff_change = working_offsets[i] - accumulated
        if abs(diff_change) > args.threshold:
            shifts.append((pairs[i][0], diff_change, pairs[i][1]))
            accumulated += diff_change

    if not shifts:
        print("No significant desync cuts found.")
        sys.exit(0)

    print(f"Found {len(shifts)} potential sync adjustments (> {args.threshold}s):")
    for rt, shift, rts in shifts:
        print(f"  At REF {rts} (~{int(rt)}s): offset work by {shift:+.3f}s")

    cmd_offsets = []
    for rt, shift, rts in shifts:
        safe_t = max(0, rt - 2.0)
        cmd_offsets.append(f"{safe_t:.1f},{shift:.3f}")

    cmd_str = ";".join(cmd_offsets)
    print("\nSuggested command (verify with check_sync.py first):")
    print(f'python3 scripts/offset_srt.py -i --offsets "{cmd_str}" "{args.work_srt}"')
