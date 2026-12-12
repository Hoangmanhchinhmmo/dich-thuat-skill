"""Render local VOICEVOX takes. Preserve silence and reject overruns rather than clipping dialogue."""
import argparse
import hashlib
import io
import json
import subprocess
import wave
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import build_opener, ProxyHandler, Request
import numpy as np
from episode import save, validate

RATE = 24000
http = build_opener(ProxyHandler({}))


def fetch(route, params=None, body=None):
    url = "http://127.0.0.1:50021/" + route
    if params:
        url += "?" + urlencode(params)
    request = Request(url, data=body, headers={"Content-Type": "application/json"})
    with http.open(request, timeout=90) as response:
        return response.read()


def pcm(blob):
    with wave.open(io.BytesIO(blob), "rb") as f:
        if (f.getframerate(), f.getnchannels(), f.getsampwidth()) != (RATE, 1, 2):
            raise ValueError("Expected VOICEVOX PCM mono 24k")
        data = np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(float)
    indices = np.flatnonzero(np.abs(data) > 27)
    if not len(indices):
        raise ValueError("Silent VOICEVOX response")
    return data[max(0,indices[0]-360):indices[-1]+600]


def wav(path, data):
    tmp = path.with_suffix(".part")
    with wave.open(str(tmp), "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", ""))
        f.writeframes(np.round(data).clip(-32767,32767).astype("<i2").tobytes())
    tmp.replace(path)


def take(cache, version, row, actor, speed):
    voice = actor["style"]
    text = row.get("reading") or row["ja"].replace("\n", "")
    options = dict(speedScale=speed, pitchScale=row.get("pitch", actor.get("pitch", 0.0)),
                   intonationScale=row.get("intonation", actor.get("intonation", 1.05)),
                   pauseLengthScale=0.72, prePhonemeLength=.035, postPhonemeLength=.055,
                   outputSamplingRate=RATE, outputStereo=False)
    sign = json.dumps([version, voice, text, options], sort_keys=True).encode()
    cached = cache / (hashlib.sha256(sign).hexdigest() + ".wav")
    kana_file = cached.with_suffix(".json")
    if cached.exists() and kana_file.is_file():
        try:
            return pcm(cached.read_bytes()), json.loads(kana_file.read_text(encoding="utf-8"))
        except (wave.Error, EOFError, ValueError):
            pass
    query = json.loads(fetch("audio_query", {"speaker": voice, "text": text}, b""))
    query.update(options)
    result = fetch("synthesis", {"speaker": voice}, json.dumps(query).encode())
    data = pcm(result)
    tmp = cached.with_suffix(".part")
    tmp.write_bytes(result)
    tmp.replace(cached)
    kana = query.get("kana", "")
    save(kana_file, json.dumps(kana, ensure_ascii=False))
    return data, kana


def synthesize(root):
    info, lines, cast = validate(root)
    cache = root / "voices" / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    names = {style["id"]: s["name"] for s in json.loads(fetch("speakers")) for style in s["styles"]}
    version = json.loads(fetch("version"))
    output = np.zeros(round(info["duration"] * RATE))
    log, over, credits = [], [], []
    for number, row in enumerate(lines, 1):
        actor = cast[row["role"]]
        if names.get(actor["style"]) != actor["name"]:
            raise ValueError(f"Voice mismatch: {actor}")
        if actor["name"] not in credits:
            credits.append(actor["name"])
        start = round(row["start"]*RATE)
        budget = round(row["end"]*RATE) - start
        speed = row.get("speed", actor.get("speed", 1.08))
        data, kana = take(cache, version, row, actor, speed)
        if len(data) > budget:
            speed = min(1.38, round(speed * len(data) / budget * 1.025, 3))
            data, kana = take(cache, version, row, actor, speed)
        tempo = 1.
        if budget < len(data) <= budget * 1.09:
            tempo = round(len(data)/budget + .025, 4)
            raw = subprocess.check_output(["ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(RATE),
                "-ac", "1", "-i", "-", "-af", f"atempo={tempo}", "-f", "s16le", "-"],
                input=data.astype("<i2").tobytes())
            data = np.frombuffer(raw, "<i2").astype(float)
        if len(data) > budget:
            over.append((number, round((len(data)-budget)/RATE, 3), row["ja"]))
            continue
        # Consistent speech RMS with headroom for expressive peaks.
        gain = min(28500 / max(abs(data)), 3200 / np.sqrt(np.mean(data**2)))
        data *= gain
        wav(root / "voices" / f"{number:03}.wav", data)
        output[start:start+len(data)] = data
        log.append(dict(**row, clip=number, kana=kana, speedScale=speed, tempo=tempo,
                        seconds=round(len(data)/RATE, 4), style=actor["style"]))
    if over:
        raise ValueError(f"Shorten Japanese lines (cue, excess seconds, line): {over}")
    wav(root / "japanese.wav", output)
    save(root / "voice_script.json", dict(engine=version, lines=log, cast=cast))
    save(root / "credits.txt", "\n".join("VOICEVOX:" + name for name in credits) + "\n")
    print(f"Rendered {len(log)} cues using {len(credits)} voices")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("episode", type=Path)
    synthesize(parser.parse_args().episode)
