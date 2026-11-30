#!/usr/bin/env python3
"""Read-only SRT structure, preservation and optional readability checks (stdlib)."""
import argparse
from collections import Counter
from dataclasses import dataclass
import html
import json
from pathlib import Path
import re
import sys
import unicodedata

STAMP = r"\d{2,}:[0-5]\d:[0-5]\d,\d{3}"
TIMING = re.compile(rf"^({STAMP})\s+-->\s+({STAMP})(?:[ \t]+.*)?$")
MARKUP = re.compile(r"</?(?:b|i|u|s|font|span|ruby|rt)(?:\s+[^<>]*)?\s*/?>|\{\\[^{}]*\}", re.I)
PLACEHOLDER = re.compile(
    r"\$\{[A-Za-z_]\w*\}|\{\{\s*[\w.]+\s*\}\}|"
    r"\{(?:[A-Za-z_]\w*|\d+)(?:![rsa])?(?::[^{}\n]+)?\}|"
    r"%(?:\d+\$|\([A-Za-z_]\w*\))?[-+#0 ]*\d*(?:\.\d+)?[diuoxXfFeEgGcs]"
)
UNNUMBERED_PRINTF = re.compile(r"%[-+#0 ]*\d*(?:\.\d+)?[diuoxXfFeEgGcs]$")


@dataclass
class Cue:
    ident: str
    timing: str
    start: int
    end: int
    lines: list[str]


def milliseconds(stamp):
    h, m, s, ms = map(int, re.split(r"[:,]", stamp))
    return ((h * 60 + m) * 60 + s) * 1000 + ms


def parse_srt(path, encoding="utf-8-sig"):
    text = Path(path).read_text(encoding=encoding)
    text = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
    if not text.strip():
        raise ValueError("Empty SRT file")
    cues = []
    for block_number, block in enumerate(re.split(r"\n[ \t]*\n+", text), 1):
        lines = block.splitlines()
        if len(lines) < 3 or not re.fullmatch(r"[0-9]+", lines[0]):
            raise ValueError(f"Block {block_number}: expected numeric ID, timing and text")
        match = TIMING.fullmatch(lines[1])
        if not match:
            raise ValueError(f"Block {block_number}: invalid SRT timestamp")
        cues.append(Cue(lines[0], lines[1], milliseconds(match[1]), milliseconds(match[2]), lines[2:]))
    return cues


def tokens(text):
    # Percent escapes must not be misread as an argument, e.g. %%s.
    text = text.replace("%%", "")
    return PLACEHOLDER.findall(text)


def visible(line):
    return unicodedata.normalize("NFC", html.unescape(MARKUP.sub("", line)))


def validate(target, source=None, *, allow_retime=False, max_cpl=None, max_cps=None, max_lines=None):
    errors, warnings = [], []

    def add(bucket, cue, code, message):
        bucket.append({"cue": cue, "code": code, "message": message})

    def structure(cues, label, readability=False):
        seen = set()
        previous = None
        for cue in cues:
            name = f"{label}:{cue.ident}"
            if cue.ident in seen:
                add(errors, name, "duplicate_id", "Duplicate cue ID")
            seen.add(cue.ident)
            if cue.end <= cue.start:
                add(errors, name, "duration", "End must be after start")
            lines = [visible(line) for line in cue.lines]
            if not any(line.strip() for line in lines):
                add(errors, name, "empty_text", "Cue has no visible text")
            if previous is not None:
                if cue.start < previous.start:
                    add(errors, name, "order", "Cue starts before the previous cue")
                elif cue.start < previous.end:
                    add(warnings, name, "overlap", "Overlaps previous cue; may be intentional")
            previous = cue
            if not readability:
                continue
            if max_lines is not None and len(lines) > max_lines:
                add(warnings, name, "line_count", f"{len(lines)} lines exceeds {max_lines}")
            if max_cpl is not None:
                for number, line in enumerate(lines, 1):
                    if len(line) > max_cpl:
                        add(warnings, name, "line_length", f"Line {number}: {len(line)} characters exceeds {max_cpl}")
            if max_cps is not None and cue.end > cue.start:
                cps = sum(map(len, lines)) * 1000 / (cue.end - cue.start)
                if cps > max_cps:
                    add(warnings, name, "reading_speed", f"{cps:.2f} CPS exceeds {max_cps}")

    structure(target, "target", readability=True)
    if source is not None:
        structure(source, "source")
        if len(source) != len(target):
            add(errors, None, "cue_count", f"Source {len(source)} cues; target {len(target)} cues")
        for position, (src, dst) in enumerate(zip(source, target), 1):
            if src.ident != dst.ident:
                add(errors, dst.ident, "id_changed", f"Position {position}: expected ID {src.ident}")
            if not allow_retime and src.timing != dst.timing:
                add(errors, dst.ident, "timing_changed", "Timestamp line differs from source")
            src_text, dst_text = "\n".join(src.lines), "\n".join(dst.lines)
            src_tokens, dst_tokens = tokens(src_text), tokens(dst_text)
            if Counter(src_tokens) != Counter(dst_tokens):
                add(errors, dst.ident, "placeholder_changed", "Placeholder values or counts differ")
            if ([t for t in src_tokens if UNNUMBERED_PRINTF.fullmatch(t)] !=
                    [t for t in dst_tokens if UNNUMBERED_PRINTF.fullmatch(t)]):
                add(errors, dst.ident, "printf_order", "Unnumbered printf argument sequence differs")
            if Counter(MARKUP.findall(src_text)) != Counter(MARKUP.findall(dst_text)):
                add(errors, dst.ident, "markup_changed", "Supported formatting tokens differ")
    return {"ok": not errors, "target_cues": len(target),
            "source_cues": len(source) if source is not None else None,
            "errors": errors, "warnings": warnings}


def positive_int(value):
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be positive")
    return number


def positive_float(value):
    import math
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("must be finite and positive")
    return number


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--encoding", default="utf-8-sig")
    parser.add_argument("--source-encoding", default="utf-8-sig")
    parser.add_argument("--allow-retime", action="store_true")
    parser.add_argument("--max-cpl", type=positive_int)
    parser.add_argument("--max-lines", type=positive_int)
    parser.add_argument("--max-cps", type=positive_float)
    args = parser.parse_args(argv)
    try:
        target = parse_srt(args.target, args.encoding)
        source = parse_srt(args.source, args.source_encoding) if args.source else None
        report = validate(target, source, allow_retime=args.allow_retime,
                          max_cpl=args.max_cpl, max_cps=args.max_cps, max_lines=args.max_lines)
    except (OSError, UnicodeError, LookupError, ValueError) as exc:
        print(json.dumps({"ok": False, "errors": [{"code": "input", "message": str(exc)}], "warnings": []}, ensure_ascii=False, indent=2))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
