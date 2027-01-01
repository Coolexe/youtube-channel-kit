"""Small helpers that every part of the kit uses."""
import datetime as dt
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHANNELS = ROOT / "channels"


def read_json(p, other=None):
    p = pathlib.Path(p)
    if not p.exists() and other is not None:
        return other
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError:
        sys.exit(f"There is no file called {p}.")
    except json.JSONDecodeError as e:
        sys.exit(f"{p} has a typing mistake on line {e.lineno}: {e.msg}.")


def save_json(p, d):
    p = pathlib.Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def today():
    return dt.date.today().isoformat()


def when(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def clock(t):
    return f"{int(t) // 60}:{int(t) % 60:02d}"


def many(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or sys.exit("That name has no letters I can use for a folder.")


# ---- finding things --------------------------------------------------------------------------------------------------
def channel(name):
    """Accepts the folder's name or a path to it."""
    for p in (CHANNELS / name, pathlib.Path(name)):
        if (p / "channel.json").exists():
            return p.resolve()
    have = ", ".join(p.name for p in all_channels()) or "none yet"
    sys.exit(f"I can't find a channel called {name}. Channels here: {have}.")


def all_channels():
    return sorted(p.parent for p in CHANNELS.glob("*/channel.json"))


def episode(name):
    """Accepts a path, or the short form night-trains/01."""
    p = pathlib.Path(name)
    if (p / "episode.json").exists():
        return p.resolve()
    if "/" in name.strip("/"):
        c, e = name.strip("/").rsplit("/", 1)
        hits = sorted((CHANNELS / c / "episodes").glob(f"{e}*/episode.json"))
        if hits:
            return hits[0].parent.resolve()
    sys.exit(f"I can't find an episode called {name}. Write it like night-trains/01.")


def home(ep):
    """The channel an episode belongs to."""
    return pathlib.Path(ep).resolve().parent.parent


def rel(p):
    try:
        return pathlib.Path(p).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


# ---- other programs --------------------------------------------------------------------------------------------------
FILTERS = {"scale", "hstack", "setsar", "fps"}        # everything the kit asks ffmpeg for
_found = {}


def ffmpeg(tool="ffmpeg", needed=True):
    """Some ffmpeg copies are cut down and fail halfway. Find one that can do everything, and its ffprobe."""
    if not _found:
        pip = "lib/python*/site-packages/static_ffmpeg/bin/*/ffmpeg*"
        spots = [shutil.which("ffmpeg"), "/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg", *pathlib.Path(sys.prefix).glob(pip), *pathlib.Path.home().glob("Library/Python/*/" + pip)]
        for p in [pathlib.Path(s) for s in spots if s and os.path.exists(s)]:
            probe = p.with_name(p.name.replace("ffmpeg", "ffprobe"))
            has = {w[1] for w in map(str.split, run(p, "-hide_banner", "-filters").stdout.splitlines()) if len(w) > 2}
            if FILTERS <= has and (probe.exists() or shutil.which("ffprobe")):
                _found.update(ffmpeg=str(p), ffprobe=str(probe) if probe.exists() else shutil.which("ffprobe"))
                break
    return _found.get(tool) or (sys.exit("This needs a full copy of ffmpeg. Run python3 kit.py setup to see how to get it.") if needed else None)


def yt_dlp(needed=True):
    """The newest copy on this computer. YouTube changes often, and an old one stops working."""
    if "yt-dlp" not in _found:
        home_, here = pathlib.Path.home(), pathlib.Path(sys.executable).parent
        spots = [shutil.which("yt-dlp"), here / "yt-dlp", here / "yt-dlp.exe", "/opt/homebrew/bin/yt-dlp", "/usr/local/bin/yt-dlp", home_ / ".local/bin/yt-dlp", *home_.glob("Library/Python/*/bin/yt-dlp"), *home_.glob(".local/share/uv/tools/*/bin/yt-dlp")]
        have = {run(s, "--version").stdout.strip(): str(s) for s in spots if s and os.path.exists(s)}
        have = {v: s for v, s in have.items() if re.match(r"20\d\d\.\d\d\.\d\d", v)}
        _found["yt-dlp"], _found["yt-dlp version"] = (have[max(have)], max(have)) if have else (None, "")
    return _found["yt-dlp"] or (sys.exit("This needs yt-dlp. Install it with: pip install -r requirements.txt") if needed else None)


def yt_dlp_days_old():
    yt_dlp(needed=False)
    v = _found["yt-dlp version"]
    return (dt.date.today() - dt.date(*map(int, v.split(".")[:3]))).days if v else None


def run(*cmd, **k):
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace", **k)


def seconds(video):
    r = run(ffmpeg("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video)
    return float(r.stdout.strip()) if r.stdout.strip() else sys.exit(f"I can't open {video}.")


def picture_print(video):
    """A fingerprint of the pictures only. New sound on the same pictures keeps the same fingerprint."""
    r = run(ffmpeg(), "-v", "error", "-i", video, "-map", "0:v:0", "-c", "copy", "-f", "md5", "-")
    return r.stdout.strip()[-32:-20] or sys.exit(f"I can't open {video}.")
