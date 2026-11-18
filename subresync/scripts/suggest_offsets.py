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

    if not os.path.exists(args.ref_srt):
        print(f"ERROR: Reference file not found: {args.ref_srt}", file=sys.stderr)
        sys.exit(1)
    if not os.path.exists(args.work_srt):
        print(f"ERROR: Working file not found: {args.work_srt}", file=sys.stderr)
        sys.exit(1)

    ref = subtitle_utils.parse_srt(args.ref_srt)
    work = subtitle_utils.parse_srt(args.work_srt)

    # Greedy matching with a coarse text-similarity guard. The guard prunes gross
    # mismatches (intro songs, background-sign translations); being length-based it
    # stays language-robust, and min_sim=0 disables it so it can never starve the
    # match below the pair minimum on legitimate inputs.
    def match_pairs(min_sim):
        pairs = []
        j = 0
        last_diff = 0
        for ref_block in ref:
            et = ref_block["start_sec"]
            ets = ref_block["start_raw"]
            etxt = ref_block["text"]

            best_diff = None
            best_val = None
            for k in range(j, min(j + 10, len(work))):
                wt = work[k]["start_sec"]
                wts = work[k]["start_raw"]
                wtxt = work[k]["text"]
                if abs(wt - et) < 8.0:
                    if subtitle_utils.simple_similarity(etxt, wtxt) < min_sim:
                        continue
                    diff = et - wt
                    if best_diff is None or abs(diff - last_diff) < abs(
                        best_diff - last_diff
                    ):
                        best_diff = diff
                        best_val = (wt, wts, wtxt, k)
            if best_diff is not None:
                pairs.append((et, ets, best_diff, etxt, best_val[2]))
                j = best_val[3] + 1
                last_diff = best_diff
        return pairs

    pairs = match_pairs(0.1)
    if len(pairs) < 5:
        retried = match_pairs(0)
        if len(retried) > len(pairs):
            print(
                f"Note: similarity guard matched only {len(pairs)} pairs; "
                f"retrying without it gave {len(retried)}."
            )
            pairs = retried

    if len(pairs) < 5:
        print(f"ERROR: Only matched {len(pairs)} pairs, need at least 5.")
        sys.exit(1)

    # --- Drift analysis ---
    times = [p[0] for p in pairs]
    offsets = [p[2] for p in pairs]
    intercept, slope, med_res = subtitle_utils.theil_sen(times, offsets)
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
