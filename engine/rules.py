"""Rules are guesses until this channel's own videos prove them."""
import sys

from .common import home, many, read_json, rel, save_json, today

GAP, NEED = 5, 3        # a look must win by 5 points, and nobody decides anything before 3 finished pairs


def status(rule):
    s = sum(1 if r["result"] == "win" else -1 for r in rule["results"])
    return "kept" if s >= 3 else "dropped" if s <= -3 else "on trial"


def vote(data, id_, video, outcome, why):
    r = next((r for r in data["rules"] if r["id"] == id_), None) or sys.exit("No rule called " + id_ + ". Rules: " + ", ".join(r["id"] for r in data["rules"]))
    r["results"] = [x for x in r["results"] if x["video"] != video] + [{"video": video, "result": outcome, "why": why, "date": today()}]   # one vote a video
    return status(r)


def result(ep, id_, outcome, why):
    d = home(ep)
    data = read_json(d / "rules.json")
    print(f"{id_} is now {vote(data, id_, ep.name, outcome, why)}.")
    save_json(d / "rules.json", data)


def live(ep, video):
    d, e = home(ep), read_json(ep / "episode.json")
    rows = read_json(d / "published.json", [])
    if any(r["episode"] == ep.name for r in rows):
        sys.exit("That episode is already recorded.")
    known = {r["id"] for r in read_json(d / "rules.json")["rules"]}
    if set(e.get("tests", [])) - known:
        sys.exit("episode.json tests a rule that isn't in rules.json: " + ", ".join(set(e["tests"]) - known))
    rows.append({"episode": ep.name, "video": video, "title": e["title"], "date": today(), "tests": e.get("tests", []), "look": e.get("look", ""), "pair": e.get("pair", "")})
    save_json(d / "published.json", rows)
    print("Recorded. In 7 days the daily page will ask for its numbers.")


def numbers(ep, stayed, watched):
    d = home(ep)
    rows = read_json(d / "published.json", [])
    r = next((r for r in rows if r["episode"] == ep.name), None) or sys.exit(f"First record the upload: python3 kit.py live {rel(ep)} VIDEO_ID")
    r.update(stayed=stayed, watched=watched, numbers_on=today())
    save_json(d / "published.json", rows)
    print(f"Saved. {verdict(rows)}")
    if r["tests"]:
        print("This video tested: " + ", ".join(r["tests"]) + ". Record each one with: python3 kit.py result")


def verdict(rows):
    """Compare two looks. Similar subjects share a pair, one in each look."""
    pairs = {}
    for r in rows:
        if r.get("pair") and r.get("look") and r.get("watched") is not None:
            pairs.setdefault(str(r["pair"]), []).append(r)
    wins, done = {}, 0
    for g in pairs.values():
        if len(g) == 2 and g[0]["look"] != g[1]["look"]:
            done += 1
            for k in ("stayed", "watched"):
                a, b = g[0].get(k), g[1].get(k)
                if a is not None and b is not None and abs(a - b) >= GAP:
                    w = g[0] if a > b else g[1]
                    wins[w["look"]] = wins.get(w["look"], 0) + 1
                    break
    if not done:
        return "No pair of looks is finished yet."
    line = f"{many(done, 'pair')} finished. " + (", ".join(f"{k} won {n}" for k, n in wins.items()) or "No winner yet") + "."
    if done < NEED:
        return line + " Too early to decide."
    best = max(wins, key=wins.get) if wins else None
    return line + (f" Use {best}." if best and wins[best] == done else " Not clear. Make two more pairs.")


def lines_for_daily(d):
    L = read_json(d / "rules.json")["rules"]
    out = [f"- {r['rule']} **{status(r)}**, {sum(x['result'] == 'win' for x in r['results'])} for and {sum(x['result'] == 'loss' for x in r['results'])} against." for r in L if r["results"]]
    fresh = [r for r in L if not r["results"]]
    return out + ([f"- {len(fresh)} not tested yet. Try this one next: {fresh[0]['rule']}"] if fresh else [])
