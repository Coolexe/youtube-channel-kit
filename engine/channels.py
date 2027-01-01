"""Start a channel, choose which channels to watch, and start an episode."""
import re
import shutil
import sys
import urllib.request

from .common import CHANNELS, ROOT, channel, read_json, rel, save_json, slug

LENGTHS = {"shorts": [20, 60], "long": [480, 1500]}


def look_up(who):
    """Turn @handle, a link or an id into (name, id). Reads one public page."""
    who = who.strip()
    if re.fullmatch(r"UC[\w-]{22}", who):
        url = "https://www.youtube.com/channel/" + who
    elif who.startswith("http"):
        url = who
    else:
        url = "https://www.youtube.com/@" + who.lstrip("@")
    if not re.match(r"https://(www\.)?youtube\.com/", url):
        sys.exit("Give me a YouTube handle such as @YouTube, or a youtube.com link.")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "en"}), timeout=20) as r:
            return found(r.read().decode("utf-8", "replace")) or sys.exit(f"I opened {url} but found no channel there.")
    except OSError as e:
        sys.exit(f"I couldn't open {url}: {e}")


def found(page):
    cid = re.search(r'"externalId":"(UC[\w-]{22})"', page) or re.search(r"channel_id=(UC[\w-]{22})", page)
    name = re.search(r'<meta property="og:title" content="([^"]+)"', page)
    return (name.group(1) if name else cid.group(1), cid.group(1)) if cid else None


def new(name, handle, makes):
    d = CHANNELS / slug(name)
    if d.exists():
        sys.exit(f"{rel(d)} is already there. Choose another name.")
    cid = look_up(handle)[1] if handle else None
    d.mkdir(parents=True)
    info = read_json(ROOT / "templates" / "channel.json")
    info.update(name=name, handle=handle or "", id=cid, makes=makes, seconds=LENGTHS[makes])
    save_json(d / "channel.json", info)
    rules = read_json(ROOT / "templates" / "rules.json")
    rules["rules"] = [{**{k: v for k, v in r.items() if k != "for"}, "results": []} for r in rules["rules"] if r["for"] in (makes, "both")]
    save_json(d / "rules.json", rules)
    for f in ("LOOK.md", "IDEAS.md"):
        shutil.copy(ROOT / "templates" / f, d / f)
    (d / "inbox").mkdir()
    (d / "inbox" / "PUT-STUDIO-EXPORTS-HERE.txt").write_text("Export audience retention from YouTube Studio as CSV and drop the file here.\n", encoding="utf-8")
    print(f"Made {rel(d)}." + ("" if cid else " It has no YouTube handle yet. Add one later with: python3 kit.py handle " + d.name + " @handle"))
    print(f"Now run: python3 kit.py next {d.name}")


def handle(name, who):
    d = channel(name)
    c = read_json(d / "channel.json")
    title, c["id"] = look_up(who)
    c["handle"] = who if who.startswith("@") else c["handle"]
    save_json(d / "channel.json", c)
    print(f"Connected to {title} ({c['id']}). I only read what is public.")


def watch(name, who):
    d = channel(name)
    c = read_json(d / "channel.json")
    for w in who:
        title, cid = look_up(w)
        c["watch"][title] = cid
        print(f"  watching {title}")
    save_json(d / "channel.json", c)


def episode(name, title):
    d = channel(name)
    makes = read_json(d / "channel.json")["makes"]
    n = 1 + max([int(p.name[:2]) for p in (d / "episodes").glob("[0-9][0-9]-*")] or [0])
    e = d / "episodes" / f"{n:02d}-{slug(title)[:40].strip('-')}"
    ep = read_json(ROOT / "templates" / f"episode-{makes}.json")
    ep["title"] = title
    save_json(e / "episode.json", ep)
    print(f"Made {rel(e)}/episode.json. Fill it in, then run: python3 kit.py check {d.name}/{n:02d}")
