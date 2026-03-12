import os
import re
import argparse


def rename_srt_to_match_mkv(lang="fr"):
    pattern = re.compile(r"S(\d+)E(\d+)", re.IGNORECASE)
    files = os.listdir(".")

    mkvs = {}
    srts = []

    for f in files:
        if f.endswith(".mkv"):
            match = pattern.search(f)
            if match:
                key = (int(match.group(1)), int(match.group(2)))
                mkvs[key] = f
        elif f.endswith(".srt"):
            srts.append(f)

    for srt in srts:
        match = pattern.search(srt)
        if match:
            key = (int(match.group(1)), int(match.group(2)))
            if key in mkvs:
                mkv_base = os.path.splitext(mkvs[key])[0]
                new_name = f"{mkv_base}.{lang}.srt" if lang else f"{mkv_base}.srt"
                print(f"Renaming: {srt} -> {new_name}")
                os.rename(srt, new_name)
            else:
                print(f"No match for {srt}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Rename SRT files to match MKV files based on SxxEyy pattern."
    )
    parser.add_argument(
        "--lang",
        type=str,
        default="fr",
        help="Language code to append to srt (e.g. en, fr). Defaults to fr.",
    )
    args = parser.parse_args()
    rename_srt_to_match_mkv(args.lang)
