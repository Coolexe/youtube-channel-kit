"""The automation: look at what exists, and name the one next job and who does it."""
import datetime as dt

from . import comments, pictures, story
from .common import home, read_json, rel

CLAUDE, YOU = "Claude", "You"


def video_of(ep):
    return next((p for p in (ep / "video.mp4", ep / "video.mov") if p.exists()), None)


def short_name(ep):
    c = home(ep)
    return f"{c.name}/{ep.name[:2]}" if c.parent.name == "channels" else rel(ep)


def next_step(d, day=None):
    """Returns (who, what to do, the command)."""
    day, c, n = day or dt.date.today(), read_json(d / "channel.json"), d.name if d.parent.name == "channels" else rel(d)
    empty = [k for k in ("about", "viewer", "different") if len(c.get(k, "").split()) < 4]
    if empty:
        return YOU, f"Tell Claude about the channel. Still missing in channel.json: {', '.join(empty)}.", ""
    if len(c["watch"]) < 3:
        return CLAUDE, "Find at least three channels worth watching, small ones with a surprise hit first. Show the owner, then add them.", f"python3 kit.py watch {n} @handle @handle @handle"
    if "TODO" in (d / "LOOK.md").read_text(encoding="utf-8"):
        return CLAUDE, "Design the look with the owner and fill in every TODO in LOOK.md.", ""
    out = {r["episode"]: r for r in read_json(d / "published.json", [])}
    for r in out.values():
        if r.get("watched") is None and (day - dt.date.fromisoformat(r["date"])).days >= 7:
            return YOU, f"\"{r['title']}\" has been out for a week. Read two numbers in YouTube Studio, and export audience retention into inbox/.", f"python3 kit.py numbers {n}/{r['episode'][:2]} --stayed 70 --watched 85"
    state = comments.read_json(comments.state_file(d), {})
    if state.get("read") and not state.get("sorted"):
        return CLAUDE, "New comments came in. Read them and write or update the lessons.", f"python3 kit.py comments {n} show"
    todo = [p.parent for p in sorted((d / "episodes").glob("*/episode.json")) if p.parent.name not in out]
    if not todo:
        return CLAUDE, "Pick the next subject with the owner, from IDEAS.md and the newest page in daily/. Then start it.", f'python3 kit.py episode {n} "Working title"'
    ep = todo[0]
    e, ch, timing = story.load(ep)
    s, got = short_name(ep), story.check(e, ch, timing)
    fix = [m for ok, m, who in got if not ok and who == CLAUDE]
    if fix:
        return CLAUDE, f"Write the script of {ep.name}. {len(fix)} checks still fail. First: {fix[0]}", f"python3 kit.py check {s}"
    owner = [m for ok, m, who in got if not ok]
    if owner:
        return YOU, owner[0], f"python3 kit.py check {s}"
    video = video_of(ep)
    if not timing:
        return YOU, "Record the script in one take, or make it with a voice you're allowed to earn money with. Save it in the episode's folder.", f"python3 kit.py listen {s} {rel(ep)}/voice.wav"
    if not video:
        return CLAUDE, f"Read the mistake notebook, then make the pictures. Save the finished video as {rel(ep)}/video.mp4.", f"python3 kit.py mistakes {n}"
    if timing.get("pictures") != pictures.picture_print(video):
        return CLAUDE, "Listen to the finished video, so the captions match it.", f"python3 kit.py listen {s} {rel(video)}"
    ok, why = pictures.passed(ep, video)
    if not ok:
        return CLAUDE, why + " Draw the sheets, look at each one, and fill in the answers.", f"python3 kit.py pictures {s}"
    page = ep / "publish" / "youtube.txt"
    if not page.exists() or not page.read_text(encoding="utf-8").startswith("READY") or not (ep / "publish" / "video.mp4").exists():
        return CLAUDE, "Make the upload folder.", f"python3 kit.py publish {s}"
    return YOU, f"Watch it once more, then upload it yourself. Everything is in {rel(ep)}/publish.", f"python3 kit.py live {s} VIDEO_ID"
