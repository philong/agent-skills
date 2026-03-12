---
name: subfpsfix
description: Detects and fixes FPS-related timing drift between a reference SRT and a working SRT file.
args: "<reference.srt> <work.srt>"
---

# FPS Fix Skill

This skill detects and corrects gradual timing drift caused by FPS mismatches (e.g., 23.976 vs 24 fps) between two subtitle files. It should be run **before** `subresync`, which only handles sudden constant offsets.

## Arguments

The skill receives two positional arguments (space-separated):

1. **`<reference_srt>`** — The reference SRT file (e.g., English). **Read-only**.
2. **`<work_srt>`** — The working SRT file (e.g., French). **Modified in-place** when fixing.

> If either argument is missing, ask the user to provide both files before proceeding.

> An alternative way is to specify which season/episode
> and which ref language and work language. In that case,
> you will look for the files from current project root directory.
> If ref language is not specified, assume it is `en`.
> If work language is not specified, assume it is `fr`.

Resolve both paths to absolute paths relative to the current working directory.

## Workflow

### Step 1: Detect Drift

Run the detection script:

```bash
python3 fpsfix.py <reference_srt> <work_srt>
```

This skill's scripts are located in the `scripts/` directory (relative to this skill directory).

The script uses both OLS and **Theil-Sen** regression (robust to ~50% outlier matches). Detection decisions are based on Theil-Sen:

- **Slope > 0.0003/s** AND **median absolute residual < 1.0s** = significant drift
- Reports: drift rate, matched FPS pair, total drift, consistent/outlier pair counts, offset percentile spread (P10/P90)

If the script reports **no significant drift**, the files do not have an FPS mismatch. Stop here and inform the user.

If the script reports **significant drift rate but high median residual** (noisy matches), consider using `--scale` with a manually calculated factor (see Step 2b).

**NOTE**: in case of any decoding error, try converting the SRT files from CP1252 to UTF-8 using `iconv` before retrying the scripts.

### Step 2a: Fix Drift (auto-detected)

If drift is confirmed, apply the fix:

```bash
python3 fpsfix.py --fix <reference_srt> <work_srt>
```

This rescales all timestamps in `<work_srt>` in-place using the detected FPS ratio.

### Step 2b: Fix Drift (manual scale)

If auto-detection reports low confidence but drift is visually apparent (e.g., you can see timestamps diverging), bypass detection entirely:

```bash
python3 fpsfix.py --scale <factor> <reference_srt> <work_srt>
```

Common scale factors:

- 23.976→24: `1.001001`
- 24→23.976: `0.999000`
- 23.976→25: `1.042709`
- 25→23.976: `0.959040`

### Step 3: Report

Report the before/after summary printed by the script. If the user plans to also run `/subresync` skill,
remind them that FPS drift is now corrected and any remaining desyncs are constant offsets from scene cuts.
