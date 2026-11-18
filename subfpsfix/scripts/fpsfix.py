#!/usr/bin/env python3
"""Detect and fix FPS-related timing drift between two SRT files."""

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

# Known FPS ratio pairs: (from_fps, to_fps, scale_factor, drift_rate_per_sec)
KNOWN_RATIOS = [
    (23.976, 24, 24 / 23.976, (24 / 23.976) - 1),
    (24, 23.976, 23.976 / 24, (23.976 / 24) - 1),
    (23.976, 25, 25 / 23.976, (25 / 23.976) - 1),
    (25, 23.976, 23.976 / 25, (23.976 / 25) - 1),
    (24, 25, 25 / 24, (25 / 24) - 1),
    (25, 24, 24 / 25, (24 / 25) - 1),
]


def match_pairs(ref, work, min_sim=0.1):
    """Greedy windowed matching with a coarse text-similarity guard.

    Candidates within 8s whose length-based similarity is below ``min_sim`` are
    skipped, pruning gross mismatches (song lyrics, recap text). The guard is
    length-based so it stays language-robust; callers can pass min_sim=0 to
    disable it when it would otherwise starve the match below the pair minimum.
    """
    pairs = []
    j = 0
    last_diff = 0
    for ref_block in ref:
        et = ref_block["start_sec"]
        etxt = ref_block["text"]
        best_diff = None
        best_k = None
        for k in range(j, min(j + 10, len(work))):
            wt = work[k]["start_sec"]
            wtxt = work[k]["text"]
            if abs(wt - et) < 8.0:
                if subtitle_utils.simple_similarity(etxt, wtxt) < min_sim:
                    continue
                diff = et - wt
                if best_diff is None or abs(diff - last_diff) < abs(
                    best_diff - last_diff
                ):
                    best_diff = diff
                    best_k = k
        if best_diff is not None:
            pairs.append((et, work[best_k]["start_sec"], best_diff))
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


def identify_fps_ratio(drift_rate):
    """Check if drift_rate matches a known FPS ratio within 5%."""
    for from_fps, to_fps, scale, known_rate in KNOWN_RATIOS:
        if abs(known_rate) < 1e-9:
            continue
        if abs(drift_rate - known_rate) / abs(known_rate) < 0.05:
            return from_fps, to_fps, scale
    return None


def detect(ref_path, work_path):
    if not os.path.exists(ref_path):
        print(f"ERROR: Reference file not found: {ref_path}", file=sys.stderr)
        return None
    if not os.path.exists(work_path):
        print(f"ERROR: Working file not found: {work_path}", file=sys.stderr)
        return None

    ref = subtitle_utils.parse_srt(ref_path)
    work = subtitle_utils.parse_srt(work_path)

    if len(ref) < 10 or len(work) < 10:
        print("ERROR: Not enough subtitles to analyze (need at least 10 in each file).")
        return None

    pairs = match_pairs(ref, work)
    if len(pairs) < 10:
        # The similarity guard can starve the match on legitimate inputs (e.g.
        # cross-language subs); retry without it before giving up.
        retried = match_pairs(ref, work, min_sim=0)
        if len(retried) > len(pairs):
            print(
                f"Note: similarity guard matched only {len(pairs)} pairs; "
                f"retrying without it gave {len(retried)}."
            )
            pairs = retried
    if len(pairs) < 10:
        print(f"ERROR: Only matched {len(pairs)} pairs, need at least 10.")
        return None

    # OLS regression
    a_ols, b_ols, r_sq = linear_regression(pairs)

    # Theil-Sen regression from shared utils
    times = [p[0] for p in pairs]
    offsets = [p[2] for p in pairs]
    a_ts, b_ts, med_res = subtitle_utils.theil_sen(times, offsets)

    duration = pairs[-1][0] - pairs[0][0]
    total_drift_ts = b_ts * duration

    # Diagnostics: offset statistics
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
    if not os.path.exists(work_path):
        print(f"ERROR: Working file not found: {work_path}", file=sys.stderr)
        return

    print(f"--- Applying scale factor {scale:.6f} to {work_path} ---")

    content = subtitle_utils.read_srt_file(work_path)

    pattern = r"(\d{2}:\d{2}:\d{2},\d{3}) --> (\d{2}:\d{2}:\d{2},\d{3})"
    first_old = None
    last_old = None
    first_new = None
    last_new = None

    def rescale(match):
        nonlocal first_old, last_old, first_new, last_new
        start_str = match.group(1)
        end_str = match.group(2)
        try:
            start_sec = subtitle_utils.time_to_seconds(start_str) * scale
            end_sec = subtitle_utils.time_to_seconds(end_str) * scale
            new_start = subtitle_utils.seconds_to_time(start_sec)
            new_end = subtitle_utils.seconds_to_time(end_sec)

            if first_old is None:
                first_old = f"{start_str} --> {end_str}"
                first_new = f"{new_start} --> {new_end}"
            last_old = f"{start_str} --> {end_str}"
            last_new = f"{new_start} --> {new_end}"

            return f"{new_start} --> {new_end}"
        except Exception:
            return match.group(0)

    new_content = re.sub(pattern, rescale, content)

    try:
        with open(work_path, "w", encoding="utf-8") as f:
            f.write(new_content)
    except Exception as e:
        print(f"ERROR: Failed to write output file: {e}", file=sys.stderr)
        return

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
