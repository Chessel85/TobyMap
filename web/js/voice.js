// The spatial voice in the browser (P2-T7b; SON-3, ANN-3, AD-10). The voice itself runs in
// voice_worker.js; this asks it for labels and plays them with the core's numbers, through
// the same chain as the other placed sounds (sounds.connectPlaced), so a label is heard from
// the same place as the item's sound, with the lower pitch behind.
//
// * The voice starts loading as soon as the page is up, in its own worker.
// * One label is made at a time. A label asked for while another is being made waits, and
//   only the newest waiting one is made; a newer label stops one already playing (ANN-3).
// * A label with queue_s stops nothing: it waits until every label before it has ended, and that many seconds
//   more (P6-T44).
// * A label that waits for the item's sound starts on the sound card's clock when it ends.
// * Above what Piper can speak, the core's time stretching makes it faster at the same pitch,
//   and behind you lower without slowing it, in the core's worker (P2-T16g, mapcore/sound/stretch.py).
import * as sounds from "./sounds.js";

let worker = null;
let state = "loading";
let making = null;       // the label being made: {gen, voice, after, asked}
let waiting = null;      // the newest label asked for while one was being made
let queued = [];         // labels with queue_s still to be made, in order
let lastEnd = 0;         // when the last label ends, on the sound card's clock
const playing = new Set();   // the labels playing, or set to start
let gen = 0;
let speaking = false;    // the newest label is being made, or is waiting to start or playing (look around waits for it)
let stretcher = null;   // (samples, rate, factor, pitch) => a promise of the samples reshaped by the core
export const info = { threads: null, isolated: null, load_ms: null };
// Each label made, for the browser tests: its words, its numbers and the time from asking to sound.
export const labels = [];

export function start() {
  const threads = new URLSearchParams(location.search).get("threads") === "1" ? 1 : 4;
  try {
    worker = new Worker(new URL("../voice_worker.js", import.meta.url), { type: "module" });
  } catch (e) {
    state = "failed";
    return;
  }
  worker.onmessage = (e) => {
    const m = e.data;
    if (m.type === "loaded") {
      state = m.state;
      Object.assign(info, { threads: m.threads ?? null, isolated: m.isolated ?? null, load_ms: m.load_ms ?? null });
    } else if (m.type === "audio" || m.type === "error") {
      finished(m);
    }
  };
  worker.onerror = () => { if (state === "loading") state = "failed"; };
  worker.postMessage({ type: "load", threads });
}

export function setStretcher(fn) {
  stretcher = fn;
}

export function getState() {
  return state;
}

// v is the core's Response.voice; after is a promise of the time the item's sound ends, or
// null. Gives the voice's state at once: unless it is "ready", nothing is said.
export function say(v, after) {
  if (state !== "ready") return state;
  speaking = true;
  if (v.queue_s != null) {
    const job = { gen, voice: v, after, asked: performance.now() };
    if (making) queued.push(job);
    else ask(job);
    return state;
  }
  stop();
  gen += 1;
  queued = [];
  const job = { gen, voice: v, after, asked: performance.now() };
  if (making) waiting = job;
  else ask(job);
  return state;
}

export const counts = { halts: 0 };

// A key press stops the voice, and whatever is still being made (P2-T17n, SON-3).
export function halt() {
  counts.halts += 1;
  stop();
  gen += 1;
  waiting = null;
  queued = [];
  speaking = false;
}

// Whether the newest label is still to be heard: being made, waiting for its item's sound, or playing (P3-T11a).
export function busy() {
  return speaking;
}

export function stop() {
  for (const source of playing) {
    try { source.stop(); } catch (e) { /* already ended */ }
  }
  playing.clear();
  lastEnd = 0;
}

function ask(job) {
  making = job;
  worker.postMessage({ type: "speak", id: job.gen, text: job.voice.text, rate: job.voice.rate });
}

async function finished(m) {
  const job = making;
  making = null;
  if (waiting) {
    const next = waiting;
    waiting = null;
    ask(next);
  } else if (queued.length) {
    ask(queued.shift());
  }
  if (!job || job.gen !== gen) return;   // a newer label was asked for
  if (m.type === "error") { speaking = false; return; }
  let samples = m.samples;
  const factor = job.voice.stretch || 1;
  const pitch = job.voice.pitch || 1;
  if ((factor > 1 || pitch < 1) && stretcher) {
    try { samples = (await stretcher(samples, m.rate, factor, pitch)) || samples; } catch (e) { /* said as made */ }
    if (job.gen !== gen) return;
  }
  const made = performance.now() - job.asked;   // the label made, before any wait for the item's sound
  const ctx = sounds.audio();
  if (!ctx || !samples.length) { speaking = false; return; }
  const buffer = ctx.createBuffer(1, samples.length, m.rate);
  buffer.copyToChannel(samples, 0);
  const at = job.after ? await job.after : 0;
  if (job.gen !== gen) return;
  const source = sounds.connectPlaced(buffer, job.voice.placed);
  const turn = job.voice.queue_s != null && lastEnd ? lastEnd + job.voice.queue_s : 0;
  const starts = Math.max(ctx.currentTime, at, turn);
  source.start(starts);
  lastEnd = starts + samples.length / m.rate;
  playing.add(source);
  source.onended = () => {
    playing.delete(source);
    if (job.gen === gen && !playing.size && !making && !queued.length) speaking = false;
  };
  labels.push({ starts, ends: lastEnd, text: job.voice.text, relative_deg: job.voice.placed.relative_deg, pitch,
                ms: Math.round(performance.now() - job.asked), made_ms: Math.round(made), threads: info.threads,
                stretch: factor, seconds: samples.length / m.rate, piper_seconds: m.samples.length / m.rate });
}
