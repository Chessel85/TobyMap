"""Tracing the edge in shape mode (P6-T51; TCH-5, TCH-1, AD-10): once round one part from 12 o'clock, clockwise, heard
as the raster scan and Roaming are: from the left or right for where the edge is across, and higher for further up.

It goes round as the drive does (mapcore/shape/drive.py), on the same clock and the same edge, with nobody steering and
no way travelled said. Where the edge is on the screen is reckoned on the view on arrival, so the whole edge is heard at
full width and height from any grid position, and a turned view is traced as it is drawn.

The sound is one tone that goes on and glides. Ctrl+Space pauses it and Space goes on; Space while it goes stops it, back
at its start (P6-T52). ShapeCommands takes these in as a mixin.
"""
from __future__ import annotations

import numpy as np

from mapcore.describe import say
from mapcore.describe import words
from mapcore.shape import scan as S

ASSERTIVE = "assertive"
TONE = "trace_edge"       # the earcon of the tone that goes on
TONE_S = 0.1              # from one move of the tone to the next; it glides between them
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

    def _shape_trace_stop(self):
        """Space while it goes: stopped, and back where it started, so Space then starts it afresh (P6-T52)."""
        drive = self.shape.drive
        drive.pause()
        drive.jump(drive.began_m)
        drive.beat = 0
        return self.Response().speak(say("shape_mode.drive.trace_stopped"), ASSERTIVE)

    def _shape_trace_step(self, r):
        """One move: on by the time gone since the last, so a late move does not make the lap longer; the sound
        there; and the neighbour named where the edge changes."""
        drive, now = self.shape.drive, self.clock()
        drive.due = max(drive.due + TONE_S, now + TONE_S / 2)
        if drive.then is not None:
            drive.at_m = min(drive.at_m + self._shape_drive_speed(drive.length_m) * max(0.0, now - drive.then),
                             drive.length_m)
        drive.then = now
        drive.beat += 1
        if not self.settings["mute"]:
            r.tones = {"glide_s": TONE_S, "placed": self._shape_trace_tone(drive)}
        self._shape_edge_look()
        del drive.to_say[:-1]   # one passed before it could be said is left out, not said late
        self._shape_drive_say(r, now)
        return r

    def _shape_trace_tone(self, drive) -> list[dict]:
        """The tone where the drive is; none when its earcon is switched off."""
        from mapcore.sound.scene import place_tone

        if not self.earcon_on(TONE):
            return []
        across, up = self._shape_trace_at(drive)
        mode, file = self.settings["sound_mode"], self.earcon_file(TONE)
        # A tone's pitch and brightness fall to the side; here the pitch is the height alone.
        ahead = place_tone(TONE, 0.0, 0.0, mode)
        placed = place_tone(TONE, (-S.PAN_DEG + 2.0 * S.PAN_DEG * across) % 360.0, 0.0, mode).to_dict()
        placed.update(file=file, gain=ahead.gain * file["gain"], cutoff_hz=ahead.cutoff_hz, pitch=pitch_at(up))
        return [placed]

    @staticmethod
    def _shape_trace_edge_words(edge: str) -> str:
        """ "Sudan." or "Coast.": the name alone, as a lap is short."""
        if not edge:
            return say("shape_mode.drive.coast")
        return words.sentence_start(say("shape_mode.drive.trace_border", name=words.name_after_of(edge)))
