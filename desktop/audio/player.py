"""The desktop's player for sounds placed in space (P2-T6b; AD-10, SON-1, SON-7, NFR-1).

The core's sound scene says how each sound should be heard; this player only carries it
out, with desktop/audio/spatial.py: the pitch, the pan or the KEMAR response, the muffling
and the loudness. Several sounds can play at once, each at its own loudness: an output
stream from sounddevice mixes whatever is playing, block by block, and never waits for
speech or for the map (SON-7).

The stream is opened when the player is made, before the first sound, so a sound starts
within 50 ms of being asked for (NFR-1). On Windows it goes through WASAPI, not the
default MME, which held each sound back about 105 ms (P2-T17e). If there is no sound device, or sounddevice
cannot be loaded, the player is silent, and `missing` says so; the window tells the user
once, in the core's words.

How long each block took to mix is kept in `block_ms`, to check the mixing never falls
behind and crackles (phase 2 plan, risks).

The crackle heard while driving (P5-T13v) was found with a recording of the mixer's output through a
virtual sound cable on the PO's laptop: the mixer's own blocks were smooth, but what reached the card
fell silent for a moment several times in 15 seconds, as the sound card's thread waited for Python while
a move was made and drawn. The stream now asks for LATENCY_S, not "low", so the card holds about 36 ms,
not 24, and no gap was heard in six recorded drives. Where the click, the crossing sounds, the hum and
the beacon together went past full loudness, the block was cut off flat, a second crackle; a limiter
now turns the whole mix down smoothly instead (LIMIT).

A turn in network mode (P5-T2i) moves the beacon through the core's placements, each at its time
on the mixer's own clock: the beat sounding now changes its place part way through, faded across
one block, and a beat that starts during the turn starts from where the turn has reached. The
placements are made on a thread of their own, so the window never waits for them.
"""
from __future__ import annotations

import threading
import time
import wave
from pathlib import Path

import numpy as np

from desktop.audio import spatial

BLOCK = 256          # frames a block: about 6 ms at 44.1 kHz
BLOCK_TIMES = 2000   # how many block times are kept
TONE_TAPS = 384      # the length of a tone's filter, about 9 ms (P6-T39)
LOOP_FADE_FRAMES = 882   # the driving hum fades in and out over 20 ms (P5-T6f)
# The sound card's buffer (P5-T13v): "low" gave 24 ms on the PO's laptop, and the card ran dry several times in a
# drive; 30 ms asked for gives about 36 ms, with no gap in six recorded drives, inside NFR-1's 50 ms for an earcon.
LATENCY_S = 0.03
# The limiter (P5-T13v): a mix louder than LIMIT is turned down to it, over LIMIT_ATTACK frames at the start of the
# block or fewer, so it is down before the first frame that would go past, and back up by LIMIT_RELEASE a block, about
# 70 ms from half loudness, so nothing is ever cut off flat.
LIMIT = 0.95
LIMIT_ATTACK = 32
LIMIT_RELEASE = 0.04


def read_mono(path: Path) -> np.ndarray:
    """A WAV file as mono samples from -1 to 1 at the player's rate."""
    with wave.open(str(path)) as w:
        rate, channels, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if width == 2:
        data = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    elif width == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    elif width == 4:
        data = np.frombuffer(raw, dtype="<i4").astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"{path.name}: {width * 8}-bit samples are not supported")
    mono = data.reshape(-1, channels).mean(axis=1)
    if rate != spatial.RATE:
        mono = spatial.resample(mono, rate / spatial.RATE)
    return mono.astype(np.float32)


class Mixer:
    """The sounds now playing, mixed a block at a time. Safe to add to from any thread."""

    def __init__(self):
        self._lock = threading.Lock()
        self._playing: list[list] = []   # [samples, position, tag, fade]; a position below 0 is a wait
        # fade: None, or "in" or "out" across the next block, as a beat changes its place (P5-T2i)
        self.block_ms: list[float] = []
        self.frames = 0                  # frames mixed so far: the mixer's own clock
        self.last_end = 0                # the frame the last sound added ends at
        # A sound repeated at a fixed number of frames, kept by the mixer itself, so nothing the
        # window is doing can delay it: the beacon (P2-T16h, SON-10). [samples, interval, tag, last]
        self._beat: list | None = None
        self._once: np.ndarray | None = None   # played whole in place of the next beat (P6-T49)
        self._once_ends = 0              # the frame it ends at: no beat starts before that
        self.beats: list[int] = []       # the frame each beat started at, the last few, for tests
        # A turn (P5-T2i): [frame, samples, last] for the beat, each put in at its frame; _turn counts the turns,
        # so placements made for one that has finished are not used.
        self._steer: list[list] = []
        self._turn = 0
        self._turning = False
        self.steered: list[int] = []     # the frame each placement of a turn was put in at, for tests
        # The driving hum (P5-T6f): one stereo loop, read at a playback rate, so a new pitch needs no new samples.
        # A new rate or loudness is reached across the next block; it fades in at its start and out at its stop,
        # over LOOP_FADE_FRAMES, so neither clicks. {"samples", "pos", "rate", "to_rate", "gain", "to_gain", "stop"}
        # Stopping with a glide (P5-T13z), "glide" is the frames left in which the rate falls to to_rate and the
        # loudness to nothing, both in a straight line.
        self._loop: dict | None = None
        # The tones, sounds that never stop (P6-T39), by name: {"samples" mono, "pos", "rate", "to_rate", "before" the
        # last samples read, "from" and "to" the filters for each ear, "done" and "glide" in frames}.
        self._tones: dict[str, dict] = {}
        self.limit_gain = 1.0            # the limiter's loudness now, 1 when it is not turning the mix down

    def set_loop(self, samples: np.ndarray, rate: float, gain: float) -> None:
        """Loop samples, read at rate (2 an octave up), at loudness gain. Called again while it plays, the loop
        carries on from where it is, at the new rate and loudness from the next block."""
        with self._lock:
            if self._loop is None:
                self._loop = {"samples": samples, "pos": 0.0, "rate": rate, "gain": 0.0}
            elif self._loop["samples"] is not samples:
                self._loop["pos"] %= len(samples)
                self._loop["samples"] = samples
            self._loop.update(to_rate=float(rate), to_gain=float(gain), stop=False, glide=None)

    def set_tones(self, tones: dict[str, tuple[np.ndarray, float, np.ndarray]], glide_frames: int) -> None:
        """The tones that sound from now, each (mono loop, rate, filter for each ear): one sounding already glides
        to its new rate and filter over glide_frames, a new one fades in, and one left out fades out (P6-T39)."""
        silent = np.zeros((TONE_TAPS, 2), dtype=np.float32)
        with self._lock:
            for name, (samples, rate, response) in tones.items():
                tone = self._tones.get(name)
                if tone is None or tone["samples"] is not samples:
                    tone = self._tones[name] = {"samples": samples, "pos": 0.0, "rate": rate, "to": silent, "done": 0,
                                                "glide": 0, "before": np.zeros(TONE_TAPS - 1, dtype=np.float32)}
                self._glide(tone, response, rate, glide_frames)
            for name, tone in self._tones.items():
                if name not in tones:
                    self._glide(tone, silent, tone["rate"], glide_frames)
                    tone["ending"] = True

    @staticmethod
    def _glide(tone: dict, response: np.ndarray, rate: float, frames: int) -> None:
        """A tone sent to a new filter and rate, from where its last glide has reached. Under the lock."""
        share = min(1.0, tone["done"] / tone["glide"]) if tone["glide"] else 1.0
        start = tone["to"] if share >= 1.0 else tone["from"] + (tone["to"] - tone["from"]) * np.float32(share)
        tone.update({"from": start, "to": response, "to_rate": float(rate), "done": 0, "glide": max(1, frames),
                     "ending": False})

    @property
    def toning(self) -> set[str]:
        """The tones sounding, but for those fading out: for tests."""
        with self._lock:
            return {name for name, tone in self._tones.items() if not tone["ending"]}

    def _mix_tones(self, out: np.ndarray, frames: int) -> None:
        """Each tone's next block added to out. Under the lock."""
        for name, tone in list(self._tones.items()):
            samples, n = tone["samples"], len(tone["samples"])
            left = tone["glide"] - tone["done"]
            rate_to = tone["to_rate"] if left <= frames else tone["rate"] + (tone["to_rate"] - tone["rate"]) * frames / left
            rates = np.linspace(tone["rate"], rate_to, frames, endpoint=False)
            pos = tone["pos"] + np.concatenate([[0.0], np.cumsum(rates[:-1])])
            whole = np.floor(pos)
            i = whole.astype(np.intp) % n
            part = samples[i] + (samples[(i + 1) % n] - samples[i]) * (pos - whole).astype(np.float32)
            heard = np.concatenate([tone["before"], part])
            for ear in (0, 1):
                new = np.convolve(heard, tone["to"][:, ear], "valid")
                if left > 0:
                    share = np.minimum(1.0, (tone["done"] + np.arange(frames, dtype=np.float32)) / tone["glide"])
                    old = np.convolve(heard, tone["from"][:, ear], "valid")
                    new = old + (new - old) * share
                out[:, ear] += new
            tone.update(pos=float((pos[-1] + rates[-1]) % n), rate=rate_to, done=tone["done"] + frames,
                        before=heard[-(TONE_TAPS - 1):])
            if tone["ending"] and tone["done"] >= tone["glide"]:
                del self._tones[name]

    def stop_loop(self, seconds: float | None = None, rate: float | None = None) -> None:
        """The loop fades out and ends: over LOOP_FADE_FRAMES, or with seconds and rate, falling to that rate as
        it fades out over the seconds, like an electric car slowing (P5-T13z)."""
        with self._lock:
            if self._loop is None:
                return
            if seconds is None:
                self._loop.update(to_gain=0.0, stop=True, glide=None)
            else:
                self._loop.update(to_rate=float(rate if rate is not None else self._loop["to_rate"]), to_gain=0.0,
                                  stop=True, glide=max(1, round(seconds * spatial.RATE)))

    @property
    def looping(self) -> dict | None:
        """The loop's rate and loudness it is going to, and whether it is stopping, or None: for tests."""
        with self._lock:
            loop = self._loop
            return None if loop is None else {"rate": loop["to_rate"], "gain": loop["to_gain"], "stop": loop["stop"]}

    def _mix_loop(self, out: np.ndarray, frames: int) -> None:
        """The loop's next block added to out. Under the lock."""
        loop = self._loop
        if loop is None:
            return
        samples = loop["samples"]
        n = len(samples)
        glide = loop.get("glide")
        if glide:   # this block's part of the glide: the rate and the loudness a straight line to their ends
            share = min(1.0, frames / glide)
            rate_to = loop["rate"] + (loop["to_rate"] - loop["rate"]) * share
            gain_to = loop["gain"] * (1.0 - share)
            loop["glide"] = glide - frames if glide > frames else 0
        else:
            rate_to = loop["to_rate"]
        rates = np.linspace(loop["rate"], rate_to, frames, endpoint=False)
        pos = loop["pos"] + np.concatenate([[0.0], np.cumsum(rates[:-1])])
        whole = np.floor(pos)
        frac = (pos - whole).astype(np.float32)[:, None]
        i = whole.astype(np.intp) % n
        part = samples[i] + (samples[(i + 1) % n] - samples[i]) * frac
        if glide:
            gain = gain_to
        else:
            step = frames / LOOP_FADE_FRAMES
            gain = loop["gain"] + max(-step, min(step, loop["to_gain"] - loop["gain"]))
        out += part * np.linspace(loop["gain"], gain, frames, dtype=np.float32)[:, None]
        loop.update(pos=float((pos[-1] + rates[-1]) % n), rate=rate_to, gain=gain)
        if loop["stop"] and gain <= 0.0:
            self._loop = None

    def set_beat(self, samples: np.ndarray, interval_frames: int, tag: str = "beacon") -> None:
        """Repeat samples every interval_frames, each replacing the last one still playing. A beat
        already going keeps its time: the new sound and interval start from the next beat. A new
        beat starts at the next block."""
        with self._lock:
            last = self._beat[3] if self._beat is not None else None
            self._beat = [samples, max(1, int(interval_frames)), tag, last]
            if self._turning:   # a new place finishes a turn at once, the beat sounding with it (P5-T2i)
                self._swap(samples, tag)
            self._steer, self._turning = [], False
            self._turn += 1

    def beat_once(self, samples: np.ndarray) -> None:
        """Play samples in place of the next beat, whole: the beat after waits for the end (P6-T49)."""
        with self._lock:
            if self._beat is not None:
                self._once = samples

    def start_turn(self) -> int:
        """A turn begins (P5-T2i): its placements follow, with steer(). Gives the turn's number."""
        with self._lock:
            self._steer, self._turning = [], True
            self._turn += 1
            self._turn_from = self.frames
            return self._turn

    def steer(self, turn: int, at_frames: int, samples: np.ndarray, last: bool = False) -> bool:
        """The beat's sound from at_frames after the turn began, for the beat sounding and the next. False when
        the turn has finished, so no more placements are needed."""
        with self._lock:
            if turn != self._turn or not self._turning:
                return False
            self._steer.append([self._turn_from + int(at_frames), samples, last])
            return True

    def _steer_due(self) -> None:
        """The placements of a turn due by now put in. Under the lock."""
        while self._steer and self._steer[0][0] <= self.frames:
            _at, samples, last = self._steer.pop(0)
            if self._beat is not None:
                self._beat[0] = samples
                self._swap(samples, self._beat[2])
            self.steered.append(self.frames)
            del self.steered[:-BLOCK_TIMES]
            if last:
                self._turning = False

    def _swap(self, samples: np.ndarray, tag: str) -> None:
        """The beat sounding now carries on at the same place in samples, faded across one block. Under the lock."""
        keep = []
        for item in self._playing:
            if item[2] != tag:
                keep.append(item)
            elif item[3] == "out":
                continue   # an older place still fading: gone
            elif item[1] <= 0:
                item[0] = samples   # not started yet
                keep.append(item)
            else:
                item[3] = "out"
                keep.append(item)
                if item[1] < len(samples):
                    keep.append([samples, item[1], tag, "in"])
        self._playing = keep

    def stop_beat(self) -> None:
        """No more beats; one still sounding is left to finish."""
        with self._lock:
            self._beat = self._once = None
            self._once_ends = 0

    @property
    def beating(self) -> bool:
        with self._lock:
            return self._beat is not None

    def _start_beats(self, frames: int) -> None:
        """Puts every beat due in the coming block into the mix, at its exact frame. Under the lock."""
        if self._beat is None:
            return
        samples, interval, tag, last = self._beat
        start = max(self.frames, self._once_ends, 0 if last is None else last + interval)
        while start < self.frames + frames:
            self._playing = [p for p in self._playing if p[2] != tag]
            now, self._once = samples if self._once is None else self._once, None
            alone = now is not samples
            if alone:
                self._once_ends = start + len(now)
            # Under its own tag, so a beat starting in the block it ends in does not cut its end off.
            self._playing.append([now, self.frames - start, f"{tag} once" if alone else tag, None])
            self._beat[3] = start
            self.beats.append(start)
            del self.beats[:-BLOCK_TIMES]
            start = max(start + interval, self._once_ends)

    def add(self, samples: np.ndarray, tag: str | None = None, start_frame: int | None = None,
            keep: bool = False, fade: bool = False) -> int:
        """Play samples from the next block, or from start_frame if that is later. A sound with a
        tag replaces one with the same tag (a newer label stops the older, ANN-3). Gives the frame
        it ends at. With keep, one with the same tag plays on, as a label that waits its turn (P6-T44). With
        fade, the one replaced fades out across the next block, as cutting it off part way clicks (P6-T46)."""
        with self._lock:
            if tag is not None and not keep:
                self._drop(tag, fade)
            wait = max(0, (start_frame or 0) - self.frames)
            self._playing.append([samples, -wait, tag, None])
            self.last_end = self.frames + wait + len(samples)
            return self.last_end

    def _drop(self, tag: str, fade: bool) -> None:
        """The sounds with this tag gone, or fading out if they have started. Under the lock."""
        going = [p for p in self._playing if p[2] == tag and p[1] > 0] if fade else []
        for item in going:
            item[3] = "out"
        self._playing = [p for p in self._playing if p[2] != tag] + going

    def stop(self, tag: str, fade: bool = False) -> None:
        with self._lock:
            self._drop(tag, fade)

    def playing(self, tag: str) -> bool:
        with self._lock:
            return any(p[2] == tag for p in self._playing)

    @property
    def busy(self) -> bool:
        with self._lock:
            return bool(self._playing)

    def _limit(self, out: np.ndarray) -> None:
        """The mix turned down smoothly where it would go past LIMIT, never cut off flat (P5-T13v)."""
        peak = float(np.abs(out).max()) if len(out) else 0.0
        want = 1.0 if peak <= LIMIT else LIMIT / peak
        start = self.limit_gain
        end = min(want, start + LIMIT_RELEASE)
        if end != 1.0 or start != 1.0:
            ramp = np.full(len(out), end, dtype=np.float32)
            if end < start:   # down within LIMIT_ATTACK, and before the first frame that would go past LIMIT
                over = np.nonzero(np.abs(out[:LIMIT_ATTACK]).max(axis=1) * start > LIMIT)[0]
                n = min(len(out), LIMIT_ATTACK, int(over[0]) if len(over) else LIMIT_ATTACK)
            else:
                n = len(out)
            ramp[:n] = np.linspace(start, end, n, endpoint=False, dtype=np.float32)
            out *= ramp[:, None]
        self.limit_gain = end
        np.clip(out, -1.0, 1.0, out=out)   # nothing is over by now; kept as a guard

    def mix(self, frames: int) -> np.ndarray:
        started = time.perf_counter()
        out = np.zeros((frames, 2), dtype=np.float32)
        with self._lock:
            self._steer_due()
            self._start_beats(frames)
            self._mix_loop(out, frames)
            self._mix_tones(out, frames)
            keep = []
            for item in self._playing:
                samples, at, _tag, fade = item
                skip = min(frames, max(0, -at))   # still waiting to start
                part = samples[max(0, at):max(0, at) + frames - skip]
                if fade is not None and len(part):
                    ramp = np.linspace(0.0, 1.0, frames, dtype=np.float32)[:len(part)]
                    part = part * (ramp if fade == "in" else 1.0 - ramp)[:, None]
                out[skip:skip + len(part)] += part
                item[1] = at + frames
                if fade == "out":
                    continue   # faded out across this block
                item[3] = None
                if item[1] < len(samples):
                    keep.append(item)
            self._playing = keep
            self.frames += frames
        self._limit(out)
        self.block_ms.append((time.perf_counter() - started) * 1000)
        del self.block_ms[:-BLOCK_TIMES]
        return out


OPEN_WAIT_S = 10.0   # the longest anything waits for the sound device to open on its thread (P4-T17r)


class SpatialPlayer:
    """Plays the core's placed sounds (Response.sounds) through the sound device."""

    def __init__(self, folder: Path | None = None, open_stream: bool | str = True):
        """open_stream: True opens the sound device now; "background" opens it on a thread of its own while
        TobyMap starts (P4-T17r), and anything that needs the device, or to know it is missing, waits for that;
        False leaves it closed."""
        from desktop.sounds import SOUNDS

        self.folder = folder or SOUNDS
        self.mixer = Mixer()
        self._cache: dict[str, np.ndarray] = {}
        self._loops: dict[tuple, np.ndarray] = {}   # the driving hum, placed, the last one only (P5-T6f)
        self._stream = None
        self._missing = False
        self._opened = threading.Event()   # set once the device is open, or found missing, or not to be opened
        self.hrtf_missing = False
        self.route: str | None = None        # the way to the sound card: "Windows WASAPI" or "default"
        self.latency_ms: float | None = None  # how long the sound card route holds sound back
        if open_stream == "background":
            threading.Thread(target=self._open_in_background, name="sound device", daemon=True).start()
            return
        if open_stream:
            self._open()
        self._opened.set()

    def _open_in_background(self) -> None:
        try:
            self._open()
        finally:
            self._opened.set()

    def wait_open(self, timeout: float = OPEN_WAIT_S) -> bool:
        """Wait until the sound device is open or found missing. True when it was settled in time."""
        return self._opened.wait(timeout)

    @property
    def stream(self):
        self.wait_open()
        return self._stream

    @stream.setter
    def stream(self, value) -> None:
        self._stream = value

    @property
    def missing(self) -> bool:
        self.wait_open()
        return self._missing

    @missing.setter
    def missing(self, value: bool) -> None:
        self._missing = value

    def _open(self) -> None:
        """WASAPI first, then the system's default route (P2-T17e, NFR-1). On Windows the default
        is MME, which held each sound back about 105 ms on the PO's laptop; WASAPI about 24 ms.
        WASAPI is opened shared, so NVDA and other programs still play, and Windows converts
        the player's rate to the sound card's own, which WASAPI alone refuses to do."""
        try:
            import sounddevice as sd
        except Exception:   # no PortAudio: carry on silent
            sd = None

        def callback(outdata, frames, _time, _status):
            outdata[:] = self.mixer.mix(frames)

        routes: list[tuple[str, dict]] = []
        if sd is not None:
            try:
                wasapi = next((a for a in sd.query_hostapis() if a["name"] == "Windows WASAPI"), None)
                if wasapi is not None and wasapi["default_output_device"] >= 0:
                    routes.append(("Windows WASAPI", {"device": wasapi["default_output_device"],
                                                      "extra_settings": sd.WasapiSettings(auto_convert=True)}))
            except Exception:
                pass
            routes.append(("default", {}))
        for route, extra in routes:
            try:
                stream = sd.OutputStream(samplerate=spatial.RATE, channels=2, dtype="float32", blocksize=BLOCK,
                                         latency=LATENCY_S, callback=callback, **extra)
                stream.start()
            except Exception:   # no device, or the device refused: try the next route
                continue
            self._stream, self.route = stream, route
            self.latency_ms = float(stream.latency) * 1000
            return
        self._stream = None
        self._missing = True

    def close(self) -> None:
        if self.stream is not None:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception:
                pass
            self.stream = None

    def _mono(self, info: dict) -> tuple[np.ndarray | None, bool]:
        """The samples of the user's own file, else the default (SON-8): (samples, own file failed)."""
        custom_failed = False
        for name in (info.get("custom"), info.get("default")):
            if not name:
                continue
            path = Path(name) if Path(name).is_absolute() else self.folder / name
            key = str(path)
            if key not in self._cache:
                try:
                    mono = read_mono(path)
                    self._cache[key] = mono if len(mono) else None   # an empty file cannot be played
                except (OSError, ValueError, EOFError, wave.Error):
                    self._cache[key] = None   # not read again at every step
            if self._cache[key] is None:
                custom_failed = custom_failed or name == info.get("custom")
                continue
            return self._cache[key], custom_failed
        return None, custom_failed

    def preload(self, infos: list[dict]) -> None:
        """Every earcon read before the first step, so none waits for the disk (NFR-1)."""
        for info in infos:
            self._mono(info)

    def play_earcon(self, info: dict) -> tuple[bool, bool]:
        """An earcon, not placed in space: the same sound in both ears at the earcon volume, as the
        web version plays it (P2-T16h, SON-7). It goes through the same mixer as every other sound,
        so it never waits for the window, and a new one never cuts or stirs up an older one.
        info is the core's earcon_file(). Returns (played, own file failed) (SON-8)."""
        mono, custom_failed = self._mono(info)
        if mono is None or self.stream is None:
            return False, custom_failed
        both = mono * np.float32(info.get("gain", 1.0))
        self.mixer.add(np.stack([both, both], axis=1))
        return True, custom_failed

    def beat(self, placed: dict, interval_s: float) -> tuple[bool, bool]:
        """The beacon: placed repeated every interval_s, timed by the mixer on the sound card's own
        clock (P2-T16h, SON-10). Called again with a new place or interval, the beat keeps its time
        and the next one is heard the new way. Returns (played, own file failed)."""
        samples, custom_failed = self.render(placed)
        if samples is None or self.stream is None:
            return False, custom_failed
        self.mixer.set_beat(samples, round(interval_s * spatial.RATE))
        return True, custom_failed

    def beat_once(self, placed: dict) -> tuple[bool, bool]:
        """placed played whole in place of the beacon's next beat (P6-T49). Returns (played, own file failed)."""
        samples, custom_failed = self.render(placed)
        if samples is None or self.stream is None:
            return False, custom_failed
        self.mixer.beat_once(samples)
        return True, custom_failed

    def stop_beat(self) -> None:
        self.mixer.stop_beat()

    def hum(self, placed: dict) -> tuple[bool, bool]:
        """The driving hum (P5-T6f, NAV-14): placed looped by the mixer, at its pitch as the playback rate and its
        loudness, until stop_hum(). Called again with a new pitch, the loop sounding changes at once. Returns
        (played, own file failed)."""
        mono, custom_failed = self._mono(placed["file"])
        if mono is None or self.stream is None:
            return False, custom_failed
        if placed["mode"] == "hrtf" and not spatial.hrtf_available():
            self.hrtf_missing = True
        key = (id(mono), placed["mode"], placed["pan"], placed["relative_deg"], placed["cutoff_hz"])
        if key not in self._loops:
            # Placed three times over, and the middle kept, so the filters have settled and the end still runs into
            # the start. At its own pitch and full loudness: the mixer gives it both.
            n = len(mono)
            three = spatial.placed(np.tile(mono, 3), dict(placed, pitch=1.0, gain=1.0))
            self._loops = {key: np.ascontiguousarray(three[n:2 * n])}
        self.mixer.set_loop(self._loops[key], placed["pitch"], placed["gain"])
        return True, custom_failed

    def tones(self, tones: dict) -> tuple[bool, bool]:
        """The sounds that never stop (P6-T39, AD-10): the core's tones, each looped, gliding to its new place over
        glide_s; none stops them. Returns (played, own file failed)."""
        if self.stream is None:
            return False, False
        made, failed = {}, False
        for placed in tones["placed"]:
            mono, custom_failed = self._mono(placed["file"])
            failed |= custom_failed
            if placed["mode"] == "hrtf" and not spatial.hrtf_available():
                self.hrtf_missing = True
            if mono is not None:
                made[placed["sound"]] = (mono, placed["pitch"], spatial.tone_response(placed, TONE_TAPS))
        self.mixer.set_tones(made, round(tones["glide_s"] * spatial.RATE))
        return bool(made), failed

    def stop_hum(self, stop: dict | None = None) -> None:
        """The hum ends: at once, or as the core's stop says, falling to its pitch over its seconds (P5-T13z)."""
        if stop:
            self.mixer.stop_loop(stop["seconds"], stop["pitch"])
        else:
            self.mixer.stop_loop()

    def steer(self, turn: dict) -> None:
        """A turn in network mode (P5-T2i): the beat moved through turn's placements, each at its time. They are
        made on a thread of their own, about 2 ms each, so the window answers the next key at once; a new beat,
        as the next response gives, finishes the turn."""
        if self.stream is None:
            return
        number = self.mixer.start_turn()
        frames = turn["frames"]

        def make() -> None:
            for i, frame in enumerate(frames):
                samples, _failed = self.render(frame["placed"])
                if samples is None or not self.mixer.steer(number, round(frame["at_s"] * spatial.RATE), samples,
                                                           last=i == len(frames) - 1):
                    return

        threading.Thread(target=make, name="turn", daemon=True).start()

    def render(self, placed: dict) -> tuple[np.ndarray | None, bool]:
        """The stereo samples for a placed sound, and whether the user's own file failed."""
        mono, custom_failed = self._mono(placed["file"])
        if mono is None:
            return None, custom_failed
        if placed["mode"] == "hrtf" and not spatial.hrtf_available():
            self.hrtf_missing = True
        return spatial.placed(mono, placed), custom_failed

    def play(self, placed: dict, tag: str | None = None) -> tuple[bool, bool]:
        """Play a placed sound at once, alongside anything already playing. With a tag, it
        replaces a sound with the same tag still playing. Returns (played, own file failed), as
        the earcon player does."""
        samples, custom_failed = self.render(placed)
        if samples is None or self.stream is None:
            return False, custom_failed
        self.mixer.add(samples, tag)
        return True, custom_failed

    def playing(self, tag: str) -> bool:
        """Whether a sound with this tag is still playing or waiting to start, as look around's item sound."""
        return self.stream is not None and self.mixer.playing(tag)

    def sweep(self, notes: list[dict]) -> tuple[bool, bool]:
        """Shape mode's scan (P6-T27, AD-10): every note of the core's sweep, each placed as the core says and
        started at its at_s, mixed into one sound that replaces a sweep still playing. No notes stops it."""
        if not notes:
            self.mixer.stop("sweep", fade=True)
            return False, False
        if self.stream is None:
            return False, False
        rendered, failed = [], False
        for placed in notes:
            samples, custom_failed = self.render(placed)
            failed |= custom_failed
            if samples is not None:
                rendered.append((round(placed["at_s"] * spatial.RATE), samples))
        if not rendered:
            return False, failed
        out = np.zeros((max(start + len(s) for start, s in rendered), 2), dtype=np.float32)
        for start, s in rendered:
            out[start:start + len(s)] += s
        self.mixer.add(out, "sweep", fade=True)
        return True, failed

    def stop(self, tag: str) -> None:
        self.mixer.stop(tag)

    @property
    def last_end(self) -> int:
        """The mixer frame the last sound played ends at: a label that waits for it starts there."""
        return self.mixer.last_end


class RecordingSpatial:
    """Stand-in for tests: records the placed sounds that would have played."""

    def __init__(self):
        self.played: list[dict] = []
        self.earcons: list[dict] = []
        self.beat_now: tuple[dict, float] | None = None   # the beacon's placed sound and interval
        self.beats_set: list[tuple[dict, float]] = []
        self.beats_once: list[dict] = []   # each sound given in place of a beat (P6-T49)
        self.turns: list[dict] = []        # each turn handed over (P5-T2i)
        self.hum_now: dict | None = None   # the driving hum looping now (P5-T6f)
        self.hums: list[dict | None] = []  # each hum handed over, None for each stop
        self.hum_stops: list[dict | None] = []   # how each stop was asked for: None at once, or the glide (P5-T13z)
        self.missing = False
        self.hrtf_missing = False
        self.last_end = 0
        self.sounding: set[str] = set()   # tags the tests say are still playing
        self.tags: list[str | None] = []    # each sound's tag, in order

    def play(self, placed: dict, tag: str | None = None) -> tuple[bool, bool]:
        self.played.append(placed)
        self.tags.append(tag)
        return True, False

    def playing(self, tag: str) -> bool:
        return tag in self.sounding

    sweeps: list | None = None

    def sweep(self, notes: list[dict]) -> tuple[bool, bool]:
        if self.sweeps is None:
            self.sweeps = []
        self.sweeps.append(notes)
        return bool(notes), False

    def stop(self, tag: str) -> None:
        self.sounding.discard(tag)

    def preload(self, infos: list[dict]) -> None:
        pass

    def play_earcon(self, info: dict) -> tuple[bool, bool]:
        self.earcons.append(info)
        return True, False

    def beat(self, placed: dict, interval_s: float) -> tuple[bool, bool]:
        self.beat_now = (placed, interval_s)
        self.beats_set.append(self.beat_now)
        return True, False

    def beat_once(self, placed: dict) -> tuple[bool, bool]:
        self.beats_once.append(placed)
        return True, False

    def stop_beat(self) -> None:
        self.beat_now = None

    def hum(self, placed: dict) -> tuple[bool, bool]:
        self.hum_now = placed
        self.hums.append(placed)
        return True, False

    def stop_hum(self, stop: dict | None = None) -> None:
        self.hum_now = None
        self.hums.append(None)
        self.hum_stops.append(stop)

    tones_set: list | None = None   # each set of tones handed over (P6-T39)

    def tones(self, tones: dict) -> tuple[bool, bool]:
        if self.tones_set is None:
            self.tones_set = []
        self.tones_set.append(tones)
        return bool(tones["placed"]), False

    def steer(self, turn: dict) -> None:
        self.turns.append(turn)

    def close(self) -> None:
        pass
