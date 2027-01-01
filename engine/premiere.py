"""Turn finished clips into an editable Premiere Pro timeline (Final Cut Pro 7 XML, which Premiere imports)."""
import json
import pathlib
import sys
import xml.etree.ElementTree as ET
from urllib.parse import quote

from . import story
from .common import ffmpeg, many, read_json, rel, run

TRACKS = [("clips", "the main pictures"), ("overlays", "see-through graphics"), ("labels", "titles and labels")]
KINDS = {".mp4", ".mov", ".wav", ".mp3", ".png", ".jpg"}


def sub(parent, tag, text=None, **attrs):
    e = ET.SubElement(parent, tag, attrs)
    if text is not None:
        e.text = str(text)
    return e


def rate(parent, fps):
    r = sub(parent, "rate")
    sub(r, "timebase", round(fps))
    sub(r, "ntsc", "FALSE")


def url(p):
    s = pathlib.Path(p).resolve().as_posix()
    return "file://localhost/" + quote(s.lstrip("/"), safe="/")


def probe(p, fps):
    j = json.loads(run(ffmpeg("ffprobe"), "-v", "error", "-show_entries", "stream=codec_type,width,height,sample_rate,channels:format=duration", "-of", "json", p).stdout or "{}")
    if not j.get("streams"):
        sys.exit(f"I can't open {p}.")
    v, a = (next((s for s in j["streams"] if s["codec_type"] == k), None) for k in ("video", "audio"))
    return {"frames": max(1, round(float(j.get("format", {}).get("duration") or 5) * fps)), "v": v, "a": a}


def xml(name, fps, size, video, audio):
    """video and audio are lists of tracks. A track is a list of {file, start, end} in frames."""
    root = ET.Element("xmeml", version="4")
    seq = sub(root, "sequence", id="sequence-1")
    sub(seq, "name", name)
    sub(seq, "duration", max(c["end"] for t in video + audio for c in t))
    rate(seq, fps)
    tc = sub(seq, "timecode")
    rate(tc, fps)
    for k, v in (("string", "00:00:00:00"), ("frame", 0), ("displayformat", "NDF")):
        sub(tc, k, v)
    media, files, n = sub(seq, "media"), {}, [0]

    def clip(track, c, kind):
        info, n[0] = probe(c["file"], fps), n[0] + 1
        ci = sub(track, "clipitem", id=f"clipitem-{n[0]}")
        sub(ci, "name", pathlib.Path(c["file"]).name)
        sub(ci, "enabled", "TRUE")
        sub(ci, "duration", info["frames"])
        rate(ci, fps)
        for k, v in (("start", c["start"]), ("end", c["end"]), ("in", 0), ("out", c["end"] - c["start"])):
            sub(ci, k, v)
        if c["file"] in files:
            sub(ci, "file", id=files[c["file"]])
        else:
            files[c["file"]] = f"file-{len(files) + 1}"
            f = sub(ci, "file", id=files[c["file"]])
            sub(f, "name", pathlib.Path(c["file"]).name)
            sub(f, "pathurl", url(c["file"]))
            rate(f, fps)
            sub(f, "duration", info["frames"])
            m = sub(f, "media")
            if info["v"]:
                s = sub(sub(m, "video"), "samplecharacteristics")
                sub(s, "width", info["v"]["width"])
                sub(s, "height", info["v"]["height"])
            if info["a"]:
                au = sub(m, "audio")
                s = sub(au, "samplecharacteristics")
                sub(s, "depth", 16)
                sub(s, "samplerate", info["a"].get("sample_rate", 48000))
                sub(au, "channelcount", info["a"].get("channels", 2))
        if kind == "audio":
            s = sub(ci, "sourcetrack")
            sub(s, "mediatype", "audio")
            sub(s, "trackindex", 1)
        elif pathlib.Path(c["file"]).suffix.lower() in (".mov", ".png"):
            sub(ci, "alphatype", "straight")
    for kind, tracks in (("video", video), ("audio", audio)):
        m = sub(media, kind)
        if kind == "video":
            s = sub(sub(m, "format"), "samplecharacteristics")
            rate(s, fps)
            sub(s, "width", size[0])
            sub(s, "height", size[1])
            for k, v in (("anamorphic", "FALSE"), ("pixelaspectratio", "square"), ("fielddominance", "none")):
                sub(s, k, v)
        else:
            sub(m, "numOutputChannels", 2)
            sub(sub(sub(m, "format"), "samplecharacteristics"), "samplerate", 48000)
        for t in tracks:
            e = sub(m, "track")
            for c in t:
                clip(e, c, kind)
            sub(e, "enabled", "TRUE")
            sub(e, "locked", "FALSE")
    return b'<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n' + ET.tostring(root)


def build(ep, fps=30):
    """Clips are named after their line, such as clips/hook.mp4. Missing ones leave a gap, so run it as often as you like."""
    e, ch, timing = story.load(ep)
    lines, total = story.timed(e, timing)
    starts = [0.0] + [l["t0"] for l in lines[1:]] + [total]
    at = {l["id"]: (round(a * fps), round(b * fps)) for l, a, b in zip(lines, starts, starts[1:])}
    find = lambda folder, i: next((p for p in sorted((ep / folder).glob(i + ".*")) if p.suffix.lower() in KINDS), None) if (ep / folder).is_dir() else None
    video = []
    for folder, _ in TRACKS:
        t = []
        for i, (a, b) in at.items():
            p = find(folder, i)
            if p:
                long = probe(p, fps)["frames"] if p.suffix.lower() in (".mp4", ".mov") else b - a
                t.append({"file": str(p), "start": a, "end": min(b, a + long)})
        video.append(t)
    if not video[0]:
        sys.exit(f"Put your first clip in {rel(ep)}/clips, named after its line, such as {lines[0]['id']}.mp4.")
    whole = next((ep / f for f in ("voice.wav", "voice.mp3") if (ep / f).exists()), None)
    audio = [[{"file": str(whole), "start": 0, "end": probe(whole, fps)["frames"]}]] if whole else []
    (ep / "timeline.xml").write_bytes(xml(e["title"] or ep.name, fps, (1080, 1920) if ch["makes"] == "shorts" else (1920, 1080), [t for t in video if t], audio))
    gone = [i for i in at if not find("clips", i)]
    print(f"{rel(ep)}/timeline.xml has {many(len(at) - len(gone), 'line')} of {len(at)}. In Premiere: File, Import." + (" Still to make: " + ", ".join(gone[:6]) if gone else ""))
