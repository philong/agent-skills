import re
from itertools import combinations

def read_srt_file(path):
    """Reads file content, trying UTF-8-sig first, then UTF-8, then CP1252, and falls back to UTF-8 with replacement."""
    for encoding in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            with open(path, "r", encoding=encoding) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()

def time_to_seconds(t_str):
    """Converts timestamp (HH:MM:SS,mmm or variations) to float seconds."""
    t_str = t_str.replace(",", ".")
    match = re.match(r"(?:(\d+):)?(\d+):(\d+)(?:\.(\d+))?", t_str)
    if not match:
        raise ValueError(f"Invalid timestamp format: {t_str}")
    h = int(match.group(1) or 0)
    m = int(match.group(2))
    s = int(match.group(3))
    
    # Handle millisecond padding
    ms_str = match.group(4) or "0"
    ms = int(ms_str.ljust(3, '0')[:3])
    return h * 3600 + m * 60 + s + ms / 1000.0

def seconds_to_time(seconds):
    """Converts float seconds back to SRT timestamp format (HH:MM:SS,mmm)."""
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
    """Parses SRT file and returns a list of dictionaries with subtitle block details."""
    content = read_srt_file(path)
    # Split blocks by blank lines, handling potential carriage returns or multiple empty lines
    blocks = re.split(r'\r?\n\s*\r?\n', content.strip())
    res = []
    for b in blocks:
        lines = b.split("\n")
        lines = [l.strip() for l in lines if l.strip()]
        if len(lines) >= 3:
            # First line is index, second line is time range, remaining are text
            m = re.search(r"(\d+:\d+:\d+[.,]\d+) --> (\d+:\d+:\d+[.,]\d+)", lines[1])
            if m:
                start_raw = m.group(1)
                end_raw = m.group(2)
                try:
                    start_sec = time_to_seconds(start_raw)
                    end_sec = time_to_seconds(end_raw)
                    text = " ".join(lines[2:])
                    res.append({
                        "index": lines[0],
                        "start_sec": start_sec,
                        "end_sec": end_sec,
                        "start_raw": start_raw,
                        "end_raw": end_raw,
                        "text": text,
                        "raw_time_line": lines[1]
                    })
                except ValueError:
                    continue
    return res

def theil_sen(times, offsets):
    """Robust Theil-Sen regression estimator. Returns (intercept, slope, median_abs_residual)."""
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

def simple_similarity(text1, text2):
    """Calculates a simple text-length similarity score to filter mismatching lines."""
    # Prune HTML tags
    t1 = re.sub(r'<[^>]+>', '', text1)
    t2 = re.sub(r'<[^>]+>', '', text2)
    # Keep only alphanumeric chars in lowercase
    t1 = re.sub(r'\W+', '', t1).lower()
    t2 = re.sub(r'\W+', '', t2).lower()
    if not t1 or not t2:
        return 0.5
    # Calculate length similarity metric
    return 1.0 - abs(len(t1) - len(t2)) / max(len(t1), len(t2))
