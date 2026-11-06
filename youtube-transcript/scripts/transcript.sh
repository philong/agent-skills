#!/usr/bin/env bash
# Usage: transcript.sh <youtube-url> [lang|orig] [extra yt-dlp args...]
# lang defaults to "orig": the language spoken in the video.
# Prints a header describing the track, then one "[m:ss] text" line per caption
# ("[h:mm:ss]" past one hour).
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <youtube-url> [lang|orig] [extra yt-dlp args...]" >&2
  exit 2
fi

url=$1
shift
# A leading dash means yt-dlp args follow with no language given.
lang=orig
if [[ $# -gt 0 && $1 != -* ]]; then
  lang=$1
  shift
fi

for cmd in yt-dlp jq; do
  command -v "$cmd" >/dev/null || { echo "Missing dependency: $cmd" >&2; exit 1; }
done

if [[ ! $lang =~ ^[A-Za-z0-9-]+$ ]]; then
  echo "Invalid language code: $lang" >&2
  exit 2
fi

dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT

# yt-dlp rewrites its cookie file on exit, so hand it a private copy; the
# refreshed copy replaces the original only after a successful run.
cookies=${YT_COOKIES_FILE:-${XDG_CONFIG_HOME:-$HOME/.config}/youtube-transcript/cookies.txt}
cookie_args=()
if [[ -f $cookies ]]; then
  install -m 600 "$cookies" "$dir/cookies.txt"
  cookie_args=(--cookies "$dir/cookies.txt")
fi

# Empty arrays are expanded as ${a[@]+"${a[@]}"}: bash < 4.4 (macOS) treats
# "${a[@]}" as unbound under set -u.
# YouTube's JS challenges need a runtime; yt-dlp only enables deno by default.
js_args=()
for rt in deno node bun; do
  if command -v "$rt" >/dev/null; then js_args=(--js-runtimes "$rt"); break; fi
done

# --ignore-no-formats-error: if the JS challenges can't be solved, format
# extraction fails but the subtitle tracks are usually still available.
common=(-q --skip-download --ignore-no-formats-error
  ${js_args[@]+"${js_args[@]}"} ${cookie_args[@]+"${cookie_args[@]}"} "$@")

# 1. Extract metadata once and pick the track.
# --no-playlist: watch?v=X&list=Y fetches only X. --flat-playlist: a playlist
# URL lists its entries without extracting every video.
# Warnings are kept in extract.log: a bot check can show up only as a warning,
# with stub metadata like a missing video.
if ! yt-dlp "${common[@]}" --no-playlist --flat-playlist -J -- "$url" > "$dir/info.json" 2> "$dir/extract.log"; then
  grep -v '^WARNING:' "$dir/extract.log" >&2 || true
  exit 1
fi

if [[ $(jq -r '._type // "video"' "$dir/info.json") == playlist ]]; then
  jq -r '"This is a playlist (\(.title // "untitled"), \(.entries | length) videos), not a video. Pass a single video URL, e.g.:",
    (.entries[:5][] | "  https://www.youtube.com/watch?v=\(.id)  \(.title // "")")' "$dir/info.json" >&2
  exit 1
fi

# Outputs "<kind> <track> <orig> <code> [<track name>]":
# kind is manual | auto | dubbed | translated | missing | none.
# The auto-caption track ending in "-orig" is speech recognition in the spoken language;
# on auto-dubbed videos, other "-orig" tracks transcribe the AI-dubbed audio.
# Captured first: with "read < <(jq ...)", a jq failure leaves read at EOF and
# set -e exits with no message.
if ! selection=$(jq -r --arg want "$lang" '
  (.subtitles // {} | del(.live_chat)) as $subs
  | ($subs | keys) as $manual
  | (.automatic_captions // {} | keys) as $auto
  # Best manual track for a language: exact code, then region variant (en-US),
  # then named tracks (en-<id>), preferring one named "Standard".
  | def best($t): $manual
      | map(select(. == $t or startswith($t + "-")))
      | sort_by([
          (if . == $t then 0 elif test("^[A-Za-z]{2,3}-[A-Za-z]{2}$") then 1 else 2 end),
          (($subs[.][0].name // "") | test("standard"; "i") | not)
        ])
      | first;
  def manual($m; $o): "manual \($m) \($o) \($m | sub("-[A-Za-z0-9_-]{11}$"; "")) \($subs[$m][0].name // "")";
  # Auto-dubbed videos have one "-orig" track per audio language; pick the one
  # matching the original audio (language_preference 10), else the video language.
  ((.formats // [] | map(select(.language_preference >= 10) | .language // empty) | first)
     // .language) as $audio
  | ($auto | map(select(endswith("-orig")) | rtrimstr("-orig"))) as $origs
  | ((($audio | values | split("-")[0]) as $base
       | $origs | map(select(split("-")[0] == $base)) | sort_by(. != $audio) | first)
     // $origs[0] // .language // "-") as $orig0
  # .language often carries a region (fr-FR) that the tracks lack (fr):
  # fall back to the base code when only it has tracks.
  | def avail($x): best($x) or ($auto | index($x + "-orig")) or ($auto | index($x));
  ($orig0 | split("-")[0]) as $obase
  | (if (avail($orig0) | not) and avail($obase) then $obase else $orig0 end) as $orig
  | (if $want == "orig" then $orig else $want end) as $t
  | if ($manual + $auto | length) == 0 then "none - \($orig) -"
    elif $t == "-" and ($manual | length) > 0 then
      # Original language unknown (no auto-captions): fall back to a manual track.
      manual(best("en") // $manual[0]; "-")
    elif $t == "-" then "missing - - -"
    elif best($t) then manual(best($t); $orig)
    elif ($auto | index($t + "-orig")) then
      (if $t == $orig then "auto" else "dubbed" end) + " \($t)-orig \($orig) \($t)"
    elif ($auto | index($t)) then
      (if $t == $orig then "auto" else "translated" end) + " \($t) \($orig) \($t)"
    else "missing \($t) \($orig) \($t)" end
' "$dir/info.json"); then
  echo "Could not pick a caption track from the video metadata." >&2
  exit 1
fi
read -r kind track orig code name <<< "$selection"

case $kind in
  none)
    # availability stays "needs_auth" for age-restricted videos even when the
    # cookies grant access; returned formats show whether we can actually watch it.
    availability=$(jq -r '.availability // "unknown"' "$dir/info.json")
    formats=$(jq -r '.formats // [] | length' "$dir/info.json")
    live_status=$(jq -r '.live_status // "not_live"' "$dir/info.json")
    if grep -q "confirm you.re not a bot" "$dir/extract.log"; then
      if [[ -f $cookies ]]; then
        echo "YouTube says \"Sign in to confirm you're not a bot\": the session in $cookies has expired. Re-export cookies from a logged-in browser session." >&2
      else
        echo "YouTube says \"Sign in to confirm you're not a bot\", and there is no cookie file. Export cookies from a logged-in browser session to $cookies." >&2
      fi
    elif [[ $live_status == is_live ]]; then
      echo "No captions: the video is a live stream. Captions only become available after the stream ends (24/7 streams never end)." >&2
    elif [[ $live_status == is_upcoming ]]; then
      echo "No captions: the video is an upcoming premiere or stream that hasn't started yet." >&2
    elif [[ $live_status == post_live ]]; then
      echo "No captions yet: the stream just ended and YouTube is still processing it. Try again later." >&2
    elif [[ $formats -eq 0 && $availability =~ ^(subscriber_only|premium_only|needs_auth|private)$ ]]; then
      echo "No captions available: video is restricted ($availability). The cookies' account must have access." >&2
    elif [[ $(jq -r '.channel_id // ""' "$dir/info.json") == "" ]]; then
      # A removed or nonexistent video yields a stub with no channel.
      echo "Video is unavailable or does not exist." >&2
    else
      echo "This video has no captions." >&2
    fi
    exit 1 ;;
  missing)
    available=$(jq -r '[.subtitles // {} | keys[] | select(. != "live_chat")] | join(", ")' "$dir/info.json")
    echo "No '$lang' captions. Original language: $orig. Manual subtitles: ${available:-none}." >&2
    echo "Auto-generated captions can be machine-translated to most languages; pass that code or 'orig'." >&2
    exit 1 ;;
esac

# 2. Download only the chosen track, reusing the extracted metadata.
sub_flag=--write-subs
[[ $kind == manual ]] || sub_flag=--write-auto-subs
yt-dlp "${common[@]}" --no-warnings --load-info-json "$dir/info.json" "$sub_flag" \
  --sub-langs "$track" --sub-format json3 -o "$dir/sub" >&2

file=$(find "$dir" -name 'sub.*.json3' | head -n1)
if [[ -z $file ]]; then
  echo "yt-dlp did not write the '$track' captions." >&2
  exit 1
fi

case $kind in
  manual) desc="manual subtitles"
    [[ -n $name ]] && desc+=" \"$name\""
    [[ $orig == - ]] && desc+="; original language unknown" ;;
  auto) desc="auto-generated, original language" ;;
  dubbed) desc="auto-generated from AI-dubbed audio; original language: $orig" ;;
  translated) desc="machine-translated from $orig auto-captions" ;;
esac
echo "[Transcript language: $code — $desc]"
echo
jq -r 'def pad: tostring | if length < 2 then "0" + . else . end;
  .events[] | select(.segs)
  | ([.segs[].utf8] | join("") | gsub("\\s+"; " ") | ltrimstr(" ") | rtrimstr(" ")) as $text
  | select($text != "")
  | (.tStartMs / 1000 | floor) as $s
  | (if $s >= 3600 then "\($s / 3600 | floor):\($s % 3600 / 60 | floor | pad)" else "\($s / 60 | floor)" end) as $min
  | "[\($min):\($s % 60 | pad)] \($text)"' "$file"

# Persist cookies YouTube refreshed during this run so the session lasts longer.
# Atomic replace: a concurrent run never reads a half-written file. Failure to
# write back (read-only file or directory) is not an error.
if [[ -s $dir/cookies.txt ]] && tmp=$(mktemp "$cookies.XXXXXX" 2>/dev/null); then
  { cp "$dir/cookies.txt" "$tmp" && mv "$tmp" "$cookies"; } 2>/dev/null || rm -f "$tmp"
fi
