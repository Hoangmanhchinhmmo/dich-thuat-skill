"""Build a UTF-8 Japanese SRT using the source ID and timing of every cue."""
import argparse
import json
from pathlib import Path
import sys

# The Windows installer uses isolated embedded Python.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_srt import Cue, TIMING, parse_srt, validate


def build(source, rows):
    if not isinstance(rows, list) or len(rows) != len(source):
        raise ValueError(f"Expected {len(source)} entries in source order")
    cues = []
    for original, row in zip(source, rows):
        ident = original.ident
        if not isinstance(row, dict) or row.get("id") != ident:
            raise ValueError(f"Expected source ID {ident!r} in this position")
        value = row.get("ja")
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Cue {ident}: missing Japanese text")
        lines = value.splitlines()
        if any(not line.strip() for line in lines):
            raise ValueError(f"Cue {ident}: blank line inside Japanese text")
        if any(TIMING.fullmatch(line.strip()) for line in original.lines + lines):
            raise ValueError(f"Cue {ident}: embedded timestamp, check block separators")
        cues.append(Cue(ident, original.timing, original.start, original.end, lines))
    report = validate(cues, source)
    if report["errors"]:
        raise ValueError(json.dumps(report["errors"], ensure_ascii=False))
    return "\n\n".join("\n".join([cue.ident, cue.timing, *cue.lines]) for cue in cues) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("translations", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source-encoding", default="utf-8-sig")
    args = parser.parse_args()
    try:
        source = parse_srt(args.source, args.source_encoding)
        rows = json.loads(args.translations.read_text(encoding="utf-8-sig"))
        text = build(source, rows)
        with args.output.open("x", encoding="utf-8", newline="\n") as out:
            try:
                out.write(text)
                out.flush()
            except OSError:
                out.close()
                args.output.unlink(missing_ok=True)
                raise
    except (ValueError, OSError, LookupError) as exc:
        parser.exit(1, f"{exc}\n")


if __name__ == "__main__":
    main()

