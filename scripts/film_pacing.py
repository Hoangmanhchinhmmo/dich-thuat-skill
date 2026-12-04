"""Opt-in, frame-accurate compression of gaps; never shorten dialogue cues."""
import math


def warp(frame, cues):
    """Map source frames through dialogue, compressed gaps, and the ending hold."""
    previous_source = previous_target = 0
    for c in cues:
        if frame < c['oa']:
            span = c['oa'] - previous_source
            return previous_target + round((frame-previous_source)*(c['a']-previous_target)/span)
        if frame < c['ob']:
            return c['a'] + round((frame-c['oa'])*(c['b']-c['a'])/(c['ob']-c['oa']))
        previous_source, previous_target = c['ob'], c['b']
    if cues and cues[-1].get('source_end', previous_source) > previous_source:
        end_source, end_target = cues[-1]['source_end'], cues[-1]['timeline_end']
        return previous_target + round((frame-previous_source)*(end_target-previous_target)/(end_source-previous_source))
    return frame + previous_target - previous_source


def frames(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError('Pacing durations must be finite positive seconds')
    return max(1, round(value * 25))


class GapPacing:
    def __init__(self, project, source):
        self.config = project.get('pacing')
        self.overrides = {}
        self.ledger = []
        if self.config is None:
            return
        if self.config.get('mode') != 'manga':
            raise ValueError('Supported pacing mode: manga')
        self.normal = frames(self.config.get('gap_max_seconds', .6))
        self.opening = frames(self.config.get('opening_max_seconds', 1))
        self.tail = frames(self.config.get('tail_max_seconds', 2))
        ids = {c.ident for c in source}
        for row in self.config.get('gaps', []):
            ident = row['before']
            if ident not in ids or ident in self.overrides or not str(row.get('purpose', '')).strip():
                raise ValueError('Gap overrides need unique existing cue IDs and a narrative purpose')
            self.overrides[ident] = (frames(row['seconds']), row['purpose'])

    def keep(self, length, before=None, opening=False):
        if length < 0:
            raise ValueError('Negative source gap')
        if self.config is None:
            return length
        cap = self.tail if before is None else self.opening if opening else self.normal
        purpose = 'Opening' if opening else 'Ending reaction' if before is None else 'Dialogue transition'
        if before in self.overrides:
            cap, purpose = self.overrides[before]
        kept = min(length, cap)
        self.ledger.append(dict(before=before, source_frames=length, kept_frames=kept, purpose=purpose))
        return kept
