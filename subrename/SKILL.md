---
name: subrename
description: Renames SRT subtitle files to match the corresponding MKV video files based on the SxxEyy pattern.
---

# Rename SRT Skill

This skill allows you to automatically rename `.srt` subtitle files to match their corresponding `.mkv` video files in a given directory. This is useful for getting media players to automatically detect and load subtitle files.

## Instructions

To use this skill, execute the `rename_srt.py` script in the directory containing your `.mkv` and `.srt` files.

1.  Identify the target directory containing the media and subtitle files you want to organize.
2.  Use the `run_command` tool to execute the python script with the target directory as the Current Working Directory (`Cwd`).

### Example Tool Call

```json
{
  "CommandLine": "rename_srt.py --lang en",
  "Cwd": "<target_directory_containing_mkv_and_srt_files>",
  "SafeToAutoRun": true,
  "WaitMsBeforeAsync": 1000
}
```

Script is located in `scripts/` directory relative to this skill directory.

## How it works

- The script scans the current working directory for `.mkv` and `.srt` files.
- It uses a regular expression `S(\d+)E(\d+)` (case-insensitive) to extract the Season and Episode numbers from the file names.
- It matches an `.srt` file to an `.mkv` file if they share the exact same Season and Episode numbers.
- The `.srt` file is then renamed to perfectly match the base name of the `.mkv` file, appending `.<lang>.srt` as the suffix. The default language is `fr` if no `--lang` argument is given.

## Notes

- The script does not search recursively; it only processes files directly in the directory it is run in.
- The appended locale defaults to `fr`, but can be changed by providing a `--lang` argument (e.g., `--lang en`). To add no language suffix, use `--lang ""`.
- It never overwrites a file. If several `.srt` files match one episode (e.g. English and French), or the new name is already taken, it renames none of them, prints an error, and exits with status 1. Ask the user which file to use, or move the other languages out of the directory and run it once per language with `--lang`.
- It logs any files it cannot match.
