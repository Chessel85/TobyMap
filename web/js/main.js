// The web shell (architecture 5.6): the regions around the core in the
// worker. It only translates keys and clicks into commands, and the core's
// responses into speech, sound, painting and focus. Every key comes from the
// command registry, and every word from the core.
import { speak, log } from "./announcer.js";
import { keyName, systemName } from "./keys.js";
import { languageOf, learn, markWhole } from "./langs.js";
import { MenuBar } from "./menu.js";
import * as ownSounds from "./own_sounds.js";
import { paintScene } from "./painter.js";
import * as scan from "./scan.js";
import * as sounds from "./sounds.js";
import { Tree } from "./tree.js";
import * as voice from "./voice.js";
import { WorkerClient } from "./worker_client.js";

const $ = (id) => document.getElementById(id);
const mapEl = $("map"), mapArea = $("map-area"), canvas = $("canvas"), treeEl = $("tree"), details = $("details");
const dialog = $("dialog"), dialogTitle = $("dialog-title"), dialogText = $("dialog-text"), dialogClose = $("dialog-close");
const settingsDialog = $("settings"), keyDialog = $("keydialog"), inputDialog = $("inputdialog"), layersDialog = $("layersdialog"), viewsDialog = $("viewsdialog"), referenceDialog = $("referencedialog"), bookmarkDialog = $("bookmarkdialog"), bookmarkManagerDialog = $("bookmarkmanagerdialog"), bookmarkListDialog = $("bookmarklistdialog"), packManagerDialog = $("packmanagerdialog"), searchDialog = $("searchdialog"), treeDialog = $("treedialog"), queryDialog = $("querydialog"), reportDialog = $("reportdialog"), messageBox = $("messagebox");
const REGIONS = ["map", "panel", "details"];  // Tab never reaches the menu bar (DP93)
const STORAGE_KEY = "tobymap";
// The bookmarks file (P4-T8a, USR-5, DP219): all the bookmark lists, as the core's GeoJSON text, in the
// browser's private storage under a key of its own, so Reset all settings and the settings' own Export and
// Open leave it alone (DP209). localStorage puts a value in place whole or not at all, so a crash never
// loses it. A damaged file is kept under BOOKMARKS_KEY + "-damaged" (or -damaged-2 and so on).
const BOOKMARKS_KEY = "tobymap-bookmarks";

const client = new WorkerClient(new URL("../worker.js", import.meta.url));
let registry = null, words = null, menubar = null, tree = null;
let lastScene = null, returnFocus = null, describing = false, heldKey = null, lastSave = null;
let toggles = {};   // the ticks of the menu items, from the core
let sideHiddenByShape = false;   // the panel and Details hidden by shape mode's H (P6-T34)
let shapeView = null;   // shape mode (P6-T26): null outside it, else {panel, close, name, keys}, from the core

// window.tobymap is for the browser tests and diagnostics only.
window.tobymap = { announcements: log, earcons: sounds.played, heard: sounds.heard, clicks: sounds.clicks, ready: false, error: null,
  paints: 0, timings: [], drawings: [], placed: sounds.placed, turns: sounds.turns, hum: sounds.humState, tones: sounds.toneState, limiter: sounds.limiterInfo, labels: voice.labels, voiceInfo: voice.info, voiceHalts: voice.counts, voiceState: voice.getState,
  scanStarted: scan.started, scanPlaying: scan.playing, sweeps: sounds.sweeps,
  // A search in the core, with its time in Pyodide (P3-T8b): for the tests and timing until the dialog comes (P3-T8c).
  search: (text, scope) => client.send({ type: "search", text, scope }),
  // Installing a pack from a catalogue entry (P4-T6c): for the browser tests until the pack manager (P4-T6d) uses it.
  // Resolves once the pack is open, or refused; the download goes on, its progress said as notices.
  install: (entry) => installEntry(entry, false),
  // The language the page marks a name with, or null (P3-T12b), for the browser tests.
  languageOf };
const told = new Set();   // voice problems and own sound files that failed, each said once

// Your own sound file could not be played, so the default was: said once for each file (SON-8).
sounds.setOwnFailed((info) => {
  const key = `own ${info.event} ${info.custom}`;
  if (told.has(key)) return;
  told.add(key);
  const { width, height } = mapSize();
  client.send({ type: "earcon_failed", event: info.event, width, height }).then((b) => handle(b)).catch(showError);
});

// Look around (P3-T11a): the core is told which item is playing, so Enter goes to it and its label
// goes to Braille and Repeat; a voice still starting, missing or failed is told at the first item.
scan.setHandlers(
  (index) => {
    const { width, height } = mapSize();
    client.send({ type: "scan_item", index, width, height }).then((b) => handle(b)).catch(showError);
  },
  (state, first) => { if (first) voiceSaid(state); });

// The spatial voice could not say a label: still starting, said each time; missing or failed, said once (P2-T7b).
function voiceSaid(state) {
  if (state === "loading" || ((state === "missing" || state === "failed") && !told.has(state))) {
    told.add(state);
    const { width, height } = mapSize();
    client.send({ type: "voice_problem", problem: state, width, height }).then((b) => handle(b)).catch(showError);
  }
}

function mapSize() {
  const r = mapArea.getBoundingClientRect();
  return { width: Math.max(1, Math.round(r.width)), height: Math.max(1, Math.round(r.height)) };
}

// The focus point goes on the core's square at the map centre after every drawing, a pixel
// to one side each time, so the browser tells a magnifier it moved (ACC-8, DP146).
let nudge = 0;
function placeFocusPoint(f) {
  if (!f) return;
  nudge = 1 - nudge;
  mapEl.style.left = `${f.x + nudge}px`;
  mapEl.style.top = `${f.y}px`;
  mapEl.style.width = `${f.width}px`;
  mapEl.style.height = `${f.height}px`;
}

function paint(scene) {
  lastScene = scene;
  placeFocusPoint(scene.focus);
  const ms = paintScene(canvas, scene);
  window.tobymap.paints += 1;
  window.tobymap.bookmarkMarks = scene.bookmarks || [];   // for the browser tests (P4-T8f)
  window.tobymap.networkMarks = scene.network || null;   // and (P5-T2p)
  client.send({ type: "painted", paintMs: ms }).catch(() => {});
}

// The orientation beacon (P2-T9, SON-10): played at once when it starts, then every interval
// from where the core last placed it, so a turn or a step moves it at the next sound. A new
// interval counts from the last sound, as on the desktop, so shape mode's pulse keeps its beat
// while a key is held (P6-T46). A response's beacon of null changes nothing; placed null stops it.
// once is a sound played whole in place of the next one, which then waits for its end, free (P6-T49).
const beacon = { placed: null, timer: null, intervalMs: 1000, last: 0, once: null, free: 0 };
function beaconArm() {
  clearTimeout(beacon.timer);
  beacon.timer = setTimeout(beaconBeat, Math.max(0, beacon.last + beacon.intervalMs, beacon.free) - performance.now());
}
function beaconBeat() {
  const now = performance.now();
  const due = Math.max(beacon.last + beacon.intervalMs, beacon.free);
  beacon.last = now - due < beacon.intervalMs / 2 ? Math.min(due, now) : now;   // a timer a little late is caught up
  const once = beacon.once;
  beacon.once = null;
  beaconArm();
  const playing = sounds.playBeacon(once || beacon.placed);
  if (once) playing.then((ms) => {
    if (beacon.timer === null) return;   // stopped meanwhile
    beacon.free = performance.now() + ms;
    beaconArm();
  });
}
function beaconUpdate(b) {
  if (!b) return;
  beacon.placed = b.placed;
  const ms = Math.round(b.interval_s * 1000);
  const changed = ms !== beacon.intervalMs;
  beacon.intervalMs = ms;
  if (b.once) beacon.once = b.once;
  if (!b.placed) {
    clearTimeout(beacon.timer);
    beacon.timer = beacon.once = null;
    beacon.free = 0;
  } else if (beacon.timer === null) {
    beaconBeat();
  } else if (changed) {
    beaconArm();
  }
}

// The drawing is made in steps, asked for only when the worker has nothing else to do, so a key's
// answer never waits for it (P3-T24a, DP202). A drawing that takes 2 seconds sends the core's words.
function drawMore() {
  const { width, height } = mapSize();
  client.idle({ type: "scene_more", width, height }).then((r) => {
    if (!r) return;   // a newer request took its place
    if (r.step_ms !== undefined) window.tobymap.drawings.push({ stepMs: r.step_ms, drawMs: r.draw_ms });   // P3-T24a
    if (r.response) handle(r);
    else {
      if (r.scene) paint(r.scene);
      if (r.controls) showControls(r.controls);
    }
    if (r.more) drawMore();
  }).catch(showError);
}

// named: a dialog's answer whose words are already the map's name, read as focus returns (P2-T17c).
function handle(result, keyAt, held = false, named = false) {
  if (!result) return;  // a movement replaced by a later one (ANN-3)
  learn(result.langs);   // the names in another language in this answer, marked as they are shown (P3-T12b)
  const r = result.response;
  if (r.stop_voice) {   // a key press stops the voice before anything is said (P2-T17n, SON-3)
    voice.halt();
    if (scan.playing()) scan.stop();   // and look around with it (P3-T11a)
  }
  // Focus moved to the Information panel or Details, as after Enter on an item, goes first: the
  // screen reader stops speaking when the focus moves, so the place said after it is heard (P2-T17k).
  // The panel and Details are brought up to date first, so the item is there.
  const focusFirst = !!r.focus && (r.focus.region === "panel" || r.focus.region === "details");
  if (focusFirst) { refreshRegions(result); applyFocus(r.focus); }
  let spoke = false;
  for (const a of r.announcements) {
    if (a.channel === "braille") { if (a.fallback) speak(a.fallback, "polite"); }  // no Braille-only route in a browser
    else if (!named) speak(a.text, a.priority);
    spoke = true;
  }
  for (const info of result.earcons || []) {
    if (!(held && info.event === "tick")) sounds.play(info);   // a held step's click was played on time already
  }
  const ends = (r.sounds || []).map((p) => sounds.playPlaced(p));   // placed in space by the core (P2-T6)
  if (r.voice) {   // a label in the spatial voice (P2-T7), after the item's sound
    const after = r.voice.after && ends.length ? Promise.all(ends).then((t) => Math.max(0, ...t)) : null;
    voiceSaid(voice.say(r.voice, after));
  }
  if (r.beacon) sounds.endTurn();   // any key finishes a turn at once (P5-T2i)
  beaconUpdate(r.beacon);
  if (r.turn) sounds.startTurn(r.turn);   // a turn in network mode: the beacon goes round with it
  if (r.hum) {   // the driving hum (P5-T6f): looped while driving, at the speed's pitch; null changes nothing
    if (r.hum.placed) sounds.playHum(r.hum.placed);
    else if (sounds.humState.playing) sounds.stopHum(r.hum.stop);   // falling in pitch at a drive's end (P5-T13z)
  }
  if (r.tones) sounds.playTones(r.tones);   // the beacons of shape mode's drive, which never stop (P6-T39)
  if (r.scan) scan.start(r.scan);   // look around (P3-T11a)
  if (r.sweep) sounds.playSweep(r.sweep);   // shape mode's scan (P6-T27); [] stops a sweep playing
  if (r.open_url) openUrl(r.open_url);
  if (r.remove_files && r.remove_files.length) client.send({ type: "remove_files", names: r.remove_files }).catch(showError);   // P4-T6d
  if (r.install) installEntry(r.install.entry, r.install.update).catch(showError);
  if (r.cancel_download) cancelDownload(r.cancel_download).catch(showError);   // Cancel download (P4-T6f)
  if (r.world_offer) setTimeout(() => offerWorld(r.world_offer), 0);
  if (r.update_check) setTimeout(() => offerUpdate(r.update_check), 0);
  if (r.welcome) setTimeout(() => {   // the offer of the Getting started guide, once the page is up (P6-T115)
    const { width, height } = mapSize();
    client.send({ type: "run", commands: [["help.welcome", {}]], width, height }).then((w) => handle(w)).catch(showError);
  }, 0);
  if (r.action === "reset") ownSounds.clear().catch(() => {});   // your own sound files go too (P2-T18h)
  if (r.bookmarks_damaged) setAsideBookmarks();   // kept, renamed, before anything is written in its place
  if (r.bookmarks !== null && r.bookmarks !== undefined) {
    try { localStorage.setItem(BOOKMARKS_KEY, r.bookmarks); } catch (e) { /* private browsing: nothing is kept */ }
  }
  if (spoke && keyAt !== undefined) {
    const now = performance.now();
    window.tobymap.timings.push(now - keyAt);
    client.send({ type: "shell_times", keyMs: now - keyAt, handedMs: 0 }).catch(() => {});
  }
  if (result.describing !== undefined) describing = result.describing;
  if (result.registry) {
    registry = result.registry;
    client.latestOnly = new Set(registry.latest_only);
    if (menubar) { menubar.build(registry.menus); menubar.setChecked(toggles); }
  }
  if (result.toggles) {
    toggles = result.toggles;
    if (menubar) menubar.setChecked(toggles);
  }
  if ("shape" in result) applyShape(result.shape);
  if (result.save && result.save !== lastSave) {
    lastSave = result.save;
    try { localStorage.setItem(STORAGE_KEY, result.save); } catch (e) { /* private browsing: nothing is kept */ }
  }
  if (result.scene) paint(result.scene);
  if (result.drawing) drawMore();
  if (result.controls) showControls(result.controls);
  if (!focusFirst) refreshRegions(result);
  if (result.regions_later) {
    regionsLater(result.settle_ms);
    if (treeEl.contains(document.activeElement) || document.activeElement === details) regionsNow();   // read there now
  }
  else if (result.panel || result.details !== undefined) regionsDone();
  if (result.map_label !== undefined) { if (named) mapLabel = result.map_label; else setMapLabel(result.map_label); }
  for (const o of r.toggle_items || []) tree.toggleItem(o);   // a double click on an item that only opens (P6-T83)
  if (r.focus && !focusFirst) applyFocus(r.focus);
  if (r.dialog) openDialog(r.dialog);
  if (r.report) reportUpdate(r.report);   // the report's list changed, as when its names arrive (P4-T17ba3)
  if (r.report_names) {   // the report's names, read when the worker is idle, as the Crossed and passed search is
    const { width, height } = mapSize();
    client.idle({ type: "report_names", width, height }).then((b) => handle(b)).catch(showError);
  }
  if (r.save_file) saveFile(r.save_file);
  if (r.background) crossedMore();
  if (result.drive_ms !== undefined) armDrive(result.drive_ms);
}

// Driving (P5-T6d, NAV-14, architecture 7.7). Every answer says when the next move of a drive is due, or -1 when
// not driving. At that time the move is asked for when the worker is free, and only one at a time, so a slow move
// never piles up behind another: the core keeps the beat, and a move made late is followed by the next half an
// interval on, as on the desktop. Its answer sets the time of the one after.
const drive = { timer: null, asked: false, on: false };
window.tobymap.drives = 0;   // the moves asked for, for the browser tests
function armDrive(ms) {
  clearTimeout(drive.timer);
  drive.timer = null;
  drive.on = ms >= 0;
  if (drive.on) drive.timer = setTimeout(driveStep, ms);
}
function driveStep() {
  drive.timer = null;
  if (drive.asked) return;   // the move asked for has not come back: its answer sets the next time
  drive.asked = true;
  window.tobymap.drives += 1;
  const { width, height } = mapSize();
  client.idle({ type: "drive_step", width, height }).then((r) => { drive.asked = false; handle(r); })
    .catch((e) => { drive.asked = false; showError(e); });
}

// The Crossed and passed search (P2-T5), a part at a time when the worker is free, until the core says it is done
// (P4-T17bf, DP233), so a key pressed during it waits for one part at most.
function crossedMore() {
  const { width, height } = mapSize();
  client.idle({ type: "crossed", width, height }).then((b) => { if (b && b.more) crossedMore(); else handle(b); })
    .catch(showError);
}

// A file for the browser to save (P4-T9d): downloaded as the core's name and type, then the core's words. Tests read
// window.tobymap.saved too, as a download needs no box here.
function saveFile(f) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([f.text], { type: f.mime }));
  a.download = f.name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  speak(f.saved, "assertive");
}

// A file the core asked for (P4-T9d): the browser's file chooser, the file read as text ("" if it cannot be), then
// the core's command run with text and file. Cancel runs nothing. `back` puts the focus on the list.
function askFile(f, apply, back) {
  const picker = document.createElement("input");
  picker.type = "file";
  picker.accept = f.accept;
  picker.hidden = true;
  picker.id = "bm-file-picker";
  document.body.append(picker);
  const done = () => picker.remove();
  picker.addEventListener("cancel", () => { done(); back(); });
  picker.addEventListener("change", async () => {
    const file = picker.files[0];
    if (!file) { done(); back(); return; }
    let text = "";
    try { text = await file.text(); } catch (e) { /* unreadable: the core says it is not a bookmark file */ }
    done();
    await bookmarkCommand(f.submit, { text, file: file.name }, apply, back);
    back();
  });
  picker.click();
}

// The address the core asked for (P3-T5b), in a new tab. Tests read window.tobymap.opened, and no tab opens.
function openUrl(url) {
  (window.tobymap.opened = window.tobymap.opened || []).push(url);
  if (!window.tobymap.noOpen) window.open(url, "_blank", "noopener");
}

// The Information panel and Details wait until the keys stop (P4-T16b, NFR-1): the worker leaves them out of a
// move's answer, and they are asked for settle_ms after the last move, when the worker is idle, or at once when the
// focus goes to them. Making them in every move's answer kept the next key waiting behind it.
const regionsWait = { timer: null, ms: 500, waiting: false };
function regionsLater(ms) {
  regionsWait.waiting = true;
  regionsWait.ms = ms || regionsWait.ms;
  clearTimeout(regionsWait.timer);
  regionsWait.timer = setTimeout(regionsSettled, regionsWait.ms);
}
function regionsSettled() {
  regionsWait.timer = null;
  if (heldKey !== null || drive.on) { regionsWait.timer = setTimeout(regionsSettled, regionsWait.ms); return; }   // still moving
  regionsNow(true);
}
function regionsDone() {
  regionsWait.waiting = false;
  clearTimeout(regionsWait.timer);
  regionsWait.timer = null;
}
function regionsNow(idle = false) {
  if (!regionsWait.waiting) return;
  regionsDone();
  const ask = idle ? client.idle({ type: "regions" }) : client.send({ type: "regions" });
  ask.then((r) => {
    if (!r) return;
    learn(r.langs);
    refreshRegions(r);
    if (r.map_label !== undefined) setMapLabel(r.map_label);
  }).catch(showError);
}
treeEl.addEventListener("focusin", () => regionsNow());
details.addEventListener("focus", () => regionsNow());

function refreshRegions(result) {
  if (result.panel) tree.fill(result.panel);
  if (result.crossed_due) crossedMore();   // Passed over opened: the search kept while it was closed (DP234)
  if (result.details !== undefined) {
    details.value = result.details;
    details.setSelectionRange(0, 0);  // so Tab or F4 always lands on the first line
    details.scrollTop = 0;
  }
}

function applyFocus(focus) {
  if (focus.region === "panel") tree.focusItem(focus.item, focus.group || "within", !!focus.heading);
  else if (focus.region === "menu") menubar.focusBar();
  else if (focus.region === "map") { menubar.closeAll(false); mapEl.focus(); }
  else if (focus.region === "details") {
    details.setSelectionRange(0, 0);  // before focus, so the first line is read on arrival
    details.scrollTop = 0;
    details.focus();
  }
}

// The map's name is the place under the centre, so the screen reader says
// just the place when Tab arrives (PO feedback on spike S5). It changes only
// while the map does not have focus, so turning never makes the screen reader
// read the name again as well as the announcement.
let mapLabel = null;
function setMapLabel(label) {
  mapLabel = label;
  if (document.activeElement !== mapEl) mapEl.setAttribute("aria-label", label);
}
mapEl.addEventListener("blur", () => { if (mapLabel) mapEl.setAttribute("aria-label", mapLabel); });

// A command chosen from a menu (P5-T7c, web checklist 12.1). The menu stays open, with the focus
// on its item, until the answer comes. Then the menu closes, and what the answer says becomes the
// map's name as the focus comes back to the map, so it is read once, in full, as after a dialog
// (closeWithAnswer). Focus moved to the map first, an answer that came at once, such as "Map not
// drawn.", was cut off in Firefox by the screen reader reading the map's name.
// An answer that opens a dialog or moves the focus elsewhere is handled as usual, the menu closed
// first; so is one that comes after the focus has left the menu, as with Escape.
function runFromMenu(name) {
  const { width, height } = mapSize();
  const args = name === "help.keys" ? { region: "map" } : {};
  const sent = entersShape(name) ? enterShape(args) : client.send({ type: "run", commands: [[name, args]], width, height });
  return sent.then((result) => {
    const waiting = menubar.contains(document.activeElement) || document.activeElement === document.body;
    menubar.closeAll(false);
    const r = result && result.response;
    if (!r || !waiting || r.dialog || (r.focus && r.focus.region !== "map")) {
      if (waiting && !(r && (r.dialog || r.focus))) mapEl.focus();
      return handle(result);
    }
    // A Braille-only message's words for the browser are part of the name too, not spoken over it.
    const said = r.announcements.map((a) => (a.channel === "braille" ? a.fallback : a.text)).filter(Boolean);
    r.announcements = [];   // all said as the map's name
    if (result.map_label !== undefined) mapLabel = result.map_label;   // the name again once the map is left
    mapEl.setAttribute("aria-label", said.join(" ") || mapLabel || "");
    mapEl.focus();
    handle(result, undefined, false, true);
  }).catch((e) => { menubar.closeAll(false); mapEl.focus(); showError(e); });
}

function run(name, args = {}, keyAt) {
  const { width, height } = mapSize();
  if (entersShape(name)) return enterShape(args).then((r) => handle(r, keyAt)).catch(showError);
  return client.send({ type: "run", commands: [[name, args]], width, height }).then((r) => handle(r, keyAt)).catch(showError);
}

// Shift let go: a scratch journey goes back (P5-T2k, DP280). Sent each time, at once (P5-T0f); the core does
// nothing when no scratch journey is open. In order behind the moves made with Shift held, so a quick tap is never lost.
function scratchEnd() {
  const { width, height } = mapSize();
  return client.send({ type: "scratch_end", width, height }).then((r) => handle(r)).catch(showError);
}

function release() {
  const { width, height } = mapSize();
  heldKey = null;
  stopHold();
  return client.send({ type: "release", width, height }).then((r) => handle(r)).catch(showError);
}

// Holding a movement key (DP129, DP140). The page keeps the beat itself: a little
// before each step's due time, from the core's timing, it sets the click on the
// sound card's clock; at the due time it sends the step to the worker. The click
// never waits for the worker, which may be busy drawing the map. Letting go before
// the due time takes back both. The core says how many of the next steps will
// move, so a step that would be blocked, at a pole, has no click.
const HOLD_LEAD_MS = 50;   // wake this early, so a busy page still has the click ready on time
let hold = null;

function startHold(name, pressedAt, info) {
  stopHold();
  if (!info || heldKey !== name) return;
  hold = { name, pressedAt, info, k: 0, sent: 0, left: info.unlimited ? Infinity : info.left,
           seen: performance.now(), timer: null, pending: new Set() };
  armHold();
}

// A click set early whose step is not yet due is taken back with its step, so
// letting go leaves no last click sounding after the key is up (2.10). A click the
// sound card has already started on will be heard, so its step is made at once:
// a click is never heard without its step.
function stopHold() {
  const h = hold;
  if (h) {
    clearTimeout(h.timer);
    for (const p of h.pending) {   // more than one at 30 steps a second, closer than the lead
      clearTimeout(p.timer);
      if (!sounds.cancel(p.click)) sendHeldStep(h, p.sent);
    }
  }
  hold = null;
}

function holdDue(h, k) {
  return h.pressedAt + h.info.delay_ms + k * h.info.every_ms;
}

function armHold() {
  hold.timer = setTimeout(holdStep, Math.max(0, holdDue(hold, hold.k) - HOLD_LEAD_MS - performance.now()));
}

function holdStep() {
  const h = hold;
  if (!h) return;
  if (performance.now() - h.seen > h.info.silence_ms) { release(); return; }   // the key was let go unseen
  const due = holdDue(h, h.k);
  // The click is set now, on the sound card's clock; the step waits for its due time,
  // so a key let go in between takes back both (stopHold).
  const click = h.info.tick && h.left > 0 ? sounds.play(h.info.earcon, due) : null;
  h.left -= 1;
  h.k += 1;
  const sent = ++h.sent;   // counted now, with h.left, so the core's count below stays right
  const p = { click, sent, timer: null };
  p.timer = setTimeout(() => { h.pending.delete(p); sendHeldStep(h, sent); }, Math.max(0, due - performance.now()));
  h.pending.add(p);
  armHold();
}

function sendHeldStep(h, sent) {
  if (hold !== h) return;
  const { width, height } = mapSize();
  client.send({ type: "run", commands: [[h.name, { held: true, repeat: true }]], width, height }).then((r) => {
    handle(r, undefined, true);
    // The core's count is from after this step; steps sent since are taken off.
    if (r && r.hold && hold === h) h.left = (r.hold.unlimited ? Infinity : r.hold.left) - (h.sent - sent);
  }).catch(showError);
}

function showError(error) {
  window.tobymap.error = String(error.message || error);
  console.error(error);
}

// Focus between the map, the Information panel and Details, wrapping round
// (UX section 2). Ctrl+Alt+M reaches the menu bar, and Tab leaves it (DP93).
function regionOf(node) {
  if (!node) return null;
  if (mapEl.contains(node)) return "map";
  if (treeEl.contains(node)) return "panel";
  if (node === details) return "details";
  if (menubar && menubar.contains(node)) return "menu";
  return null;
}

function focusRegion(region) {
  if (region === "map") mapEl.focus();
  else if (region === "panel") tree.focusCurrent();
  else if (region === "details") details.focus();
}

function moveRegion(step) {
  const here = regionOf(document.activeElement) || "map";
  // Past a region that is hidden, as Details is in shape mode (P6-T66).
  const hidden = (r) => (r !== "map" && $("side").hidden) || (r === "details" && Boolean(shapeView));
  let i = here === "menu" ? (step > 0 ? REGIONS.length - 1 : 0) : REGIONS.indexOf(here);
  do i = (i + step + REGIONS.length) % REGIONS.length; while (hidden(REGIONS[i]));
  focusRegion(REGIONS[i]);
}

function openModal() {
  return dialog.open || settingsDialog.open || keyDialog.open || inputDialog.open || layersDialog.open || viewsDialog.open || referenceDialog.open || bookmarkDialog.open || bookmarkManagerDialog.open || bookmarkListDialog.open || packManagerDialog.open || searchDialog.open || treeDialog.open || queryDialog.open || reportDialog.open || messageBox.open;
}

document.addEventListener("keydown", (e) => {
  if (!registry) return;
  sounds.unlock();
  if (keyDialog.open) return captureKey(e);
  if (openModal()) {
    if (e.key === "Tab") trapTab(e);
    return;
  }
  if (e.key === "Tab" && !e.ctrlKey && !e.altKey && !describing) {
    e.preventDefault();
    moveRegion(e.shiftKey ? -1 : 1);
    return;
  }
  const key = keyName(e);
  if (!key) return;
  const region = regionOf(document.activeElement);
  const keyAt = performance.now();
  if (describing) {  // the key describer: every key is described, none is carried out
    e.preventDefault();
    const { width, height } = mapSize();
    client.send({ type: "press", key, region: region || "map", width, height }).then((r) => handle(r, keyAt)).catch(showError);
    return;
  }
  // The region's own keys (the map's, or the Information panel's), then the keys that work anywhere. In shape mode
  // the map has shape mode's keys in place of its own (P6-T26).
  const keysOf = region === "map" && shapeView ? shapeView.keys : region;
  const name = (keysOf && registry.keymap[keysOf] && registry.keymap[keysOf][key]) || registry.keymap.global[key];
  if (!name) return;
  e.preventDefault();
  if (registry.held.includes(name)) {
    if (e.repeat) {   // the page's own beat steps; a repeat only shows the key is still down
      if (hold && hold.name === name) hold.seen = performance.now();
      return;
    }
    heldKey = name;
    stopHold();
    const { width, height } = mapSize();
    client.send({ type: "run", commands: [[name, {}]], width, height }).then(async (r) => {
      handle(r, keyAt);
      // Joined to a later movement, the press has no answer of its own: ask for the timing.
      const info = r ? r.hold : (await client.send({ type: "hold" })).hold;
      startHold(name, keyAt, info);
    }).catch(showError);
    return;
  }
  // The region goes with the command, so Go to and Type a bearing send the focus back there (P2-T17k).
  const params = name === "help.keys" ? { region: region || "map" } : { pressed_in: region || "map" };
  // In Details the core is told which line the cursor is on, for Enter on the Wikipedia article line.
  if (name === "details.open_line") params.line = details.value.slice(0, details.selectionStart).split(String.fromCharCode(10)).length - 1;
  run(name, params, keyAt);
});

document.addEventListener("keyup", (e) => {
  if (registry && e.key === "Shift" && !e.repeat) scratchEnd();
  if (!registry || heldKey === null || e.repeat) return;
  const key = keyName(e);
  const name = key && (registry.keymap[shapeView ? shapeView.keys : "map"][key] || registry.keymap.global[key]);   // P6-T40
  if (name === heldKey) release();
});
window.addEventListener("blur", () => { if (heldKey) release(); if (registry) scratchEnd(); });

// What Tab reaches in a dialog: not a hidden page of the settings, and only the
// chosen tab of the tab list.
function tabbable(container) {
  return [...container.querySelectorAll("button, input, select, textarea, [role=option], [role=treeitem], [role=listbox]")]
    .filter((el) => !el.disabled && el.tabIndex >= 0 && !el.closest("[hidden]"));
}

function trapTab(e) {  // keep focus inside a dialog
  const open = [messageBox, settingsDialog, inputDialog, layersDialog, viewsDialog, referenceDialog, bookmarkListDialog, bookmarkManagerDialog, packManagerDialog, bookmarkDialog, searchDialog, treeDialog, queryDialog, reportDialog, dialog].find((d) => d.open);   // the top one first
  const items = tabbable(open);
  const i = items.indexOf(document.activeElement);
  e.preventDefault();
  items[(i + (e.shiftKey ? -1 : 1) + items.length) % items.length].focus();
}

// The mouse: a click moves the location, the wheel changes the zoom, a drag turns the globe (NAV-9, NAV-13, VIS-4).
let press = null;
mapArea.addEventListener("pointerdown", (e) => {
  const r = canvas.getBoundingClientRect();
  mapEl.focus();
  press = { x: e.clientX, y: e.clientY, lastX: e.clientX, lastY: e.clientY, dragged: false, w: r.width, h: r.height, left: r.left, top: r.top };
  mapArea.setPointerCapture(e.pointerId);
  e.preventDefault();
});
mapArea.addEventListener("pointermove", (e) => {
  if (!press) return;
  if (!press.dragged && Math.abs(e.clientX - press.x) + Math.abs(e.clientY - press.y) < 5) return;
  press.dragged = true;
  const dx = e.clientX - press.lastX, dy = e.clientY - press.lastY;
  press.lastX = e.clientX;
  press.lastY = e.clientY;
  heldKey = "drag";
  run("map.drag", { dx, dy, width: press.w, height: press.h });
});
mapArea.addEventListener("pointerup", (e) => {
  if (!press) return;
  const p = press;
  press = null;
  if (p.dragged) release();
  else run("map.click", { x: e.clientX - p.left, y: e.clientY - p.top, width: p.w, height: p.h });
});
mapArea.addEventListener("wheel", (e) => {
  e.preventDefault();
  run("map.zoom_to", { direction: e.deltaY < 0 ? -1 : 1 });  // wheel up zooms in
}, { passive: false });

// Dialogs -----------------------------------------------------------------------

function openDialog(d) {
  returnFocus = document.activeElement && document.activeElement !== document.body ? document.activeElement : mapEl;
  if (d.kind === "settings") return openSettings(d);
  if (d.kind === "input") return openInput(d);
  if (d.kind === "fields") return openFields(d);
  if (d.kind === "layers") return openLayers(d);
  if (d.kind === "views") return openViews(d);
  if (d.kind === "reference_areas") return openReferenceAreas(d);
  if (d.kind === "bookmark") return openBookmark(d);
  if (d.kind === "bookmark_manager") return openBookmarkManager(d);
  if (d.kind === "pack_manager") return openPackManager(d);
  if (d.kind === "bookmark_list") { bookmarkListAfter = null; return openBookmarkList(d); }
  if (d.kind === "search") return openSearch(d);
  if (d.kind === "tree") return openTree(d);
  if (d.kind === "query") return openQuery(d);
  if (d.kind === "report") return openReport(d);
  if (d.kind === "confirm") return openConfirm(d);
  if (d.copy && navigator.clipboard) navigator.clipboard.writeText(d.copy).catch(() => {});
  dialogTitle.textContent = d.title;
  dialog.querySelectorAll(".sounds").forEach((el) => el.remove());
  dialog.querySelectorAll(".history").forEach((el) => el.remove());
  // Hierarchy mode's lists, the ambiguous up and Down's two lists, are the same list as the location
  // history, with Cancel in place of Close (P3-T6b, ACC-7). Choosing a kind opens its features in the
  // same box.
  const list = d.kind === "history" || d.kind === "choose";
  if (d.kind === "sounds") soundsList(d);
  if (list) historyList(d);
  dialogClose.textContent = d.kind === "choose" ? d.cancel : words.close;
  dialogText.hidden = d.kind === "sounds" || list;
  dialogText.value = d.text;
  dialogText.setAttribute("aria-label", d.title);
  if (!dialog.open) dialog.showModal();
  if (d.kind === "sounds") return $("sounds-list").focus();
  if (list) return $("history-list").focus();
  dialogText.focus();
  dialogText.setSelectionRange(0, 0);
}

// Help, The sounds: one list, a single stop for Tab, and a Play button. Enter,
// Space or Play plays the chosen sound (DP134, PO feedback on web checklist 9).
function soundsList(d) {
  const list = document.createElement("select");
  list.id = "sounds-list";
  list.className = "sounds";
  list.size = Math.min(d.items.length, 8);
  list.setAttribute("aria-label", d.title);
  for (const item of d.items) {
    const o = document.createElement("option");
    o.value = item.event;
    o.textContent = item.label;
    list.appendChild(o);
  }
  list.selectedIndex = 0;
  const play = () => { if (list.value) run("sound.preview", { event: list.value }); };
  list.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); play(); }
  });
  const playButton = button(d.play, play, "sounds-play");
  playButton.className = "sounds";
  dialogTitle.after(list, playButton);
}

// The location history: one list of places, newest first, opened on where you are now. Enter on a
// place goes there and closes the list (NAV-10, DP158); if the core refuses, it says why and the list stays.
function historyList(d) {
  const help = document.createElement("p");
  help.id = "history-help";
  help.className = "history";
  help.textContent = d.help;
  help.hidden = !d.help;   // no help: only the title is said as it opens (P4-T17w)
  const list = document.createElement("select");
  list.id = "history-list";
  list.className = "history";
  list.size = Math.min(d.lines.length, 10);
  const name = d.list === undefined ? d.title : d.list;   // the list's own name, empty so the title is said once
  if (name) list.setAttribute("aria-label", name);
  if (d.help) list.setAttribute("aria-describedby", "history-help");
  for (const line of d.lines) {
    const o = document.createElement("option");
    o.textContent = line;
    list.appendChild(markWhole(o, line));
  }
  list.selectedIndex = d.current || 0;
  const message = document.createElement("p");
  message.id = "history-message";
  message.className = "history";
  list.addEventListener("keydown", (e) => {
    if (e.key !== "Enter") return;
    e.preventDefault();
    submit(d.go, { index: list.selectedIndex }, message, dialog);
  });
  dialogTitle.after(help, list, message);
  if (d.ok) {   // such as Save, which goes on with the chosen line (P4-T17w)
    const ok = button(d.ok, () => submit(d.go, { index: list.selectedIndex }, message, dialog), "history-ok");
    ok.classList.add("history");
    message.after(ok);
  }
}

// Send a typed answer or a chosen entry to the core. If it is refused, show and say why and keep the
// box open; otherwise close the box and carry out the answer.
function submit(name, args, message, box) {
  const { width, height } = mapSize();
  return client.send({ type: "run", commands: [[name, args]], width, height }).then((r) => {
    if (r.response.error) {
      message.textContent = r.response.error;
      speak(r.response.error, "assertive");
      return;
    }
    closeWithAnswer(box, [r]);
  }).catch(showError);
}

// Close a dialog and carry out its answer, such as Go to's place or the layers changed. The screen
// reader reads the map's name as the focus comes back to it, so what the answer says becomes that
// name and is not spoken as well; with nothing to say, the name is the place after the changes.
// Spoken too, the place was said twice; set after the close, the old place was read (P2-T17c, web
// checklist 5.2 and 8.6). The name is set while the box still has focus, as closing it moves the focus.
function closeWithAnswer(box, results) {
  const target = returnTarget();
  if (target === mapEl) {
    const said = [];
    for (const r of results) {
      for (const a of r.response.announcements) if (a.channel !== "braille") said.push(a.text);
      if (r.map_label !== undefined) mapLabel = r.map_label;   // the name again once the map is left
    }
    mapEl.setAttribute("aria-label", said.join(" ") || mapLabel || "");
  }
  box.close();
  for (const r of results) handle(r, undefined, false, target === mapEl);
  // Opened in the Information panel or Details, the answer may have moved the focus there, such as
  // to the first item of the same group after Go to: the box's close comes back to that (P2-T17k).
  if (target !== mapEl && document.activeElement && document.activeElement !== document.body) {
    returnFocus = document.activeElement;
  }
}

// The layers list (SCP-6, SCP-7): a tree, as the Information panel is, with each layer a check box
// under its group, which has one too. While a group's box is clear, its layers cannot be changed, and keep their own
// boxes (P6-T84). The Bookmarks group holds the bookmark lists, and has the settings of the Bookmarks layer itself; Space switches it, Left and Right close and open a group (P2-T18b). A Settings
// button opens the zoom range and crossing sound of the layer last focused, in the same box. OK
// sends one layers.set for each layer changed, Cancel sends nothing. All words come from the core.
function openLayers(d) {
  const box = layersDialog;
  const layers = {};
  // Pyodide turns None into undefined; null is "no limit" and "no sound" in the lists below.
  const groups = {};   // each group by its id, and the group of each layer
  for (const g of d.groups) for (const l of [g, ...g.layers]) {
    groups[l.id] = g;
    layers[l.id] = { ...l, max_zoom_m: l.max_zoom_m ?? null, crossing_earcon: l.crossing_earcon ?? null, sound: l.sound ?? null };
  }
  const start = JSON.parse(JSON.stringify(layers));
  let current = null;
  const expanded = new Set(d.groups.map((_g, i) => String(i)));   // all open at first; kept while the box is open

  const showList = () => {
    const body = focusModeBody(box);
    box.setAttribute("aria-label", d.title);
    const title = document.createElement("h2");
    title.textContent = d.title;
    body.append(title);
    const list = document.createElement("ul");
    list.id = "layers-tree";
    list.setAttribute("role", "tree");
    list.setAttribute("aria-label", d.words.list);
    body.append(list);
    // A group's id in the tree is "group:" and its place in the list.
    const groupAt = (id) => (/^group:\d+$/.test(id) ? d.groups[Number(id.slice(6))].id : id);
    const settings = unavailableButton(d.words.settings_button, () => showSettings(), "layers-settings");
    // A group's heading has no settings (P6-T99), but for the Bookmarks one, which has the layer's.
    const mark = () => setAvailable(settings, groups[current].id === current ? groups[current].settings : layers[groups[current].id].on);
    const fill = () => tree.fill(d.groups.map((g, i) => ({ id: String(i), label: g.name, checked: layers[g.id].on,
      items: g.layers.map((l) => ({ id: l.id, label: l.name, checked: layers[l.id].on, disabled: !layers[g.id].on })) })));
    const tree = new Tree(list, (id, group) => { current = id || d.groups[Number(group)].id; mark(); },
      (id, checked) => { layers[groupAt(id)].on = checked; fill(); mark(); });
    tree.expanded = expanded;
    current = current || d.groups[0].id;   // it opens on the first group's heading, Boundaries (P6-T98)
    fill();
    for (const item of list.querySelectorAll('[aria-checked]')) item.dataset.layer = groupAt(item.dataset.id);
    mark();
    const ok = button(d.words.ok, apply, "layers-ok");
    const cancel = button(d.words.cancel, () => box.close(), "layers-cancel");
    body.append(settings, ok, cancel);
  };

  const apply = () => {
    const commands = [];
    for (const id of Object.keys(layers)) {
      const values = {};
      for (const f of ["on", "min_zoom_m", "max_zoom_m", "crossing_earcon", "sound", "outline"]) {
        if (layers[id][f] !== start[id][f]) values[f] = layers[id][f];
      }
      if (Object.keys(values).length) commands.push([d.set, { layer: id, values }]);
    }
    if (!commands.length) return box.close();
    const { width, height } = mapSize();
    client.send({ type: "run", commands, width, height }).then((r) => closeWithAnswer(box, [r])).catch(showError);
  };

  const zoomSelect = (name, value, none, zooms) => {
    const sel = document.createElement("select");
    sel.setAttribute("aria-label", name);
    const add = (v, text) => {
      const o = document.createElement("option");
      o.value = JSON.stringify(v);
      o.textContent = text;
      sel.append(o);
    };
    add(none, d.every_zoom);
    for (const z of zooms) add(z.value, z.label);
    sel.value = JSON.stringify(value === undefined ? none : value);
    return sel;
  };

  const showSettings = () => {
    const l = layers[current];
    const body = focusModeBody(box);
    const title = document.createElement("h2");
    title.textContent = d.words.settings_title.replace("{layer}", l.name);
    box.setAttribute("aria-label", title.textContent);
    const row = (text, control) => {
      const label = document.createElement("label");
      label.append(text + " ", control);
      return label;
    };
    const minZoom = zoomSelect(d.words.min_zoom, l.min_zoom_m || 0, 0, d.zooms);
    const maxZoom = zoomSelect(d.words.max_zoom, l.max_zoom_m, null, d.zooms_farthest);
    const crossing = document.createElement("select");
    crossing.setAttribute("aria-label", d.words.crossing);
    for (const [v, text] of [[null, d.words.no_sound], ...d.earcons.map((e) => [e.event, e.label])]) {
      const o = document.createElement("option");
      o.value = JSON.stringify(v);
      o.textContent = text;
      crossing.append(o);
    }
    crossing.value = JSON.stringify(l.crossing_earcon);
    const layerSound = document.createElement("select");
    layerSound.setAttribute("aria-label", d.words.layer_sound);
    for (const [v, text] of [[null, d.words.no_sound], ...d.earcons.map((e) => [e.event, e.label])]) {
      const o = document.createElement("option");
      o.value = JSON.stringify(v);
      o.textContent = text;
      layerSound.append(o);
    }
    layerSound.value = JSON.stringify(l.sound);
    // Whether its areas' outlines are drawn on the map, for an area layer (P3-T23, DP198).
    const outline = document.createElement("input");
    outline.type = "checkbox";
    outline.id = "layer-outline";
    outline.checked = l.outline !== false;
    const outlineRow = row(d.words.outline, outline);
    outlineRow.hidden = l.geometry !== "area";
    const message = document.createElement("p");
    message.id = "layer-settings-message";   // shown here and said by the announcer, once
    const ok = button(d.words.ok, () => {
      const low = JSON.parse(minZoom.value), high = JSON.parse(maxZoom.value);
      const { width, height } = mapSize();
      client.send({ type: "run", commands: [[d.check, { low, high }]], width, height }).then((r) => {
        if (r.response.error) { message.textContent = r.response.error; speak(r.response.error, "assertive"); return; }
        Object.assign(l, { min_zoom_m: low, max_zoom_m: high });
        if (!l.range_only) Object.assign(l, { crossing_earcon: JSON.parse(crossing.value), sound: JSON.parse(layerSound.value),
                           outline: outline.checked });
        showList();
        focusLayer();
      }).catch(showError);
    }, "layer-settings-ok");
    const cancel = button(d.words.cancel, () => {
      showList();
      focusLayer();
    }, "layer-settings-cancel");
    body.append(title, row(d.words.min_zoom, minZoom), document.createElement("br"),
               row(d.words.max_zoom, maxZoom), document.createElement("br"),
               // A bookmark list has a scale range and no sounds (P6-T84).
               ...(l.range_only ? [] : [row(d.words.crossing, crossing), document.createElement("br"),
                                        row(d.words.layer_sound, layerSound), document.createElement("br")]),
               outlineRow, message, ok, cancel);
    minZoom.focus();
  };

  // The current layer's item, its group opened, takes the focus and the tree's one Tab stop.
  const focusLayer = () => {
    const item = box.querySelector(`[data-layer="${CSS.escape(current)}"]`);
    const group = item.parentElement.closest('[role="treeitem"]');
    if (group && group.getAttribute("aria-expanded") !== "true") {
      group.setAttribute("aria-expanded", "true");
      expanded.add(group.dataset.id.replace(/^group:/, ""));
    }
    for (const other of box.querySelectorAll('#layers-tree [role="treeitem"]')) other.tabIndex = -1;
    item.tabIndex = 0;
    item.focus();
  };

  showList();
  const first = current;
  box.showModal();   // the browser puts the focus on the first heading, which would make it the current one
  current = first;
  focusLayer();
}

// The reference areas (P6-T12, DP311; ACC-7): the list smallest first, Remove, OK and Cancel. The core keeps the
// changes in a copy; Remove changes only that, OK sends reference.apply, which keeps them, and Cancel, or Escape,
// sends nothing. Remove is unavailable on the line saying there are none: it stays in the Tab order with
// aria-disabled, so a screen reader says "unavailable", and a press does nothing. Every word comes from the core.
function openReferenceAreas(d) {
  const box = referenceDialog;
  const words = d.words;
  let items = d.listing.items;
  let current = d.listing.current;
  let list = null;
  const run = (name, args) => {
    const { width, height } = mapSize();
    return client.send({ type: "run", commands: [[name, args]], width, height });
  };
  const show = () => {
    const body = focusModeBody(box);
    box.setAttribute("aria-label", d.title);
    const title = document.createElement("h2");
    title.textContent = d.title;
    const help = document.createElement("p");
    help.id = "reference-help";
    help.textContent = d.help;
    list = document.createElement("select");
    list.id = "reference-list";
    list.size = Math.max(2, Math.min(items.length, 10));
    list.setAttribute("aria-label", words.list);
    list.setAttribute("aria-describedby", "reference-help");
    for (const item of items) {
      const o = document.createElement("option");
      o.textContent = item.label;
      list.appendChild(markWhole(o, item.label));
    }
    list.selectedIndex = current;
    const message = document.createElement("p");
    message.id = "reference-message";
    const remove = button(words.remove, () => {
      if (remove.getAttribute("aria-disabled") === "true") return;
      run(d.remove, { index: current }).then((r) => {
        if (!r.response.reference_areas) return;
        items = r.response.reference_areas.items;
        current = r.response.reference_areas.current;
        show();   // the focus back on the list first, so the words follow it
        for (const a of r.response.announcements) if (a.channel !== "braille") {
          $("reference-message").textContent = a.text;
          speak(a.text, "assertive");
        }
      }).catch(showError);
    }, "reference-remove");
    const mark = () => remove.setAttribute("aria-disabled", String(!(items[current] || {}).removable));
    list.addEventListener("change", () => { current = list.selectedIndex; mark(); });
    mark();
    const ok = button(words.ok, () => {
      run(d.apply, {}).then((r) => closeWithAnswer(box, [r])).catch(showError);
    }, "reference-ok");
    const cancel = button(words.cancel, () => box.close(), "reference-cancel");
    body.append(title, help, list, message, remove, ok, cancel);
    list.focus();
  };
  show();
  box.showModal();
  list.focus();
}

// The map types (P3-T23, P3-T28h, P4-T14g; ACC-7): a list open on the view in use, Add, Save changes, Rename and
// Delete buttons, OK and Cancel. The core keeps the changes in a copy; OK sends views.apply with the chosen
// line, which keeps them, and Cancel, or Escape, sends nothing. Add and Rename swap the box's body for a name field and back.
// Every word comes from the core.
function openViews(d) {
  const box = viewsDialog;
  const words = d.words;
  let items = d.views.items;
  let current = d.views.current;
  let list = null;
  const run = (name, args) => {
    const { width, height } = mapSize();
    return client.send({ type: "run", commands: [[name, args]], width, height });
  };

  const showList = () => {
    const body = focusModeBody(box);
    box.setAttribute("aria-label", d.title);
    const title = document.createElement("h2");
    title.textContent = d.title;
    const help = document.createElement("p");
    help.id = "views-help";
    help.textContent = d.help;
    list = document.createElement("select");
    list.id = "views-list";
    list.size = Math.max(2, Math.min(items.length, 10));
    list.setAttribute("aria-label", words.list);
    list.setAttribute("aria-describedby", "views-help");
    for (const item of items) {
      const o = document.createElement("option");
      o.textContent = item.label;
      list.appendChild(markWhole(o, item.label));
    }
    list.selectedIndex = current;
    const message = document.createElement("p");
    message.id = "views-message";
    const tell = (text) => { message.textContent = text; speak(text, "assertive"); };
    const after = (r) => {   // the list as the core now has it; the focus back on it
      if (r.response.error) return tell(r.response.error);
      if (r.response.views) { items = r.response.views.items; current = r.response.views.current; }
      for (const a of r.response.announcements) if (a.channel !== "braille") message.textContent = a.text;
      showList();
      for (const a of r.response.announcements) if (a.channel !== "braille") speak(a.text, "assertive");
    };
    const add = button(words.add, () => showName(words.add_title, "", (text) => run(d.add, { text })), "views-add");
    // Save changes, Rename and Delete (P4-T14g): where the core's line says they cannot be pressed, they stay in
    // the Tab order with aria-disabled, so a screen reader says "unavailable", and a press does nothing.
    const usable = (b) => b.getAttribute("aria-disabled") !== "true";
    const save = button(words.save, () => {
      if (usable(save)) run(d.save, { index: current }).then(after).catch(showError);
    }, "views-save");
    const rename = button(words.rename, () => {
      if (!usable(rename)) return;
      const item = items[current];
      showName(words.rename_title.replace("{name}", item.id), item.id, (text) => run(d.rename, { index: current, text }));
    }, "views-rename");
    const del = button(words.delete, () => {
      if (usable(del)) run(d.delete, { index: current }).then(after).catch(showError);
    }, "views-delete");
    const mark = () => {
      const item = items[current] || {};
      save.setAttribute("aria-disabled", String(!item.save));
      rename.setAttribute("aria-disabled", String(!item.own));
      del.setAttribute("aria-disabled", String(!item.own));
    };
    list.addEventListener("change", () => { current = list.selectedIndex; mark(); });
    mark();
    const ok = button(words.ok, apply, "views-ok");
    const cancel = button(words.cancel, () => box.close(), "views-cancel");
    body.append(title, help, list, message, add, save, rename, del, ok, cancel);
    list.focus();   // on the view in use, or the one just chosen
  };

  const apply = () => {
    run(d.apply, { index: current }).then((r) => closeWithAnswer(box, [r])).catch(showError);
  };

  const showName = (heading, start, send) => {
    const body = focusModeBody(box);
    box.setAttribute("aria-label", heading);
    const title = document.createElement("h2");
    title.textContent = heading;
    const label = document.createElement("label");
    label.textContent = words.name_label;
    const field = document.createElement("input");
    field.type = "text";
    field.id = "views-name";
    field.autocomplete = "off";
    field.spellcheck = false;
    field.value = start;
    label.htmlFor = field.id;
    const help = document.createElement("p");
    help.id = "views-name-help";
    help.textContent = words.name_help;
    field.setAttribute("aria-describedby", "views-name-help");
    const message = document.createElement("p");
    message.id = "views-name-message";
    const go = () => send(field.value).then((r) => {
      if (r.response.error) { message.textContent = r.response.error; speak(r.response.error, "assertive"); return; }
      items = r.response.views.items;
      current = r.response.views.current;
      showList();
      for (const a of r.response.announcements) if (a.channel !== "braille") speak(a.text, "assertive");
    }).catch(showError);
    const ok = button(words.ok, go, "views-name-ok");
    const cancel = button(words.cancel, () => { showList(); }, "views-name-cancel");
    body.append(title, label, field, help, message, ok, cancel);
    field.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } });
    field.focus();
    field.select();
  };

  // Escape in the name form goes back to the list; in the list it cancels the box, as the browser does.
  box.oncancel = (e) => { if ($("views-name")) { e.preventDefault(); showList(); } };
  showList();
  box.showModal();
  list.focus();
}

// The bookmark dialog (P4-T8b, USR-1, DP219; ACC-7), in Tab order: Name (filled and numbered), Feature and
// Coordinates (read-only inputs, so Tab reaches them), the Bookmark list box on the list used last, New list, OK and
// Cancel. OK sends the core's bookmark.add with the name and the chosen list; a refusal is shown and said and the box
// stays. New list swaps the body for a name field and back, and the core adds the list to the box, chosen. Every word
// and value comes from the core.
function openBookmark(d) {
  const box = bookmarkDialog;
  const words = d.words;
  let lists = d.lists;
  let name = d.name;
  const run = (command, args) => {
    const { width, height } = mapSize();
    return client.send({ type: "run", commands: [[command, args]], width, height });
  };
  const field = (id, label, value, readOnly) => {
    const l = document.createElement("label");
    l.textContent = label;
    const input = document.createElement("input");
    input.type = "text";
    input.id = id;
    input.autocomplete = "off";
    input.spellcheck = false;
    input.readOnly = readOnly;
    input.value = value;
    l.htmlFor = id;
    return [l, input];
  };

  const showForm = () => {
    const body = focusModeBody(box);
    box.setAttribute("aria-label", d.title);
    const title = document.createElement("h2");
    title.textContent = d.title;
    const help = document.createElement("p");
    help.textContent = d.help;
    const [nameLabel, nameInput] = field("bookmark-name", words.name_label, name, false);
    const [featureLabel, featureInput] = field("bookmark-feature", words.feature_label, d.feature, true);
    const [coordLabel, coordInput] = field("bookmark-coordinates", words.coordinates_label, d.coordinates, true);
    const listLabel = document.createElement("label");
    listLabel.textContent = words.list_label;
    const list = document.createElement("select");
    list.id = "bookmark-list";
    list.size = Math.max(2, Math.min(lists.items.length, 6));
    listLabel.htmlFor = list.id;
    for (const item of lists.items) {
      const o = document.createElement("option");
      o.textContent = item;
      list.appendChild(o);
    }
    list.selectedIndex = lists.current;
    const message = document.createElement("p");
    message.id = "bookmark-message";
    const newList = button(words.new_list, () => { name = nameInput.value; lists = { ...lists, current: list.selectedIndex }; showNewList(); }, "bookmark-new-list");
    const ok = button(words.ok, () => {
      run(d.add, { text: nameInput.value, list: list.selectedIndex }).then((r) => {
        if (r.response.error) { message.textContent = r.response.error; speak(r.response.error, "assertive"); return; }
        closeWithAnswer(box, [r]);
      }).catch(showError);
    }, "bookmark-ok");
    const cancel = button(words.cancel, () => box.close(), "bookmark-cancel");
    body.append(title, help, nameLabel, nameInput, featureLabel, featureInput, coordLabel, coordInput, listLabel, list, message, newList, ok, cancel);
    nameInput.focus();
    nameInput.select();
  };

  const showNewList = () => {
    const body = focusModeBody(box);
    box.setAttribute("aria-label", words.new_list_title);
    const title = document.createElement("h2");
    title.textContent = words.new_list_title;
    const [label, input] = field("bookmark-new-name", words.new_list_label, "", false);
    const help = document.createElement("p");
    help.id = "bookmark-new-help";
    help.textContent = words.new_list_help;
    input.setAttribute("aria-describedby", help.id);
    const message = document.createElement("p");
    message.id = "bookmark-new-message";
    const go = () => run(d.new_list, { text: input.value }).then((r) => {
      if (r.response.error) { message.textContent = r.response.error; speak(r.response.error, "assertive"); return; }
      lists = r.response.bookmark_lists;
      showForm();
      $("bookmark-list").focus();
    }).catch(showError);
    const ok = button(words.ok, go, "bookmark-new-ok");
    const cancel = button(words.cancel, () => { showForm(); $("bookmark-list").focus(); }, "bookmark-new-cancel");
    body.append(title, label, input, help, message, ok, cancel);
    input.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } });
    input.focus();
  };

  // Escape in the new list form goes back to the bookmark form; in the form it cancels the box, as the browser does.
  box.oncancel = (e) => { if ($("bookmark-new-name")) { e.preventDefault(); showForm(); $("bookmark-list").focus(); } };
  showForm();
  box.showModal();
  $("bookmark-name").focus();
}

// Installing a pack from a catalogue entry (P4-T6c, P4-T6d): the worker downloads it into private storage and opens it at
// once. Resolves, once it is open or refused, with whether it opened; the download goes on, its progress said as notices.
// An update (the pack in use is replaced) is closed and deleted first, by the worker. The pack manager's lines are
// brought up to date when it has started.
let packManagerRefresh = null;
function installEntry(entry, update) {
  keepPacks();
  return client.send({ type: "install", entry, update: !!update, ...mapSize() }).then((r) => {
    handle(r);
    if (packManagerRefresh) packManagerRefresh();
    return !!(r && r.opened);
  });
}

// Ask the browser to keep what is stored here, so that it never deletes a pack by itself when the computer is short of
// space (P6-T118, PCK-4). Chrome and Edge decide without asking, and may say no until the page is used more; Firefox
// asks the user. Nothing waits for the answer, which may never come. Asked at each install, and at a start with packs
// stored here at most once a week, so that Firefox does not ask at every start.
const KEEP_KEY = "tobymap-keep-asked", KEEP_AGAIN_MS = 7 * 24 * 3600 * 1000;
function keepPacks() {
  if (!navigator.storage || !navigator.storage.persist) return;
  try { localStorage.setItem(KEEP_KEY, String(Date.now())); } catch (e) { /* private browsing */ }
  navigator.storage.persist().then(() => { if (packManagerRefresh) packManagerRefresh(); }, () => {});
}

async function keepPacksAtStart() {
  try {
    if (Date.now() - Number(localStorage.getItem(KEEP_KEY) || 0) < KEEP_AGAIN_MS) return;
    if (await navigator.storage.persisted()) return;
    for await (const name of (await navigator.storage.getDirectory()).keys()) {
      if (name.endsWith(".pack")) { keepPacks(); return; }
    }
  } catch (e) { /* no private storage: nothing to keep */ }
}

// Cancel download (P4-T6f): the worker stops it, keeping its .part file to carry on next time; the pack manager's
// lines then say how much is held.
function cancelDownload(name) {
  return client.send({ type: "install_cancel", name }).then(() => { if (packManagerRefresh) packManagerRefresh(); });
}

// The catalogue's text, from the address in the core's defaults or, for local serving and the tests, ?catalogue=. The
// page reads it; the core makes everything of it. {text}, {failed} when it could not be read, or {unset} when this
// copy has no address, as in the browser tests (P6-T111).
function fetchCatalogue(urls) {
  const url = new URLSearchParams(location.search).get("catalogue") || (urls && urls.web) || "";
  if (!url) return Promise.resolve({ unset: true });
  return fetch(url, { cache: "no-cache" })
    .then((res) => { if (!res.ok) throw new Error(`${url}: ${res.status}`); return res.text(); })
    .then((text) => ({ text }), () => ({ failed: true }));
}

// The first start with no world pack: the core offers to download it, once the catalogue is read. With no address
// to read it from, nothing is said (the pack manager says so when it is opened).
function offerWorld(offer) {
  fetchCatalogue(offer.catalogue_urls).then((arg) => {
    if (arg.unset) return;
    const { width, height } = mapSize();
    return client.send({ type: "run", commands: [["packs.first_run", arg]], width, height }).then((r) => handle(r));
  }).catch(showError);
}

// At start with a pack installed: the catalogue is read, and the core offers a newer pack once (P4-T6e). Silent when
// there is no address yet or it cannot be read.
function offerUpdate(check) {
  fetchCatalogue(check.catalogue_urls).then((arg) => {
    if (!arg.text) return;
    const { width, height } = mapSize();
    return client.send({ type: "run", commands: [["packs.update_offer", arg]], width, height }).then((r) => handle(r));
  }).catch(showError);
}

// The pack manager (P): the packs, each with its name, size, date and state, then Install, Update, Remove, Cancel
// download (P4-T6f) and Close.
// A button that cannot act on the chosen line stays in the Tab order, aria-disabled (ACC-7). The catalogue is read
// here and handed to the core, which builds every line; Remove asks first, in the message box. Every word is the core's.
function openPackManager(d) {
  const box = packManagerDialog;
  const words = d.words, commands = d.commands;
  let items = d.lines.items, current = d.lines.current;
  let lines, note, space, install, update, remove, cancel;
  const mark = (i) => {
    const item = items[i] || {};
    setAvailable(install, !!item.install);
    setAvailable(update, !!item.update);
    setAvailable(remove, !!item.remove);
    setAvailable(cancel, !!item.cancel);
  };
  const apply = (r) => {
    if (!r.pack_manager) return;
    items = r.pack_manager.items;
    current = r.pack_manager.current;
    note.textContent = r.pack_manager.note || r.pack_manager.none;
    space.textContent = r.pack_manager.space || "";
    lines.fill(items, current, false);
  };
  const back = () => lines.el.children[lines.current]?.focus();
  const command = (name, args) => bookmarkCommand(name, args, apply, back);
  // Every listing is handed the worker's downloads and .part files (P4-T6f).
  const listing = (args) => client.send({ type: "pack_status" })
    .then((status) => command(commands.listing, { ...args, ...status }), showError);

  const body = focusModeBody(box);
  box.setAttribute("aria-label", d.title);
  const title = document.createElement("h2");
  title.textContent = d.title;
  const help = document.createElement("p");
  help.id = "pm-help";
  help.textContent = d.help;
  lines = bookmarkListBox("pm-list", words.list, { checks: false, onChange: (i) => { current = Math.max(i, 0); mark(i); } });
  lines.el.setAttribute("aria-describedby", "pm-help pm-space pm-note");   // P5-T7b: space left and the note heard too
  note = document.createElement("p");
  note.id = "pm-note";
  note.textContent = words.loading;
  space = document.createElement("p");   // the space left for packs (P4-T6g); the browser has no folder to move
  space.id = "pm-space";
  space.textContent = d.lines.space || "";
  install = unavailableButton(words.install, () => command(commands.install, { index: current }), "pm-install");
  update = unavailableButton(words.update, () => command(commands.update, { index: current }), "pm-update");
  remove = unavailableButton(words.remove, () => command(commands.remove, { index: current }), "pm-remove");
  cancel = unavailableButton(words.cancel, () => command(commands.cancel, { index: current }), "pm-cancel");
  const close = button(words.close, () => box.close(), "pm-close");
  body.append(title, help, lines.el, note, space, install, update, remove, cancel, close);
  lines.fill(items, current, false);
  packManagerRefresh = () => { if (box.open) listing({ index: current }); };
  box.showModal();
  lines.el.children[lines.current]?.focus();
  if (!items.length) lines.el.focus();
  fetchCatalogue(d.catalogue_urls).then((arg) => { if (box.open) listing({ ...arg, index: current }); });
}

// The bookmark manager and the bookmark list dialog (P4-T8e, USR-3, DP219 point 7; ACC-7). Neither has OK: each change
// is run in the core at once, and handle() keeps the bookmarks file, fills the Information panel again and says what the
// core said. Delete in the core is a question, shown in the message box with Cancel first; Delete runs the core's
// submit. Buttons that cannot act now stay in the Tab order with aria-disabled, so a screen reader says "unavailable",
// and a press does nothing. Every word and every line comes from the core.

// Run a core command for one of these two dialogs. A question is asked; a refusal is said and returned for the
// caller to show; any other answer is handled (file, panel, speech) and the listing in it given to `apply`.
function bookmarkCommand(command, args, apply, back) {
  const { width, height } = mapSize();
  return client.send({ type: "run", commands: [[command, args || {}]], width, height }).then((result) => {
    const r = result.response;
    if (r.dialog && r.dialog.kind === "confirm") { bookmarkAsk(r.dialog, apply, back); return result; }
    if (r.error) { speak(r.error, "assertive"); return result; }
    handle(result);
    apply(r);
    if (r.open_file) askFile(r.open_file, apply, back);
    return result;
  }).catch(showError);
}

function bookmarkAsk(d, apply, back) {
  $("messagebox-title").textContent = d.title;
  $("messagebox-text").textContent = d.text;
  messageBox.querySelectorAll("button, label").forEach((b) => b.remove());
  let sending = false;
  const ok = button(d.ok, () => {
    if (sending) return;
    sending = true;
    const { width, height } = mapSize();
    client.send({ type: "run", commands: [[d.submit, {}]], width, height }).then((result) => {
      handle(result);
      apply(result.response);
      messageBox.close();
    }).catch(showError);
  }, "messagebox-ok");
  const cancel = button(d.cancel, () => messageBox.close(), "messagebox-cancel");
  messageBox.append(ok, cancel);
  messageAfter = back;
  messageBox.showModal();
  cancel.focus();
}

// A list box of lines: Up, Down, Home and End move, each line takes real focus (a roving tabindex), and with `checks`
// Space or a click switches a line on or off, as the layers list does. `onEnter` is Enter on a line.
function bookmarkListBox(id, label, { checks, onChange, onCheck, onEnter }) {
  const list = document.createElement("ul");
  list.id = id;
  list.setAttribute("role", "listbox");
  list.setAttribute("aria-label", label);
  list.className = "bookmark-lines";
  const box = { el: list, items: [], current: 0 };
  const options = () => [...list.children];
  const select = (i, focus = true) => {
    const all = options();
    if (!all.length) return;
    box.current = Math.max(0, Math.min(all.length - 1, i));
    all.forEach((o, n) => { o.tabIndex = n === box.current ? 0 : -1; o.setAttribute("aria-selected", String(n === box.current)); });
    if (focus) all[box.current].focus();
    onChange(box.current);
  };
  box.fill = (items, current, focus) => {
    box.items = items;
    list.replaceChildren(...items.map((item) => {
      const o = document.createElement("li");
      o.setAttribute("role", "option");
      o.textContent = item.label;
      if (checks) o.setAttribute("aria-checked", String(!!item.on));
      return o;
    }));
    list.tabIndex = items.length ? -1 : 0;   // an empty list is itself reached by Tab, so its description is read
    if (items.length) select(current, focus);
    else { onChange(-1); if (focus) list.focus(); }
  };
  const toggle = (i) => {
    const o = options()[i];
    if (!checks || !o) return;
    onCheck(i, o.getAttribute("aria-checked") !== "true");
  };
  list.addEventListener("keydown", (e) => {
    const i = box.current;
    if (e.key === "ArrowDown") select(i + 1);
    else if (e.key === "ArrowUp") select(i - 1);
    else if (e.key === "Home") select(0);
    else if (e.key === "End") select(options().length - 1);
    else if (e.key === " ") toggle(i);
    else if (e.key === "Enter" && onEnter) { onEnter(i); e.stopPropagation(); }
    else return;
    e.preventDefault();
  });
  list.addEventListener("click", (e) => {
    const o = e.target.closest("li");
    if (!o) return;
    const i = options().indexOf(o);
    select(i);
    toggle(i);
  });
  return box;
}

// A button that can be unavailable and still be reached by Tab.
function unavailableButton(label, onClick, id) {
  const b = button(label, () => { if (b.getAttribute("aria-disabled") !== "true") onClick(); }, id);
  b.setAttribute("aria-disabled", "false");
  return b;
}
const setAvailable = (b, on) => b.setAttribute("aria-disabled", String(!on));

// Alt with a letter presses a button or reaches a box, the letters from the core (P4-T17w): `controls` maps each
// word's key to its element. The screen reader says the key from aria-keyshortcuts. Set again each time the box is
// filled, so only the elements shown now are reached.
function accessKeys(box, access, controls) {
  const letters = Object.entries(controls).filter(([k]) => access && access[k]).map(([k, el]) => {
    const letter = access[k].toUpperCase();
    el.setAttribute("aria-keyshortcuts", "Alt+" + letter);
    return [letter, el];
  });
  box.onkeydown = (e) => {
    if (!e.altKey || e.ctrlKey || e.metaKey || !e.code.startsWith("Key")) return;
    const found = letters.find(([letter, el]) => e.code === "Key" + letter && el.isConnected);
    if (!found) return;
    e.preventDefault();
    e.stopPropagation();
    const el = found[1];
    el.focus();
    if (el.tagName === "BUTTON") el.click();
  };
}

// The bookmark manager (Ctrl+Shift+B), in Tab order: the lists (a check box on each; Space switches it, Enter is OK;
// Open list is Alt+O), Open list, New list, Rename, Move up, Move down, Delete list, Zoom range, Save to a file, Load a file, OK and
// Cancel, each but OK and Cancel with an Alt key. Changes are held in the core until OK; Cancel or Escape drops them
// (P4-T17w). It opens saying only its title, on the first list.
function openBookmarkManager(d) {
  const box = bookmarkManagerDialog;
  const words = d.words, commands = d.commands;
  let lines = null;
  let items = d.lists.items;
  let current = d.lists.current;
  const nullable = (v) => (v === undefined ? null : v);
  let ended = false;
  const end = (which) => {   // the core's OK or Cancel, once, however the box closes
    if (ended) return;
    ended = true;
    bookmarkRun(commands[which], {}).then(handle).catch(showError);
    if (box.open) box.close();
  };
  box.onclose = () => end("cancel");

  const apply = (r) => {
    if (r.bookmark_manager) { items = r.bookmark_manager.items; current = r.bookmark_manager.current; }
    if (lines && lines.el.isConnected) lines.fill(items, current, true);
  };
  const back = () => { if (lines && lines.el.isConnected) lines.el.children[lines.current]?.focus(); };
  const command = (name, args) => bookmarkCommand(name, args, apply, back);

  const showList = () => {
    const body = focusModeBody(box);
    box.setAttribute("aria-label", d.title);
    const title = document.createElement("h2");
    title.textContent = d.title;
    let up, down, routeBox;
    const mark = (i) => {
      current = i;
      const item = items[i] || {};
      if (up) { setAvailable(up, !!item.up); setAvailable(down, !!item.down); }
      if (routeBox) { routeBox.checked = !!item.route; routeBox.disabled = !items[i]; }
    };
    lines = bookmarkListBox("bm-list", words.list, {
      checks: true, onChange: mark,
      onCheck: (i, on) => command(commands.on, { index: i, on }),
      onEnter: () => end("ok"),
    });
    const routeLabel = document.createElement("label");   // for the chosen list (P4-T17bg, DP236)
    routeBox = document.createElement("input");
    routeBox.type = "checkbox";
    routeBox.id = "bm-route";
    routeBox.addEventListener("change", () => command(commands.route, { index: current, route: routeBox.checked }));
    routeLabel.append(routeBox, " " + words.route);
    mark(current);
    const open = unavailableButton(words.open_list, () => openList(), "bm-open");
    const add = unavailableButton(words.new, () => showName(words.new_title, "", (text) => bookmarkRun(commands.new, { text })), "bm-new");
    const rename = unavailableButton(words.rename, () => {
      const item = items[current];
      showName(words.rename_title.replace("{name}", item.name), item.name, (text) => bookmarkRun(commands.rename, { index: current, text }));
    }, "bm-rename");
    up = unavailableButton(words.up, () => command(commands.move, { index: current, by: -1 }), "bm-up");
    down = unavailableButton(words.down, () => command(commands.move, { index: current, by: 1 }), "bm-down");
    const del = unavailableButton(words.delete, () => command(commands.delete, { index: current }), "bm-delete");
    const zoom = unavailableButton(words.zoom, () => showZoom(), "bm-zoom");
    const save = unavailableButton(words.save_file, () => {
      afterCloseFocus = back;   // the four lines close back onto the list
      command(commands.save_file, { index: current }).then((r) => { if (!r || !r.response.dialog) afterCloseFocus = null; });
    }, "bm-save");
    const openFile = unavailableButton(words.open_file, () => command(commands.open_file, {}), "bm-open-file");
    const ok = button(words.ok, () => end("ok"), "bm-ok");
    const cancel = button(words.cancel, () => end("cancel"), "bm-cancel");
    body.append(title, lines.el, routeLabel, open, add, rename, up, down, del, zoom, save, openFile, ok, cancel);
    accessKeys(box, d.access, { open_list: open, new: add, rename, up, down, delete: del, zoom, save_file: save,
                                open_file: openFile });
    lines.fill(items, current, false);
    lines.el.children[current]?.focus();
  };

  // A command from a form: the answer, or a refusal the form shows.
  const bookmarkRun = (name, args) => {
    const { width, height } = mapSize();
    return client.send({ type: "run", commands: [[name, args]], width, height });
  };
  const finishForm = (result) => {
    handle(result);
    apply(result.response);
    showList();
  };

  const openList = () => {
    if (!items.length) return;
    const row = current;
    bookmarkRun(commands.open_list, { index: row }).then((result) => {
      bookmarkListAfter = () => {
        bookmarkRun(commands.listing, { index: row }).then((r) => {
          apply(r.response);
          lines.el.children[lines.current]?.focus();
        }).catch(showError);
      };
      openBookmarkList(result.response.dialog);
    }).catch(showError);
  };

  const formTitle = (text) => {
    const body = focusModeBody(box);
    box.setAttribute("aria-label", text);
    const title = document.createElement("h2");
    title.textContent = text;
    body.append(title);
    return body;
  };

  const showName = (heading, start, send) => {
    const body = formTitle(heading);
    box.onkeydown = null;   // the lists' Alt keys are not here
    const label = document.createElement("label");
    label.textContent = words.name_label;
    const field = document.createElement("input");
    field.type = "text";
    field.id = "bm-name";
    field.autocomplete = "off";
    field.spellcheck = false;
    field.value = start;
    label.htmlFor = field.id;
    const help = document.createElement("p");
    help.id = "bm-name-help";
    help.textContent = words.name_help;
    field.setAttribute("aria-describedby", help.id);
    const message = document.createElement("p");
    message.id = "bm-name-message";
    const go = () => send(field.value).then((result) => {
      const error = result.response.error;
      if (error) { message.textContent = error; speak(error, "assertive"); return; }
      finishForm(result);
    }).catch(showError);
    const ok = button(words.ok, go, "bm-name-ok");
    const cancel = button(words.cancel, () => showList(), "bm-name-cancel");
    body.append(label, field, help, message, ok, cancel);
    field.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); e.stopPropagation(); go(); } });
    field.focus();
    field.select();
  };

  const zoomSelect = (name, value, none, zooms) => {
    const sel = document.createElement("select");
    sel.setAttribute("aria-label", name);
    const add = (v, text) => {
      const o = document.createElement("option");
      o.value = JSON.stringify(v);
      o.textContent = text;
      sel.append(o);
    };
    add(none, d.every_zoom);
    for (const z of zooms) add(z.value, z.label);
    sel.value = JSON.stringify(value === undefined ? none : value);
    return sel;
  };

  const showZoom = () => {
    const item = items[current];
    const row = current;
    const body = formTitle(words.zoom_title.replace("{name}", item.name));
    box.onkeydown = null;
    const label = (text, control) => {
      const l = document.createElement("label");
      l.append(text + " ", control);
      return l;
    };
    const min = zoomSelect(words.min_zoom, item.min_zoom_m || 0, 0, d.zooms);
    const max = zoomSelect(words.max_zoom, nullable(item.max_zoom_m), null, d.zooms_farthest);
    min.id = "bm-zoom-min";
    max.id = "bm-zoom-max";
    const message = document.createElement("p");
    message.id = "bm-zoom-message";
    const ok = button(words.ok, () => {
      bookmarkRun(commands.zoom, { index: row, low: JSON.parse(min.value), high: JSON.parse(max.value) }).then((result) => {
        const error = result.response.error;
        if (error) { message.textContent = error; speak(error, "assertive"); min.focus(); return; }
        finishForm(result);
      }).catch(showError);
    }, "bm-zoom-ok");
    const cancel = button(words.cancel, () => showList(), "bm-zoom-cancel");
    body.append(label(words.min_zoom, min), document.createElement("br"), label(words.max_zoom, max), message, ok, cancel);
    min.focus();
  };

  // Escape in a form goes back to the lists; in the lists it closes the box, as Cancel does. The core's Cancel is
  // sent here, at once, not from the close event, which comes later: a manager opened again before it came was
  // opened before the Cancel and still held the dropped changes.
  box.oncancel = (e) => { if ($("bm-name") || $("bm-zoom-min")) { e.preventDefault(); showList(); } else end("cancel"); };
  showList();
  box.showModal();
  back();
}

// The bookmark list dialog, from Open list in the manager or the Map menu: one list's bookmarks. In Tab order: the
// bookmarks, Move up, Move down, Other list (Alt+O), Copy to list (Alt+C), Move to list (Alt+M), Delete (Alt+T), OK and
// Cancel. OK, or Enter in the list, keeps its changes for the manager; Cancel or Escape drops them (P4-T17w).
let bookmarkListAfter = null;
function openBookmarkList(d) {
  const box = bookmarkListDialog;
  const words = d.words, commands = d.commands, li = d.list;
  const targets = d.lists.targets || [];
  let items = d.lists.items;
  let current = d.lists.current;
  let lines, up, down, target, copy, move, del;
  let ended = false;
  const end = (which) => {   // sent before the box closes, so the manager's lines are counted after it
    if (ended) return;
    ended = true;
    client.send({ type: "run", commands: [[commands[which], {}]], ...mapSize() }).then(handle).catch(showError);
    if (box.open) box.close();
  };
  box.onclose = () => end("cancel");
  box.oncancel = () => end("cancel");   // Escape: the core's Cancel at once, not when the close event comes

  const mark = (i) => {
    current = i;
    const item = items[i];
    setAvailable(up, !!(item && item.up));
    setAvailable(down, !!(item && item.down));
    const can = !!item && targets.length > 0;
    setAvailable(copy, can);
    setAvailable(move, can);
    setAvailable(del, !!item);
  };
  // A change that leaves the lines as they were, such as Copy to list, leaves the focus where it is, so the screen
  // reader says only "Copied ..."; after any other, such as Move to list, the focus goes to the current line, read
  // after the words (P5-T13ad).
  const apply = (r) => {
    if (!r.bookmark_list) return;
    const next = r.bookmark_list.items;
    const same = next.length === items.length && next.every((it, k) => it.label === items[k].label)
      && r.bookmark_list.current === current;
    items = next;
    lines.el.setAttribute("aria-description", r.bookmark_list.empty || "");
    if (same) { lines.items = items; mark(current); return; }
    lines.fill(items, r.bookmark_list.current, true);
  };
  const back = () => { (lines.el.children[lines.current] || lines.el).focus(); };
  const command = (name, args) => bookmarkCommand(name, { list: li, ...args }, apply, back);

  const body = focusModeBody(box);
  box.setAttribute("aria-label", d.title);
  const title = document.createElement("h2");
  title.textContent = d.title;
  const help = document.createElement("p");
  help.id = "bl-help";
  help.textContent = d.help;
  lines = bookmarkListBox("bl-list", words.list, { checks: false, onChange: mark, onEnter: () => end("ok") });
  lines.el.setAttribute("aria-describedby", "bl-help");
  up = unavailableButton(words.up, () => command(commands.move, { index: current, by: -1 }), "bl-up");
  down = unavailableButton(words.down, () => command(commands.move, { index: current, by: 1 }), "bl-down");
  const targetLabel = document.createElement("label");
  targetLabel.textContent = words.target_label + " ";
  target = document.createElement("select");
  target.id = "bl-target";
  for (const t of targets) {
    const o = document.createElement("option");
    o.value = String(t.index);
    o.textContent = t.name;
    target.append(o);
  }
  if (!targets.length) {
    const o = document.createElement("option");
    o.textContent = words.no_target;
    target.append(o);
  }
  targetLabel.append(target);
  const go = (name) => { if (targets.length && items[current]) command(commands[name], { index: current, target: Number(target.value) }); };
  copy = unavailableButton(words.copy, () => go("copy"), "bl-copy");
  move = unavailableButton(words.move, () => go("move_to"), "bl-move");
  del = unavailableButton(words.delete, () => command(commands.delete, { index: current }), "bl-delete");
  const ok = button(words.ok, () => end("ok"), "bl-ok");
  const cancel = button(words.cancel, () => end("cancel"), "bl-cancel");
  body.append(title, help, lines.el, up, down, targetLabel, copy, move, del, ok, cancel);
  accessKeys(box, d.access, { target_label: target, copy, move, delete: del });
  lines.el.setAttribute("aria-description", d.lists.empty || "");
  lines.fill(items, current, false);
  box.showModal();
  back();
}

// Enter in the Name box or the list presses OK; on a button it presses that button; in the new list's box it is that form's OK.
bookmarkDialog.addEventListener("keydown", (e) => {
  if (e.key !== "Enter" || e.target.tagName === "BUTTON" || e.target.id === "bookmark-new-name") return;
  e.preventDefault();
  e.stopPropagation();   // the dialog may close at once; the document handler must not see this Enter as the map's
  $("bookmark-ok").click();
});

// Enter in the reference areas list presses OK; on a button it presses that button (P6-T12).
referenceDialog.addEventListener("keydown", (e) => {
  if (e.key !== "Enter" || e.target.tagName === "BUTTON") return;
  e.preventDefault();
  e.stopPropagation();   // the dialog may close at once; the document handler must not see this Enter as the map's
  $("reference-ok").click();
});

// Enter in the views list presses OK; on a button it presses that button; in the name field it is that form's OK.
viewsDialog.addEventListener("keydown", (e) => {
  if (e.key !== "Enter" || e.target.tagName === "BUTTON" || e.target.id === "views-name") return;
  e.preventDefault();
  e.stopPropagation();   // the dialog may close at once; the document handler must not see this Enter as the map's
  $("views-ok").click();
});

// Space ticks a box, and Enter anywhere but on a button presses OK: the list's, or the layer
// settings' (PO feedback on web checklist 2.6, as on the desktop).
layersDialog.addEventListener("keydown", (e) => {
  if (e.key !== "Enter" || e.target.tagName === "BUTTON") return;
  e.preventDefault();
  e.stopPropagation();   // the dialog may close at once; the document handler must not see this Enter as the map's
  ($("layer-settings-ok") || $("layers-ok")).click();
});

// A box to type in, with OK and Cancel: a bearing or coordinates (NAV-8, NAV-12, ACC-7).
function openInput(d) {
  const box = inputDialog;
  box.replaceChildren();
  const title = document.createElement("h2");
  title.textContent = d.title;
  box.setAttribute("aria-label", d.title);
  const label = document.createElement("label");
  label.textContent = d.label;
  const field = document.createElement("input");
  field.type = "text";
  field.id = "input-field";
  field.autocomplete = "off";
  field.spellcheck = false;
  label.htmlFor = field.id;
  if (d.value) field.value = d.value;   // Go to starts with where you are, chosen below (P4-T17aj)
  const help = document.createElement("p");
  help.id = "input-help";
  help.textContent = d.help;
  // Go to has no help: its label is enough (the PO, 8 November 2026).
  if (d.help) field.setAttribute("aria-describedby", "input-help");
  // What can't be read opens a message box with the core's words and an OK button; after OK you are
  // back in the field with your text chosen, so typing replaces it (P2-T17o, as on the desktop). The
  // screen reader reads the message box as the focus enters it, so the words are not spoken as well.
  let sending = false;
  const go = () => {
    if (sending || messageBox.open) return;   // Enter can arrive twice: one answer at a time
    sending = true;
    const { width, height } = mapSize();
    client.send({ type: "run", commands: [[d.submit, { text: field.value }]], width, height }).then((r) => {
      sending = false;
      if (r.response.error) return showMessage(d.title, r.response.error, d.ok, () => { field.focus(); field.select(); });
      closeWithAnswer(box, [r]);
    }).catch((error) => { sending = false; showError(error); });
  };
  const ok = button(d.ok, go, "input-ok");
  const cancel = button(d.cancel, () => box.close(), "input-cancel");
  box.append(title, label, field, ...(d.help ? [help] : []), ok, cancel);
  field.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } });
  box.showModal();
  field.focus();
  if (d.value) field.select();
}

// A few settings in a box of their own, with OK and Cancel (ACC-7), such as shape mode's colours (P6-T28). Each
// field as the Settings dialog shows it, from the core. Nothing changes until OK, which sends every value to the
// core's submit command; a refusal, such as rows that are not a multiple of 3, opens a message box with the core's words,
// and after its OK you are back in the first field, as in the typing box above.
function openFields(d) {
  const box = inputDialog;
  box.replaceChildren();
  const title = document.createElement("h2");
  title.textContent = d.title;
  box.setAttribute("aria-label", d.title);
  box.append(title);
  const controls = {};
  for (const f of d.fields) {
    const label = document.createElement("label");
    label.textContent = f.label + " ";
    let control;
    if (f.kind === "choice") {
      control = document.createElement("select");
      for (const [value, text] of f.choices) {
        const o = document.createElement("option");
        o.value = value;
        o.textContent = text;
        control.appendChild(o);
      }
      control.value = f.value;
    } else if (f.kind === "yes_no") {
      control = document.createElement("input");
      control.type = "checkbox";
      control.checked = !!f.value;
    } else {
      control = textField(f, f.value);
    }
    control.id = `fields-${f.id}`;
    controls[f.id] = { control, kind: f.kind };
    label.appendChild(control);
    box.append(label, document.createElement("br"));
  }
  const first = d.fields.length ? controls[d.fields[0].id].control : null;
  let sending = false;
  const go = () => {
    if (sending || messageBox.open) return;
    sending = true;
    const values = {};
    for (const [id, { control, kind }] of Object.entries(controls)) {
      values[id] = kind === "yes_no" ? control.checked : kind === "number" ? Number(control.value) : control.value;
    }
    const { width, height } = mapSize();
    client.send({ type: "run", commands: [[d.submit, { values }]], width, height }).then((r) => {
      sending = false;
      if (r.response.error) return showMessage(d.title, r.response.error, d.ok, () => { if (first) first.focus(); });
      closeWithAnswer(box, [r]);
    }).catch((error) => { sending = false; showError(error); });
  };
  const ok = button(d.ok, go, "fields-ok");
  const cancel = button(d.cancel, () => box.close(), "fields-cancel");
  box.append(ok, cancel);
  for (const { control } of Object.values(controls)) {
    control.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } });
  }
  box.showModal();
  if (first) first.focus();
}

// Search (P3-T8c, P3-T8d; SRB-1, SRB-2): a field, a choice of where to search, and a list of results
// found after a short pause in typing. Down in the field moves into the list; Enter on a result, or in
// the field, goes there. The core searches and gives every word; a newer search throws an older answer away.
function openSearch(d) {
  const box = searchDialog;
  box.replaceChildren();
  box.setAttribute("aria-label", d.title);
  const title = document.createElement("h2");
  title.textContent = d.title;
  const label = document.createElement("label");
  label.textContent = d.label;
  const field = document.createElement("input");
  field.type = "text";
  field.id = "search-field";
  field.autocomplete = "off";
  field.spellcheck = false;
  field.setAttribute("aria-describedby", "search-help");
  label.htmlFor = field.id;
  const help = document.createElement("p");
  help.id = "search-help";
  help.textContent = d.help;
  const scopeLabel = document.createElement("label");
  scopeLabel.textContent = d.scope_label;
  const scope = document.createElement("select");
  scope.id = "search-scope";
  scopeLabel.htmlFor = scope.id;
  for (const s of d.scopes) {
    const o = document.createElement("option");
    o.value = s.id;
    o.textContent = s.label;
    scope.appendChild(o);
  }
  const listLabel = document.createElement("label");
  listLabel.textContent = d.results_label;
  const list = document.createElement("select");
  list.id = "search-list";
  list.size = 8;
  listLabel.htmlFor = list.id;
  const message = document.createElement("p");
  message.id = "search-message";
  message.setAttribute("role", "status");
  let ids = [], timer = null, newest = 0, sending = false;
  const ask = (name, args) => {
    const { width, height } = mapSize();
    return client.send({ type: "run", commands: [[name, args]], width, height });
  };
  const search = () => {
    timer = null;
    const mine = ++newest;
    return ask(d.query, { text: field.value, scope: scope.value }).then((r) => {
      if (mine !== newest) return r;
      const found = r.response.found || { lines: [], ids: [], none: "" };
      ids = found.ids;
      learn(r.langs);
      list.replaceChildren();
      for (const line of found.lines) {
        const o = document.createElement("option");
        o.textContent = line;
        list.appendChild(markWhole(o, line));
      }
      if (ids.length) list.selectedIndex = 0;
      message.textContent = found.none;
      handle(r, undefined, false, false);   // the Search group is refilled; nothing is said
      return r;
    }).catch(showError);
  };
  const later = () => { clearTimeout(timer); timer = setTimeout(search, d.delay_ms); };
  const flush = async () => { if (timer !== null) { clearTimeout(timer); await search(); } };
  const go = async () => {
    if (sending) return;   // Enter can arrive twice: one answer at a time
    sending = true;
    await flush();
    if (!ids.length || list.selectedIndex < 0) { sending = false; return; }
    ask(d.go, { id: ids[list.selectedIndex] }).then((r) => {
      sending = false;
      if (r.response.error) { message.textContent = r.response.error; speak(r.response.error, "assertive"); return; }
      closeWithAnswer(box, [r]);
    }).catch((error) => { sending = false; showError(error); });
  };
  field.addEventListener("input", later);
  scope.addEventListener("change", later);
  field.addEventListener("keydown", async (e) => {
    if (e.key === "Enter") { e.preventDefault(); go(); }
    else if (e.key === "ArrowDown" && !e.altKey) {
      e.preventDefault();
      await flush();
      if (ids.length) list.focus();
    }
  });
  list.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } });
  const goButton = button(d.go_label, go, "search-go");
  const cancel = button(d.cancel, () => {
    clearTimeout(timer); newest++; box.close();
    run(d.cancel_command);   // the Search group as it was (P4-T17ah)
    if (d.back) run(d.back);   // opened by the query builder: back to it (P3-T28q)
  }, "search-cancel");
  // Escape does the same as Cancel; the box is shared, so this is set on every opening.
  box.oncancel = () => { clearTimeout(timer); newest++; run(d.cancel_command); if (d.back) run(d.back); };
  box.append(title, label, field, help, scopeLabel, scope, listLabel, list, message, goButton, cancel);
  box.showModal();
  field.focus();
}

// The report of a long list (P4-T17ba3; INF-10, DP227, ACC-7): the order, the filter, the count shown, a list that
// puts only the rows in view into the page (at most d.rows at a time, each asked for from the core, which makes only
// those), the chosen row's place such as "1 of 30,285", Go to and Close. The list is one stop for Tab, a listbox of
// options with their place in the whole (aria-posinset, aria-setsize); Up, Down, Page Up, Page Down, Home and End
// move through it, Enter goes. All words, the order and the rows come from the core.
let reportView = null;
function reportUpdate(state) { if (reportView) reportView.update(state); }

function openReport(d) {
  const box = reportDialog;
  box.replaceChildren();
  box.setAttribute("aria-label", d.title);
  const words = d.words;
  const AT = d.rows || 25;
  const make = (tag, text, id) => { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (id) e.id = id; return e; };
  const title = make("h2", d.title);
  const help = make("p", d.help, "report-help");
  const sortLabel = make("label", words.sort_label);
  const sort = make("select", undefined, "report-sort");
  sortLabel.htmlFor = sort.id;
  for (const s of d.sorts) {
    const o = make("option", s.label);
    o.value = s.id;
    sort.appendChild(o);
  }
  sort.value = d.sort;
  const filterLabel = make("label", words.filter_label);
  const filter = make("input", undefined, "report-filter");
  filter.type = "text";
  filter.autocomplete = "off";
  filter.spellcheck = false;
  filterLabel.htmlFor = filter.id;
  const shown = make("p", "", "report-shown");
  shown.setAttribute("role", "status");
  const listLabel = make("label", words.list_label, "report-list-label");
  const list = make("div", undefined, "report-list");
  list.setAttribute("role", "listbox");
  list.setAttribute("aria-labelledby", listLabel.id);
  list.setAttribute("aria-describedby", "report-place");
  list.tabIndex = 0;
  const place = make("p", "", "report-place");
  const message = make("p", "", "report-message");
  message.setAttribute("role", "status");

  let total = d.state.shown, sel = 0, top = 0, rev = null, newest = 0, timer = null, sending = false, ended = false;
  const cache = new Map();   // row -> {id, label}, and its place, for the rows seen since the list last changed
  const placeOf = new Map();
  const ask = (name, args) => {
    const { width, height } = mapSize();
    return client.send({ type: "run", commands: [[name, args]], width, height });
  };
  const paintList = () => {
    list.replaceChildren();
    const end = Math.min(total, top + AT);
    for (let i = top; i < end; i++) {
      const row = cache.get(i);
      const o = make("div", row ? row.label : "");
      o.id = "report-row-" + i;
      o.setAttribute("role", "option");
      o.setAttribute("aria-posinset", String(i + 1));
      o.setAttribute("aria-setsize", String(total));
      o.setAttribute("aria-selected", i === sel ? "true" : "false");
      if (row) markWhole(o, row.label);
      o.addEventListener("click", () => { sel = i; show(); });
      list.appendChild(o);
    }
    const here = $("report-row-" + sel);
    if (here) { list.setAttribute("aria-activedescendant", here.id); here.scrollIntoView({ block: "nearest" }); }
    else list.removeAttribute("aria-activedescendant");
    place.textContent = placeOf.get(sel) || "";
  };
  // Show the window holding the chosen row, asking the core for the rows of it not seen yet.
  const show = () => {
    if (total === 0) { top = 0; sel = 0; paintList(); return Promise.resolve(); }
    sel = Math.min(Math.max(sel, 0), total - 1);
    if (sel < top) top = sel;
    else if (sel >= top + AT) top = sel - AT + 1;
    top = Math.max(0, Math.min(top, total - 1));
    let missing = false;
    for (let i = top; i < Math.min(total, top + AT); i++) if (!cache.has(i)) { missing = true; break; }
    if (!missing) { paintList(); return Promise.resolve(); }
    paintList();   // the place and selection now; the words when the core answers
    const mine = ++newest;
    return client.send({ type: "report_rows", start: top, count: AT }).then((r) => {
      if (mine !== newest || !r) return;
      learn(r.langs);
      for (const row of r.rows) cache.set(row.row, { id: row.id, label: row.label });
      for (const p of r.position) placeOf.set(p.row, p.text);
      paintList();
    }).catch(showError);
  };
  const update = (state) => {
    if (!state.open || ended) return;
    const key = JSON.stringify(state.rev);
    if (key !== rev) {
      rev = key;
      cache.clear();
      // A row's place, such as "1 of 48", depends only on the row and how many are shown: kept while that count
      // stays, so the line is not emptied while the rows are asked for again, as when the names have been read
      // (P4-T17bm: the place was found empty just after the dialog opened).
      if (state.shown !== total) placeOf.clear();
      total = state.shown;
      show();
    }
    shown.textContent = state.shown_text;
    if (sort.value !== state.sort) sort.value = state.sort;
  };
  const apply = (name, args) => ask(name, args).then((r) => { handle(r); return r; }).catch(showError);
  const filterNow = () => { timer = null; return apply(d.filter_command, { text: filter.value }); };
  const flush = async () => { if (timer !== null) { clearTimeout(timer); await filterNow(); } };
  const close = () => {
    if (ended) return;
    ended = true;
    clearTimeout(timer);
    newest++;
    reportView = null;
    run(d.close);
    box.close();
  };
  const go = async () => {
    if (sending || ended) return;   // Enter can arrive twice: one answer at a time
    sending = true;
    await flush();
    if (total === 0) { sending = false; return; }
    ask(d.go, { row: sel }).then((r) => {
      sending = false;
      const state = r.response.report;
      if (!state || state.open !== false) return;   // nothing to go to
      ended = true;
      reportView = null;
      closeWithAnswer(box, [r]);
    }).catch((error) => { sending = false; showError(error); });
  };
  sort.addEventListener("change", () => apply(d.sort_command, { sort: sort.value }));
  filter.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(filterNow, 200); });
  filter.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); go(); } });
  list.addEventListener("keydown", (e) => {
    const to = { ArrowDown: sel + 1, ArrowUp: sel - 1, PageDown: sel + AT, PageUp: sel - AT, Home: 0, End: total - 1 }[e.key];
    if (e.key === "Enter" && !e.altKey && !e.ctrlKey) { e.preventDefault(); go(); }
    else if (to !== undefined && !e.altKey && !e.ctrlKey) { e.preventDefault(); sel = to; show(); }
  });
  const goButton = button(words.go, go, "report-go");
  const closeButton = button(words.close, close, "report-close");
  box.oncancel = (e) => { e.preventDefault(); close(); };   // Escape does the same as Close; the box is shared
  box.append(title, help, sortLabel, sort, filterLabel, filter, shown, listLabel, list, place, message, goButton, closeButton);
  reportView = { update };
  update(d.state);
  box.showModal();
  list.focus();
}

// The query builder (P3-T10b, INF-9): three lists, Find, Relation and Of, a distance field shown only when the
// chosen relation has a distance, and OK and Cancel (ACC-7). OK runs the core's query.run with the chosen ids;
// an error is shown and spoken and the form stays open, an answer closes it. All words come from the core.
function openQuery(d) {
  const box = queryDialog;
  box.replaceChildren();
  box.setAttribute("aria-label", d.title);
  const title = document.createElement("h2");
  title.textContent = d.title;
  const help = document.createElement("p");
  help.id = "query-help";
  help.textContent = d.help;
  const makeList = (id, labelText, items, chosen) => {
    const label = document.createElement("label");
    label.textContent = labelText;
    const list = document.createElement("select");
    list.id = id;
    list.size = Math.min(6, Math.max(2, items.length));
    label.htmlFor = id;
    items.forEach((item, i) => {
      const o = document.createElement("option");
      o.value = item.id;
      o.textContent = item.label;
      list.appendChild(markWhole(o, item.label));
    });
    if (items.length) list.selectedIndex = 0;
    if (chosen) { const at = items.findIndex((item) => item.id === chosen); if (at >= 0) list.selectedIndex = at; }
    return { label, list };
  };
  const layers = makeList("query-layer", d.find_label, d.layers, (d.chosen || {}).layer);
  const relations = makeList("query-relation", d.relation_label, d.relations, (d.chosen || {}).relation);
  const of = makeList("query-of", d.of_label, d.of, (d.chosen || {}).of);
  const distanceLabel = document.createElement("label");
  distanceLabel.textContent = d.distance_label;
  const distance = document.createElement("input");
  distance.type = "text";
  distance.id = "query-distance";
  distance.autocomplete = "off";
  distance.spellcheck = false;
  distance.value = String(d.distance);
  distanceLabel.htmlFor = distance.id;
  const message = document.createElement("p");
  message.id = "query-message";
  message.setAttribute("role", "status");
  const showDistance = () => {
    const r = d.relations[relations.list.selectedIndex];
    const wanted = !!(r && r.distance);
    distanceLabel.hidden = distance.hidden = !wanted;
  };
  relations.list.addEventListener("change", showDistance);
  let sending = false;
  const ok = () => {
    if (sending) return;   // Enter can arrive twice: one answer at a time
    sending = true;
    const args = { layer: layers.list.value, relation: relations.list.value, of: of.list.value };
    if (!distance.hidden) args.distance = distance.value;
    const { width, height } = mapSize();
    client.send({ type: "run", commands: [[d.run, args]], width, height }).then((r) => {
      sending = false;
      if (r.response.error) { message.textContent = r.response.error; speak(r.response.error, "assertive"); return; }
      closeWithAnswer(box, [r]);
    }).catch((error) => { sending = false; showError(error); });
  };
  distance.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); ok(); } });
  const okButton = button(d.ok, ok, "query-ok");
  const cancel = button(d.cancel, () => box.close(), "query-cancel");
  box.append(title, help, layers.label, layers.list, relations.label, relations.list, of.label, of.list,
             distanceLabel, distance, message, okButton, cancel);
  showDistance();
  box.showModal();
  layers.list.focus();
}

// The world tree (P3-T9a, SRB-3): the Information panel's tree code, so the screen reader says each item's
// level and position, such as "level 3, 5 of 44". World is the one top item; a branch is asked of the core
// (d.children) only when it is opened, and kept while the box is open. Enter, or Go, on an item goes there;
// Cancel closes (ACC-7). All words come from the core.
function openTree(d) {
  const box = treeDialog;
  box.replaceChildren();
  box.setAttribute("aria-label", d.title);
  const title = document.createElement("h2");
  title.textContent = d.title;
  const help = document.createElement("p");
  help.id = "world-tree-help";
  help.textContent = d.help;
  const list = document.createElement("ul");
  list.id = "world-tree";
  list.setAttribute("role", "tree");
  list.setAttribute("aria-label", d.title);
  list.setAttribute("aria-describedby", help.id);
  const message = document.createElement("p");
  message.id = "world-tree-message";
  message.setAttribute("role", "status");
  const branches = { world: d.root.items };   // each opened branch, by id
  const leaves = new Set();                   // opened branches with nothing below
  // The branches open when the tree last closed, with their items from the core (P3-T19e).
  for (const b of d.open || []) branches[b.id] = b.items;
  let current = "world", sending = false;
  const ask = (name, args) => {
    const { width, height } = mapSize();
    return client.send({ type: "run", commands: [[name, args]], width, height });
  };
  // An item the core knows has nothing under it is not a branch, so it is not said as collapsed (P3-T19e).
  const node = (n) => ({ id: n.id, label: n.label, expandable: !n.leaf && !leaves.has(n.id),
                         children: (branches[n.id] || []).map(node) });
  const show = () => tree.fill([{ id: "world", label: d.root.label, items: branches.world.map(node) }]);
  // Each move tells the core where the focus is, as its path of ids from World, so W opens the tree there again.
  const moved = (id) => {
    current = id || "world";
    if (!d.at || !tree.current) return;
    const path = [];
    for (let i = tree.current; i; i = i.parentElement.closest('[role="treeitem"]')) path.unshift(i.dataset.id);
    ask(d.at, { path }).catch(showError);
  };
  const tree = new Tree(list, (id) => moved(id), null, null, (id, open) => {
    if (!open || branches[id] || leaves.has(id)) return;
    ask(d.children, { id }).then((r) => {
      const b = r.response.branch || { items: [], none: "" };
      learn(r.langs);
      if (b.items.length) branches[id] = b.items; else leaves.add(id);
      show();
      if (!b.items.length && b.none) { message.textContent = b.none; speak(b.none, "assertive"); }
    }).catch(showError);
  });
  tree.expanded.add("world");
  for (const b of d.open || []) tree.expanded.add(b.id);
  show();
  const go = () => {
    if (sending) return;   // Enter can arrive twice: one answer at a time
    sending = true;
    ask(d.go, { id: current }).then((r) => {
      sending = false;
      if (r.response.error) { message.textContent = r.response.error; speak(r.response.error, "assertive"); return; }
      closeWithAnswer(box, [r]);
    }).catch((error) => { sending = false; showError(error); });
  };
  list.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.ctrlKey && !e.altKey) { e.preventDefault(); go(); } });
  const goButton = button(d.go_label, go, "world-tree-go");
  const cancel = button(d.cancel, () => box.close(), "world-tree-cancel");
  box.append(title, help, list, message, goButton, cancel);
  box.showModal();
  const first = (d.focus && tree._byId(d.focus)) || list.querySelector('[role="group"] [role="treeitem"]')
    || list.querySelector('[role="treeitem"]');
  if (d.focus && first && first.dataset.id === d.focus) current = d.focus;
  tree._setCurrent(first, false, true);
  if (first) first.focus();
}

// A message box over another box: a title, the words, and one OK button, which has the focus. OK,
// Enter on it, Space or Escape closes it, and then `after` puts the focus back (P2-T17o).
let messageAfter = null;
function showMessage(title, text, okWord, after) {
  $("messagebox-title").textContent = title;
  $("messagebox-text").textContent = text;
  messageBox.querySelectorAll("button, label").forEach((b) => b.remove());
  messageBox.append(button(okWord, () => messageBox.close(), "messagebox-ok"));
  messageAfter = after;
  messageBox.showModal();
  $("messagebox-ok").focus();
}
// A question in the message box, such as Reset all settings (P2-T18h): the core's words, its button
// to go ahead, and Cancel, which has the focus first. The answer is carried out before the box closes,
// so the map's name as the focus comes back is what it said, as for Go to (P2-T17c).
// An offer with a check box, d.check, such as the welcome (P6-T115), is told of either button, and its button to go
// ahead has the focus. d.then is a command to run after either answer, as the welcome follows the world pack's question.
function openConfirm(d) {
  $("messagebox-title").textContent = d.title;
  $("messagebox-text").textContent = d.text;
  messageBox.querySelectorAll("button, label").forEach((b) => b.remove());
  const tick = document.createElement("input");
  tick.type = "checkbox";
  tick.id = "messagebox-check";
  let sending = false;
  const answer = (yes) => {
    const commands = [];
    if (d.check) commands.push([d.submit, { yes, checked: tick.checked }]);
    else if (yes) commands.push([d.submit, {}]);
    if (d.then) commands.push([d.then, {}]);
    if (sending) return;
    if (!commands.length) { messageBox.close(); return; }
    sending = true;
    const { width, height } = mapSize();
    client.send({ type: "run", commands, width, height })
      .then((r) => closeWithAnswer(messageBox, [r])).catch(showError);
  };
  const ok = button(d.ok, () => answer(true), "messagebox-ok");
  const cancel = button(d.cancel, () => answer(false), "messagebox-cancel");
  if (d.check) {
    const label = document.createElement("label");
    label.append(tick, ` ${d.check}`);
    messageBox.append(label);
  }
  messageBox.append(ok, cancel);
  messageBox.oncancel = (e) => { e.preventDefault(); answer(false); };   // Escape is the same as the second button
  messageAfter = () => { messageBox.oncancel = null; afterClose(); };
  messageBox.showModal();
  (d.check ? ok : cancel).focus();
}
messageBox.addEventListener("close", () => {
  if (messageBox.open) return;   // the answer opened it again with the next question, which has the focus (P6-T115)
  const after = messageAfter;
  messageAfter = null;
  if (after) after();
});

dialogClose.addEventListener("click", () => dialog.close());
function returnTarget() {
  // Menu commands return focus to the map, as on the desktop.
  return returnFocus && document.contains(returnFocus) && !menubar.contains(returnFocus) ? returnFocus : mapEl;
}
let afterCloseFocus = null;
function afterClose(e) {
  // The close event comes after the answer is handled: if the answer opened the box again, as Down's
  // second list does (P3-T6b), the focus stays in it.
  if (e && e.target.open) return;
  if (afterCloseFocus) { const f = afterCloseFocus; afterCloseFocus = null; f(); return; }
  // On a busy page the event comes late, when you may already have gone on, such as to the map: the focus is then left
  // where you put it, or your next keys would go to the place you had left (P6-T62).
  const target = returnTarget(), here = regionOf(document.activeElement);
  if (here && here !== "menu" && document.activeElement !== target) return;
  target.focus();
}
dialog.addEventListener("close", afterClose);
settingsDialog.addEventListener("close", afterClose);
inputDialog.addEventListener("close", afterClose);
layersDialog.addEventListener("close", afterClose);
viewsDialog.addEventListener("close", afterClose);
referenceDialog.addEventListener("close", afterClose);
bookmarkDialog.addEventListener("close", afterClose);
bookmarkManagerDialog.addEventListener("close", afterClose);
packManagerDialog.addEventListener("close", (e) => { packManagerRefresh = null; afterClose(e); });
// The bookmark list dialog opened from the manager returns to it, with the lines counted again; from the Map menu it
// returns to the map (P4-T8e).
bookmarkListDialog.addEventListener("close", (e) => {
  const after = bookmarkListAfter;
  bookmarkListAfter = null;
  if (after) after();
  else afterClose(e);
});
searchDialog.addEventListener("close", afterClose);
treeDialog.addEventListener("close", afterClose);
queryDialog.addEventListener("close", afterClose);
reportDialog.addEventListener("close", afterClose);
// Enter in a settings field presses OK, as on the desktop (web checklist 5).
settingsDialog.addEventListener("keydown", (e) => {
  const el = e.target;
  if (e.key === "Enter" && (el.tagName === "SELECT" || (el.tagName === "INPUT" && el.type !== "file")
      || el.getAttribute("role") === "option") && el.id !== "settings-keys") {   // an earcon in its list (P2-T17p)
    e.preventDefault();
    e.stopPropagation();   // the dialog may close at once; the document handler must not see this Enter as the map's
    $("settings-ok").click();
  }
});

// NVDA's browse mode turns Enter on a check box into a click, so Enter ticked the box instead
// of pressing OK, and the page never saw the key (P2-T17b, web checklist 8.6 and 10.6). Inside
// role="application" NVDA stays in focus mode, as on the map, so Enter and Space reach the page:
// Space ticks, Enter presses OK, and Enter on a button presses that button.
function focusModeBody(box) {
  const body = document.createElement("div");
  body.className = "dialog-body";
  body.setAttribute("role", "application");
  box.replaceChildren(body);
  return body;
}

function button(label, onClick, id) {
  const b = document.createElement("button");
  b.type = "button";
  b.textContent = label;
  if (id) b.id = id;
  b.addEventListener("click", onClick);
  return b;
}

// The settings dialog: a tab list with one page for each group, as on the
// desktop, so it is not one long page (PO feedback on web checklist 2). Left and
// Right move along the tabs; Tab goes into the page. Enter in a field is OK.
async function openSettings() {
  const schema = await client.send({ type: "schema" });
  const body = focusModeBody(settingsDialog);
  const title = document.createElement("h2");
  title.textContent = words.settings_title;
  settingsDialog.setAttribute("aria-label", words.settings_title);
  body.appendChild(title);
  const tablist = document.createElement("div");
  tablist.setAttribute("role", "tablist");
  tablist.setAttribute("aria-label", words.settings_title);
  body.appendChild(tablist);
  const tabs = [], pages = [];
  const addPage = (id, label) => {
    const tab = document.createElement("button");
    tab.type = "button";
    tab.id = `settings-tab-${id}`;
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", `settings-page-${id}`);
    tab.textContent = label;
    const page = document.createElement("div");
    page.id = `settings-page-${id}`;
    page.className = "settings-page";
    page.setAttribute("role", "tabpanel");
    page.setAttribute("aria-labelledby", tab.id);
    const i = tabs.length;
    tab.addEventListener("click", () => choose(i));
    tab.addEventListener("keydown", (e) => {
      const step = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
      if (e.key === "Home" || e.key === "End") { e.preventDefault(); choose(e.key === "Home" ? 0 : tabs.length - 1, true); }
      else if (step) { e.preventDefault(); choose((i + step + tabs.length) % tabs.length, true); }
    });
    tablist.appendChild(tab);
    body.appendChild(page);
    tabs.push(tab);
    pages.push(page);
    return page;
  };
  const choose = (i, focus) => {
    tabs.forEach((tab, k) => {
      tab.setAttribute("aria-selected", String(k === i));
      tab.tabIndex = k === i ? 0 : -1;
      pages[k].hidden = k !== i;
    });
    if (focus) tabs[i].focus();
  };
  const controls = {};
  const ownChanges = new Map();   // your own sound files chosen, kept in the browser only on OK
  const earconValues = {};   // the Earcons tab's values, for every earcon, kept until OK (P2-T17p)
  for (const tab of schema.tabs) {
    const page = addPage(tab.id, tab.label);
    if (tab.earcons) {
      earconsPage(page, tab, schema.values, earconValues, ownChanges);
      continue;
    }
    const groups = {};   // a group of settings shown together, by its name, such as the kinds of stop (P5-T13s)
    for (const f of tab.fields) {
      if (f.kind === "layers") {   // a group of its own, a check box for each layer offered (P5-T13t)
        const control = layerChecks(f, schema.values[f.id]);
        control.dataset.field = f.id;
        control.dataset.kind = f.kind;
        controls[f.id] = control;
        page.appendChild(control);
        continue;
      }
      let into = page;
      if (f.group) {
        if (!groups[f.group]) {
          groups[f.group] = settingsGroup(f.group);
          page.appendChild(groups[f.group]);
        }
        into = groups[f.group];
      }
      const label = document.createElement("label");
      label.textContent = f.label + " ";
      let control;
      if (f.kind === "choice") {
        control = document.createElement("select");
        for (const [value, text] of f.choices) {
          const o = document.createElement("option");
          o.value = value;
          o.textContent = text;
          control.appendChild(o);
        }
        control.value = schema.values[f.id];
      } else if (f.kind === "yes_no") {
        control = document.createElement("input");
        control.type = "checkbox";
        control.checked = !!schema.values[f.id];
      } else if (f.kind === "sound_file") {
        control = soundFileField(f, schema.values[f.id], ownChanges);
      } else {
        control = textField(f, schema.values[f.id]);
      }
      control.dataset.field = f.id;
      control.dataset.kind = f.kind;
      controls[f.id] = control;
      label.appendChild(control);
      into.appendChild(label);
      if (control.extras) into.append(" ", ...control.extras);
      into.appendChild(document.createElement("br"));
    }
    // A setting under a switch is unavailable while the switch is off (P5-T13s).
    for (const f of tab.fields) {
      const sw = f.under && controls[f.under];
      if (!sw || !controls[f.id]) continue;
      const show = () => setCheckAvailable(controls[f.id], sw.checked);
      sw.addEventListener("change", show);
      show();
    }
    // A setting that needs a switch is disabled while the switch is off, and Tab passes over it (P6-T93).
    for (const f of tab.fields) {
      const sw = f.needs && controls[f.needs];
      if (!sw) continue;
      const show = () => {
        for (const c of [controls[f.id], ...(controls[f.id].extras || [])]) c.disabled = !sw.checked;
      };
      sw.addEventListener("change", show);
      show();
    }
  }
  // The keys: one list, a single stop for Tab, and a Change key button, as on the desktop.
  const keys = addPage("keys", words.keys_tab);
  const keyList = document.createElement("select");
  keyList.id = "settings-keys";
  keyList.size = 10;
  keyList.setAttribute("aria-label", words.keys_tab);
  const fillKeys = () => {
    const keep = Math.max(0, keyList.selectedIndex);
    keyList.textContent = "";
    for (const c of schema.keys) {
      const o = document.createElement("option");
      o.textContent = `${c.label}: ${c.key_text || words.no_key}`;
      keyList.appendChild(o);
    }
    keyList.selectedIndex = keep;
  };
  fillKeys();
  const changeKey = async () => {
    const c = schema.keys[keyList.selectedIndex];
    if (!c) return;
    const k = await askKey(c);
    if (k !== null) { c.key = k; c.key_text = await client.send({ type: "key_text", key: k }); fillKeys(); }
    keyList.focus();
  };
  keyList.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); e.stopPropagation(); changeKey(); } });
  // Key maps and key files (P3-T31b). A key map applies at once, as a changed key does; the core says
  // what happened, and a bad key file changes nothing. The list is made again from the core's.
  const keymapLabel = document.createElement("label");
  const keymapBox = document.createElement("select");
  keymapBox.id = "settings-keymap";
  const showKeymaps = () => {
    keymapBox.textContent = "";
    for (const k of schema.keymaps) {
      const o = document.createElement("option");
      o.value = k.id;
      o.textContent = k.label;
      o.selected = k.chosen;
      keymapBox.appendChild(o);
    }
  };
  showKeymaps();
  keymapLabel.append(words.keymap_label + " ", keymapBox);
  const keysMessage = document.createElement("p");
  keysMessage.id = "settings-keys-message";
  keysMessage.setAttribute("role", "status");
  const keysRan = async (name, args) => {
    const { width, height } = mapSize();
    const r = await client.send({ type: "run", commands: [[name, args]], width, height });
    handle(r);
    const said = r.response.announcements.map((a) => a.text).join(" ");
    keysMessage.textContent = said;   // shown, and spoken by handle
    const fresh = await client.send({ type: "schema" });
    schema.keys = fresh.keys;
    schema.keymaps = fresh.keymaps;
    showKeymaps();
    fillKeys();
  };
  keymapBox.addEventListener("change", () => keysRan("keys.keymap", { keymap: keymapBox.value }));
  const saveKeys = async () => {
    const text = await client.send({ type: "key_file" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "application/json" }));
    a.download = words.key_file_name;
    a.click();
    URL.revokeObjectURL(a.href);
  };
  const keyFile = document.createElement("input");
  keyFile.type = "file";
  keyFile.id = "settings-keys-open";
  keyFile.accept = "application/json,.json";
  keyFile.setAttribute("aria-label", words.keys_open);
  keyFile.addEventListener("change", async () => {
    const f = keyFile.files[0];
    if (!f) return;
    let text = "";
    try { text = await f.text(); } catch (e) { /* unreadable: the core says it is not a key file */ }
    keyFile.value = "";
    await keysRan("keys.open", { text });
  });
  keys.append(keymapLabel, document.createElement("br"), keyList, document.createElement("br"),
    button(words.key_change, changeKey, "settings-change-key"),
    button(words.keys_save, saveKeys, "settings-keys-save"), keyFile,
    button(words.keys_reset, () => keysRan("keys.reset", {}), "settings-keys-reset"), keysMessage);
  choose(0);
  const bar = document.createElement("div");
  bar.appendChild(button(words.ok, async () => {
    for (const [event, change] of ownChanges) {
      try {
        if (change) await ownSounds.put(event, change.name, change.bytes);
        else await ownSounds.remove(event);
      } catch (e) { /* no storage, as in private browsing: the default plays and you are told */ }
    }
    if (ownChanges.size) sounds.forgetOwn();
    const values = { ...earconValues };
    for (const [id, control] of Object.entries(controls)) {
      values[id] = control.dataset.kind === "yes_no" ? control.checked
        : control.dataset.kind === "layers" ? control.value()
        : control.dataset.kind === "number" ? Number(control.value) : control.value;
    }
    for (const [id, value] of Object.entries(values)) {
      const same = Array.isArray(value) ? JSON.stringify(value) === JSON.stringify(schema.values[id])
        : value === schema.values[id];
      if (!same) await run("settings.set", { field: id, value });
    }
    settingsDialog.close();
  }, "settings-ok"));
  bar.appendChild(button(words.cancel, () => settingsDialog.close(), "settings-cancel"));
  // Reset all settings comes after Cancel (the PO, 30 November 2026): it closes Settings, then asks.
  bar.appendChild(button(words.reset_settings, () => { settingsDialog.close(); run("settings.reset"); }, "settings-reset"));
  bar.appendChild(button(words.export, exportSettings, "settings-export"));
  const file = document.createElement("input");
  file.type = "file";
  file.accept = "application/json";
  file.setAttribute("aria-label", words.import);
  file.addEventListener("change", () => importSettings(file));
  bar.appendChild(file);
  body.appendChild(bar);
  settingsDialog.showModal();
  tabs[0].focus();
}

// A number or text box in Settings. Arriving with Tab chooses the whole value, so typing replaces
// it (web checklist 8). In a number box Home sets the largest value, as Home is above End on the
// keyboard, and End the smallest, as on the desktop (P2-T17m, desktop checklist 12.4).
function textField(f, value) {
  const control = document.createElement("input");
  control.type = f.kind === "number" ? "number" : "text";
  if (f.kind === "number") {
    control.min = f.min;
    control.max = f.max;
    control.step = f.step || 1;   // the beacon's seconds go in halves (P2-T17m)
    control.addEventListener("keydown", (e) => {
      if ((e.key !== "Home" && e.key !== "End") || e.ctrlKey || e.altKey || e.shiftKey || e.metaKey) return;
      e.preventDefault();
      control.value = e.key === "Home" ? f.max : f.min;
      control.dispatchEvent(new Event("input"));
      control.select();
    });
  }
  control.value = value;
  control.addEventListener("focus", () => control.select());
  return control;
}

// The Earcons tab (P2-T17p; SON-6, SON-7, SON-8, DP163, desktop checklist 10.6): one list of every
// earcon, each with a check box to play it or not; Space ticks it, Enter presses OK. Each item
// takes the focus itself, as the web shell's rule asks. Below the list, one set of controls for
// the earcon chosen in it: its own volume and your own file, whose labels say which earcon they
// are for. What is changed is kept in `values`, for every earcon, until OK.
// A group of settings shown together, named for screen readers by its legend (P5-T13s).
function settingsGroup(name) {
  const box = document.createElement("fieldset");
  box.className = "settings-group";
  const legend = document.createElement("legend");
  legend.textContent = name;
  box.appendChild(legend);
  return box;
}

// A check box that can be unavailable and still be reached by Tab (P5-T13s, ACC-7): aria-disabled, so a screen
// reader says "unavailable", and a click or Space changes nothing. For a setting of layers, each of its check boxes.
function setCheckAvailable(control, on) {
  const boxes = control.dataset.kind === "layers" ? control.querySelectorAll("input[type=checkbox]") : [control];
  for (const box of boxes) {
    if (on) box.removeAttribute("aria-disabled"); else box.setAttribute("aria-disabled", "true");
  }
}
document.addEventListener("click", (e) => {
  const el = e.target;
  if (el && el.matches && el.matches("input[type=checkbox][aria-disabled=true]")) e.preventDefault();
}, true);

// A setting of layers (P5-T13t), such as "Stop beside the road at": a group named by the setting with a check box for
// each layer the core offers. value() is the layers checked, with a layer chosen before that is not offered now, from
// a pack not open, kept. Hidden when nothing is offered.
function layerChecks(f, chosen) {
  const box = settingsGroup(f.label);
  const checks = {};
  for (const [id, name] of f.choices || []) {
    const label = document.createElement("label");
    const check = document.createElement("input");
    check.type = "checkbox";
    check.checked = (chosen || []).includes(id);
    check.dataset.layer = id;
    checks[id] = check;
    label.append(check, " " + name);
    box.append(label, document.createElement("br"));
  }
  box.hidden = !Object.keys(checks).length;
  box.value = () => (chosen || []).filter((id) => !(id in checks))
    .concat(Object.keys(checks).filter((id) => checks[id].checked));
  return box;
}

function earconsPage(page, tab, start, values, ownChanges) {
  const fields = {};
  for (const f of tab.fields) { fields[f.id] = f; values[f.id] = start[f.id]; }
  const heading = document.createElement("div");
  heading.id = "settings-earcons-label";
  heading.textContent = tab.list_label;
  const list = document.createElement("div");
  list.id = "settings-earcons";
  list.className = "earcon-list";
  list.setAttribute("role", "listbox");
  list.setAttribute("aria-labelledby", heading.id);
  const below = document.createElement("div");
  let current = 0;
  const marks = [];
  const options = tab.earcons.map((r, i) => {
    const o = document.createElement("div");
    o.setAttribute("role", "option");
    o.id = `settings-earcon-${r.event}`;
    o.dataset.earcon = r.event;
    const mark = document.createElement("input");   // shown for sighted users; the option says checked
    mark.type = "checkbox";
    mark.tabIndex = -1;
    mark.setAttribute("aria-hidden", "true");
    marks.push(mark);
    o.append(mark, " " + r.label);
    o.addEventListener("click", (e) => { if (e.target === mark) tick(i); show(i, true); });
    list.append(o);
    return o;
  });
  const tick = (i) => {
    const id = tab.earcons[i].on;
    values[id] = !values[id];
    paint(i);
  };
  const paint = (i) => {
    const on = !!values[tab.earcons[i].on];
    options[i].setAttribute("aria-checked", String(on));
    marks[i].checked = on;
    if (i === current) availability();
  };
  // An earcon switched off has its volume and file controls disabled, so Tab goes from the list straight to OK
  // (P6-T89, as on the desktop).
  const availability = () => {
    const off = !values[tab.earcons[current].on];
    below.querySelectorAll("input, button").forEach((c) => { c.disabled = off; });
  };
  const show = (i, focus) => {
    current = i;
    options.forEach((o, k) => {
      o.tabIndex = k === i ? 0 : -1;
      o.setAttribute("aria-selected", String(k === i));
    });
    if (focus) options[i].focus();
    const r = tab.earcons[i];
    below.textContent = "";
    const volume = fields[r.volume], own = fields[r.file];
    const box = textField(volume, values[r.volume]);
    box.dataset.field = r.volume;
    box.dataset.kind = "number";
    box.addEventListener("input", () => { values[r.volume] = Number(box.value); });
    const file = soundFileField(own, values[r.file], ownChanges, (name) => { values[r.file] = name; });
    file.dataset.field = r.file;
    file.dataset.kind = "sound_file";
    for (const [f, control] of [[volume, box], [own, file]]) {
      const label = document.createElement("label");
      label.textContent = f.label + " ";
      label.appendChild(control);
      below.appendChild(label);
      if (control.extras) below.append(" ", ...control.extras);
      below.appendChild(document.createElement("br"));
    }
    availability();
  };
  list.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.altKey || e.metaKey) return;
    const last = options.length - 1;
    const to = { ArrowDown: Math.min(last, current + 1), ArrowUp: Math.max(0, current - 1), Home: 0, End: last }[e.key];
    if (to !== undefined) { e.preventDefault(); show(to, true); }
    else if (e.key === " ") { e.preventDefault(); tick(current); }
  });
  tab.earcons.forEach((_r, i) => paint(i));
  show(0, false);
  page.append(heading, list, below);
}

// Your own sound file for an earcon (P2-T8b, SON-8, DP123): a read-only box with the file's
// name, empty for the default, then Browse and Default. A file that is not a
// WAV sound the browser can play is refused, shown and said. Nothing is kept until OK.
function soundFileField(f, value, ownChanges, onChange = () => {}) {
  const control = document.createElement("input");
  control.type = "text";
  control.readOnly = true;
  control.value = value;
  const picker = document.createElement("input");
  picker.type = "file";
  picker.accept = ".wav,audio/wav,audio/x-wav,audio/wave";
  picker.hidden = true;
  picker.id = `settings-file-${f.earcon}`;
  const message = document.createElement("span");
  message.setAttribute("role", "status");
  message.id = `settings-file-message-${f.earcon}`;
  const choose = button(words.choose_file, () => picker.click(), `settings-choose-${f.earcon}`);
  choose.setAttribute("aria-label", words.choose_file_for.replace("{name}", f.name));
  const useDefault = button(words.use_default, () => {
    control.value = "";
    message.textContent = "";
    ownChanges.set(f.earcon, null);
    onChange("");
    control.focus();
  }, `settings-default-${f.earcon}`);
  useDefault.setAttribute("aria-label", words.use_default_for.replace("{name}", f.name));
  picker.addEventListener("change", async () => {
    const file = picker.files[0];
    picker.value = "";
    if (!file) return;
    const bytes = await file.arrayBuffer();
    let ok = ownSounds.isWav(bytes);
    if (ok) {
      try { await sounds.audio().decodeAudioData(bytes.slice(0)); } catch (e) { ok = false; }
    }
    if (ok) {
      control.value = file.name;
      message.textContent = "";
      ownChanges.set(f.earcon, { name: file.name, bytes });
      onChange(file.name);
    } else {
      message.textContent = words.file_unreadable.replace("{file}", file.name);   // shown and said once
      speak(message.textContent, "assertive");
    }
    choose.focus();
  });
  control.extras = [choose, useDefault, picker, message];   // on the box's line, after its label
  return control;
}

function exportSettings() {
  const blob = new Blob([lastSave || "{}"], { type: "application/json" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "tobymap-settings.json";
  a.click();
  URL.revokeObjectURL(a.href);
}

// A damaged bookmarks file, kept under a free name of its own, so nothing is lost (P4-T8a).
function setAsideBookmarks() {
  try {
    const text = localStorage.getItem(BOOKMARKS_KEY);
    if (text === null) return;
    let aside = `${BOOKMARKS_KEY}-damaged`;
    for (let n = 2; localStorage.getItem(aside) !== null; n++) aside = `${BOOKMARKS_KEY}-damaged-${n}`;
    localStorage.setItem(aside, text);
    localStorage.removeItem(BOOKMARKS_KEY);
  } catch (e) { /* private browsing: nothing is kept */ }
}

async function importSettings(input) {
  const file = input.files[0];
  if (!file) return;
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(JSON.parse(await file.text()))); } catch (e) { return; }
  location.reload();
}

// Press the key you want for a command (ACC-3). Resolves to the key, or null if cancelled.
function askKey(command) {
  return new Promise((resolve) => {
    keyDialog.textContent = "";
    keyDialog.setAttribute("aria-label", command.label);
    const prompt = document.createElement("p");
    prompt.textContent = words.key_prompt;
    const field = document.createElement("input");
    field.type = "text";
    field.readOnly = true;
    field.value = command.key_text || command.key;
    field.setAttribute("aria-label", words.key_field);
    field.id = "key-field";
    const message = document.createElement("p");
    message.id = "key-message";
    message.setAttribute("role", "status");
    keyDialog.dataset.key = command.key;
    const finish = (value) => { keyDialog.close(); resolve(value); };
    const apply = async () => {
      const { width, height } = mapSize();
      const r = await client.send({ type: "run", commands: [["keys.remap", { command: command.name, key: keyDialog.dataset.key }]], width, height });
      const said = r.response.announcements.map((a) => a.text).join(" ");
      if (r.response.settings_changed) { handle(r); finish(keyDialog.dataset.key); }
      else { message.textContent = said; speak(said, "assertive"); field.focus(); }   // shown and spoken (checklist 2.6)
    };
    const bar = document.createElement("div");
    bar.appendChild(button(words.ok, apply, "key-ok"));
    bar.appendChild(button(words.key_clear, () => { keyDialog.dataset.key = ""; field.value = ""; $("key-message").textContent = ""; field.focus(); }, "key-clear"));
    bar.appendChild(button(words.cancel, () => finish(null), "key-cancel"));
    keyDialog.append(prompt, field, message, bar);
    keyDialog.showModal();
    field.focus();
  });
}

function captureKey(e) {
  const field = $("key-field");
  if (document.activeElement !== field) {
    if (e.key === "Tab") trapKeyTab(e);
    return;
  }
  if (e.key === "Tab") return trapKeyTab(e);
  const key = keyName(e);
  e.preventDefault();
  if (key) {
    keyDialog.dataset.key = key;
    field.value = key;
    $("key-message").textContent = "";
    client.send({ type: "key_text", key }).then((text) => { if (keyDialog.dataset.key === key) field.value = text; }).catch(() => {});
  }
}

function trapKeyTab(e) {
  const items = [...keyDialog.querySelectorAll("button, input")];
  const i = items.indexOf(document.activeElement);
  e.preventDefault();
  items[(i + (e.shiftKey ? -1 : 1) + items.length) % items.length].focus();
}

// The status line and the move and zoom buttons (P3-T18). The buttons are made once, from the core's
// list, with tabindex -1; a mouse press does not take the focus, so the map keeps it.
let controlsBuilt = false;
function showControls(c) {
  const box = $("controls");
  box.hidden = !c.show;
  $("status").textContent = c.status;
  $("status").setAttribute("aria-label", c.status_name);
  if (controlsBuilt) {   // named for what the key does now: North or Forward or Up
    for (const b of c.buttons) { const el = $("control-" + b.name); el.textContent = b.label; el.title = b.tooltip; }
    return;
  }
  controlsBuilt = true;
  const row = $("control-buttons");
  row.setAttribute("aria-label", c.group);
  for (const b of c.buttons) {
    const el = document.createElement("button");
    el.type = "button";
    el.id = "control-" + b.name;
    el.tabIndex = -1;
    el.textContent = b.label;
    el.title = b.tooltip;
    el.addEventListener("mousedown", (e) => e.preventDefault());
    el.addEventListener("click", () => run(b.name));
    row.appendChild(el);
  }
}

// Shape mode fills the screen with the map and the Information panel alone (P6-T67): no menu bar, status line,
// buttons or Details, and the browser's own full screen where it allows it. That is done before the core is asked, so
// it fits the view, and says its scale, at the full size. Escape leaves the browser's full screen, which no page can
// stop; shape mode goes on. With no area here, the answer has no shape mode, and the page goes back as it was.
let shapeEntering = false;
function entersShape(name) { return name === "shape.toggle" && !shapeView && !shapeEntering; }
async function enterShape(args) {
  shapeEntering = true;
  try {
    await fillScreen(true);
    return await client.send({ type: "run", commands: [["shape.toggle", args]], ...mapSize() });
  } finally {
    shapeEntering = false;
  }
}

async function fillScreen(on) {
  const page = document.documentElement;
  if (page.classList.contains("shape-full") === on) return;
  page.classList.toggle("shape-full", on);
  if (on) {
    if (document.activeElement === details) mapEl.focus();
    tree.toFirst();   // the panel starts at its first group
  }
  try {
    const asked = on ? page.requestFullscreen?.() : (document.fullscreenElement ? document.exitFullscreen() : null);
    if (asked) await Promise.race([asked, new Promise((done) => setTimeout(done, 1000))]);
  } catch (e) { /* the browser does not allow it: shape mode fills the page */ }
  await new Promise((done) => setTimeout(done, 50));   // the page laid out at its new size
}

// Shape mode (P6-T26): the page filled, and the Information panel hidden when its key hides it.

function applyShape(view) {
  shapeView = view || null;
  if (!shapeEntering) fillScreen(Boolean(shapeView));
  document.title = shapeView ? shapeView.title : words.window_title;
  const hide = Boolean(shapeView && !shapeView.panel);
  const side = $("side");
  if (hide && side.contains(document.activeElement)) mapEl.focus();
  // So the map fills the window (P6-T34). Only what shape mode hid is shown again.
  if (hide !== sideHiddenByShape) { side.hidden = hide; sideHiddenByShape = hide; }
  // A click every second while the shape is worked out (P6-T36): the core says which and how often.
  const busy = shapeView && shapeView.busy;
  if (!busy && busyTimer) { clearInterval(busyTimer); busyTimer = null; }
  else if (busy && !busyTimer) busyTimer = setInterval(() => sounds.play(busy.earcon), busy.every_ms);
}
let busyTimer = null;

function applyWords() {
  document.title = words.window_title;
  treeEl.setAttribute("aria-label", words.panel);
  details.setAttribute("aria-label", words.details);
  $("menubar").setAttribute("aria-label", words.menu_bar);
  dialogClose.textContent = words.close;
}

async function boot() {
  mapArea.hidden = false;
  $("side").hidden = false;
  client.onNotice = (text) => speak(text, "polite");   // the map download's progress
  client.onUpdate = (result) => {   // a pack download that ended, or went wrong and was taken out of use (P4-T6c)
    handle(result);
    if (packManagerRefresh) packManagerRefresh();   // its line follows (P4-T6f)
  };
  const { width, height } = mapSize();
  let saved = "";
  try { saved = localStorage.getItem(STORAGE_KEY) || ""; } catch (e) { saved = ""; }
  let bookmarks = "";
  try { bookmarks = localStorage.getItem(BOOKMARKS_KEY) || ""; } catch (e) { bookmarks = ""; }
  // ?at=43.08,-79.08 in the address starts there instead of the last place (for testing).
  const at = new URLSearchParams(location.search).get("at") || "";
  // ?slowdraw=200 makes every drawing take 200 ms longer, for the held key test only (P2-T14).
  const slowMs = Number(new URLSearchParams(location.search).get("slowdraw")) || 0;
  const result = await client.send({ type: "start", width, height, saved, at, slowMs, system: systemName(), bookmarks });
  registry = result.registry;
  words = result.words;
  client.latestOnly = new Set(registry.latest_only);
  applyWords();
  // A group opened or closed: the core fills only the open groups (P3-T4a, NFR-1).
  // A group or an item opened or closed: the core fills the open groups, and the open items, such as a
  // neighbour in Bordering, which lists the ends of the shared border (P3-T4a, P3-T24f).
  // A subgroup opened or closed is told apart, as the core keeps those and closes a long one (P6-T104).
  const sendOpen = (subgroup = null) => {
    const open = [...tree.openGroups(), ...[...tree.expanded].filter((id) => !id.startsWith("heading:"))];
    client.send({ type: "panel", open, subgroup }).then((r) => { if (r) { learn(r.langs); refreshRegions(r); } }).catch(showError);
  };
  tree = new Tree(treeEl, (id, group) => run("panel.select", { item: id, group }), null, () => sendOpen(),
                  (id, open, group) => sendOpen(id.startsWith("heading:") ? { group, id, open } : null),
                  () => run("panel.go", { click: true }));
  menubar = new MenuBar($("menubar"), registry.menus, runFromMenu, moveRegion, () => mapEl.focus());
  $("loading").remove();
  $("app").removeAttribute("aria-busy");
  // The start is not spoken: the screen reader reads the map's name as the focus arrives, which cut
  // the start off, so "Press F1 for keys" was never heard. The map is named with the start, less the
  // page's title, so it is heard once, in full; leaving the map names it after the place (P2-T17d).
  mapEl.setAttribute("aria-label", result.start_label);
  handle(result, undefined, false, true);
  sounds.preload(result.preload);
  // The map was measured while the loading message still took room: its size now is told before the page is
  // ready, so Nearby lists from the map shown from the start (DP230, NAV-13).
  const sized = mapSize();
  if (sized.width !== width || sized.height !== height) {
    const r = await client.send({ type: "scene", ...sized });
    if (r && r.panel) refreshRegions(r);
    if (r && r.drawing) drawMore();
  }
  mapEl.focus();
  window.tobymap.ready = true;
  keepPacksAtStart();
  voice.start();   // the spatial voice loads in its own worker while you start (P2-T7b)
  voice.setStretcher((samples, rate, factor, pitch) => client.send({ type: "stretch", samples, rate, factor, pitch }));

  let resizeTimer = null;
  new ResizeObserver(() => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
      const size = mapSize();
      if (lastScene && size.width === lastScene.width && size.height === lastScene.height) return;
      client.send({ type: "scene", ...size }).then((r) => {
        if (r && r.panel) refreshRegions(r);   // Nearby follows the map's size (DP230)
        if (r && r.drawing) drawMore();
      }).catch(showError);
    }, 100);
  }).observe(mapArea);
}

boot().catch((error) => {
  showError(error);
  $("loading").textContent = `TobyMap could not start: ${window.tobymap.error}`;
});
