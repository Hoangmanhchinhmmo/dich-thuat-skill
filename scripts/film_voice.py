"""Local VOICEVOX lifecycle and 24 kHz PCM synthesis."""
from array import array
from contextlib import contextmanager
from pathlib import Path
from urllib import parse, request
import hashlib
import io
import json
import os
import socket
import subprocess
import tempfile
import time
import wave


def fetch(port, route, params=None, body=None, timeout=120):
    query = '?' + parse.urlencode(params) if params else ''
    req = request.Request(f'http://127.0.0.1:{port}/{route}{query}', data=body,
                          headers={'Content-Type': 'application/json'})
    with request.urlopen(req, timeout=timeout) as response:
        return response.read()


@contextmanager
def engine(runtime, port):
    try:
        json.loads(fetch(port, 'speakers', timeout=2))
    except (OSError, ValueError):
        pass
    else:
        yield port
        return
    exe = runtime.get('voicevox') or os.environ.get('VOICEVOX_ENGINE')
    if not exe or not Path(exe).is_file():
        raise ValueError('Start VOICEVOX or set VOICEVOX_ENGINE to vv-engine/run.exe.')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        owned_port = sock.getsockname()[1]
    proc = subprocess.Popen([exe, '--host', '127.0.0.1', '--port', str(owned_port)],
                            cwd=Path(exe).parent, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(240):
            if proc.poll() is not None:
                raise RuntimeError(f'VOICEVOX exited at startup ({proc.returncode})')
            try:
                json.loads(fetch(owned_port, 'speakers', timeout=2))
                break
            except (OSError, ValueError):
                time.sleep(.5)
        else:
            raise RuntimeError('VOICEVOX did not become ready')
        yield owned_port
    finally:
        if proc.poll() is None:
            if os.name == 'nt':
                subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            else:
                proc.terminate()
            proc.wait(timeout=20)


def pcm(blob):
    with wave.open(io.BytesIO(blob), 'rb') as f:
        if (f.getframerate(), f.getnchannels(), f.getsampwidth()) != (24000, 1, 2):
            raise ValueError('Expected 24 kHz mono PCM16')
        values = array('h', f.readframes(f.getnframes()))
    if not values or max(map(abs, values)) < 22:
        raise ValueError('Empty or silent VOICEVOX output')
    first = next(i for i,v in enumerate(values) if abs(v) > 21)
    tail = next(i for i,v in enumerate(reversed(values)) if abs(v) > 21)
    return values[max(0, first-480):min(len(values),len(values)-tail+720)]


def speech(port, version, speaker, text, cache):
    options = dict(speedScale=speaker.get('speed', 1.13), pitchScale=speaker.get('pitch', 0),
                   prePhonemeLength=.035, postPhonemeLength=.05, outputSamplingRate=24000,
                   outputStereo=False, pauseLengthScale=.82)
    style = speaker['style']
    key = hashlib.sha256(json.dumps([version, style, options, text],
                                    sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    dest = cache / (key+'.wav')
    if dest.exists():
        try:
            return pcm(dest.read_bytes())
        except (ValueError, EOFError, wave.Error):
            pass
    q = json.loads(fetch(port, 'audio_query', {'speaker':style, 'text':text}, b''))
    q.update(options)
    blob = fetch(port,'synthesis',{'speaker':style},json.dumps(q).encode())
    result = pcm(blob)
    with tempfile.NamedTemporaryFile(dir=cache,delete=False) as tmp:
        tmp.write(blob)
    os.replace(tmp.name,dest)
    return result
