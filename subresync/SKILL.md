---
name: subresync
description: Resyncs a working SRT file to match the timings of a reference SRT file using iterative in-place offset adjustments.
args: "<reference.srt> <work.srt>"
---

# SubResync Skill

This skill resyncs a working subtitle file to match the timings of a reference subtitle file. The `scripts/` directory (located from this skill directory) contains tools to aid in this process:
- `offset_srt.py` - applies the offset rule (modifies the file in-place with `-i`). Supports `--lerp` for smooth interpolation.
- `find_breaks.py` - lists gaps > 10 seconds to locate commercial breaks.
- `check_sync.py` - side-by-side verification of subtitles near a timestamp.
- `suggest_offsets.py` - automatically compares the subtitles and proposes offset rules. Detects linear drift and supports `--detrend`.

## Arguments

The skill receives two positional arguments (space-separated):

1. **`<reference_srt>`** — The reference SRT file (e.g., English). **Read-only**, used only for timing comparison.
2. **`<work_srt>`** — The working SRT file (e.g., French). **Modified in-place** by the offset script.

> If either argument is missing, ask the user to provide both files before proceeding.

> An alternative way is to specify which season/episode
and which ref language and work language. In that case,
you will look for the files from current project root directory.
If ref language is not specified, assume it is `en`.
If work language is not specified, assume it is `fr`.

Resolve both paths to absolute paths relative to the current working directory.

## Context

Typical usage involves aligning a translated subtitle file to a reference file. Since the video sources may have different cuts (e.g., inserted or removed commercial breaks), the subtitle track will suddenly go out of sync by a constant amount at various points.

**Assumptions & Rules:**

- This skill assumes there are no FPS differences (no gradual drift stretching over time). If you suspect a progressive linear drift (timestamps diverging more and more over time), run the `/subfpsfix` skill first to detect and correct FPS mismatches before proceeding here.
- Desyncs are sudden and constant, corresponding to scene cuts.
- The entries in the two SRTs do not necessarily match 1:1. The working SRT might have extra lines for translating written text or missing lines. The final credits also typically do not match.
- Offsets are applied _in-place_ to `<work_srt>`.
- In case you encounter a decoding error while running the scripts, try converting the SRT files from CP1252 to UTF-8 using `iconv` before retrying.

## Workflow Overview

You will use the provided scripts in `scripts/` to compare scenes in `<work_srt>` against `<reference_srt>`, identify desync points, and apply offsets to `<work_srt>`.

### Step 0: Drift Check

Before detecting scene-cut offsets, check for linear drift:

```bash
python3 suggest_offsets.py <reference_srt> <work_srt>
```

Look at the **"Drift Analysis"** section at the top of the output:
- If it says **"WARNING: Significant linear drift detected"**: run `/subfpsfix` first to correct the FPS mismatch, then come back here.
- If drift + scene cuts coexist (combo scenario), use `--detrend` to subtract the drift before detecting shifts:
  ```bash
  python3 suggest_offsets.py --detrend <reference_srt> <work_srt>
  ```
  Then fix the drift with `/subfpsfix`, and apply the detrended scene-cut offsets with `offset_srt.py`.

### Step 1: Automatic Offset Detection
1. Use `suggest_offsets.py` to automatically compare the files and suggest offset rules. This tool works by finding chronologically aligned statements and calculating shifts in sync difference.
   ```bash
   python3 suggest_offsets.py <reference_srt> <work_srt> [--threshold <seconds>]
   ```
   > **Note on `--threshold`**: The default is `0.35` seconds. The script ignores desync shifts smaller than this value to avoid false positives from minor translation timing jitter. Increase the threshold if it's over-detecting shifts, or decrease it if a real shift was missed because it was very small.
2. The script will output a list of detected desync moments and suggest a single command to run `offset_srt.py` with the correct arguments string to fix all shifts at once.

### Step 2: Verification
1. Verify the proposed times using `check_sync.py`. Check the sync before and after the cut times.
   ```bash
   python3 check_sync.py <reference_srt> <work_srt> <time_in_seconds_or_MM:SS>
   ```
2. If `suggest_offsets.py` couldn't find matches because translations are extremely different or the gap spacing is tricky, you can manually find structural cuts (usually video commercial breaks) using `find_breaks.py`.
   ```bash
   python3 find_breaks.py <reference_srt> [threshold_seconds]
   # also try it on the work_srt
   python3 find_breaks.py <work_srt> [threshold_seconds]
   ```
   > **Note on `[threshold_seconds]`**: The default is `10.0` seconds. It locates places where no one is speaking for longer than the threshold. If commercial breaks are shorter, you can lower this value (e.g., `5.0`). If the output is too noisy (too many gaps), increase it (e.g., `15.0`) to focus on only the major scene cuts.
3. If necessary, you can fall back to manually verifying gaps by invoking `check_sync.py` iteratively and hunting for where a mismatch begins.

### Step 3: Apply the Offsets
1. Once the offset string is finalized, apply it iteratively or all at once using `offset_srt.py`.
   ```bash
   python3 offset_srt.py -i --offsets "time,delay;time,delay" <work_srt>
   ```
   > **Note**: Offsets are cumulative. The delay applies from the given `time` threshold until the end of the file or until the next threshold is hit.

2. **Smooth interpolation mode** (`--lerp`): For gradual corrections (e.g., correcting residual drift after subfpsfix, or combo scenarios), use `--lerp` to linearly interpolate between anchor points instead of step functions:
   ```bash
   python3 offset_srt.py -i --lerp --offsets "time,delay;time,delay" <work_srt>
   ```
   In lerp mode:
   - Before the first anchor: constant offset = first anchor's delay
   - After the last anchor: constant offset = last anchor's delay
   - Between anchors: linearly interpolated

   **Important**: This skills assumes FPS is already fixed. Use `--lerp` as last resort only and inform the user you tried /subfpsfix already and had no choice.

3. Re-verify around the cut times with `check_sync.py` to ensure the updated file is properly aligned.

### Step 4: Final Verification

- Verify the beginning, middle sections, and the latest dialogues to ensure everything stays in sync relative to the reference file. (Ignore end credits if they do not match the reference).

## Tooling Examples

Apply a step offset of `-1.5s` after 15:30:
```bash
python3 offset_srt.py -i --offsets "15:30,-1.5" <work_srt>
```

Smooth interpolation for gradual drift correction (combo scenario — drift + scene cut at ~32:47):
```bash
# First fix FPS drift with /subfpsfix, then handle the scene cut:
python3 offset_srt.py -i --lerp --offsets "0,0.0;32:47,0.0;32:48,-1.5;60:00,-1.5" <work_srt>
```
