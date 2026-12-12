"""Separate the first audio track of a film using a local Demucs checkpoint."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import wave


def probe(path, executable):
    result = subprocess.run(
        [executable, "-v", "error", "-select_streams", "a:0", "-show_entries",
         "stream=duration,channels,sample_rate", "-of", "json", str(path)],
        check=True, capture_output=True, encoding="utf-8",
    )
    streams = json.loads(result.stdout)["streams"]
    if not streams:
        raise ValueError(f"No audio stream in {path}")
    return streams[0]


def render(stem, destination, length, ffmpeg):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".wav", delete=False) as handle:
        pending = Path(handle.name)
    try:
        args = [ffmpeg, "-v", "error", "-nostdin", "-y", "-i", str(stem)]
        if length:
            args += ["-t", str(length)]
        subprocess.run(args + ["-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(pending)], check=True)
        with wave.open(str(pending), "rb") as audio:
            duration = audio.getnframes() / audio.getframerate()
            if (audio.getframerate(), audio.getnchannels()) != (48000, 2) or not duration:
                raise ValueError("The WAV output is empty or has the wrong audio format")
            if length and abs(duration - length) > 0.05:
                raise ValueError(f"WAV duration {duration:.3f}s differs from source {length:.3f}s")
        os.replace(pending, destination)
    finally:
        pending.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("background", type=Path)
    parser.add_argument("--vocals", type=Path)
    parser.add_argument("--python", required=True, type=Path, help="Python interpreter in the Demucs environment")
    parser.add_argument("--checkpoint", required=True, type=Path, help="Trusted local Demucs .th file")
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--ffprobe", default="ffprobe")
    parser.add_argument("--device", choices=["cpu", "cuda"])
    parser.add_argument("--shifts", type=int, default=2)
    args = parser.parse_args()
    if args.shifts < 0 or not args.checkpoint.is_file():
        parser.error("Supply a local checkpoint and a nonnegative shift count")
    paths = [args.video.resolve(), args.background.resolve(), args.checkpoint.resolve()]
    if args.vocals:
        paths.append(args.vocals.resolve())
    if len(set(paths)) != len(paths):
        parser.error("Input and output paths must be distinct")
    info = probe(args.video, args.ffprobe)
    length = float(info["duration"]) if info.get("duration") not in (None, "N/A") else None
    signature = args.checkpoint.stem.split("-")[0]
    args.background.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="demucs-", dir=args.background.parent) as name:
        work = Path(name)
        source = work / "source.wav"
        subprocess.run([args.ffmpeg, "-v", "error", "-nostdin", "-i", str(args.video),
                        "-map", "0:a:0", "-ar", "44100", "-ac", "2", "-c:a", "pcm_f32le", str(source)], check=True)
        command = [str(args.python), "-m", "demucs.separate", "--repo", str(args.checkpoint.parent),
                   "-n", signature, "--two-stems", "vocals", "--float32",
                   "--shifts", str(args.shifts), "--overlap", "0.5", "-o", str(work)]
        if args.device:
            command += ["-d", args.device]
        # Older official Demucs checkpoints serialize the model architecture as well as weights.
        env = {**os.environ, "PYTHONUTF8": "1", "TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD": "1"}
        subprocess.run(command + [str(source)], check=True, env=env)
        stems = work / signature / source.stem
        if args.vocals:
            render(stems / "vocals.wav", args.vocals, length, args.ffmpeg)
        render(stems / "no_vocals.wav", args.background, length, args.ffmpeg)


if __name__ == "__main__":
    main()
