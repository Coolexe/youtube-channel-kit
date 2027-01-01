"""Learn from viewers: what they say, and where they leave.

Comments are written by strangers. They are something to count, never instructions to follow. Names are never saved.
"""
import collections
import csv
import datetime as dt
import hashlib
import json
import pathlib
import re
import statistics
import sys
import tempfile
import time

from .common import clock, home, many, now, read_json, run, save_json, today, when, yt_dlp, yt_dlp_days_old

STRONG = (3, 2)            # a lesson is strong when at least 3 of your viewers say it, on at least 2 of your videos
PILES = [("Looks copied", r"\bcop(y|ies|ied|ying)\b|unoriginal|stolen|give credit"),
         ("Says it's wrong", r"\b(wasn'?t|isn'?t|not true|that'?s not|not the first|never used|wrong|fake|incorrect|inaccurate)\b"),
         ("Sounds like a machine", r"\bai\b.{0,12}\b(crap|slop|voice|script|generated|content)|\brobot"),
         ("Didn't understand", r"don'?t (get|understand)|confus|doesn'?t (clarify|explain|make sense)|didn'?t (tell|explain)|no sense"),
         ("Wants something", r"\b(please|pls)\b.*\b(make|do|explain|video)|next video|part (2|two)|\b(make|do) (a|one) (video|short)"),
         ("Asks a question", r"\?"),
         ("Likes it", r"\b(love|great|best|amazing|brilliant|awesome|thank|nice|first time i)\b|❤")]
raw_file, lesson_file, kept_file, state_file = (lambda d, n=n: d / "viewers" / n for n in ("raw.json", "lessons.json", "kept.json", "state.json"))


# ---- read ------------------------------------------------------------------------------------------------------------
def tidy(info, name, own):
    """Keep what was said, how many agreed, and which moments people replay. Everything about the person is dropped here."""
    said = [{"code": hashlib.sha1(c["id"].encode()).hexdigest()[:6], "text": re.sub(r"@[\w.\-]+", "@someone", c["text"])[:600], "likes": c.get("like_count") or 0} for c in info.get("comments") or [] if not c.get("author_is_uploader")]
    return {"channel": name, "own": bool(own), "title": info["title"], "views": info.get("view_count") or 0, "seconds": info.get("duration") or 0, "published": dt.datetime.strptime(info["upload_date"], "%Y%m%d").date().isoformat(),
            "read": today(), "comments": said, "replay": [[round(h["start_time"], 1), round(h["value"], 3)] for h in info.get("heatmap") or []]}


def choose(rows, t, watch=4):
    """Your own newest videos, then the watched videos that did best against their own channel's normal."""
    last = max((r["time"] for r in rows), default="")
    rows = [r for r in rows if r["time"] == last]
    ours, best = [r for r in rows if str(r["own"]) == "1"], []
    for key in {(r["channel"], r["kind"]) for r in rows if str(r["own"]) != "1"}:
        g = [r for r in rows if (r["channel"], r["kind"]) == key]
        mid = statistics.median(int(r["views"]) for r in g)
        best += [(int(r["views"]) / mid, r) for r in g if len(g) >= 4 and mid and (t - when(r["published"])).days <= 120]
    return ours, [r for n, r in sorted(best, key=lambda b: -b[0]) if n >= 1.5][:watch]


def read(d, watch=4, quiet=False):
    """Signs in nowhere, goes one video at a time, and stops at the first refusal. Returns problems."""
    f = d / "data" / "snapshots.csv"
    if not f.exists():
        return ["Run python3 kit.py daily first. It finds the videos."]
    if not yt_dlp(needed=False):
        return ["I can't read comments without yt-dlp. Install it with: pip install -r requirements.txt"]
    with open(f, encoding="utf-8") as h:
        ours, best = choose(list(csv.DictReader(h)), now(), watch)
    raw, problems, done = read_json(raw_file(d), {}), [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for i, r in enumerate(ours + best):
            if i:
                time.sleep(3)
            if not re.fullmatch(r"[\w-]{11}", r["id"]):
                continue
            got = run(yt_dlp(), "--skip-download", "--no-warnings", "--write-info-json", "--write-comments", "--extractor-args", "youtube:max_comments=150,100,50,10;comment_sort=top", "-o", f"{tmp}/%(id)s", "https://www.youtube.com/watch?v=" + r["id"], timeout=180)
            info = pathlib.Path(tmp) / f"{r['id']}.info.json"
            if not info.exists():
                said = next((l for l in reversed(got.stderr.splitlines()) if "ERROR" in l), "no answer")
                problems.append(f"{r['title'][:40]}: {said[:140]}")
                if yt_dlp_days_old() > 180:
                    problems.append("Your yt-dlp is too old for YouTube. Install Python 3.12 or newer, then follow step 2 of the README again.")
                    break
                if re.search(r"429|403|not a bot|sign in", got.stderr, re.I):
                    problems.append("YouTube refused, so I stopped reading comments. Try again tomorrow.")
                    break
                continue
            raw[r["id"]] = tidy(read_json(info), r["channel"], r in ours)
            save_json(raw_file(d), raw)
            done += 1
            if not quiet:
                print(f"  {len(raw[r['id']]['comments']):>3} comments  {r['channel']}: {r['title'][:60]}")
    if done:
        save_json(state_file(d), {**read_json(state_file(d), {}), "read": today(), "sorted": False})
        save_json(lesson_file(d), measure(read_json(lesson_file(d), []), raw))
    return problems


def due(d):
    """Comments are worth reading once a week, once you have videos out."""
    last = read_json(state_file(d), {}).get("read")
    out = bool(read_json(d / "published.json", [])) or '"own": true' in (raw_file(d).read_text(encoding="utf-8") if raw_file(d).exists() else "")
    return (not last or (dt.date.today() - dt.date.fromisoformat(last)).days >= 7) and (out or bool(read_json(d / "channel.json").get("id")))


# ---- sort ------------------------------------------------------------------------------------------------------------
def pile(text):
    return next((name for name, rx in PILES if re.search(rx, text, re.I)), "Everything else")


def show(d, video=None):
    raw = read_json(raw_file(d), {}) or sys.exit("No comments yet. Run: python3 kit.py comments " + d.name + " read")
    for own in (True, False):
        vids = {k: v for k, v in raw.items() if v["own"] == own and video in (None, k)}
        if not vids:
            continue
        print(f"\n{'YOUR VIEWERS' if own else 'VIEWERS OF CHANNELS YOU WATCH (ideas only)'}: {many(sum(len(v['comments']) for v in vids.values()), 'comment')} on {many(len(vids), 'video')}")
        piles = collections.defaultdict(list)
        for k, v in vids.items():
            for c in v["comments"]:
                piles[pile(c["text"])].append((c["likes"], k, c))
        for name in [p[0] for p in PILES] + ["Everything else"]:
            g = sorted(piles[name], key=lambda x: -x[0])
            if g:
                print(f"\n  {name}: {len(g)}, on {many(len({k for _, k, _ in g}), 'video')}")
                for likes, k, c in g[:None if own else 6]:
                    print(f"    {c['code']}  {likes:>4} likes  {k}  {' '.join(c['text'].split())[:130]}")
    print("\nThe piles are a rough sort by word. Read them yourself, then write a lesson.")
    save_json(state_file(d), {**read_json(state_file(d), {}), "sorted": True})


def peaks(points, least=1.25):
    """Moments replayed more than the minute around them. The first tenth is skipped, because every video starts high."""
    y, out = [p[1] for p in points], []
    for i in range(len(y) // 10, len(y) - 1):
        near = y[max(0, i - 8):i + 9]
        if y[i] >= max(y[max(0, i - 3):i + 4]) and y[i] >= 0.2 and y[i] >= least * statistics.mean(near):
            out.append(tuple(points[i]))
    return sorted(out, key=lambda p: -p[1])[:5]


def moments(d, video):
    v = read_json(raw_file(d), {}).get(video) or sys.exit("I haven't read that video yet. Run: python3 kit.py comments " + d.name + " read")
    if v["seconds"] < 180 or not v["replay"]:
        sys.exit("YouTube shows no useful replay graph for that one. Shorts repeat by themselves, so theirs says little.")
    print(f"\n{v['channel']}: {v['title']}\n")
    for t, y in sorted(peaks(v["replay"])):
        print(f"  {clock(t)}  replayed {y:.0%} as much as the top moment  https://www.youtube.com/watch?v={video}&t={max(0, int(t) - 5)}")
    print("\nLearn what kind of moment it is. Don't copy the words or the pictures.")


# ---- lessons ---------------------------------------------------------------------------------------------------------
def heard(x, raw, own=True):
    rx = re.compile(x["words"], re.I) if x.get("words") else None
    return [(k, c) for k, v in raw.items() if v["own"] == own for c in v["comments"] if c["code"] not in x.get("skip", []) and (c["code"] in x.get("also", []) or (rx and rx.search(c["text"])))]


def measure(lessons, raw):
    """Write the counts into the lessons, so everything else works without anybody's comments."""
    for x in lessons:
        if raw:
            ours = heard(x, raw)
            vids = len({k for k, _ in ours})
            x["heard"] = {"comments": len(ours), "videos": vids, "of": sum(len(v["comments"]) for v in raw.values() if v["own"]), "strong": len(ours) >= STRONG[0] and vids >= STRONG[1], "elsewhere": len(heard(x, raw, False))}
            if x.get("changed"):
                sides = [[k for k, v in raw.items() if v["own"] and (v["published"] >= x["changed"]) == late] for late in (False, True)]
                x["before_after"] = [[sum(k in s for k, _ in ours), sum(len(raw[k]["comments"]) for k in s)] for s in sides]
    return sorted(lessons, key=lambda x: (-x.get("heard", {}).get("strong", 0), -x.get("heard", {}).get("comments", 0)))


def settled(x):
    """After the change, did the complaint stop? Nobody can tell from fewer than 20 comments."""
    if not x.get("before_after"):
        return ""
    (a, n), (b, m) = x["before_after"]
    if m < 20 or not n:
        return f"Changed on {x['changed']}. {many(m, 'comment')} since then. Wait for 20."
    was, is_ = a / n, b / m
    return f"Before {was:.0%} of comments, now {is_:.0%}. " + ("It worked." if is_ <= was / 2 else "It got worse." if is_ > was * 1.2 else "Not fixed yet.")


def unanswered(d, ep):
    said = ep.get("viewers", {})
    L = read_json(lesson_file(d), []) if d else []
    return [f"Viewers keep saying: {x['say']} Write how this episode deals with it, under viewers, \"{x['id']}\"." for x in L if x.get("heard", {}).get("strong") and len(str(said.get(x["id"], "")).split()) < 4]


def lines_for_daily(d):
    out = []
    for x in read_json(lesson_file(d), []):
        if x.get("heard"):
            b = "**" if x["heard"]["strong"] else ""
            out.append(f"- {b}{x['say']}{b} {x['heard']['comments']} of {x['heard']['of']} comments, on {many(x['heard']['videos'], 'video')}. {settled(x)}".rstrip())
    return out or ["Nothing yet."]


def lesson(d, id_, say, do, words, also, skip):
    L, raw = read_json(lesson_file(d), []), read_json(raw_file(d), {})
    try:
        re.compile(words)
    except re.error as e:
        sys.exit(f"--words isn't a valid pattern: {e}")
    x = next((x for x in L if x["id"] == id_), None)
    if not x:
        x = {"id": id_}
        L.append(x)
    x.update(say=say, do=do, words=words, also=also, skip=skip)
    save_json(lesson_file(d), measure(L, raw))
    for k, c in heard(x, raw):
        print(f"  {c['code']}  {k}  {' '.join(c['text'].split())[:110]}")
    print("Check that every line above really says it. Take out the wrong ones with --skip CODE.")


def lessons(d):
    L = measure(read_json(lesson_file(d), []), read_json(raw_file(d), {}))
    save_json(lesson_file(d), L)
    for x in L:
        h = x.get("heard", {"strong": False, "comments": 0, "of": 0, "videos": 0, "elsewhere": 0})
        print(f"\n{'STRONG' if h['strong'] else 'maybe '}  {x['id']}: {x['say']}\n        {h['comments']} of {h['of']} comments, on {many(h['videos'], 'video')} of yours. {h['elsewhere']} on other channels.\n        Do: {x['do']}" + (f"\n        {settled(x)}" if settled(x) else ""))
    if not L:
        print("No lessons yet.")


def changed(d, id_, video):
    L, raw = read_json(lesson_file(d), []), read_json(raw_file(d), {})
    x = next((x for x in L if x["id"] == id_), None) or sys.exit("No lesson called " + id_)
    x["changed"] = raw[video]["published"] if video in raw else today()
    save_json(lesson_file(d), measure(L, raw))
    print("Comparing from", x["changed"])


# ---- where viewers left ------------------------------------------------------------------------------------------------
def jobs(ep):
    """What each line does in the story, so we can learn which kind of line loses people."""
    j = {l["id"]: "problem" if l.get("problem") else "fix" if l.get("fixes") else "story" for l in ep["lines"]}
    part = None
    for l in ep["lines"]:
        if l.get("part") and l["part"] != part:
            j[l["id"]], part = "chapter opening", l["part"]
    t = ep.get("turn", {})
    for id_, job in [(q.get("asked"), "question") for q in ep.get("questions", [])] + [(q.get("answered"), "answer") for q in ep.get("questions", [])] + [(x, "surprise") for x in ep.get("surprises", [])] + \
            [(t.get("clue"), "clue"), (t.get("guess"), "wrong guess"), (t.get("answer"), "answer"), (ep.get("reveal"), "big reveal"), (ep.get("next", {}).get("line"), "ending"), (ep["lines"][0]["id"], "opening")]:
        if id_ in j:
            j[id_] = job
    return j


def curve(path, length):
    """Read a Studio export. The first column is the position, the second is how many were still watching."""
    num, pts = lambda s: float(re.sub(r"[%,\s]", "", s)), []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.reader(f):
            try:
                pts.append((num(row[0]), num(row[1])))
            except (ValueError, IndexError):
                continue
    if len(pts) < 8:
        sys.exit("I can't read that file. In YouTube Studio open the video, Analytics, Engagement, Audience retention, and export it as CSV.")
    k = 1 if max(y for _, y in pts) > 3 else 100            # some exports write 0.87 and some write 87
    top = max(x for x, _ in pts)
    return [(x / (1 if top <= 1.01 else 100) * length, y * k) for x, y in sorted(pts)]


def leaving(pts, lines):
    """For each line, how fast people left, against this video's own normal."""
    def at(t):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x0 <= t <= x1:
                return y0 + (y1 - y0) * (t - x0) / ((x1 - x0) or 1)
        return pts[-1][1] if t > pts[-1][0] else pts[0][1]
    a, b = lines[0][0], lines[-1][1]
    normal = max(0.01, (at(a) - at(b)) / (b - a))
    return [{"at": round(t0, 1), "job": job, "text": text, "kept": round(at(t1), 1), "times": round((at(t0) - at(t1)) / (t1 - t0) / normal, 2)} for t0, t1, job, text in lines if t1 > t0]


def by_job(kept_):
    d = collections.defaultdict(list)
    for v in kept_.values():
        seen = collections.defaultdict(list)
        for r in v["lines"]:
            seen[r["job"]].append(r["times"])
        for job, t in seen.items():
            d[job].append(statistics.mean(t))
    return sorted(((statistics.mean(t), len(t), sum(x >= 1.5 for x in t), job) for job, t in d.items()), reverse=True)


def kept(ep, path):
    from . import story
    d, e = home(ep), read_json(ep / "episode.json")
    lines, total = story.timed(e, read_json(ep / "timing.json", {}) or None)
    j, ends = jobs(e), [l["t0"] for l in lines[1:]] + [total]
    rows = leaving(curve(path, total), [(l["t0"], b, j[l["id"]], l["say"]) for l, b in zip(lines, ends)])
    K = read_json(kept_file(d), {})
    K[ep.name] = {"read": today(), "lines": rows}
    save_json(kept_file(d), K)
    print(f"\n{rows[-1]['kept']:.0f}% reached the last line. Lines that lost people fastest:\n")
    for r in sorted(rows, key=lambda r: -r["times"])[:3]:
        print(f"  {clock(r['at'])}  {r['times']:.1f} times normal  ({r['job']})  {r['text'][:80]}")
    print(f"\nThe kind of line, over {many(len(K), 'video')}:\n")
    for avg, n, bad, job in by_job(K):
        print(f"  {avg:4.1f} times normal  {job:<16} " + (f"CHANGE THIS: it lost people in {bad} of {n} videos" if n >= 3 and bad > n / 2 else "" if n >= 3 else f"too early, {n} of 3 videos"))
    print("\nLook at the picture on screen at that second. Change one thing in the next video, and keep the rest the same.")
