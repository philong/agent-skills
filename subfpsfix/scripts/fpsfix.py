#!/usr/bin/env python3
"""Detect and fix FPS-related timing drift between two SRT files."""

import sys
import re
import argparse
from itertools import combinations

# Known FPS ratio pairs: (from_fps, to_fps, scale_factor, drift_rate_per_sec)
KNOWN_RATIOS = [
    (23.976, 24, 24 / 23.976, (24 / 23.976) - 1),
    (24, 23.976, 23.976 / 24, (23.976 / 24) - 1),
    (23.976, 25, 25 / 23.976, (25 / 23.976) - 1),
    (25, 23.976, 23.976 / 25, (23.976 / 25) - 1),
    (24, 25, 25 / 24, (25 / 24) - 1),
    (25, 24, 24 / 25, (24 / 25) - 1),
]


def time_to_seconds(t_str):
    h, m, s_ms = t_str.split(":")
    s, ms = s_ms.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def seconds_to_time(seconds):
    if seconds < 0:
        seconds = 0
    total_ms = round(seconds * 1000)
    h = total_ms // 3_600_000
    total_ms %= 3_600_000
    m = total_ms // 60_000
    total_ms %= 60_000
    s = total_ms // 1000
    ms = total_ms % 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def parse_srt(path):
    with open(path, "r", encoding="utf-8") as f:
        blocks = f.read().strip().split("\n\n")
    res = []
    for b in blocks:
        lines = b.split("\n")
        if len(lines) >= 3:
            match = re.match(r"(\d+:\d+:\d+,\d+) --> (\d+:\d+:\d+,\d+)", lines[1])
            if match:
                start_sec = time_to_seconds(match.group(1))
                text = " ".join(lines[2:])
                res.append((start_sec, text))
    return res


def match_pairs(ref, work):
    """Greedy windowed matching from suggest_offsets.py."""
    pairs = []
    j = 0
    last_diff = 0
    for et, _ in ref:
        best_diff = None
        best_k = None
        for k in range(j, min(j + 10, len(work))):
            if abs(work[k][0] - et) < 8.0:
                diff = et - work[k][0]
                if best_diff is None or abs(diff - last_diff) < abs(
                    best_diff - last_diff
                ):
                    best_diff = diff
                    best_k = k
        if best_diff is not None:
            pairs.append((et, work[best_k][0], best_diff))
            j = best_k + 1
            last_diff = best_diff
    return pairs


def linear_regression(pairs):
    """Fit offset = a + b * ref_time. Returns (a, b, r_squared)."""
    n = len(pairs)
    if n < 2:
        return 0, 0, 0

    sum_x = sum(p[0] for p in pairs)
    sum_y = sum(p[2] for p in pairs)
    sum_xx = sum(p[0] ** 2 for p in pairs)
    sum_xy = sum(p[0] * p[2] for p in pairs)

    denom = n * sum_xx - sum_x**2
    if abs(denom) < 1e-12:
        return sum_y / n, 0, 0

    b = (n * sum_xy - sum_x * sum_y) / denom
    a = (sum_y - b * sum_x) / n

    # R²
    y_mean = sum_y / n
    ss_tot = sum((p[2] - y_mean) ** 2 for p in pairs)
    ss_res = sum((p[2] - (a + b * p[0])) ** 2 for p in pairs)
    r_sq = 1 - ss_res / ss_tot if ss_tot > 1e-12 else 0

    return a, b, r_sq


def theil_sen(pairs):
    """Theil-Sen estimator: median of pairwise slopes. Resistant to ~50% outliers.
    Returns (intercept, slope, median_abs_residual)."""
    n = len(pairs)
    if n < 2:
        return 0, 0, float("inf")

    xs = [p[0] for p in pairs]
    ys = [p[2] for p in pairs]

    # Compute pairwise slopes — for large n, subsample
    slopes = []
    if n <= 500:
        for i, j in combinations(range(n), 2):
            dx = xs[j] - xs[i]
            if abs(dx) > 0.01:
                slopes.append((ys[j] - ys[i]) / dx)
    else:
        import random

        random.seed(42)
        indices = list(range(n))
        for _ in range(50000):
            i, j = random.sample(indices, 2)
            dx = xs[j] - xs[i]
            if abs(dx) > 0.01:
                slopes.append((ys[j] - ys[i]) / dx)

    if not slopes:
        return sum(ys) / n, 0, float("inf")

    slopes.sort()
    slope = slopes[len(slopes) // 2]

    # Intercept: median of (y_i - slope * x_i)
    intercepts = [ys[i] - slope * xs[i] for i in range(n)]
    intercepts.sort()
    intercept = intercepts[n // 2]

    # Median absolute residual
    residuals = sorted(abs(ys[i] - (intercept + slope * xs[i])) for i in range(n))
    med_abs_res = residuals[n // 2]

    return intercept, slope, med_abs_res


def identify_fps_ratio(drift_rate):
    """Check if drift_rate matches a known FPS ratio within 5%."""
    for from_fps, to_fps, scale, known_rate in KNOWN_RATIOS:
        if abs(known_rate) < 1e-9:
            continue
        if abs(drift_rate - known_rate) / abs(known_rate) < 0.05:
            return from_fps, to_fps, scale
    return None


def detect(ref_path, work_path):
    ref = parse_srt(ref_path)
    work = parse_srt(work_path)

    if len(ref) < 10 or len(work) < 10:
        print("ERROR: Not enough subtitles to analyze (need at least 10 in each file).")
        return None

    pairs = match_pairs(ref, work)
    if len(pairs) < 10:
        print(f"ERROR: Only matched {len(pairs)} pairs, need at least 10.")
        return None

    # OLS regression (kept for comparison)
    a_ols, b_ols, r_sq = linear_regression(pairs)

    # Theil-Sen regression (robust, used for decision)
    a_ts, b_ts, med_res = theil_sen(pairs)

    duration = pairs[-1][0] - pairs[0][0]
    total_drift_ts = b_ts * duration

    # Diagnostics: offset statistics
    offsets = [p[2] for p in pairs]
    offsets_sorted = sorted(offsets)
    n = len(offsets_sorted)
    median_offset = offsets_sorted[n // 2]
    p10 = offsets_sorted[int(n * 0.1)]
    p90 = offsets_sorted[int(n * 0.9)]

    # Count consistent vs outlier pairs (residual from Theil-Sen line)
    consistent = sum(1 for p in pairs if abs(p[2] - (a_ts + b_ts * p[0])) < 0.5)
    outliers = len(pairs) - consistent

    print(
        f"Matched {len(pairs)} subtitle pairs over {duration:.0f}s ({duration/60:.1f} min)"
    )
    print(f"  Consistent pairs: {consistent}  Outliers: {outliers}")
    print(
        f"  Median offset: {median_offset:.3f}s  P10/P90 spread: [{p10:.3f}, {p90:.3f}]s"
    )
    print()
    print(f"OLS fit:       offset = {a_ols:.3f} + {b_ols:.6f}*t  (R² = {r_sq:.4f})")
    print(
        f"Theil-Sen fit: offset = {a_ts:.3f} + {b_ts:.6f}*t  (median |residual| = {med_res:.4f}s)"
    )
    print(f"Drift rate (Theil-Sen): {b_ts:.6f}/s  ({b_ts*60:.4f}/min)")
    print(f"Total drift over file: {total_drift_ts:.2f}s")

    # Detection decision based on Theil-Sen
    # Significant drift: slope > 0.0003/s AND median residual < 1.0s (consistent linear trend)
    if abs(b_ts) < 0.0003:
        print("\nNo significant FPS drift detected (slope too small).")
        return None
    if med_res > 1.0:
        print(
            f"\nDrift rate looks significant but median residual = {med_res:.3f}s is too high."
        )
        print(
            "  This suggests noisy matches or mixed offsets rather than clean FPS drift."
        )
        print("  Consider using --scale <factor> if you're confident drift exists.")
        return None

    match = identify_fps_ratio(b_ts)
    if match:
        from_fps, to_fps, scale = match
        print(
            f"\nDetected FPS mismatch: work is timed for {from_fps} fps, ref is {to_fps} fps"
        )
        print(f"Scale factor to fix: {scale:.6f}")
        print(f"\nRecommendation: run with --fix to rescale work SRT timestamps")
        return scale
    else:
        scale = 1 + b_ts
        print(f"\nDrift does not match any known FPS ratio pair.")
        print(f"Raw scale factor: {scale:.6f}")
        print(f"\nRecommendation: run with --fix to rescale (or investigate manually)")
        return scale


def apply_scale(work_path, scale):
    """Apply a scale factor to all timestamps in work_path."""
    print(f"--- Applying scale factor {scale:.6f} to {work_path} ---")

    with open(work_path, "r", encoding="utf-8") as f:
        content = f.read()

    pattern = r"(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})"
    first_old = None
    last_old = None
    first_new = None
    last_new = None

    def rescale(match):
        nonlocal first_old, last_old, first_new, last_new
        start_str = match.group(1)
        end_str = match.group(2)
        start_sec = time_to_seconds(start_str) * scale
        end_sec = time_to_seconds(end_str) * scale
        new_start = seconds_to_time(start_sec)
        new_end = seconds_to_time(end_sec)

        if first_old is None:
            first_old = f"{start_str} --> {end_str}"
            first_new = f"{new_start} --> {new_end}"
        last_old = f"{start_str} --> {end_str}"
        last_new = f"{new_start} --> {new_end}"

        return f"{new_start} --> {new_end}"

    new_content = re.sub(pattern, rescale, content)

    with open(work_path, "w", encoding="utf-8") as f:
        f.write(new_content)

    print(f"First subtitle: {first_old}  =>  {first_new}")
    print(f"Last subtitle:  {last_old}  =>  {last_new}")
    print(f"Done. {work_path} rescaled in-place.")


def fix(ref_path, work_path):
    scale = detect(ref_path, work_path)
    if scale is None:
        print("\nNo fix applied.")
        return

    print()
    apply_scale(work_path, scale)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Detect and fix FPS drift between SRT files."
    )
    parser.add_argument("reference", help="Reference SRT file (read-only)")
    parser.add_argument("work", help="Working SRT file (modified with --fix)")
    parser.add_argument("--fix", action="store_true", help="Apply the fix in-place")
    parser.add_argument(
        "--scale",
        type=float,
        help="Bypass detection; apply this scale factor directly",
    )
    args = parser.parse_args()

    if args.scale:
        apply_scale(args.work, args.scale)
    elif args.fix:
        fix(args.reference, args.work)
    else:
        detect(args.reference, args.work)
