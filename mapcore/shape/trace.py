"""Tracing the edge in shape mode (P6-T51; TCH-5, TCH-1, AD-10): once round one part from 12 o'clock, clockwise, heard
as the raster scan and Roaming are: from the left or right for where the edge is across, and higher for further up.

It goes round as the drive does (mapcore/shape/drive.py), on the same clock and the same edge, with nobody steering and
no way travelled said. Where the edge is on the screen is reckoned on the view on arrival, so the whole edge is heard at
full width and height from any grid position, and a turned view is traced as it is drawn.

The sound is a setting: one tone that goes on and glides, or beeps, the scan's own land sound. ShapeCommands takes
these in as a mixin.
"""
from __future__ import annotations

import numpy as np

from mapcore.describe import say
from mapcore.describe import words
from mapcore.shape import drive as D
from mapcore.shape import scan as S

TONE = "trace_edge"       # the earcon of the tone that goes on
TONE_S = 0.1              # from one move of the tone to the next; it glides between them
BEEP_S = 0.12             # from one beep to the next: no shorter than the lowest beep lasts, so none is cut off
# Height is all in the pitch here, with no row to count, so it has three times the scan's half octave. The top is as
# the scan's top row.
SPAN_OCTAVES = 1.5
TOP_PITCH = 2.0 ** (S.ROW_SPAN_OCTAVES / 2.0)


def pitch_at(up: float) -> float:
    """The pitch this far up the shape, from 0 at its bottom to 1 at its top."""
    return float(TOP_PITCH * 2.0 ** (SPAN_OCTAVES * (min(max(up, 0.0), 1.0) - 1.0)))


class TraceCommands:
    """The tracing part of ShapeCommands."""

    def _shape_traces(self) -> bool:
        return self.settings["shape_listen"] == "trace"

    def _shape_trace_at(self, drive) -> tuple[float, float]:
        """Where the drive is on the screen, as shares of the part's own box there: (across from its left, up from
        its bottom), each 0 to 1."""
        s = self.shape
        key = (s.arrival, s.heading, tuple(self.map_size))
        if drive.screen is None or drive.screen[0] != key:
            drive.screen = (key, *self._shape_trace_screen(drive))
        _key, across, up = drive.screen
        return float(np.interp(drive.at_m, drive.along, across)), float(np.interp(drive.at_m, drive.along, up))

    def _shape_trace_screen(self, drive) -> tuple[np.ndarray, np.ndarray]:
        from mapcore.render import globe

        lat, lon = drive.projection.inverse_many(drive.xy)
        px, py, _depth = globe.project_points(self._shape_arrival_view(), lat, lon)

        def share(v):
            low, wide = float(v.min()), float(v.max() - v.min())
            return (v - low) / wide if wide > 0 else np.full(len(v), 0.5)

        return share(np.asarray(px, dtype=float)), share(np.asarray(py, dtype=float))

    def _shape_trace_step(self, r):
        """One move: on by the time gone since the last, so a late move does not make the lap longer; the sound
        there; and the neighbour named where the edge changes."""
        drive, now = self.shape.drive, self.clock()
        beeps = self.settings["shape_trace_sound"] == "beep"
        every = BEEP_S if beeps else TONE_S
        drive.due = max(drive.due + every, now + every / 2)
        if drive.then is not None:
            drive.at_m = min(drive.at_m + self._shape_drive_speed(drive.length_m) * max(0.0, now - drive.then),
                             drive.length_m)
        drive.then = now
        drive.beat += 1
        if not self.settings["mute"]:
            self._shape_trace_sound(r, drive, beeps)
        self._shape_edge_look()
        del drive.to_say[:-1]   # one passed before it could be said is left out, not said late
        self._shape_drive_say(r, now)
        return r

    def _shape_trace_sound(self, r, drive, beeps: bool) -> None:
        from mapcore.sound.scene import place, place_tone

        across, up = self._shape_trace_at(drive)
        direction = (-S.PAN_DEG + 2.0 * S.PAN_DEG * across) % 360.0
        sound = S.LAND if beeps else TONE
        mode, file = self.settings["sound_mode"], self.earcon_file(sound)
        placed = None
        if self.earcon_on(sound):
            if beeps:
                placed = place(sound, direction, 0.0, 0.0, 1.0, self.curve(), mode).to_dict()
            else:   # a tone's pitch and brightness fall to the side; here the pitch is the height alone
                ahead = place_tone(sound, 0.0, 0.0, mode)
                placed = dict(place_tone(sound, direction, 0.0, mode).to_dict(), gain=ahead.gain,
                              cutoff_hz=ahead.cutoff_hz)
            placed.update(file=file, gain=placed["gain"] * file["gain"], pitch=pitch_at(up))
        if beeps:
            r.sweep = [] if placed is None else [dict(placed, at_s=0.0)]
        else:
            r.tones = {"glide_s": TONE_S, "placed": [] if placed is None else [placed]}
        if beeps and self._toning:   # changed from the tone on the way
            r.tones = {"glide_s": D.STOP_S, "placed": []}

    @staticmethod
    def _shape_trace_edge_words(edge: str) -> str:
        """ "Sudan." or "Coast.": the name alone, as a lap is short."""
        if not edge:
            return say("shape_mode.drive.coast")
        return words.sentence_start(say("shape_mode.drive.trace_border", name=words.name_after_of(edge)))
