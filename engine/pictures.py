"""Look at the finished pictures properly, and remember what went wrong. Works on any video file, however it was made.

Writing what you see before you judge it, the points, and the notebook are adapted from AI Video Factory by Ersin KOÇ (MIT, see CREDITS.md).
"""
import concurrent.futures
import re
import subprocess
import sys

from .common import ffmpeg, home, many, picture_print, read_json, rel, save_json, today

# id, points lost, the question, and what to do next time
CHECKS = [
    ("story", 3, "Does it show what the line says?", "Show what the line says, not something near it."),
    ("empty", 3, "Is there something worth looking at?", "Never leave an empty screen."),
    ("spoiler", 3, "Is the answer still hidden until its own line?", "Check the background for the answer before you give it."),
    ("covered", 3, "Are faces, labels and the main thing clear of anything in front?", "Keep things away from faces and labels."),
    ("cut", 3, "Are faces, words and the main thing clear of the edge?", "Aim the camera at what matters."),
    ("true", 3, "Is every object, costume, map and number right for the facts?", "Check each object against its source before you show it."),
    ("phone", 3, "Are labels clear of captions and YouTube's buttons?", "Keep labels out of the bottom fifth and the right edge."),
    ("readable", 1, "Can you read every word at phone size?", "Make words bigger, or show fewer."),
    ("size", 1, "Is the important thing big enough to notice?", "Move closer to what the line is about."),
    ("busy", 1, "Is there one clear thing to look at?", "Take something away."),
    ("same", 1, "Does it look different from the line before?", "Change the camera distance by at least a quarter."),
    ("still", 1, "Does something happen between the two pictures?", "Give every line one thing that moves."),
    ("look", 1, "Does it follow LOOK.md?", "Read LOOK.md again before you draw."),
    ("other", 1, "Is it free of anything else a viewer would call broken?", "Fix it, then write down what it was."),
]
ALWAYS = ("story", "empty", "spoiler", "true", "busy", "other")
NOTES = {"sees": "Who and what is there, and what are they doing?", "words": "Every word on screen, and where it sits.", "edges": "What touches an edge, or covers something else?"}
LAZY = re.compile(r"^(ok(ay)?|fine|good|none|nothing( wrong)?|n/?a|pass(ed)?|yes|no( (issues?|problems?))?( found)?|looks? (fine|good|ok))[.!]?$", re.I)
PASS, LEAST = 8, 20


def times(l):
    """Two pictures a line: soon after it starts, and near its end."""
    return [round(l["t0"] + (l["t1"] - l["t0"]) * k, 2) for k in (0.3, 0.95)]


def too_long(frames, step, limit):
    """Stretches where the picture barely changes. frames: small grey pictures, one every `step` seconds."""
    out, s, n = [], 0, len(frames[0]) if frames else 1
    busy = lambda f: sum(abs(x - sum(f) / n) for x in f) / n or 1
    for i in range(1, len(frames) + 1):
        if i == len(frames) or sum(abs(a - b) for a, b in zip(frames[s], frames[i])) / n >= 0.2 * busy(frames[s]):
            if (i - s) * step > limit:
                out.append((s * step, i * step))
            s = i
    return out


def show(ep, video, only=None):
    from . import story
    e, out = read_json(ep / "episode.json"), ep / "pictures"
    timing = read_json(ep / "timing.json", {}) or sys.exit("First find out when every line is said: python3 kit.py listen EPISODE VIDEO")
    lines, _ = story.timed(e, timing)
    lines = [l for l in lines if not only or l["id"] in only]
    if only and len(lines) != len(only):
        sys.exit("Some of those lines don't exist. Lines: " + ", ".join(l["id"] for l in e["lines"]))
    out.mkdir(exist_ok=True)
    if not only:
        for old in out.glob("sheet*.jpg"):
            old.unlink()
    groups = [lines[i:i + 3] for i in range(0, len(lines), 3)]

    def sheet(job):
        n, g = job
        name, T = out / f"{'again' if only else 'sheet'}{n}.jpg", [t for l in g for t in times(l)]
        chain = "".join(f"[{i}:v]scale=-2:640,setsar=1[v{i}];" for i in range(len(T))) + "".join(f"[v{i}]" for i in range(len(T))) + (f"hstack=inputs={len(T)}" if len(T) > 1 else "null")
        r = subprocess.run([ffmpeg(), "-v", "error", "-y", *[x for t in T for x in ("-ss", str(t), "-i", str(video))], "-filter_complex", chain, "-frames:v", "1", "-q:v", "3", str(name)], capture_output=True, text=True)
        return name, g, r.stderr if r.returncode else ""
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for name, g, bad in pool.map(sheet, enumerate(groups, 1)):
            if bad:
                sys.exit(bad)
            print(f"{rel(name)}: " + " | ".join(l["id"] for l in g))
    f = out / "answers.json"
    old = read_json(f, {"lines": {}}) if only else {"lines": {}}
    for l in lines:
        old["lines"][l["id"]] = {"says": l["say"], "should_show": l.get("show", ""), **{k: "" for k in NOTES}, "verdict": {c[0]: None for c in CHECKS}, "why": {}}
    save_json(f, {"how": "Look at the pictures first and fill in the three notes. Only then give each check pass, fail or na. Every fail needs a 'why'.", "notes": NOTES, "checks": {c[0]: c[2] for c in CHECKS}, "pictures": picture_print(video), "lines": old["lines"]})
    raw = subprocess.run([ffmpeg(), "-v", "error", "-i", str(video), "-vf", "fps=2,scale=24:24:flags=area", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    for a, b in too_long([raw[i:i + 576] for i in range(0, len(raw) - 575, 576)], 0.5, 6 if read_json(home(ep) / "channel.json")["makes"] == "shorts" else 12):
        print(f"  {a:.0f} to {b:.0f} s: the picture barely changes. Move the camera or change the shot in there.")
    print("Now look at the pictures and fill in", rel(f))


def problem(line, seen):
    """Why an answer can't be trusted, or None."""
    for k in NOTES:
        v = (line.get(k) or "").strip()
        if len(v) < LEAST or LAZY.match(v):
            return f"'{k}' doesn't say what is in the picture"
        if v.lower() in seen:
            return f"'{k}' is copied from another line"
        seen.add(v.lower())
    for c in CHECKS:
        v = line["verdict"].get(c[0])
        if v not in ("pass", "fail", "na"):
            return f"'{c[0]}' has no verdict"
        if v == "na" and c[0] in ALWAYS:
            return f"'{c[0]}' always applies"
        if v == "fail" and len(line.get("why", {}).get(c[0]) or "") < LEAST:
            return f"'{c[0]}' failed but doesn't say why"


def grade(a):
    seen, rows = set(), []
    for i, x in a["lines"].items():
        bad = problem(x, seen)
        pts = None if bad else max(0, 10 - sum(c[1] for c in CHECKS if x["verdict"][c[0]] == "fail"))
        rows.append((i, pts, bad or ", ".join(f"{k}: {x['why'][k]}" for k, v in x["verdict"].items() if v == "fail")))
    return rows


def passed(ep, video):
    f = ep / "pictures" / "answers.json"
    if not f.exists():
        return False, "Nobody has looked at the pictures yet."
    a = read_json(f)
    low = [i for i, p, _ in grade(a) if p is None or p < PASS]
    if low:
        return False, "These pictures need work: " + ", ".join(low) + "."
    if a["pictures"] != picture_print(video):
        return False, "The pictures changed after they were checked. Look again."
    return True, "All the pictures passed."


def score(ep):
    a, d = read_json(ep / "pictures" / "answers.json"), home(ep)
    rows, book = grade(a), read_json(d / "mistakes.json", {"mistakes": []})
    for i, pts, text in rows:
        print(f"  {'again' if pts is None else str(pts) + '/10':>6}  {i:<10} {text}")
        for k, v in a["lines"][i]["verdict"].items():
            if pts is not None and v == "fail":
                remember(book, ep.name, i, k, a["lines"][i]["why"][k])
    save_json(d / "mistakes.json", book)
    low = [r[0] for r in rows if r[1] is None or r[1] < PASS]
    print(f"\n{len(rows) - len(low)} of {len(rows)} passed (8 or more)." + (f" Fix, then look again at: {','.join(low)}" if low else ""))
    return len(low)


def remember(book, video, line, check, why):
    """One entry for each kind of mistake. It counts videos, so a repeat in the same video changes nothing."""
    m = next((m for m in book["mistakes"] if m["check"] == check), None)
    if not m:
        m = {"check": check, "next_time": next(c[3] for c in CHECKS if c[0] == check), "seen": []}
        book["mistakes"].append(m)
    if not any(s["video"] == video and s["line"] == line for s in m["seen"]):
        m["seen"].append({"video": video, "line": line, "what": why, "date": today()})
    return book


def mistakes(d):
    book = read_json(d / "mistakes.json", {"mistakes": []})["mistakes"]
    for m in sorted(book, key=lambda m: (-len({s["video"] for s in m["seen"]}), -len(m["seen"])))[:10]:
        print(f"{many(len({s['video'] for s in m['seen']}), 'video')}: {m['next_time']}\n    last time: {m['seen'][-1]['what']} ({m['seen'][-1]['video']}, {m['seen'][-1]['line']})")
    if not book:
        print("The notebook is empty.")
