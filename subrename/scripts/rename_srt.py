#!/usr/bin/env python3
import os
import re
import argparse
import sys


def rename_srt_to_match_mkv(directory=".", lang="fr"):
    pattern = re.compile(r"S(\d+)E(\d+)", re.IGNORECASE)
    
    if not os.path.isdir(directory):
        print(f"ERROR: Directory does not exist: {directory}", file=sys.stderr)
        sys.exit(1)

    try:
        files = os.listdir(directory)
    except Exception as e:
        print(f"ERROR: Could not list directory {directory}: {e}", file=sys.stderr)
        sys.exit(1)

    mkvs = {}
    srts = []

    for f in files:
        f_lower = f.lower()
        if f_lower.endswith(".mkv"):
            match = pattern.search(f)
            if match:
                key = (int(match.group(1)), int(match.group(2)))
                mkvs[key] = f
        elif f_lower.endswith(".srt"):
            srts.append(f)

    for srt in srts:
        match = pattern.search(srt)
        if match:
            key = (int(match.group(1)), int(match.group(2)))
            if key in mkvs:
                mkv_base, _ = os.path.splitext(mkvs[key])
                new_name = f"{mkv_base}.{lang}.srt" if lang else f"{mkv_base}.srt"
                
                src_path = os.path.join(directory, srt)
                dst_path = os.path.join(directory, new_name)
                
                if src_path == dst_path:
                    print(f"Skipping: {srt} is already named correctly.")
                    continue
                    
                print(f"Renaming: {srt} -> {new_name}")
                try:
                    os.rename(src_path, dst_path)
                except Exception as e:
                    print(f"ERROR: Failed to rename {srt}: {e}", file=sys.stderr)
            else:
                print(f"No match for {srt}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Rename SRT files to match MKV files based on SxxEyy pattern."
    )
    parser.add_argument(
        "directory",
        nargs="?",
        default=".",
        help="Target directory containing MKV and SRT files. Defaults to current directory.",
    )
    parser.add_argument(
        "--lang",
        type=str,
        default="fr",
        help="Language code to append to srt (e.g. en, fr). Defaults to fr. Pass empty string to append nothing.",
    )
    args = parser.parse_args()
    rename_srt_to_match_mkv(args.directory, args.lang)
