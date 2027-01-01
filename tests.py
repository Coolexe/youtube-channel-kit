"""Checks that the kit works. No internet, no other programs. Run: python3 kit.py selftest"""
import copy
import datetime as dt
import json
import pathlib
import shutil
import tempfile

from engine import channels, comments, common, daily, pictures, premiere, publish, rules, steps, story, voice

SAMPLE = common.ROOT / "example" / "small-parts"
EP = SAMPLE / "episodes" / "01-window-hole"


def fails(ep, ch, timing=None):
    return [m for ok, m, _ in story.check(ep, ch, timing) if not ok]


def test_short_script():
    ep, ch, _ = story.load(EP)
    ep.update(owner_read=True, voice="mine")
    assert fails(ep, ch) == [], fails(ep, ch)
    L = ep["lines"]
    change = lambda **k: fails({**copy.deepcopy(ep), **k}, ch)
    for want, k in (("60 letters", {"title": "Windows #plane"}), ("cover_words", {"cover_words": "Plane window"}), ("aloud", {"owner_read": False}), ("earn money", {"voice": "free-plan"}),
                    ("source", {"claims": [{"say": "x"}]}), ("under left_out", {"left_out": []}), ("16 words", {"repeat_line": "Never said."}), ("under questions", {"questions": [{"asked": "through", "answered": "ask"}]}),
                    ("fair clue", {"turn": {"clue": "through", "guess": "guess", "answer": "where"}}), ("next episode", {"next": {}}), ("never-say", {"title": "A life hack for planes"}),
                    ("fixes it", {"lines": [{k: v for k, v in l.items() if k != "fixes"} for l in L]}), ("what we see", {"lines": [{**l, "show": ""} for l in L]}), ("Say the strange thing", {"lines": L + [{"id": "z", "say": "You won't believe this.", "show": "a b c"}]}),
                    ("what is happening", {"lines": [{**L[0], "say": "It was 1954."}] + L[1:]}), ("range is", {"lines": L + [{"id": f"x{i}", "say": "one two three four five six seven eight nine ten", "show": "a b c"} for i in range(9)]}), ("same id", {"lines": L + [L[0]]})):
        assert any(want in m for m in change(**k)), (want, change(**k))
    assert fails({"lines": []}, ch) == ["Write the script first. Every line needs an id and something to say."]


def long_episode():
    words = ["Mira has one hour of air left.", "So how did she get stuck in a room with two doors?"]
    lines = [{"id": "a0", "part": "Cold open", "say": words[0], "show": "a lit room"}, {"id": "a1", "part": "Cold open", "say": words[1], "show": "two steel doors"}]
    for p in range(1, 6):
        for i in range(12):
            n = (9, 22, 14, 30, 6)[i % 5]
            lines.append({"id": f"p{p}l{i}", "part": f"{p}. Part", "say": " ".join(["word"] * n).capitalize() + ("?" if i == 11 and p < 5 else "."), "show": "a b c"})
    lines[-1]["say"] = "The door was never locked."
    Q = [{"asked": "a1", "answered": "p5l11"}] + [{"asked": f"p{p}l11", "answered": f"p{p + 1}l6"} for p in range(1, 5)]
    return {"title": "Inside the Room With Two Doors", "cover_words": "One hour", "lines": lines, "questions": Q, "turn": {"clue": "p1l2", "guess": "p3l3", "answer": "p5l11"}, "people": ["Mira"], "surprises": ["p1l4", "p2l3"], "reveal": "p3l2",
            "repeat_line": "The door was never locked.", "claims": [{"say": "x", "source": "https://example.org"}], "left_out": ["x"], "owner_read": True, "voice": "mine"}


def test_long_script():
    ep, ch = long_episode(), {"name": "C", "makes": "long", "seconds": [300, 1500], "never_say": []}
    assert fails(ep, ch) == [], fails(ep, ch)
    for want, k in (("biggest reveal", {"reveal": "p1l1"}), ("nothing left to wonder", {"questions": [ep["questions"][0]] + [{"asked": "p1l1", "answered": "p1l3"}] * 3}), ("two surprising", {"surprises": []}), ("first 30 seconds", {"people": ["Nobody"]})):
        assert any(want in m for m in fails({**ep, **k}, ch)), (want, fails({**ep, **k}, ch))
    assert story.flattest([5, 6, 5, 7, 6, 20]) == 5 and story.flattest([3, 12, 5, 20]) == 1


def test_daily():
    t = dt.datetime(2030, 1, 10, tzinfo=dt.timezone.utc)
    xml = ('<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns:media="http://search.yahoo.com/mrss/"><entry><yt:videoId>abc</yt:videoId><title>A &amp; B</title>'
           '<link rel="alternate" href="https://www.youtube.com/shorts/abc"/><published>2030-01-01T00:00:00+00:00</published><media:group><media:community><media:starRating count="5"/><media:statistics views="100"/></media:community></media:group></entry></feed>')
    r = daily.read_feed(xml, "X", 1, t)[0]
    assert (r["views"], r["likes"], r["kind"], r["title"]) == (100, 5, "short", "A & B")
    mk = lambda i, v, day=0, own=0: {"id": i, "views": v, "likes": 0, "own": own, "channel": "C", "kind": "long", "title": i, "published": "2029-12-20T00:00:00+00:00", "time": (t + dt.timedelta(days=day)).isoformat()}
    assert daily.gains([mk("a", 100), mk("a", 300, 2), mk("b", 10)])[0]["a_day"] == 100 and daily.gains([mk("a", 100), mk("a", 300, .2)]) == []
    w = daily.winners([mk(k, v) for k, v in (("a", 10), ("b", 10), ("c", 10), ("d", 50))], t)
    assert [x["id"] for x in w] == ["d"] and w[0]["times"] == 5 and daily.winners([mk("a", 10), mk("b", 99)], t) == []      # two videos can't show what is normal
    assert channels.found('<meta property="og:title" content="Night"><script>"externalId":"UC' + "a" * 22 + '"') == ("Night", "UC" + "a" * 22) and channels.found("nothing") is None


def test_comments():
    info = {"title": "T", "view_count": 9, "duration": 30, "upload_date": "20300105", "comments": [{"id": f"Ug{i}x4AaABAg", "text": "@somebody.else-1 you copied them", "author": "@somebody", "author_url": "x"} for i in range(50)] + [{"id": "own", "text": "thanks", "author_is_uploader": True}]}
    v = comments.tidy(info, "C", 1)
    assert "somebody" not in json.dumps(v) and len({c["code"] for c in v["comments"]}) == 50 and v["published"] == "2030-01-05"
    assert [comments.pile(t) for t in ("this is copied", "that's not right", "ai slop", "I don't get it", "please make a video on gold", "where is it?", "love this", "hm")] == [p[0] for p in comments.PILES] + ["Everything else"]
    mk = lambda own, day, *T: {"own": own, "published": day, "read": "2030-01-20", "comments": [{"code": f"{day}{i}", "text": t, "likes": 1} for i, t in enumerate(T)]}
    raw = {"a": mk(True, "2030-01-01", "copied", "copy", "hi", "ok"), "b": mk(True, "2030-01-02", "Copy!", "the copyright"), "w": mk(False, "2030-01-01", "copy", "copy", "copy")}
    x = {"id": "c", "say": "Copied.", "do": "d", "words": r"\bcop(y|ied)\b"}
    h = comments.measure([x], raw)[0]["heard"]
    assert h == {"comments": 3, "videos": 2, "of": 6, "strong": True, "elsewhere": 3}
    assert not comments.measure([dict(x)], {"a": raw["a"], "w": raw["w"]})[0]["heard"]["strong"]                       # other channels never make a lesson strong
    assert len(comments.heard({**x, "skip": ["2030-01-010"]}, raw)) == 2 and len(comments.heard({**x, "also": ["2030-01-012"]}, raw)) == 4
    x["changed"] = "2030-02-01"
    for texts, want in ((["fine"] * 19, "Wait for 20"), (["fine"] * 25, "It worked"), (["copy"] * 25, "worse")):
        raw["n"] = mk(True, "2030-02-01", *texts)
        assert want in comments.settled(comments.measure([x], raw)[0])
    pts = [(i * 5.0, 0.2) for i in range(60)]
    pts[30], pts[2] = (150.0, 0.9), (10.0, 1.0)
    assert comments.peaks(pts) == [(150.0, 0.9)]
    lines = [(0, 10, "opening", "a"), (10, 20, "problem", "b"), (20, 30, "answer", "c")]
    got = comments.leaving([(0, 100), (10, 95), (20, 65), (30, 60)], lines)
    assert [r["job"] for r in got if r["times"] > 1.5] == ["problem"] and comments.by_job({str(i): {"lines": got} for i in range(3)})[0][1:] == (3, 3, "problem")
    with tempfile.TemporaryDirectory() as tmp:
        p = pathlib.Path(tmp) / "r.csv"
        for head, rows in (("Position (%),Retention (%)\n", [f"{i * 10},{100 - i * 5}" for i in range(11)]), ("a,b\n", [f"{i / 10},{1 - i * .05}" for i in range(11)])):
            p.write_text(head + "\n".join(rows), encoding="utf-8")
            c = comments.curve(p, 40)
            assert c[0] == (0, 100) and abs(c[-1][0] - 40) < 1e-6 and abs(c[-1][1] - 50) < 1e-6


def test_voice_and_captions():
    lines = [{"id": "a", "say": "Ten ants dig."}, {"id": "b", "say": "So where is it?"}]
    heard = [("ten", 0.1, .4), ("ants", .5, .8), ("so", 2.0, 2.2), ("where", 2.3, 2.6), ("is", 2.6, 2.7), ("it", 2.7, 3.0)]
    got, gone = voice.line_up(lines, heard, 3.5)
    assert gone == ["dig."] and voice.norm("10") == "ten" and [l["id"] for l in got] == ["a", "b"] and .8 <= got[0]["words"][2]["t0"] <= got[0]["t1"] <= 2.0 and got[1]["t0"] == 2.0
    assert publish.srt(got).startswith("1\n00:00:00,100 --> ") and publish.stamp(3725.5) == "01:02:05,500"
    c = publish.cues(got)
    assert [x[2] for x in c] == ["Ten ants dig.", "So where is it?"] and c[0][1] < c[1][0]
    assert publish.chapters([(3, "a"), (40, "b"), (45, "c"), (90, "d")], 200) == ["0:00 a", "0:40 b", "1:30 d"] and publish.chapters([(0, "a"), (40, "b")], 300) == []
    e = {"title": "Where?", "publish": {"tags": ["a"], "comment": "x"}}
    assert publish.page(e, [], "d").startswith("READY") and publish.page(e, ["fix me"], "d").startswith("NOT READY")
    for broken in ("x" * 101, "a < b"):
        try:
            publish.page({**e, "title": broken}, [], "d")
        except SystemExit:
            continue
        raise AssertionError("a bad title got through")


def test_pictures():
    good = {"sees": "A yellow hole glows in the middle sheet.", "words": "Caption ONLY THE MIDDLE ONE, above the centre.", "edges": "The bench touches the bottom edge.", "verdict": {c[0]: "pass" for c in pictures.CHECKS}, "why": {}}
    other = {**good, "sees": "A cup sits still on a tray table.", "words": "Caption WHY DOESN'T THE AIR, in cream.", "edges": "The seat back leaves the left side."}
    g = lambda **L: pictures.grade({"lines": L})
    fail = lambda why, **v: {**good, "verdict": {**good["verdict"], **v}, "why": why}
    assert [r[1] for r in g(a=good, b=other)] == [10, 10] and g(a=good, b=good)[1][1] is None and g(a={**good, "sees": "Looks good."})[0][1] is None
    assert "why" in g(a=fail({}, cut="fail"))[0][2] and "always" in g(a=fail({}, true="na"))[0][2] and g(a=fail({"cut": "The word leaves the right edge."}, cut="fail"))[0][1] == 7
    b = {"mistakes": []}
    for v, l in (("01", "a"), ("01", "a"), ("02", "a")):
        pictures.remember(b, v, l, "cut", "x")
    assert len(b["mistakes"]) == 1 and len(b["mistakes"][0]["seen"]) == 2
    A, B = bytes([0, 200] * 50), bytes([200, 0] * 50)
    assert pictures.too_long([A] * 20 + [B] * 4, .5, 6) == [(0, 10.0)] and pictures.too_long([A, B] * 12, .5, 6) == []


def test_rules():
    d = {"rules": [{"id": "r", "results": []}]}
    assert [rules.vote(d, "r", v, o, "") for v, o in (("1", "win"), ("1", "win"), ("2", "win"), ("3", "win"), ("4", "loss"))] == ["on trial", "on trial", "on trial", "kept", "on trial"]
    P = lambda n, a, b: [{"pair": n, "look": "ink", "stayed": a, "watched": 50}, {"pair": n, "look": "clay", "stayed": b, "watched": 50}]
    assert "Too early" in rules.verdict(P(1, 70, 60)) and "Use ink" in rules.verdict(P(1, 70, 60) + P(2, 70, 60) + P(3, 80, 60)) and "Not clear" in rules.verdict(P(1, 70, 60) + P(2, 50, 60) + P(3, 80, 60)) and "No pair" in rules.verdict([])


def test_next_step():
    """Walk one channel from nothing to ready, and check who is asked at every stop."""
    with tempfile.TemporaryDirectory() as tmp:
        d = pathlib.Path(tmp) / "c"
        shutil.copytree(SAMPLE, d)
        ep, day = d / "episodes" / "01-window-hole", dt.date(2030, 1, 20)
        put = lambda p, **k: common.save_json(p, {**common.read_json(p), **k})
        who = lambda: steps.next_step(d, day)[:2]
        put(d / "channel.json", about="")
        assert who()[0] == "You" and "about" in who()[1]
        put(d / "channel.json", about="One tiny part of a thing.")
        assert "channels worth watching" in who()[1]
        put(d / "channel.json", watch={"a": "1", "b": "2", "c": "3"})
        look = (d / "LOOK.md").read_text(encoding="utf-8")
        (d / "LOOK.md").write_text("TODO", encoding="utf-8")
        assert "Design the look" in who()[1]
        (d / "LOOK.md").write_text(look, encoding="utf-8")
        assert who()[0] == "You" and "aloud" in who()[1]
        put(ep / "episode.json", owner_read=True, voice="mine", claims=[])
        assert who()[0] == "Claude" and "source" in who()[1]
        put(ep / "episode.json", claims=[{"say": "x", "source": "https://example.org"}])
        assert "Record the script" in who()[1]
        common.save_json(d / "viewers" / "lessons.json", [{"id": "copied", "say": "Copied.", "do": "x", "heard": {"strong": True, "comments": 5, "videos": 3, "of": 9}}])
        assert "Viewers keep saying" in who()[1]
        put(ep / "episode.json", viewers={"copied": "It uses a look nobody else has."})
        common.save_json(d / "viewers" / "state.json", {"read": "2030-01-19", "sorted": False})
        assert "New comments" in who()[1]
        common.save_json(d / "viewers" / "state.json", {"read": "2030-01-19", "sorted": True})
        common.save_json(d / "published.json", [{"episode": "01-window-hole", "title": "T", "date": "2030-01-10"}])
        assert who()[0] == "You" and "out for a week" in who()[1]
        common.save_json(d / "published.json", [{"episode": "01-window-hole", "title": "T", "date": "2030-01-10", "watched": 80}])
        assert "next subject" in who()[1]


def test_templates_and_files():
    for kind in ("shorts", "long"):
        e = common.read_json(common.ROOT / "templates" / f"episode-{kind}.json")
        assert "Write the script first" in story.check(e, {"makes": kind, "name": "x", "seconds": [1, 2]})[0][1]
    x = premiere.url("/a b/c.mp4")
    assert x.startswith("file://localhost/") and "%20" in x
    assert common.slug("Night Trains!") == "night-trains" and common.many(1, "video") == "1 video" and common.many(2, "video") == "2 videos"


def main():
    tests = [(n, f) for n, f in globals().items() if n.startswith("test_")]
    for name, f in tests:
        f()
        print("  ok  ", name[5:].replace("_", " "))
    print(f"\nAll {len(tests)} checks passed.")
