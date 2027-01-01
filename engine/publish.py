"""Make everything the YouTube upload page asks for. It never uploads anything.

One folder for each upload, and the chapter rules, are adapted from AI Video Factory by Ersin KOÇ (MIT, see CREDITS.md).
"""
import os
import shutil
import subprocess
import sys

from . import pictures, story
from .common import clock, ffmpeg, read_json, rel, seconds

LIMITS = {"title": 100, "description": 5000, "tags": 500}        # YouTube's own limits
AI_RULES = "https://support.google.com/youtube/answer/14328491"


def stamp(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def cues(lines):
    """One caption a sentence, eight words at most. A caption stays a moment longer, but never into the next one."""
    out = []
    for x in lines:
        part = []
        for i, w in enumerate(x["words"]):
            part.append(w)
            if w["w"][-1] in ".?!" or len(part) == 8 or i + 1 == len(x["words"]):
                out.append([part[0]["t0"], part[-1]["t1"], " ".join(p["w"] for p in part)])
                part = []
    for i, c in enumerate(out):
        c[1] = max(c[0] + 0.2, min(c[1] + 0.35, out[i + 1][0] - 0.04) if i + 1 < len(out) else c[1] + 0.35)
    return out


def srt(lines):
    return "".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{t}\n\n" for i, (a, b, t) in enumerate(cues(lines), 1))


def chapters(marks, length):
    """For long videos. YouTube needs the first at 0:00, at least three, and at least ten seconds each."""
    keep = []
    for t, name in sorted(marks):
        if not keep or (t - keep[-1][0] >= 10 and length - t >= 10):
            keep.append((t if keep else 0, name))
    return [f"{clock(t)} {name}" for t, name in keep] if len(keep) >= 3 and length > 180 else []


def description(ep, lines, length):
    marks, part = [], None
    for l in lines:
        if l.get("part") and l["part"] != part:
            part = l["part"]
            marks.append((l["t0"], part))
    p = [ep["publish"]["description"].strip(), "\n".join(chapters(marks, length)), "What we simplified:\n" + "\n".join("- " + s for s in ep.get("left_out", [])), "Sources:\n" + "\n".join("- " + c["source"] for c in ep.get("claims", [])), ep["publish"].get("small_print", "")]
    return "\n\n".join(x for x in p if x)


def blockers(ep, video):
    e, ch, timing = story.load(ep)
    bad = [m for ok, m, _ in story.check(e, ch, timing) if not ok]
    ok, why = pictures.passed(ep, video)
    if not ok:
        bad.append(why)
    if timing and timing.get("pictures") != pictures.picture_print(video):
        bad.append("The captions were timed on another version of the video. Run: python3 kit.py listen EPISODE VIDEO")
    if not timing:
        bad.append("There are no captions yet. Run: python3 kit.py listen EPISODE VIDEO")
    return bad


def page(ep, bad, desc):
    u, tags = ep["publish"], ", ".join(ep["publish"]["tags"])
    for k, v in (("title", ep["title"]), ("description", desc), ("tags", tags)):
        if len(v) > LIMITS[k] or "<" in v or ">" in v:
            sys.exit(f"The {k} is too long for YouTube, or has a < or > in it.")
    top = "READY. Read it once more, then upload it yourself." if not bad else "NOT READY. Fix these first:\n" + "\n".join("- " + b for b in bad)
    return f"""{top}

TITLE
{ep['title']}

DESCRIPTION
{desc}

TAGS (they matter very little, so don't spend time here)
{tags}

FIRST COMMENT (post it yourself, then pin it)
{u['comment']}

SETTINGS
- Subtitles: upload captions.srt.
- Thumbnail: cover.jpg.
- Made for kids: your decision.
- Altered or AI-made content: your decision. Read YouTube's page before you answer: {AI_RULES}

AFTER YOU UPLOAD
python3 kit.py live EPISODE VIDEO_ID
"""


def build(ep, video):
    e, out = read_json(ep / "episode.json"), ep / "publish"
    if not e.get("publish", {}).get("description") or not e["publish"].get("comment"):
        sys.exit('Fill in "publish" in episode.json first: description, tags, comment and cover_at.')
    bad, timing = blockers(ep, video), read_json(ep / "timing.json", {})
    lines, _ = story.timed(e, timing or None)
    out.mkdir(exist_ok=True)
    text = page(e, bad, description(e, lines, seconds(video)))
    (out / "youtube.txt").write_text(text, encoding="utf-8")
    if timing:
        (out / "captions.srt").write_text(srt(timing["lines"]), encoding="utf-8")
    own = next((p for p in (ep / "cover.png", ep / "cover.jpg") if p.exists()), None)
    src = ["-i", str(own)] if own else ["-ss", str(e["publish"].get("cover_at", 1)), "-i", str(video)]
    subprocess.run([ffmpeg(), "-v", "error", "-y", *src, "-frames:v", "1", "-q:v", "3", str(out / "cover.jpg")], check=True)
    v = out / "video.mp4"
    if v.exists():
        v.unlink()
    if not bad:
        try:
            os.link(video, v)          # the same file in two places, so it takes no extra room
        except OSError:
            shutil.copy(video, v)
    print(rel(out) + ("\nREADY to upload by hand." if not bad else "\nNOT READY:\n  " + "\n  ".join(bad)))
    return len(bad)
