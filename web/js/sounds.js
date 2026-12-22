// The sound player (P1-T10/T11, P2-T8; SON-7, SON-8): the earcons through Web Audio.
// Each is a short WAV, fetched and decoded once, and played at the same time
// as speech, at the earcon volume. The page's mute and each earcon's switch are
// the core's: an earcon that is off never arrives here. Your own file, kept in the
// browser (js/own_sounds.js), plays instead of the default; if it cannot be
// played, the default does and onOwnFailed is called, so you are told.
import * as own from "./own_sounds.js";

let context = null;
const buffers = new Map();

export function audio() {
  if (!context) {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    if (!Ctx) return null;
    context = new Ctx();
  }
  return context;
}

// Every sound goes out through one limiter (P5-T13v): where the click, the crossing sounds, the hum and the
// beacon together would go past full loudness, the mix is turned down smoothly, not cut off flat, which
// crackles. As the desktop's mixer does with its own limiter.
let limiter = null;
export function output() {
  const ctx = audio();
  if (!limiter) {
    limiter = new DynamicsCompressorNode(ctx, { threshold: -1, knee: 0, ratio: 20, attack: 0.001, release: 0.07 });
    limiter.connect(ctx.destination);
  }
  return limiter;
}

// The limiter's settings, once a sound has made it, for the browser tests.
export function limiterInfo() {
  return limiter && { threshold: limiter.threshold.value, ratio: limiter.ratio.value };
}

// Called on a key press, because browsers only start audio after a user action.
export function unlock() {
  const ctx = audio();
  if (ctx && ctx.state === "suspended") ctx.resume();
}

async function load(file) {
  if (buffers.has(file)) return buffers.get(file);
  const promise = (async () => {
    const ctx = audio();
    const response = await fetch(new URL(`../sounds/${file}`, import.meta.url));
    if (!ctx || !response.ok) throw new Error(`No sound ${file}`);
    return ctx.decodeAudioData(await response.arrayBuffer());
  })();
  buffers.set(file, promise);
  promise.catch(() => buffers.delete(file));
  return promise;
}

// The decoded sound of your own file for an earcon, kept by its name, so a new file is read again.
function loadOwn(info) {
  const key = `own:${info.event}:${info.custom}`;
  if (buffers.has(key)) return buffers.get(key);
  const promise = (async () => {
    const kept = await own.get(info.event);
    if (!kept || kept.name !== info.custom) throw new Error(`No own sound for ${info.event}`);
    return audio().decodeAudioData(kept.bytes.slice(0));   // decoding takes the bytes; keep ours
  })();
  buffers.set(key, promise);
  return promise;   // a failure is kept, so it is tried and told only once
}

// Called with the core's earcon_file() when your own file could not be played.
export let onOwnFailed = () => {};
export function setOwnFailed(callback) { onOwnFailed = callback; }

// Which file each earcon was played from, your own or the default, for the browser tests.
export const heard = [];

// The sound for an earcon: your own if it plays, else the default.
async function bufferFor(info, record = false) {
  if (info.custom) {
    try {
      const buffer = await loadOwn(info);
      if (record) heard.push({ event: info.event, own: true });
      return buffer;
    } catch (e) {
      onOwnFailed(info);
    }
  }
  const buffer = await load(info.default);
  if (record) heard.push({ event: info.event, own: false });
  return buffer;
}

// Forget the decoded sounds of your own files, after they are changed in Settings.
export function forgetOwn() {
  for (const key of [...buffers.keys()]) if (key.startsWith("own:")) buffers.delete(key);
}

// infos are the core's earcon_file() for every earcon.
export function preload(infos) {
  for (const info of infos) bufferFor(info).catch(() => {});
}

// info is the core's earcon_file(): the file and the earcon volume as gain.
export const played = [];
// The clicks of a held key: when each was due and when it was set to sound, on
// the page's clock (performance.now), for the held key test (P2-T14).
export const clicks = [];

// at, if given, is when to play on the page's clock. The sound card's own clock
// then starts it at exactly that moment, however busy the page is (DP140).
// Gives a handle for cancel(), so a click set early can be taken back; its done is
// settled once the sound is set going.
export function play(info, at) {
  played.push(info.event);
  const click = at === undefined ? null : { due: at, at: Math.max(at, performance.now()), cancelled: false };
  if (click) clicks.push(click);
  const handle = { click, source: null, startAt: 0, done: null };
  handle.done = (async () => {
    try {
      const buffer = await bufferFor(info, true);
      if (click && click.cancelled) return;   // let go while the sound was still loading
      const ctx = audio();
      const source = ctx.createBufferSource();
      source.buffer = buffer;
      const gain = ctx.createGain();
      gain.gain.value = info.gain === undefined ? 1 : info.gain;
      source.connect(gain).connect(output());
      handle.startAt = at === undefined ? 0 : audioTime(ctx, at);
      handle.source = source;
      source.start(handle.startAt);
    } catch (e) {
      // No sound file or no audio: nothing to do, the earcon is only a help.
    }
  })();
  return handle;
}

// Takes back a click set to sound later, if the sound card has not started on it, and
// says whether it did (Phase 2 web checklist 2.10). The sound card works some way ahead
// of what is heard, about 35 ms in Firefox and 55 in Chromium; a click it has started on
// is heard anyway, so it is left to finish, never cut off.
export function cancel(handle) {
  if (!handle || !handle.click) return true;
  if (handle.source) {
    if (audio().currentTime >= handle.startAt) return false;   // the sound card has it
    try { handle.source.stop(); } catch (e) { /* already ended */ }
  }
  handle.click.cancelled = true;
  return true;
}

// A time on the page's clock as a time on the sound card's clock.
function audioTime(ctx, at) {
  const stamp = ctx.getOutputTimestamp ? ctx.getOutputTimestamp() : null;
  if (stamp && stamp.performanceTime) return Math.max(0, stamp.contextTime + (at - stamp.performanceTime) / 1000);
  return Math.max(0, ctx.currentTime + (at - performance.now()) / 1000);
}

// Sounds placed in space by the core's sound scene (P2-T6c; AD-10, SON-1). The core says
// how each is heard: pan, pitch, loudness and muffling. This only carries the numbers
// out, as the desktop's player does, so both place a sound the same way.
// placed is the list of what was made, for the browser tests.
export const placed = [];

// Plays a placed sound and gives the time on the sound card's clock when it ends, so a label
// that waits for it can start then; 0 if it did not play. scan marks look around's item sound
// (P3-T11a), which stopScan() stops, even while it is still loading.
let scanSource = null;
let scanGen = 0;
export async function playPlaced(p, scan = false) {
  const gen = scan ? ++scanGen : 0;
  try {
    const buffer = await bufferFor(p.file);
    if (scan && gen !== scanGen) return 0;   // stopped while loading
    const source = connectPlaced(buffer, p);
    source.start();
    if (scan) scanSource = source;
    return audio().currentTime + buffer.duration / p.pitch;
  } catch (e) {
    // No sound file or no audio: nothing to do; the sound is only a help.
    return 0;
  }
}

// Shape mode's scan (P6-T27, AD-10): every note of the core's sweep, placed as the core says and started at its
// at_s on the sound card's clock, in place of a sweep still playing. No notes stops it. sweeps is for the tests.
let sweepSources = [];
let sweepGen = 0;
export const sweeps = [];
export async function playSweep(notes) {
  const gen = ++sweepGen;
  for (const source of sweepSources) fadeOut({ source });   // cut off part way, each would click (P6-T46)
  sweepSources = [];
  sweeps.push(notes.length);
  if (!notes.length) return;
  try {
    const buffers = await Promise.all(notes.map((p) => bufferFor(p.file)));
    if (gen !== sweepGen) return;   // another sweep, or a stop, while loading
    // Many notes are set a little ahead, so the first is not late; one alone, as when roaming, goes at once, or a
    // held key's next would replace it before it started (P6-T46).
    const t0 = audio().currentTime + (notes.length > 1 ? 0.05 : 0.005);
    notes.forEach((p, i) => {
      const source = connectPlaced(buffers[i], p);
      source.start(t0 + p.at_s);
      sweepSources.push(source);
    });
  } catch (e) {
    // No sound file or no audio: nothing to do; the scan is only a help.
  }
}

export function stopScan() {
  scanGen += 1;
  if (scanSource) { try { scanSource.stop(); } catch (e) { /* already ended */ } }
  scanSource = null;
}

// The orientation beacon (P2-T9, SON-10): a placed sound that stops its last one still
// playing, so a long sound of your own never piles up. Gives how long it lasts, in ms (P6-T49).
let beaconSource = null;
export async function playBeacon(p) {
  try {
    const buffer = await bufferFor(p.file);
    if (beaconSource) { try { beaconSource.stop(); } catch (e) { /* already ended */ } }
    const now = turnNow();   // during a turn, from where it has reached, and on round with it (P5-T2i)
    beaconSource = connectPlaced(buffer, now ? now.placed : p);
    if (now) steer(beaconSource, now.rest);
    beaconSource.start();
    return 1000 * buffer.duration / p.pitch;
  } catch (e) {
    return 0;   // No sound file or no audio: nothing to do; the beacon is only a help.
  }
}

// The driving hum (P5-T6f, NAV-14): the core's placed hum looped, its pitch as the playback rate. Called again
// while it plays, the loop sounding goes to the new pitch and loudness at once; it fades in at its start and
// out at its stop, over 20 ms, so neither clicks. humState is for the browser tests.
const HUM_FADE_S = 0.02;
let hum = null;   // { source, gain, file }
export const humState = { playing: false, pitch: null, gain: null, starts: 0, stops: [] };

export async function playHum(p) {
  humState.playing = true;
  humState.pitch = p.pitch;
  humState.gain = p.gain;
  try {
    const buffer = await bufferFor(p.file);
    if (!humState.playing) return;   // stopped while it was loading
    const ctx = audio();
    const now = ctx.currentTime;
    if (hum && hum.file === p.file.custom + "|" + p.file.default) {
      hum.source.playbackRate.setTargetAtTime(p.pitch, now, 0.005);
      hum.source.nodes.gain.gain.setTargetAtTime(p.gain, now, 0.005);
      return;
    }
    if (hum) fadeOut(hum);
    const source = connectPlaced(buffer, p);
    source.loop = true;
    const level = source.nodes.gain.gain;
    level.setValueAtTime(0, now);
    level.linearRampToValueAtTime(p.gain, now + HUM_FADE_S);
    source.start(now);
    hum = { source, file: p.file.custom + "|" + p.file.default };
    humState.starts += 1;
  } catch (e) {
    // No sound file or no audio: nothing to do; the hum is only a help.
  }
}

// stop, if given, is the core's way of stopping at the end of a drive (P5-T13z): the hum falls to stop.pitch as it
// fades out over stop.seconds, like an electric car slowing. Without it, the 20 ms fade.
export function stopHum(stop) {
  humState.playing = false;
  humState.stops.push(stop || null);
  if (hum) fadeOut(hum, stop);
  hum = null;
}

function fadeOut(h, stop) {
  try {
    const now = audio().currentTime;
    const seconds = stop ? stop.seconds : HUM_FADE_S;
    const level = h.source.nodes.gain.gain;
    level.cancelScheduledValues(now);
    level.setValueAtTime(level.value, now);
    level.linearRampToValueAtTime(0, now + seconds);
    if (stop) {
      const rate = h.source.playbackRate;
      rate.cancelScheduledValues(now);
      rate.setValueAtTime(rate.value, now);
      rate.linearRampToValueAtTime(stop.pitch, now + seconds);
    }
    h.source.stop(now + seconds + 0.01);
  } catch (e) { /* already ended */ }
}

// The sounds that never stop (P6-T39, AD-10): the core's tones, each looped and known by its name, gliding from how it
// is heard now to its new numbers over glide_s. A new one fades in, and one left out fades out. toneState is for the
// browser tests.
const tones = new Map();   // name => source
let tonesWanted = new Map();
export const toneState = { playing: [], pitch: {}, starts: 0 };

export function playTones(t) {
  tonesWanted = new Map(t.placed.map((p) => [p.sound, p]));
  toneState.playing = [...tonesWanted.keys()];
  for (const p of t.placed) toneState.pitch[p.sound] = p.pitch;
  for (const [name, source] of tones) {
    if (tonesWanted.has(name)) { glide(source, tonesWanted.get(name), t.glide_s); continue; }
    tones.delete(name);
    fadeOut({ source }, { seconds: t.glide_s, pitch: source.playbackRate.value });
  }
  for (const p of t.placed) if (!tones.has(p.sound)) startTone(p, t.glide_s);
}

async function startTone(first, seconds) {
  try {
    const buffer = await bufferFor(first.file);
    const p = tonesWanted.get(first.sound);   // as it is by now, once loaded
    if (!p || tones.has(first.sound)) return;
    const source = connectPlaced(buffer, p);
    source.loop = true;
    source.nodes.gain.gain.value = 0;
    tones.set(p.sound, source);
    source.start();
    glide(source, p, seconds);
    toneState.starts += 1;
  } catch (e) {
    // No sound file or no audio: nothing to do; the tone is only a help.
  }
}

function glide(source, p, seconds) {
  const now = audio().currentTime;
  for (const [param, value] of numbersOf(source, p)) {
    const from = param.value;
    param.cancelScheduledValues(now);
    param.setValueAtTime(from, now);
    param.linearRampToValueAtTime(value, now + seconds);
  }
}

// A turn in network mode (P5-T2i; NAV-5, architecture 7.7): the core's beacon placed every 25 ms from
// the way you faced to the way you face now, each with its time from the start. The beacon sounding,
// and one that starts during the turn, move through them on the sound card's own clock, each number
// ramped to the next. The response after it finishes the turn at once: endTurn().
let turn = null;   // { start: the sound card's time, frames }
export const turns = [];   // each turn, for the browser tests

export function startTurn(t) {
  const ctx = audio();
  if (!ctx || !t || !t.frames.length) return;
  turn = { start: ctx.currentTime, frames: t.frames };
  turns.push({ seconds: t.seconds, frames: t.frames.length });
  if (beaconSource) steer(beaconSource, t.frames.slice(1));
}

// The turn's place now and the places still to come, or null when no turn is going.
function turnNow() {
  if (!turn) return null;
  const elapsed = audio().currentTime - turn.start;
  const i = turn.frames.findIndex((f) => f.at_s > elapsed);
  if (i < 0) { turn = null; return null; }
  return { placed: turn.frames[Math.max(0, i - 1)].placed, rest: turn.frames.slice(i) };
}

// The beacon sounding put at the turn's end at once, for a key pressed during the turn.
export function endTurn() {
  if (!turn) return;
  const last = turn.frames[turn.frames.length - 1];
  turn = null;
  if (beaconSource) steer(beaconSource, [], last.placed);
}

// A placed source's moving parts, each with the core's number for it.
function numbersOf(source, p) {
  const nodes = source.nodes;
  const list = [[source.playbackRate, p.pitch], [nodes.filter.frequency, Math.min(p.cutoff_hz, audio().sampleRate / 2)],
    [nodes.gain.gain, p.gain]];
  if (p.mode === "hrtf") {
    const r = (p.relative_deg * Math.PI) / 180;
    list.push([nodes.panner.positionX, Math.sin(r)], [nodes.panner.positionZ, -Math.cos(r)]);
  } else {
    list.push([nodes.panner.pan, p.pan]);
  }
  return list;
}

// Each of the source's numbers ramped through the frames still to come; at, if given, set at once.
function steer(source, frames, at) {
  const ctx = audio();
  const nodes = source.nodes;
  if (!nodes) return;
  const now = ctx.currentTime;
  const params = (p) => numbersOf(source, p);
  try {
    for (const [param, value] of params(at || (frames[0] && frames[0].placed) || {})) {
      param.cancelScheduledValues(now);
      param.setValueAtTime(at ? value : param.value, now);
    }
    if (at) return;
    for (const f of frames) {
      const when = turn ? turn.start + f.at_s : now;
      for (const [param, value] of params(f.placed)) param.linearRampToValueAtTime(value, Math.max(now, when));
    }
  } catch (e) {
    // A number out of range, or nodes already gone: the beacon is only a help.
  }
}

// A buffer through the core's numbers: pitch, muffling, loudness, then the pan or the browser's
// HRTF. Gives the source, not started. The spatial voice uses it too (js/voice.js).
export function connectPlaced(buffer, p) {
  const ctx = audio();
  const source = ctx.createBufferSource();
  source.buffer = buffer;
  source.playbackRate.value = p.pitch;                  // lower behind you, in both modes
  const filter = ctx.createBiquadFilter();               // the muffling
  filter.type = "lowpass";
  filter.frequency.value = Math.min(p.cutoff_hz, ctx.sampleRate / 2);
  filter.Q.value = -3.0103;                              // in decibels: no peak at the cut-off
  const gain = ctx.createGain();
  gain.gain.value = p.gain;
  let panner;
  if (p.mode === "hrtf") {
    // Web Audio's own HRTF. The listener faces -z with +x to the right; the distance
    // is the core's loudness, so the panner itself changes nothing with distance.
    const r = (p.relative_deg * Math.PI) / 180;
    panner = new PannerNode(ctx, { panningModel: "HRTF", distanceModel: "linear", rolloffFactor: 0,
      positionX: Math.sin(r), positionY: 0, positionZ: -Math.cos(r) });
  } else {
    panner = new StereoPannerNode(ctx, { pan: p.pan });  // equal-power, as the desktop's
  }
  source.connect(filter).connect(gain).connect(panner).connect(output());
  source.nodes = { filter, gain, panner };   // a turn moves them (P5-T2i)
  placed.push({ sound: p.sound, mode: p.mode, pitch: source.playbackRate.value, cutoff_hz: filter.frequency.value,
    gain: gain.gain.value, pan: p.mode === "hrtf" ? null : panner.pan.value,
    x: p.mode === "hrtf" ? panner.positionX.value : null, z: p.mode === "hrtf" ? panner.positionZ.value : null });
  return source;
}
