"""Read the public numbers once a day and write one page a person can act on."""
import csv
import statistics
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

from . import comments, rules, steps
from .common import all_channels, channel, now, read_json, rel, today, when

FIELDS = ["time", "channel", "own", "id", "kind", "published", "views", "likes", "title"]
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "m": "http://search.yahoo.com/mrss/"}


def read_feed(xml, name, own, t):
    rows = []
    for e in ET.fromstring(xml).findall("a:entry", NS):
        stats, star = e.find(".//m:statistics", NS), e.find(".//m:starRating", NS)
        if stats is not None:
            rows.append({"time": t.isoformat(), "channel": name, "own": int(own), "id": e.find("yt:videoId", NS).text, "kind": "short" if "/shorts/" in e.find("a:link", NS).get("href") else "long",
                         "published": e.find("a:published", NS).text, "views": int(stats.get("views")), "likes": int(star.get("count")) if star is not None else 0, "title": e.find("a:title", NS).text or ""})
    return rows


def snapshot(d):
    """One request a channel, three seconds apart. It stops at the first refusal."""
    c, t, rows, problems = read_json(d / "channel.json"), now(), [], []
    todo = ([(c["name"], c["id"], 1)] if c["id"] else []) + [(n, i, 0) for n, i in c["watch"].items()]
    for i, (name, cid, own) in enumerate(todo):
        if i:
            time.sleep(3)
        try:
            with urllib.request.urlopen(urllib.request.Request("https://www.youtube.com/feeds/videos.xml?channel_id=" + cid, headers={"User-Agent": "Mozilla/5.0"}), timeout=15) as r:
                rows += read_feed(r.read(), name, own, t)
        except urllib.error.HTTPError as e:
            problems.append(f"{name}: YouTube answered {e.code}." + (" It has no public videos yet, or the id is wrong." if e.code == 404 else ""))
            if e.code in (403, 429):
                problems.append("I stopped there. Try again tomorrow.")
                break
        except (OSError, ET.ParseError) as e:
            problems.append(f"{name}: {e}")
    if rows:
        f = d / "data" / "snapshots.csv"
        f.parent.mkdir(exist_ok=True)
        fresh = not f.exists()
        with open(f, "a", newline="", encoding="utf-8") as h:
            w = csv.DictWriter(h, FIELDS)
            if fresh:
                w.writeheader()
            w.writerows(rows)
    return rows, problems


def load(d):
    f = d / "data" / "snapshots.csv"
    if not f.exists():
        return []
    with open(f, newline="", encoding="utf-8") as h:
        return [{**r, "views": int(r["views"]), "likes": int(r["likes"]), "own": int(r["own"])} for r in csv.DictReader(h)]


def gains(snaps):
    """New views a day, from two readings at least 12 hours apart."""
    by, out = {}, []
    for r in sorted(snaps, key=lambda r: r["time"]):
        by.setdefault(r["id"], []).append(r)
    for g in by.values():
        last = g[-1]
        before = [r for r in g if (when(last["time"]) - when(r["time"])).total_seconds() >= 43200]
        if before:
            days = (when(last["time"]) - when(before[-1]["time"])).total_seconds() / 86400
            out.append({**last, "a_day": (last["views"] - before[-1]["views"]) / days})
    return sorted(out, key=lambda r: -r["a_day"])


def winners(rows, t, least=1.5):
    """Recent videos that beat their own channel's middle video. A giant channel's big number doesn't count by itself."""
    newest, out = {}, []
    for r in sorted(rows, key=lambda r: r["time"]):
        newest[r["id"]] = r
    for key in {(r["channel"], r["kind"]) for r in newest.values()}:
        g = [r for r in newest.values() if (r["channel"], r["kind"]) == key]
        old = [r["views"] for r in g if (t - when(r["published"])).days >= 7]
        mid = statistics.median(old) if len(old) >= 4 else 0
        if mid:
            out += [{**r, "times": r["views"] / mid} for r in g if not r["own"] and r["views"] / mid >= least and (t - when(r["published"])).days <= 120]
    return sorted(out, key=lambda r: -r["times"])


def page(d, rows, problems):
    snaps, cell = load(d), lambda s: s.replace("|", "/").replace("[", "(").replace("]", ")")[:70]
    link = lambda r: f"[{cell(r['title'])}](https://www.youtube.com/watch?v={r['id']})"
    who, job, cmd = steps.next_step(d)
    L = [f"# {read_json(d / 'channel.json')['name']}, {today()}", "", "## Do this next", "", f"**{who}:** {job}"] + (["", "```bash", cmd, "```"] if cmd else [])
    L += ["", "## Your videos", ""]
    g, mine = [r for r in gains(snaps) if r["own"]], [r for r in rows if r["own"]]
    if g:
        L += ["| Video | Views | New a day |", "|---|---|---|"] + [f"| {link(r)} | {r['views']:,} | {r['a_day']:+,.0f} |" for r in g[:8]]
    else:
        L += [f"First reading saved for {len(mine)} of your videos. Growth shows from the next one." if mine else "None are public yet."]
    L += ["", "## Beating their own channel's normal", ""]
    w = winners(snaps, now())[:10]
    L += (["| Times normal | Channel | Kind | Video | Views |", "|---|---|---|---|---|"] + [f"| {r['times']:.1f}x | {cell(r['channel'])} | {r['kind']} | {link(r)} | {r['views']:,} |" for r in w]) if w else ["Nothing today."]
    L += ["", "## What viewers keep saying", ""] + comments.lines_for_daily(d)
    L += ["", "## Your rules", ""] + rules.lines_for_daily(d)
    return "\n".join(L + (["", "## Problems", ""] + ["- " + p for p in problems] if problems else [])) + "\n"


def daily(name=None, no_comments=False):
    for d in [channel(name)] if name else all_channels():
        rows, problems = snapshot(d)
        if not no_comments and comments.due(d) and not any("stopped" in p for p in problems):
            problems += comments.read(d, quiet=True)
        out = d / "daily" / f"{today()}.md"
        out.parent.mkdir(exist_ok=True)
        out.write_text(page(d, rows, problems), encoding="utf-8")
        print(f"{rel(out)}: {len(rows)} videos read. {' '.join(problems) or 'No problems.'}")
