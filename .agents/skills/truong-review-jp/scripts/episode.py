"""Prepare a local translation workspace, then validate and export Codex's dialogue."""
import argparse
import json
import math
import os
import re
import subprocess
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".part")
    temp.write_text(data if isinstance(data, str) else json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    os.replace(temp, path)


def stamp(t):
    mins, ms = divmod(round(t * 1000), 60000)
    h, m = divmod(mins, 60)
    return f"{h:02}:{m:02}:{ms//1000:02},{ms%1000:03}"


def timecode(s):
    h, m, sec, ms = map(int, re.split("[:,.]", s))
    if m >= 60 or sec >= 60:
        raise ValueError("Invalid timestamp: " + s)
    return 3600*h + 60*m + sec + ms/1000


def parse_srt(text):
    rows = []
    for block in re.split(r"\n\s*\n", text.strip()):
        number, timing, line = block.strip().split("\n", 2)
        start, end = map(timecode, re.split(r"\s*-->\s*", timing.strip()))
        if not line.strip() or end <= start or (rows and int(number) <= rows[-1]["index"]):
            raise ValueError("Invalid SRT block " + number)
        rows.append(dict(index=int(number), start=start, end=end, zh=line.strip()))
    return rows


def srt(rows, field):
    return "\n\n".join(f"{r.get('index', i)}\n{stamp(r['start'])} --> {stamp(r['end'])}\n{r[field]}"
                       for i, r in enumerate(rows, 1)) + "\n"


def probe(video):
    info = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=width,height,duration:format=duration", "-of", "json", str(video)]))
    stream = info["streams"][0]
    return dict(video=str(video), width=stream["width"], height=stream["height"],
                duration=float(stream.get("duration") or info["format"]["duration"]))


def prepare(args):
    source = args.input.resolve()
    if source.is_dir():
        source = source / "project.json"
    raw = args.srt
    if source.suffix.lower() == ".json":
        video = Path(read(source)["video_path"])
        if not raw:
            matches = list(source.parent.glob("*_raw.srt"))
            if len(matches) == 1:
                raw = matches[0]
    else:
        video = source
    info = probe(video.resolve())
    root = args.out
    manifest = root / "input.json"
    if manifest.exists() and read(manifest)["video"] != info["video"]:
        raise ValueError("Choose a new episode directory for this video")
    if raw:
        rows = parse_srt(raw.read_text(encoding="utf-8-sig"))
        info["raw"] = str(raw.resolve())
    elif args.model and args.model.is_dir():
        from faster_whisper import WhisperModel
        model = WhisperModel(str(args.model), device="cpu", compute_type="int8", local_files_only=True)
        segments, _ = model.transcribe(str(video), language="zh", condition_on_previous_text=False)
        rows = [dict(start=s.start, end=s.end, zh=s.text.strip()) for s in segments if s.text.strip()]
    else:
        raise ValueError("Pass --srt, a Truong Review project with *_raw.srt, or --model LOCAL_WHISPER")
    if not rows or max(r["end"] for r in rows) > info["duration"] + 0.5:
        raise ValueError("Check transcript against video duration")
    original = root / "raw.zh.srt"
    content = srt(rows, "zh")
    if original.exists() and original.read_text(encoding="utf-8") != content:
        raise ValueError("Transcript changed. Use a new workspace to preserve prior edits")
    save(original, content)
    save(manifest, info)
    print(f"{len(rows)} cues, {info['duration']:.3f} seconds")


def check_japanese(text, original, location):
    if not isinstance(text, str) or not re.search(r"[ぁ-ヿ一-龯]", text) or (
        text.strip() == original.strip() or re.search(r"\n\s*\n", text)
    ):
        raise ValueError(f"Check Japanese at {location}")


def validate(root):
    info = read(root / "input.json")
    script = read(root / "dialogue.json")
    cast = read(root.parent / "series" / "voice_cast.json")
    previous = 0
    if not script:
        raise ValueError("No dialogue")
    for index, cue in enumerate(script, 1):
        a, b = cue["start"], cue["end"]
        if not (previous <= a < b <= info["duration"]) or not math.isfinite(b):
            raise ValueError(f"Overlap or invalid timing at cue {index}")
        if cue["role"] not in cast or not all(cue[k].strip() for k in ("zh", "ja")):
            raise ValueError(f"Missing voice or translation at cue {index}")
        check_japanese(cue["ja"], cue["zh"], f"cue {index}")
        previous = b
    outputs = {"source.zh.srt": srt(script, "zh"), "adapted.ja.srt": srt(script, "ja")}
    bridge = root / "matched.json"
    if not bridge.is_file() and (root / "TruongReview.ja.srt").exists():
        raise ValueError("Missing matched.json. Restore the mapping before reusing the existing import SRT")
    if bridge.is_file():
        raw = parse_srt((root / "raw.zh.srt").read_text(encoding="utf-8"))
        mapped = read(bridge)
        if len(mapped) != len(raw):
            raise ValueError("Each original cue needs one Japanese line for Truong Review")
        for item, entry in zip(raw, mapped):
            if not isinstance(entry, list) or len(entry) != 2 or entry[0] not in cast:
                raise ValueError(f"Check speaker and text at matched.json cue {item['index']}")
            role, line = entry
            check_japanese(line, item["zh"], f"matched.json cue {item['index']}")
            item["ja"] = f"[{role}] {line.strip()}"
        outputs["TruongReview.ja.srt"] = srt(raw, "ja")
    for name, content in outputs.items():
        save(root / name, content)
    return info, script, cast


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="action", required=True)
    prep = commands.add_parser("prepare")
    prep.add_argument("input", type=Path)
    prep.add_argument("--srt", type=Path)
    prep.add_argument("--model", type=Path)
    prep.add_argument("--out", type=Path, required=True)
    commands.add_parser("check").add_argument("out", type=Path)
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args)
    else:
        print("Validated", len(validate(args.out)[1]), "cues")
