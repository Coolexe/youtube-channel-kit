#!/usr/bin/env python3
"""Run a YouTube channel from one folder. It never uploads, posts or spends anything.

START      setup                                     what this computer still needs
           demo                                      add a finished example channel to look at
           new "Night Trains" --makes shorts|long    start a channel (add --handle @you if it exists)
           handle CHANNEL @you                       connect your real channel later
           watch CHANNEL @one @two @three            channels to learn from

EVERY DAY  daily [CHANNEL]                           read public numbers and comments, write today's page
           next [CHANNEL]                            the one next job, and who does it

MAKE       episode CHANNEL "Title"                   start an episode
           check EPISODE                             test the script before anyone records or draws it
           listen EPISODE FILE [--cut]               time the script to a recording or a finished video
           mistakes CHANNEL                          what went wrong before. Read it before you draw
           premiere EPISODE                          an editable timeline from the clips made so far
           pictures EPISODE [--lines a,b]            two pictures for every line, to look at
           score EPISODE                             mark the pictures out of 10
           publish EPISODE                           captions, cover, title and description, ready to paste

LEARN      live EPISODE VIDEO_ID                     you uploaded it
           numbers EPISODE --stayed 70 --watched 85  after 7 days, from YouTube Studio
           kept EPISODE FILE.csv                     which lines lost people
           result EPISODE RULE win|loss "why"        what this video proved
           comments CHANNEL read|show|lessons        what viewers say
           comments CHANNEL lesson ID "they say" "we do" --words "pattern" [--also codes] [--skip codes]
           comments CHANNEL moments VIDEO_ID         what people replay in a long video
           comments CHANNEL changed ID VIDEO_ID      compare before and after a fix

           selftest                                  check that the kit itself works

CHANNEL is the folder's name, such as night-trains. EPISODE is night-trains/01.
"""
import argparse
import pathlib
import shutil
import sys

if sys.version_info < (3, 9):
    sys.exit("This needs Python 3.9 or newer. Get it from python.org.")
sys.dont_write_bytecode = True
for s in (sys.stdout, sys.stderr):
    if hasattr(s, "reconfigure"):
        s.reconfigure(encoding="utf-8", errors="replace")

from engine import channels, comments, common, daily, pictures, premiere, publish, rules, steps, story, voice  # noqa: E402


def setup():
    import importlib.util
    skill = [common.ROOT / ".claude/skills/animate", pathlib.Path.home() / ".claude/skills/animate", *pathlib.Path.home().glob(".claude/plugins/**/skills/animate")]
    rows = [("Python 3.9 or newer", True, "everything", ""),
            ("a full ffmpeg", common.ffmpeg(needed=False), "pictures, captions, covers", "Mac: brew install ffmpeg. Windows: winget install ffmpeg"),
            ("yt-dlp", common.yt_dlp(needed=False), "reading public comments", "pip install -r requirements.txt"),
            ("faster-whisper", importlib.util.find_spec("faster_whisper"), "timing the voice and making captions", "pip install -r requirements.txt"),
            ("Node", shutil.which("node"), "drawing with the animate skill (optional)", "nodejs.org"),
            ("the animate skill", any(p.exists() for p in skill), "one way to draw the video (optional)", "github.com/cth9191/animate")]
    age = common.yt_dlp_days_old()
    if age and age > 180:
        rows[2] = ("a newer yt-dlp", False, "reading public comments", "install Python 3.12 or newer, then follow step 2 of the README again")
    for name, ok, why, how in rows:
        print(f"  {'ok     ' if ok else 'missing'}  {name:<22} for {why}" + ("" if ok else f"\n           get it: {how}"))
    print("\nThe daily page, the script check and the next step work with Python alone.")


def demo():
    d = common.CHANNELS / "small-parts"
    if d.exists():
        sys.exit("The example is already in channels/small-parts.")
    shutil.copytree(common.ROOT / "example" / "small-parts", d)
    print("Added channels/small-parts. Now try:\n  python3 kit.py next small-parts\n  python3 kit.py check small-parts/01")


def what_next(name):
    found = [common.channel(name)] if name else common.all_channels()
    if not found:
        print('There is no channel here yet. Start one:\n  python3 kit.py new "Your Channel" --makes shorts')
    for d in found:
        who, job, cmd = steps.next_step(d)
        print(f"{common.read_json(d / 'channel.json')['name']}\n  {who}: {job}" + (f"\n  {cmd}" if cmd else ""))


def video(ep):
    return steps.video_of(ep) or sys.exit(f"Save the finished video as {common.rel(ep)}/video.mp4 first.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage="python3 kit.py COMMAND ...")
    sp = ap.add_subparsers(dest="cmd", metavar="COMMAND", required=True)

    def cmd(name, *args, **flags):
        p = sp.add_parser(name)
        for a in args:
            p.add_argument(a.rstrip("?*"), nargs={"?": "?", "*": "+"}.get(a[-1]))
        for k, v in flags.items():
            p.add_argument("--" + k.replace("_", "-"), **v)
    flag, listed = {"action": "store_true"}, {"type": lambda s: [x for x in s.split(",") if x], "default": []}
    for c in ("setup", "demo", "selftest"):
        cmd(c)
    cmd("new", "name", makes={"choices": ["shorts", "long"], "required": True}, handle={})
    cmd("handle", "channel", "who")
    cmd("watch", "channel", "who*")
    cmd("daily", "channel?", no_comments=flag)
    cmd("next", "channel?")
    cmd("episode", "channel", "title")
    for c in ("check", "premiere", "score", "publish"):
        cmd(c, "episode")
    cmd("listen", "episode", "file", cut=flag)
    cmd("mistakes", "channel")
    cmd("pictures", "episode", lines=listed)
    cmd("live", "episode", "video")
    cmd("numbers", "episode", stayed={"type": float}, watched={"type": float, "required": True})
    cmd("kept", "episode", "file")
    cmd("result", "episode", "rule", "outcome", "why")
    cmd("comments", "channel", "what", "id?", "say?", "do?", words={"default": ""}, also=listed, skip=listed)
    a = ap.parse_args()
    ep = common.episode(a.episode) if hasattr(a, "episode") else None
    f = pathlib.Path(a.file) if hasattr(a, "file") else None
    if f and not f.exists():
        sys.exit(f"There is no file called {f}.")
    if a.cmd == "setup": setup()
    elif a.cmd == "demo": demo()
    elif a.cmd == "selftest":
        import tests
        tests.main()
    elif a.cmd == "new": channels.new(a.name, a.handle, a.makes)
    elif a.cmd == "handle": channels.handle(a.channel, a.who)
    elif a.cmd == "watch": channels.watch(a.channel, a.who)
    elif a.cmd == "daily": daily.daily(a.channel, a.no_comments)
    elif a.cmd == "next": what_next(a.channel)
    elif a.cmd == "episode": channels.episode(a.channel, a.title)
    elif a.cmd == "check": sys.exit(1 if story.show(ep) else 0)
    elif a.cmd == "listen": (voice.cut if a.cut else voice.listen)(ep, f)
    elif a.cmd == "mistakes": pictures.mistakes(common.channel(a.channel))
    elif a.cmd == "premiere": premiere.build(ep)
    elif a.cmd == "pictures": pictures.show(ep, video(ep), a.lines)
    elif a.cmd == "score": sys.exit(1 if pictures.score(ep) else 0)
    elif a.cmd == "publish": sys.exit(1 if publish.build(ep, video(ep)) else 0)
    elif a.cmd == "live": rules.live(ep, a.video)
    elif a.cmd == "numbers": rules.numbers(ep, a.stayed, a.watched)
    elif a.cmd == "kept": comments.kept(ep, f)
    elif a.cmd == "result":
        if a.outcome not in ("win", "loss"):
            sys.exit("The outcome is win or loss.")
        rules.result(ep, a.rule, a.outcome, a.why)
    elif a.cmd == "comments":
        d = common.channel(a.channel)
        if a.what == "read":
            print("\n".join(comments.read(d)) or f"\nNow run: python3 kit.py comments {a.channel} show")
        elif a.what == "show": comments.show(d, a.id)
        elif a.what == "lessons": comments.lessons(d)
        elif a.what == "moments" and a.id: comments.moments(d, a.id)
        elif a.what == "changed" and a.say: comments.changed(d, a.id, a.say)
        elif a.what == "lesson" and a.do and (a.words or a.also): comments.lesson(d, a.id, a.say, a.do, a.words, a.also, a.skip)
        else: sys.exit("Use read, show, lessons, moments, changed or lesson. Run python3 kit.py --help to see how.")


if __name__ == "__main__":
    main()
