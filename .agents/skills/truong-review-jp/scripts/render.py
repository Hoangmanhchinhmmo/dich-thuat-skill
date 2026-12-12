"""Mix a separated bed with timed Japanese dialogue. Never map source audio."""
import argparse
import json
import subprocess
from pathlib import Path
from episode import read, save, validate


def ass_time(t):
    minutes, cs = divmod(round(t * 100), 6000)
    return f"{minutes//60}:{minutes%60:02}:{cs//100:02}.{cs%100:02}"


def safe_text(text):
    if any(ch in text for ch in "{}\\"):
        raise ValueError("Use plain subtitle text without ASS commands")
    return text.replace("\n", r"\N")


def captions(root, info, rows, y, credit_start):
    height = round(1080 * info["height"] / info["width"])
    middle = round(height * y)
    lines = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", f"PlayResY: {height}",
             "WrapStyle: 2", "ScaledBorderAndShadow: yes", "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
             "Style: JP,Noto Sans JP,72,&H00FFFFFF,&H00FFFFFF,&H00161514,&H00161514,-1,0,0,0,100,100,0,0,1,0,0,5,0,0,0,1",
             "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]

    def event(layer, start, end, text):
        lines.append(f"Dialogue: {layer},{ass_time(start)},{ass_time(end)},JP,,0,0,0,,{text}")

    for row in rows:
        start, end = row["start"], row["end"]
        parts = row["ja"].splitlines()
        size = min(76, int(1250 / max(map(len, parts))))
        if len(parts) > 2 or size < 54:
            raise ValueError(f"Break or shorten caption at {start}")
        h = 114 if len(parts) == 1 else 174
        box = (rf"{{\an7\pos(65,{middle-h//2})\p1\1c&H211C18&\1a&H09&}}"
               f"m 16 0 l 934 0 b 944 0 950 6 950 16 l 950 {h-16} b 950 {h-6} 944 {h} 934 {h} "
               f"l 16 {h} b 6 {h} 0 {h-6} 0 {h-16} l 0 16 b 0 6 6 0 16 0")
        event(0, start, end, box)
        event(1, start, end, rf"{{\pos(540,{middle})\fs{size}}}" + safe_text(row["ja"]))
    cards = root / "cards.json"
    if cards.exists():
        for card in read(cards):
            if not (0 <= card["start"] < card["end"] <= info["duration"]):
                raise ValueError("Invalid title card timing")
            event(2, card["start"], card["end"],
                  rf"{{\an8\pos(540,{round(height*.1)})\fs60\bord3\shad1\fad(100,100)}}" + safe_text(card["ja"]))
    if credit_start is not None:
        text = (root / "credits.txt").read_text(encoding="utf-8").strip()
        event(2, credit_start, min(credit_start + 3.6, info["duration"]),
              r"{\an7\pos(48,86)\fs43\bord2\shad1\fad(180,180)}" + safe_text(text))
    save(root / "work" / "japanese.ass", "\n".join(lines) + "\n")


def render(args):
    root = args.episode.resolve()
    info, rows, cast = validate(root)
    voice = read(root / "voice_script.json")
    if voice["cast"] != cast or len(voice["lines"]) != len(rows) or any(
            {k: v for k, v in recorded.items() if k not in ("clip", "style", "speedScale", "tempo", "seconds", "kana")} != row
            for row, recorded in zip(rows, voice["lines"])):
        raise ValueError("Run speak.py again after editing the cast or dialogue")
    captions(root, info, rows, args.band, args.credit_at)
    duration = info["duration"]
    credits = (root / "credits.txt").read_text(encoding="utf-8").strip()
    video = root / (root.name + "_JAPANESE.mp4")
    if video.resolve() == Path(info["video"]).resolve():
        raise ValueError("Refusing to overwrite the source")
    temp = root / "work" / "rendering.mp4"
    mix = ("[1:a]aresample=48000,asplit=2[voice][key];"
           "[2:a]volume=0.48[bg];"
           "[bg][key]sidechaincompress=threshold=0.035:ratio=3:attack=12:release=280[bed];"
           "[voice][bed]amix=inputs=2:normalize=0:duration=first,"
           "loudnorm=I=-16:LRA=9:TP=-1.8,aresample=48000[audio]")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", info["video"],
                    "-i", "japanese.wav", "-i", "background.wav", "-filter_complex", mix,
                    "-map", "0:v:0", "-map", "[audio]", "-vf", "ass=work/japanese.ass",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-metadata:s:a:0", "language=jpn",
                    "-metadata", "comment=" + credits, "-movflags", "+faststart", "-t", str(duration),
                    str(temp)], cwd=root, check=True)
    streams = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
        "stream=codec_type,codec_name,width,height,duration,nb_frames:stream_tags=language",
        "-of", "json", str(temp)]))["streams"]
    if [s["codec_type"] for s in streams] != ["video", "audio"] or any(
            abs(float(s["duration"]) - duration) > .08 for s in streams):
        raise ValueError("Unexpected streams or duration mismatch")
    if any(streams[0][k] != info[k] for k in ("width", "height")):
        raise ValueError("Video dimensions changed")
    subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(temp), "-f", "null", "-"], check=True)
    measurement = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(temp), "-vn",
        "-af", "loudnorm=I=-16:LRA=9:TP=-1.8:print_format=json", "-f", "null", "-"],
        capture_output=True, check=True).stderr.decode("utf-8", "replace")
    levels, _ = json.JSONDecoder().raw_decode(measurement[measurement.rfind("{"):])
    temp.replace(video)
    save(root / "quality_report.json", dict(cues=len(rows), streams=streams, credits=credits,
         loudness_lufs=float(levels["input_i"]), true_peak_dbtp=float(levels["input_tp"]),
         original_audio_mapped=False, max_speed=max(row["speedScale"] for row in voice["lines"]),
         max_tempo=max(row["tempo"] for row in voice["lines"]), decode_ok=True))
    print(video)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("episode", type=Path)
    parser.add_argument("--band", type=float, default=.78, help="Vertical center of the original subtitles, 0–1")
    parser.add_argument("--credit-at", type=float, help="Time in seconds for in-picture voice credits")
    args = parser.parse_args()
    if not .1 <= args.band <= .9:
        parser.error("Choose a visible subtitle band")
    render(args)
