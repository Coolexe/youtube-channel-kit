"""Test a script before anybody records or draws it. Short rules for Shorts, chapter rules for long videos."""
import re

from . import comments
from .common import home, read_json

WORDS_A_SECOND = 2.5
DATE = re.compile(r"\b(january|february|march|april|june|july|august|september|october|november|december|1[5-9]\d\d|20\d\d|o'clock|morning|evening|midnight|noon)\b|^(it was|once)\b", re.I)
TEASE = re.compile(r"(you won't believe|you'll never believe|wait (till|until) you|something (crazy|strange|insane) happened|this will shock you|stay (tuned|until the end))", re.I)
VOICES = {"mine": "the owner's own recording", "licensed": "a voice you have the right to earn money with"}


def sentences(text):
    return [s for s in re.split(r"(?<=[.?!])\s+", text.strip()) if s]


def timed(ep, timing=None):
    """Lines with a start and an end. Real times once the voice exists, an estimate before that."""
    real = {x["id"]: x for x in (timing or {}).get("lines", [])}
    out, t = [], 0.0
    for l in ep["lines"]:
        n = len(l["say"].split())
        if l["id"] in real:
            a, b = real[l["id"]]["t0"], real[l["id"]]["t1"]
        else:
            a, b = t, t + n / WORDS_A_SECOND
        out.append({**l, "t0": round(a, 2), "t1": round(b, 2)})
        t = b + 0.25
    return out, round(timing["seconds"] if timing else t, 1)


def flattest(lengths):
    """The longest run of sentences that are all within two words of each other. Long runs sound like a drone."""
    best = 0
    for i in range(len(lengths)):
        j = i
        while j + 1 < len(lengths) and max(lengths[i:j + 2]) - min(lengths[i:j + 2]) <= 2:
            j += 1
        best = max(best, j - i + 1)
    return best


def check(ep, ch, timing=None):
    """Returns [(ok, message, who has to fix it)]."""
    out = []
    add = lambda ok, good, bad, who="Claude": out.append((bool(ok), good if ok else bad, who))
    if not ep.get("lines") or not all(l.get("id") and l.get("say", "").strip() for l in ep["lines"]):
        return [(False, "Write the script first. Every line needs an id and something to say.", "Claude")]
    lines, total = timed(ep, timing)
    ids, short = [l["id"] for l in lines], ch["makes"] == "shorts"
    if len(set(ids)) != len(ids):
        return [(False, "Two lines have the same id. Give each line its own.", "Claude")]
    at = lambda i: ids.index(i) if i in ids else None
    start = lambda i: lines[at(i)]["t0"] if at(i) is not None else None
    text, title, said = " ".join(l["say"] for l in lines), ep.get("title", ""), sentences(lines[0]["say"])[0]
    lo, hi = ch["seconds"]

    add(title and len(title) <= 60 and "#" not in title and ch["name"].lower() not in title.lower(), "The title is short, with no tags or channel name.", "Keep the title under 60 letters, with no tags and no channel name.")
    add(ep.get("cover_words") and not set(re.findall(r"\w{4,}", ep["cover_words"].lower())) & set(re.findall(r"\w{4,}", title.lower())), "The cover adds something the title doesn't say.", "Write cover_words, and don't repeat a word from the title.")
    add(not DATE.search(said) and len(said.split()) <= 14, "The first sentence says what is happening.", "Open on what is happening, in 14 words or fewer. Put dates on screen instead.")
    add(not TEASE.search(text), "No empty teasers.", "Say the strange thing itself. Don't promise that one is coming.")
    limit = 6 if short else 40
    asked = next((l["t0"] for l in lines if "?" in l["say"]), None)
    add(asked is not None and asked <= limit, f"The first question lands at {asked or 0:.0f} seconds.", f"Ask the main question in the first {limit} seconds.")
    add(lo <= total <= hi, f"It runs about {total:.0f} seconds.", f"It runs about {total:.0f} seconds. This channel's range is {lo} to {hi}.")
    longest = 14 if short else 40
    add(all(len(l["say"].split()) <= longest for l in lines), f"No line is longer than {longest} words.", f"Split these lines, they are over {longest} words: " + ", ".join(l["id"] for l in lines if len(l["say"].split()) > longest))
    add(all(len(l.get("show", "").split()) >= 3 for l in lines), "Every line says what we see.", "Write what we see, in three words or more, for: " + ", ".join(l["id"] for l in lines if len(l.get("show", "").split()) < 3))

    good = [q for q in ep.get("questions", []) if at(q.get("asked")) is not None and at(q.get("answered")) is not None and at(q["asked"]) < at(q["answered"])]
    need = 1 if short else 4
    add(len(good) >= need and len(good) == len(ep.get("questions", [])), "Every question gets answered after it is asked.", f"List at least {need} under questions. Each needs 'asked' and 'answered', and the answer comes later.")
    t = ep.get("turn", {})
    order = [at(t.get(k)) for k in ("clue", "guess", "answer")]
    add(None not in order and order == sorted(set(order)), "It gives a fair clue, then a wrong guess, then the answer.", "Fill in turn: a line with a fair clue, then one that lets people guess wrong, then the answer.")
    if short:
        problems = [i for i, l in enumerate(lines) if l.get("problem")]
        add(problems and all(any(l.get("fixes") == ids[i] for l in lines[i + 1:]) for i in problems), "Every problem gets fixed later.", "Mark at least one line as a problem, and a later line that fixes it.")
        add(sum(bool(re.match(r"(but|so)\b", l["say"], re.I)) for l in lines) >= 2, "The lines are joined by but and so.", "Join at least two lines with but or so. 'And then' is where people leave.")
        z = at(ep.get("next", {}).get("line"))
        add(z is not None and z >= len(ids) - 3 and ep["next"].get("episode"), "It ends by opening the next episode.", "End on something the next episode answers, and name that episode under next.")
    else:
        beats = sorted({0.0, total, *(start(q[k]) for q in good for k in ("asked", "answered"))})
        gap = max(b - a for a, b in zip(beats, beats[1:]))
        add(gap <= 150, f"A question opens or closes at least every {gap:.0f} seconds.", f"{gap:.0f} seconds pass with no question opening or closing. Keep it under 150.")
        parts = []
        for l in lines:
            if not parts or parts[-1][0] != l.get("part", ""):
                parts.append([l.get("part", ""), l["t0"], l["t1"]])
            parts[-1][2] = l["t1"]
        body = parts[1][1] if len(parts) > 1 else 0        # the opening's main question stays open all along, so it doesn't count here
        closed = [p[0] for p in parts[1:-1] if not any(body <= start(q["asked"]) < p[2] <= start(q["answered"]) for q in good)]
        add(len(parts) >= 3 and not closed, "Every chapter ends with a new question still open.", "Use at least three parts." if len(parts) < 3 else "These chapters end with nothing left to wonder about: " + ", ".join(closed))
        r = start(ep.get("reveal"))
        add(r is not None and .4 <= r / total <= .6, f"The big reveal is at {100 * (r or 0) / total:.0f}%.", "Name the biggest reveal under reveal, and place it between 40% and 60%.")
        add(sum((start(x) or 1e9) <= 300 for x in ep.get("surprises", [])) >= 2, "Two surprises land in the first five minutes.", "Name two surprising lines in the first five minutes under surprises.")
        first = " ".join(l["say"] for l in lines if l["t0"] < 30)
        add(any(p.lower() in first.lower() for p in ep.get("people", [])), "Somebody to follow appears in the first 30 seconds.", "Name somebody to follow in the first 30 seconds, and list them under people.")
        run = flattest([len(s.split()) for s in sentences(text)])
        add(run <= 4, "Sentence lengths vary.", f"{run} sentences in a row are nearly the same length. Break them up.")
    share = ep.get("repeat_line", "")
    add(share and share in text and len(share.split()) <= 16, "There is one line a viewer can repeat to a friend.", "Put the whole story in one line of 16 words or fewer, say it in the video, and copy it to repeat_line.")

    add(ep.get("claims") and all(c.get("say") and str(c.get("source", "")).startswith("http") for c in ep["claims"]), f"All {len(ep.get('claims', []))} facts have a source.", "List every fact under claims, each with a link to its source.")
    add(ep.get("left_out"), "What we simplified is written down.", "Write down what the video leaves out or simplifies, under left_out.")
    never = [w for w in ch.get("never_say", []) if re.search(w, text + " " + title, re.I)]
    add(not never, "Nothing from the never-say list.", "Remove these, they're on this channel's never-say list: " + ", ".join(never))
    for m in comments.unanswered(ch.get("_home"), ep):
        out.append((False, m, "Claude"))
    add(ep.get("owner_read"), "The owner read it aloud and changed it.", "Read it aloud and put it in your own words. Then set owner_read to true.", "You")
    add(ep.get("voice") in VOICES, "The voice may be used in a video that earns money.", "Choose the voice. Write mine for your own recording, or licensed for one you're allowed to earn money with.", "You")
    return out


def load(ep):
    ch = read_json(home(ep) / "channel.json")
    ch["_home"] = home(ep)
    return read_json(ep / "episode.json"), ch, read_json(ep / "timing.json", {}) or None


def show(ep):
    got = check(*load(ep))
    bad = [r for r in got if not r[0]]
    print(f"{len(got) - len(bad)} passed, {len(bad)} to fix\n")
    for ok, m, who in sorted(got, key=lambda r: r[0]):
        print(f"  ok            {m}" if ok else f"  FIX ({who}) {m}" if who == "Claude" else f"  FIX (you)    {m}")
    return len(bad)
