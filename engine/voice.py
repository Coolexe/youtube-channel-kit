"""Find out when every line is said, and whether every word can be understood. Uses faster-whisper, on this computer."""
import difflib
import re
import subprocess
import sys

from .common import clock, ffmpeg, many, picture_print, read_json, save_json, seconds

SMALL = "zero one two three four five six seven eight nine ten eleven twelve".split()
norm = lambda w: (lambda s: SMALL[int(s)] if s.isdigit() and int(s) < len(SMALL) else s)(re.sub(r"[^\w]", "", w.lower()))


def hear(path, language):
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("This needs faster-whisper. Install it with: pip install -r requirements.txt")
    model = WhisperModel("small" if language != "en" else "small.en", device="cpu", compute_type="int8")
    parts, _ = model.transcribe(str(path), word_timestamps=True, beam_size=5, language=language, condition_on_previous_text=False)
    return [(norm(w.word), float(w.start), float(w.end)) for s in parts for w in s.words or [] if norm(w.word)]


def line_up(lines, heard, total):
    """Match the script to what was heard. Words that weren't heard get a time between their neighbours."""
    flat = [(i, w) for i, l in enumerate(lines) for w in l["say"].split() if norm(w)]
    at = {}
    for m in difflib.SequenceMatcher(None, [norm(w) for _, w in flat], [h[0] for h in heard], False).get_matching_blocks():
        for k in range(m.size):
            at[m.a + k] = heard[m.b + k][1:]
    gone = [flat[i][1] for i in range(len(flat)) if i not in at]
    lost = [l["id"] for n, l in enumerate(lines) if not any(i in at for i, (k, _) in enumerate(flat) if k == n)]
    if lost:
        sys.exit("I couldn't hear these lines at all: " + ", ".join(lost) + ". Is this the right recording?")
    keys = sorted(at)
    for i in range(len(flat)):
        if i not in at:
            a = max((k for k in keys if k < i), default=None)
            b = min((k for k in keys if k > i), default=None)
            lo, hi = at[a][1] if a is not None else 0.0, at[b][0] if b is not None else total
            n, p = (b if b is not None else len(flat)) - (a if a is not None else -1) - 1, i - (a if a is not None else -1) - 1
            at[i] = (lo + (hi - lo) * p / n, lo + (hi - lo) * (p + 1) / n)
    out = []
    for n, l in enumerate(lines):
        w = [{"w": flat[i][1], "t0": round(at[i][0], 2), "t1": round(at[i][1], 2)} for i in range(len(flat)) if flat[i][0] == n]
        out.append({"id": l["id"], "t0": w[0]["t0"], "t1": w[-1]["t1"], "words": w})
    return out, gone


def listen(ep, path, save=None):
    """Writes timing.json next to the script. Works on a voice recording or on the finished video."""
    e, c = read_json(ep / "episode.json"), read_json(ep.parent.parent / "channel.json")
    total = seconds(path)
    lines, gone = line_up(e["lines"], hear(path, c.get("language", "en")), total)
    n = sum(len(l["words"]) for l in lines)
    save_json(save or ep / "timing.json", {"from": path.name, "seconds": round(total, 2), "lines": lines, **({"pictures": picture_print(path)} if path.suffix.lower() in (".mp4", ".mov") else {})})
    print(f"{n - len(gone)} of {many(n, 'word')} were understood. It runs {clock(total)}." + (" Not caught: " + ", ".join(gone[:12]) + ". Listen to those yourself." if gone else ""))
    return lines


def cut(ep, path):
    """Save one WAV a line, cut halfway through the silence between lines."""
    lines, out = listen(ep, path), ep / "voice"
    out.mkdir(exist_ok=True)
    total = seconds(path)
    edges = [0.0] + [(a["t1"] + b["t0"]) / 2 for a, b in zip(lines, lines[1:])] + [total]
    for l, a, b in zip(lines, edges, edges[1:]):
        subprocess.run([ffmpeg(), "-v", "error", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(path), "-vn", "-ac", "1", "-ar", "48000", str(out / f"{l['id']}.wav")], check=True)
    print(f"Saved {many(len(lines), 'file')} in {out.name}/, one for each line.")
