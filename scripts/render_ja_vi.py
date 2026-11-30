"""Build Mincho subtitles with Japanese above Vietnamese for a 9:16 video."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

# Embedded Python on Windows uses a private path and omits the script directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_srt import parse_srt, validate


FONT = Path(__file__).resolve().parents[1] / "assets/fonts/NotoSerifCJKjp-Bold.otf"
HEADER = """[Script Info]
Title: Japanese and Vietnamese - Mincho
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes
YCbCr Matrix: TV.709

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Japanese,Noto Serif CJK JP,80,&H003DDDFF,&H003DDDFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3.4,1.0,5,54,54,0,1
Style: Vietnamese,Noto Serif CJK JP,51,&H0069E8FF,&H0069E8FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,1.8,0.6,5,54,54,0,1
Style: Band,Noto Serif CJK JP,20,&H001C1915,&H001C1915,&H001C1915,&H001C1915,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def ass_time(ms):
    hours, remainder = divmod((ms + 5) // 10, 360000)
    minutes, remainder = divmod(remainder, 6000)
    seconds, cents = divmod(remainder, 100)
    return f"{hours}:{minutes:02d}:{seconds:02d}.{cents:02d}"


def build_ass(srt, band_top):
    try:
        from PIL import ImageFont
    except ImportError as exc:
        raise ValueError("Install Pillow with: python -m pip install Pillow") from exc

    cues = parse_srt(srt)
    report = validate(cues, max_lines=2)
    if report["errors"]:
        raise ValueError(str(report["errors"]))
    fonts = [ImageFont.truetype(str(FONT), size) for size in (80, 51)]
    if any(font.getname() != ("Noto Serif CJK JP", "Bold") for font in fonts):
        raise ValueError("The bundled font does not match the Mincho preset")
    missing = fonts[0].getmask(chr(0x10FFFF))
    missing_glyph = (missing.size, bytes(missing))
    events = [HEADER.rstrip("\n")]
    previous_end = 0

    for cue in cues:
        if len(cue.lines) != 2 or any(not line.strip() for line in cue.lines):
            raise ValueError(f"Cue {cue.ident}: expected a Japanese line and a Vietnamese line")
        if cue.start < previous_end:
            raise ValueError(f"Cue {cue.ident}: overlapping cues")
        previous_end = cue.end
        start, end = ass_time(cue.start), ass_time(cue.end)
        if start == end:
            raise ValueError(f"Cue {cue.ident}: shorter than ASS timing precision")
        band = rf"{{\an7\pos(0,{band_top})\p1\bord0\shad0}}m 0 0 l 1080 0 1080 202 0 202"
        events.append(f"Dialogue: 0,{start},{end},Band,,0,0,0,,{band}")

        for line, style, font, maximum, minimum, offset in zip(
            cue.lines, ("Japanese", "Vietnamese"), fonts, (80, 51), (64, 45), (58, 146)
        ):
            if any(char in line for char in "{}\\"):
                raise ValueError(f"Cue {cue.ident}: use plain text without ASS control characters")
            for char in set(line):
                mask = fonts[0].getmask(char)
                if (mask.size, bytes(mask)) == missing_glyph:
                    raise ValueError(f"Cue {cue.ident}: the font has no glyph for {char!r}")
            advance = font.getlength(line)
            size = min(maximum, int(960 * sum(font.getmetrics()) / max(1, advance)))
            if size < minimum:
                raise ValueError(f"Cue {cue.ident}: shorten the {style} line to fit safely")
            tags = rf"{{\an5\pos(540,{band_top + offset})\q2\fs{size}}}"
            events.append(f"Dialogue: 1,{start},{end},{style},,0,0,0,,{tags}{line}")

    return "\n".join(events) + "\n"


def burn_video(video, ass, mp4, ffmpeg):
    with tempfile.TemporaryDirectory(prefix="mincho-", dir=mp4.parent) as temporary:
        work = Path(temporary)
        fonts = work / "fonts"
        fonts.mkdir()
        shutil.copyfile(FONT, fonts / FONT.name)
        shutil.copyfile(ass, work / "captions.ass")
        candidate = work / "video.mp4"
        subprocess.run(
            [ffmpeg, "-nostdin", "-n", "-hide_banner", "-loglevel", "warning",
             "-i", str(video), "-vf", "ass=captions.ass:fontsdir=fonts",
             "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264", "-preset", "fast",
             "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "copy",
             "-movflags", "+faststart", str(candidate)],
            cwd=work,
            check=True,
        )
        if mp4.exists():
            raise FileExistsError(mp4)
        candidate.rename(mp4)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("srt", type=Path, help="UTF-8 SRT, two lines per cue (Japanese then Vietnamese)")
    parser.add_argument("ass", type=Path, help="ASS output path")
    parser.add_argument("--band-top", type=int, default=1222, help="band top in the 1080×1920 design")
    parser.add_argument("--video", type=Path, help="optional source video in 9:16")
    parser.add_argument("--mp4", type=Path, help="optional MP4 output with burned subtitles")
    parser.add_argument("--ffmpeg", default="ffmpeg", help="FFmpeg executable name or path")
    args = parser.parse_args()
    if (args.video is None) != (args.mp4 is None):
        parser.error("--video and --mp4 must be supplied together")
    if not 0 <= args.band_top <= 1718:
        parser.error("--band-top must be between 0 and 1718")

    try:
        ass = args.ass.resolve()
        if ass.suffix.lower() != ".ass":
            raise ValueError("ASS output must have the .ass extension")
        ffmpeg = None
        if args.video is not None:
            mp4 = args.mp4.resolve()
            if mp4.suffix.lower() != ".mp4" or mp4.exists():
                raise ValueError("Use a new output path with the .mp4 extension")
            if not mp4.parent.is_dir() or not args.video.is_file():
                raise ValueError("The source video and MP4 output folder must exist")
            executable = shutil.which(args.ffmpeg)
            if executable is None:
                raise ValueError("FFmpeg is missing; install it or pass --ffmpeg with its path")
            ffmpeg = str(Path(executable).resolve())

        content = build_ass(args.srt, args.band_top)
        with ass.open("x", encoding="utf-8-sig") as target:
            target.write(content)
        print(ass)
        if ffmpeg is not None:
            burn_video(args.video.resolve(), ass, mp4, ffmpeg)
            print(mp4)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()
