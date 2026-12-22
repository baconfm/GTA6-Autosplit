import { regions } from "./regions.js";
import { obsMessage, digest, obsFrame } from "./obs.js";
import { debug, resetDebugState } from "./debug.js";
import { routeEditor } from "./route-editor.js";

const $ = id => document.getElementById(id);
const video = $("video");
const canvas = document.createElement("canvas");
const ctx = canvas.getContext("2d");
const route = await request("/cues").catch(error => {
  debug("Setup", "Could not load the route. " + error.message);
  $("status").textContent = "Could not load the route. Restart Start.cmd and refresh.";
  $("connect").disabled = $("start").disabled = true;
  throw error;
});
const {cues} = route;
const autoStart = $("auto-start");
const firstDetection = $("first-detection");
const recoverMissed = $("recover-missed");
const gearTruck = $("gear-truck");
const hudColors = $("hud-colors");
if (!route.autoStart) {
  autoStart.disabled = true;
  $("settings-status").textContent = "Auto-start requires the updated companion server. Restart Start.cmd from the current folder and refresh.";
  debug("Setup", $("settings-status").textContent);
}
debug("Setup", `Loaded ${cues.length} automatic cues.`);
let stream, obs, obsSource, generation = 0, pendingScan;

// Browsers slow page timers to about one per second in a hidden tab. Worker timers keep their pace.
const waiting = new Map();
let waitId = 0;
let timerWorker;
try {
  timerWorker = new Worker(URL.createObjectURL(new Blob(
    ["onmessage = ({data: [id, ms]}) => setTimeout(() => postMessage(id), ms);"], {type: "text/javascript"})));
  timerWorker.onmessage = ({data}) => {
    waiting.get(data)?.();
    waiting.delete(data);
  };
  timerWorker.onerror = () => {
    timerWorker = undefined;
    debug("Setup", "Background timer unavailable. Keep this window visible during runs.");
    for (const resolve of waiting.values()) resolve();
    waiting.clear();
  };
} catch {
  timerWorker = undefined;
  debug("Setup", "Background timer unavailable. Keep this window visible during runs.");
}
function wait(ms) {
  return new Promise(resolve => {
    if (!timerWorker) return void setTimeout(resolve, ms);
    waiting.set(++waitId, resolve);
    timerWorker.postMessage([waitId, ms]);
  });
}

// canvas.toBlob also waits about a second in a hidden tab, so encode directly.
function canvasPng() {
  const data = atob(canvas.toDataURL("image/png").split(",")[1]);
  return new Blob([Uint8Array.from(data, letter => letter.charCodeAt(0))], {type: "image/png"});
}

let audio;
function prepareSound() {
  // Browsers only allow sound after a click, so call this from the arm buttons.
  try {
    audio ??= new AudioContext();
    void audio.resume().catch(() => {});
  } catch {
    debug("Setup", "Warning sound unavailable.");
  }
}
function warningSound() {
  if (audio?.state !== "running") return;
  for (const [offset, pitch] of [[0, 880], [.2, 660], [.4, 880]]) {
    const tone = audio.createOscillator();
    const volume = audio.createGain();
    tone.frequency.value = pitch;
    volume.gain.value = .15;
    tone.connect(volume).connect(audio.destination);
    tone.start(audio.currentTime + offset);
    tone.stop(audio.currentTime + offset + .15);
  }
}
function connectionStatus(id, state, message) {
  const indicator = $(id);
  if (indicator.dataset.state === state && indicator.textContent === message) return;
  indicator.dataset.state = state;
  indicator.textContent = message;
}

async function liveStatus() {
  const path = category.value === "auto" ? "/status?category=1" : "/status";
  return request(path).catch(error => ({error: error.message, detail: error.detail, index: -1}));
}

function showLiveStatus(state) {
  const phases = {NotRunning: "Timer reset", Running: "Running", Paused: "Paused", Ended: "Finished"};
  connectionStatus("live-status", state.error ? "error" : "ok",
    state.error ? "Unavailable · TCP 16834" : "Connected · " + (phases[state.phase] || state.phase));
}

async function checkIdleLiveSplit() {
  if (!$("connect").disabled) {
    const run = generation;
    const mode = category.value;
    const state = await liveStatus();
    if (run === generation && mode === category.value && !$("connect").disabled) {
      showLiveStatus(state);
      applyAutoCategory(state);
    }
  }
  setTimeout(checkIdleLiveSplit, 3000);
}

function hasTextLikeDetail() {
  const {width, height} = canvas;
  const pixels = ctx.getImageData(0, 0, width, height).data;
  const light = (x, y) => {
    const i = (y * width + x) * 4;
    return (pixels[i] + 2 * pixels[i+1] + pixels[i+2]) / 4;
  };
  for (let y = 2; y < height - 2; y += 2) {
    let edges = 0;
    for (let x = 1; x < width - 1; x++) {
      const current = light(x, y);
      const previous = light(x - 1, y);
      if (Math.max(current, previous) >= 145 && Math.abs(current - previous) >= 45 && ++edges >= 6) return true;
    }
  }
  return false;
}
function disarm(message = "Disarmed", obsFailed = false) {
  debug("Capture", message);
  generation++;
  pendingScan?.abort();
  stream?.getTracks().forEach(track => track.stop());
  obs?.close();
  obs = null;
  $("capture-label").textContent = "OBS";
  connectionStatus("obs-status", obsFailed ? "error" : "idle", obsFailed ? "Connection failed" : "Disconnected");
  video.srcObject = null;
  video.hidden = true;
  $("start").disabled = false;
  $("connect").disabled = false;
  $("stop").disabled = true;
  $("snapshot").disabled = true;
  $("status").textContent = message;
}
async function request(path, options) {
  const response = await fetch(path, options);
  const result = await response.json().catch(() => {
    throw Error(`Invalid response from ${path} (HTTP ${response.status}).`);
  });
  if (!response.ok) {
    const error = Error(result.error || `Companion request failed (HTTP ${response.status}).`);
    error.detail = result.detail;
    throw error;
  }
  return result;
}
let saved;
try {
  saved = await request("/settings");
  if (typeof saved?.obsUrl === "string") $("obs-url").value = saved.obsUrl;
  if (typeof saved?.obsSource === "string") $("obs-source").value = saved.obsSource;
  if ([...hudColors.options].some(option => option.value === saved?.hudColors)) hudColors.value = saved.hudColors;
} catch (error) {
  debug("Settings", error.message);
  $("settings-status").textContent = error.message;
}
autoStart.checked = Boolean(route.autoStart) && (saved?.autoStart ?? true) === true;
gearTruck.checked = (saved?.gearTruck ?? true) === true;
firstDetection.checked = (saved?.firstDetection ?? true) === true;
recoverMissed.checked = Boolean(route.recovery) && (saved?.recoverMissed ?? true) === true;
recoverMissed.disabled = !route.recovery;
const category = $("category");
const profiles = route.profiles;
const orders = {lucia: saved?.missionOrder, chapter1: saved?.chapter1MissionOrder,
  // Older multichapter orders included the retired sign cue.
  multi: Array.isArray(saved?.multiMissionOrder) ? saved.multiMissionOrder.filter(id => id !== 20) : undefined};
category.add(new Option("Auto · use LiveSplit category", "auto"));
for (const [id, profile] of Object.entries(profiles)) category.add(new Option(profile.label, id));
category.value = saved?.profile === "auto" || Object.hasOwn(profiles, saved?.profile) ? saved.profile : "chapter1";
category.disabled = false;
let editor;
let activeProfile;
let routeRevision = 0;
function selectProfile(profile) {
  activeProfile = profile;
  routeRevision++;
  editor = routeEditor(route, profiles[profile], orders[profile], async missionOrder => {
    category.disabled = true;
    try {
      await request("/settings", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({profile, missionOrder})
      });
      orders[profile] = missionOrder.slice();
      routeRevision++;
    } finally {
      category.disabled = false;
    }
  });
  $("route-status").textContent = "";
}
function applyAutoCategory(state) {
  if (category.value !== "auto") return;
  const detected = profiles[state.profile];
  if (detected && activeProfile !== state.profile && !category.disabled) selectProfile(state.profile);
  const message = state.error ? "Waiting for LiveSplit to report its category."
    : detected ? "LiveSplit category · " + detected.label
    : (state.category || "Unknown LiveSplit category") + " · choose a category manually to arm autosplits.";
  if ($("category-status").textContent !== message) $("category-status").textContent = message;
}
category.onchange = () => {
  routeRevision++;
  if (category.value === "auto") {
    $("category-status").textContent = "Reading category from LiveSplit…";
  } else {
    selectProfile(category.value);
    $("category-status").textContent = "Manual selection · " + profiles[category.value].label;
  }
};
selectProfile(category.value === "auto" ? "lucia" : category.value);
if (category.value !== "auto") $("category-status").textContent = "Manual selection · " + profiles[category.value].label;
void checkIdleLiveSplit();
$("save-settings").onclick = async () => {
  try {
    await request("/settings", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        obsUrl: $("obs-url").value, obsSource: $("obs-source").value, autoStart: $("auto-start").checked,
        profile: category.value, hudColors: hudColors.value, gearTruck: gearTruck.checked,
        firstDetection: firstDetection.checked, recoverMissed: recoverMissed.checked
      })
    });
    $("settings-status").textContent = "Saved to settings.json.";
    debug("Settings", "Saved settings.");
  } catch (error) {
    debug("Settings", error.message);
    $("settings-status").textContent = error.message;
  }
};
const ACTIVE_SCAN_PERIOD_MS = 1000 / 15;
const FAST_SCAN_PERIOD_MS = 1000 / 30;
// Keep color-sensitive, OCR and unverified crops lossless.
const jpegRegions = new Set(["skip", "girls_trip", "moses", "slam_dunk", "breakfast_run",
  "checking_out", "welcome_vice_city", "swamped", "gone_fishing"]);
const imageRegions = new Set([...jpegRegions, "daily_driver", "scooter_bros", "coffee_choices", "afternoon_delight"]);
const IDLE_SCAN_DELAY_MS = 220;
const MIN_SCAN_DELAY_MS = 5;

function waitForNextScan(passStartedAt, {active, fast}) {
  // Count capture, LiveSplit status and OCR toward the normal scan interval.
  // Never overlap passes or try to catch up after a slow frame.
  const period = fast ? FAST_SCAN_PERIOD_MS : ACTIVE_SCAN_PERIOD_MS;
  const delay = active || fast
    ? Math.max(fast ? 1 : MIN_SCAN_DELAY_MS, period - (performance.now() - passStartedAt))
    : IDLE_SCAN_DELAY_MS;
  return wait(delay);
}

// Only cues that belong to one mission may skip ahead. Caller names, rent, workouts and cash can repeat.
const recoveryRegions = new Set(["ammu", "stash", "marina", "yacht", "swamped", "retirement", "bucked", "tourist",
  "mission_title", "girls_trip", "moses", "scooter_bros", "pendant", "daily_driver", "slam_dunk", "breakfast_run",
  "afternoon_delight", "checking_out", "welcome_vice_city"]);
// These rows are missing or renamed in some split files, so the server checks their name before splitting.
const namedRows = new Set(["Daily Driver", "Prepare for Vice City", "Checking Out"]);
const RECOVERY_PERIOD_MS = 400;
const RECOVERY_CONFIRM_MS = 300;
const RECOVERY_LOOKAHEAD = 3;

function recoveryTargets(order, position) {
  const targets = [];
  for (let row = position + 1; row < order.length && targets.length < RECOVERY_LOOKAHEAD; row++) {
    const {name, end, start} = editor.plan(order, row);
    const cueId = [end, start].find(id => typeof id === "number" && recoveryRegions.has(cues[id][1]));
    if (cueId !== undefined) targets.push({row, name, cueId, region: cues[cueId][1]});
  }
  return targets;
}

const whiteTextRegions = new Set(["phone", "strength", "island", "donnie", "stash", "ammu", "bucked"]);
function drawCrop(source, region, {scale, filterWhite}) {
  const width = source.videoWidth || source.naturalWidth;
  const height = source.videoHeight || source.naturalHeight;
  const [x, y, w, h] = regions[region];
  canvas.width = Math.min(1600, Math.round(width * w * scale));
  canvas.height = Math.round(canvas.width * height * h / (width * w));
  ctx.drawImage(source, x * width, y * height, w * width, h * height, 0, 0, canvas.width, canvas.height);
  if (!filterWhite) return;
  const frame = ctx.getImageData(0, 0, canvas.width, canvas.height);
  for (let i = 0; i < frame.data.length; i += 4) {
    const value = Math.min(frame.data[i], frame.data[i+1], frame.data[i+2]) >= 175 ? 0 : 255;
    frame.data[i] = frame.data[i+1] = frame.data[i+2] = value;
  }
  ctx.putImageData(frame, 0, 0);
}
function cropSettings(region) {
  const filterWhite = whiteTextRegions.has(region);
  const scale = ["tourist", "mission_title", "retirement", "pendant", "skip"].includes(region) ? 3
    : filterWhite || ["leave", "boutique", "marina", "sunbelt", "yacht"].includes(region) ? 2 : 1;
  return {scale, filterWhite};
}

function mapFrame(source) {
  const width = source.videoWidth || source.naturalWidth;
  const height = source.videoHeight || source.naturalHeight;
  canvas.width = 232;
  canvas.height = 40;
  ctx.drawImage(source, 2224 * width / 2560, 368 * height / 1440,
    232 * width / 2560, 40 * height / 1440, 0, 0, 232, 40);
  return canvasPng();
}

async function scan(run) {
  let scannedRevision = -1;
  let previousTarget;
  let previousMatch = false;
  let previousBackupMatch = false;
  let startedOnSkip = false;
  let cashSeen = false;
  let primedPosition;
  let lastPhase;
  let lastOcrAt = -Infinity;
  let lastRawAt = -Infinity;
  let cachedStatus;
  let jpegSupported = true;
  async function captureFrame(jpegWidth) {
    if (!obs) return video;
    if (!jpegWidth || !jpegSupported) return obsFrame(obs, obsSource);
    const socket = obs;
    try {
      return await obsFrame(socket, obsSource, false, jpegWidth);
    } catch (error) {
      if (run !== generation || socket !== obs) throw error;
      jpegSupported = false;
      debug("Capture", "OBS JPEG unavailable. Using PNG.");
      return obsFrame(socket, obsSource);
    }
  }
  let lastRecoveryAt = -Infinity;
  let recoveryTurn = 0;
  let recoveryHit;
  const blockedRecovery = new Set();
  function nextRecovery(state, order) {
    const now = performance.now();
    if (!recoverMissed.checked || !state.ready || cashSeen) {
      recoveryHit = undefined;
      return;
    }
    if (recoveryHit?.position !== state.index || recoveryHit.revision !== routeRevision) recoveryHit = undefined;
    // See the cue twice, a moment apart, before skipping anything.
    if (recoveryHit) return now - recoveryHit.at >= RECOVERY_CONFIRM_MS ? recoveryHit.target : undefined;
    if (now - lastRecoveryAt < RECOVERY_PERIOD_MS) return;
    const targets = recoveryTargets(order, state.index)
      .filter(target => !blockedRecovery.has(`${state.index}:${target.row}`));
    return targets[recoveryTurn++ % targets.length];
  }
  // Returns true when the pass must be abandoned because the timer or route changed.
  async function recover(target, state, order, revision, source) {
    const stale = () => run !== generation || revision !== routeRevision;
    const confirming = recoveryHit !== undefined;
    source ??= await captureFrame(jpegRegions.has(target.region) ? 1600 : 0);
    if (stale()) return true;
    drawCrop(source, target.region, cropSettings(target.region));
    const body = canvasPng();
    const headers = {"Content-Type": "image/png", "X-HUD-Colors": hudColors.value};
    if (category.value === "auto") headers["X-Expected-Profile"] = activeProfile;
    if (namedRows.has(target.name)) headers["X-Expected-Split"] = target.name;
    pendingScan = new AbortController();
    let result;
    try {
      result = await request(`/scan/recover/${state.index}/${target.row}/${target.cueId}${confirming ? "/confirm" : ""}`,
        {method: "POST", headers, body, signal: pendingScan.signal});
    } finally {
      lastRecoveryAt = performance.now();
      recoveryHit = undefined;
    }
    if (stale()) return true;
    if (!result.match) return false;
    if (result.blocked) {
      blockedRecovery.add(`${state.index}:${target.row}`);
      debug("Recovery", `${cues[target.cueId][0]} seen, but LiveSplit has no "${target.name}" row there. Nothing was changed.`);
      return true;
    }
    if (!result.split) {
      recoveryHit = {position: state.index, revision, target, at: performance.now()};
      return false;
    }
    const missed = [];
    for (let row = state.index; row < target.row; row++) missed.push(editor.plan(order, row).name);
    warningSound();
    cashSeen = previousMatch = previousBackupMatch = false;
    primedPosition = undefined;
    $("status").textContent = `Missed split skipped · ${missed.join(", ")}`;
    debug("Recovery", `${cues[target.cueId][0]} matched. Skipped ${missed.join(", ")} and split ${target.name}.`);
    return true;
  }
  let lastErrorAt = -Infinity;
  while (run === generation) {
    try {
    const passStartedAt = performance.now();
    const mode = category.value;
    const revisionBeforeStatus = routeRevision;
    // After a miss, reuse status briefly. The server rechecks the timer on every hit.
    const reuse = cachedStatus && cachedStatus.revision === routeRevision && cachedStatus.mode === mode
      && passStartedAt < cachedStatus.until;
    const state = reuse ? cachedStatus.state : await liveStatus();
    const statusUntil = reuse ? cachedStatus.until : passStartedAt + 100;
    cachedStatus = undefined;
    if (run !== generation) return;
    if (revisionBeforeStatus !== routeRevision) continue;
    showLiveStatus(state);
    applyAutoCategory(state);
    const revision = routeRevision;
    if (mode === "auto" && (state.error || state.profile !== activeProfile)) {
      $("status").textContent = state.error ? "Preview only · " + state.error
        : "Preview only · waiting for a supported LiveSplit category.";
      previousMatch = previousBackupMatch = false;
      await waitForNextScan(passStartedAt, {active: false, fast: false});
      continue;
    }
    const order = editor.order();
    const profile = profiles[activeProfile];
    const fixedManual = new Map(profile.fixedManual ?? []);
    if (scannedRevision !== revision) {
      scannedRevision = revision;
      previousMatch = previousBackupMatch = cashSeen = false;
      primedPosition = undefined;
      debug("Category", profile.label);
      debug("Route", order.map((id, position) => id === null ? fixedManual.get(position) : typeof id === "string" ? id : route.segments[id]).join(" → "));
    }
    if (!state.error) lastPhase = state.phase;
    if (state.phase === "NotRunning") blockedRecovery.clear();
    const entry = order[state.index];
    const plan = editor.plan(order, state.index);
    let wrongRow = false;
    // Older Chapter 2 files omit Prepare for Vice City. Never advance out of Checking Out on its own title.
    if (["Checking Out", "Welcome To Vice City"].includes(plan.next) && (state.name || "").trim().toLowerCase() !== plan.name.toLowerCase()) {
      plan.name = state.name;
      delete plan.start;
      wrongRow = true;
    }
    const hasEnd = typeof plan.end === "number";
    const cueId = hasEnd ? plan.end : plan.start ?? null;
    const cue = cues[cueId];
    const activeScan = state.ready && Boolean(cue);
    if (!state.error && (plan.end !== "cashSkip" || state.phase === "NotRunning")) cashSeen = false;
    if (!state.error && (state.index !== primedPosition || ["NotRunning", "Ended"].includes(state.phase))) {
      primedPosition = undefined;
    }
    const watchingPrologue = route.prologueSequence && state.ready && plan.end === "cashSkip";
    debug("LiveSplit", state.error ? [state.error, state.detail].filter(Boolean).join(" ")
      : `${state.phase} · ${state.index < 0 ? "no active split" : "position " + (state.index + 1)}${cue ? " · " + cue[0] : ""}`,
      {changeOnly: true});
    const chapterStart = activeProfile === "chapter2" && state.phase === "NotRunning" && autoStart.checked;
    const transition = activeProfile === "multi" && state.ready && state.index === order.length - profile.chapter2Order.length;
    if (!state.error && (chapterStart || transition)) {
      const later = nextRecovery(state, order);
      if (later && await recover(later, state, order, revision)) continue;
      $("status").textContent = "Watching for Map updated";
      const source = await captureFrame(1280);
      if (run !== generation) return;
      if (revision !== routeRevision) continue;
      const body = await mapFrame(source);
      if (run !== generation) return;
      if (revision !== routeRevision) continue;
      const headers = {"Content-Type": "image/png"};
      if (mode === "auto") headers["X-Expected-Profile"] = activeProfile;
      const action = chapterStart ? "start" : "split";
      pendingScan = new AbortController();
      const result = await request("/scan/chapter2/" + action,
        {method: "POST", headers, body, signal: pendingScan.signal});
      if (run !== generation) return;
      if (revision !== routeRevision) continue;
      if (result.match) {
        debug("Chapter 2", result.text + (result.started ? " · started" : result.split ? " · split" : " · timer changed"));
      }
      $("ocr").textContent = result.text;
      if (!result.match) cachedStatus = {state, revision, mode, until: statusUntil};
      await waitForNextScan(passStartedAt, {active: true, fast: true});
      continue;
    }
    const previewIndex = cue ? state.index : 0;
    const watchingSkip = activeProfile !== "chapter2" && autoStart.checked && lastPhase === "NotRunning";
    const backupCue = cueId === 4
      ? {region: "boutique", scale: 2, headers: {"X-Lab-Fees": "boutique"}, label: "Boutique message"}
      : cueId === 2 && gearTruck.checked
        ? {region: "truck", scale: 1, headers: {"X-Gear-Up": "truck"}, label: "Get in Cal's truck"}
        : null;
    const backups = backupCue ? [backupCue] : [];
    if (hasEnd && plan.start != null) {
      const [label, region] = cues[plan.start];
      backups.push({label, region, scale: ["tourist", "mission_title"].includes(region) ? 3 : 1,
        target: "/scan/" + state.index + "/" + plan.start});
    }
    const prime = route.primingCues?.[cue?.[1]];
    const watchingPrime = prime && state.index !== primedPosition;
    const cueName = watchingPrime ? prime[1]
      : cue?.[1] === "bucked" ? "Brian Bucked You $200" : cue?.[0];
    const captureRegion = watchingSkip ? "skip" : watchingPrime ? prime[0] : cue ? cue[1] : cues[0][1];
    const target = watchingSkip ? "/scan/skip" : watchingPrime ? `/scan/prime/${cue[1]}` : `/scan/${previewIndex}/${cueId ?? 0}`;
    const canConfirm = watchingSkip ? !startedOnSkip : activeScan && !watchingPrime;
    const singleMatch = firstDetection.checked;
    const scanKey = `${target}:${captureRegion}`;
    if (scanKey !== previousTarget) previousMatch = false;
    if (scanKey !== previousTarget || !backups.length || !canConfirm) previousBackupMatch = false;
    previousTarget = scanKey;
    $("status").textContent = state.error ? "Preview only · " + state.error
      : activeProfile === "chapter2" && state.phase === "NotRunning" ? "Start Chapter 2 manually in LiveSplit"
      : watchingSkip ? "Watching for the Skip prompt"
      : state.phase !== "Running" ? "Preview only · waiting for LiveSplit to start or resume."
      : !cue && !watchingPrologue ? "Split manually · " + (plan.name || fixedManual.get(state.index) || entry || state.name || profile.manual[state.index - order.length]?.[0] || "active split")
      : watchingPrologue ? "Prologue · watching for " + (cashSeen ? "Skip" : "Grab the cash") + (cue ? " or " + cue[0] : "")
      : (hasEnd ? plan.name + " end" : plan.next + " start") + " · " + cueName
        + (hasEnd && plan.start != null ? " or " + plan.next + " start" : "");
    if (!cue && !watchingPrologue && (activeProfile === "chapter2" || state.phase === "Running")) {
      previousMatch = false;
      const later = (obs || video.videoWidth) && !wrongRow ? nextRecovery(state, order) : undefined;
      if (later && await recover(later, state, order, revision)) continue;
      await waitForNextScan(passStartedAt, {active: false, fast: false});
      continue;
    }
    if (obs || video.videoWidth) {
      debug("HUD colors", hudColors.value, {changeOnly: true});
      const scanHeaders = {"Content-Type": "image/png", "X-HUD-Colors": hudColors.value};
      if (mode === "auto") scanHeaders["X-Expected-Profile"] = activeProfile;
      const useJpeg = jpegRegions.has(captureRegion) && (!watchingPrologue || cashSeen)
        && backups.every(item => jpegRegions.has(item.region));
      const later = watchingSkip || wrongRow ? undefined : nextRecovery(state, order);
      const frameSource = await captureFrame(useJpeg ? 1600 : 0);
      if (run !== generation) return;
      if (revision !== routeRevision) continue;
      const width = frameSource.videoWidth || frameSource.naturalWidth;
      const height = frameSource.videoHeight || frameSource.naturalHeight;
      // A lossless frame suits every cue. A JPEG frame only suits the regions checked with it.
      if (later && await recover(later, state, order, revision,
          useJpeg && !jpegRegions.has(later.region) ? undefined : frameSource)) continue;
      if (watchingPrologue) {
        const [x, y, w, h] = regions[cashSeen ? "skip" : "cash"];
        const scale = cashSeen ? 3 : 1;
        debug("Prologue crop", `${cashSeen ? "Skip" : "Grab the cash"} · ${width} × ${height} frame · crop at ${Math.round(x * width)}, ${Math.round(y * height)} · ${Math.round(w * width)} × ${Math.round(h * height)}`, {changeOnly: true});
        canvas.width = Math.round(width * w * scale);
        canvas.height = Math.round(height * h * scale);
        ctx.drawImage(frameSource, x * width, y * height, w * width, h * height,
          0, 0, canvas.width, canvas.height);
        const frame = canvasPng();
        pendingScan = new AbortController();
        const path = cashSeen ? `/scan/prologue/skip/${state.index}` : "/scan/prologue/cash";
        const result = await request(path, {
          method: "POST", headers: scanHeaders, body: frame, signal: pendingScan.signal
        });
        if (run !== generation) return;
        if (revision !== routeRevision) continue;
        if (result.split) {
          cashSeen = previousMatch = false;
          $("status").textContent = "Split recorded · Prologue";
          debug("Split", `Position ${state.index + 1} · Prologue · Skip after Grab the cash.`);
          continue;
        }
        if (!cashSeen && result.match) {
          cashSeen = true;
          debug("Prologue", "Grab the cash matched. Waiting for the next Skip prompt.");
        }
      }
      if (watchingPrologue && !cue) {
        await waitForNextScan(passStartedAt, {active: true, fast: cashSeen});
        continue;
      }
      const region = regions[captureRegion];
      if (!region) throw Error("The companion server and page are out of sync. Restart Start.cmd and refresh.");
      const [x,y,w,h] = region;
      debug("Frame", `${width} × ${height} · ${captureRegion} crop at ${Math.round(x*width)}, ${Math.round(y*height)} · ${Math.round(w*width)} × ${Math.round(h*height)}`, {changeOnly: true});
      drawCrop(frameSource, captureRegion, watchingSkip ? {scale: 3, filterWhite: true}
        : watchingPrime ? {scale: 2, filterWhite: false} : cropSettings(captureRegion));
      if ((watchingSkip || (!watchingPrime && !["daily_driver", "scooter_bros", "welcome_vice_city", "checking_out", "afternoon_delight", "coffee_choices", "breakfast_run", "slam_dunk", "pendant", "moses", "girls_trip", "gone_fishing", "ammu", "leave", "boutique", "strength", "island", "donnie", "stash", "marina", "sunbelt", "yacht", "swamped", "retirement", "tourist", "mission_title", "bucked"].includes(captureRegion)
          && performance.now() - lastOcrAt < 2000)) && !hasTextLikeDetail()) {
        previousMatch = false;
        if (watchingSkip && startedOnSkip) {
          startedOnSkip = false;
          debug("Start", "Skip cleared. Autostart is ready again.");
        }
        $("ocr").textContent = "Frame skipped · no text-like detail.";
        debug("Detector", "Frame skipped · no text-like detail.", {changeOnly: true});
        await waitForNextScan(passStartedAt, {active: activeScan, fast: watchingSkip});
        continue;
      }
      lastOcrAt = performance.now();
      const frame = canvasPng();
      pendingScan = new AbortController();
      const confirm = canConfirm && (singleMatch || watchingSkip || cueId === 0 || cueId === 1 || previousMatch);
      let result = await request(target + (confirm ? "/confirm" : ""), {
        method:"POST", headers:scanHeaders, body:frame, signal: pendingScan.signal
      });
      if (run !== generation) return;
      if (revision !== routeRevision) continue;
      previousMatch = !watchingSkip && canConfirm && result.match && !result.split;
      let matchedCue = cueName;
      const lastBackup = previousBackupMatch;
      previousBackupMatch = false;
      for (const backupCue of backups) {
        if (!canConfirm || result.match) break;
        const backupTarget = backupCue.target ?? target;
        const [tx, ty, tw, th] = regions[backupCue.region];
        canvas.width = Math.round(width * tw * backupCue.scale);
        canvas.height = Math.round(height * th * backupCue.scale);
        ctx.drawImage(frameSource, tx * width, ty * height, tw * width, th * height,
          0, 0, canvas.width, canvas.height);
        const backupFrame = canvasPng();
        const backup = await request(backupTarget + (singleMatch || lastBackup === backupTarget ? "/confirm" : ""), {
          method: "POST", headers: {...scanHeaders, ...backupCue.headers},
          body: backupFrame, signal: pendingScan.signal
        });
        if (run !== generation) return;
        if (revision !== routeRevision) continue;
        previousBackupMatch = backup.match && !backup.split && backupTarget;
        if (backup.match) {
          result = backup;
          matchedCue = `${backupCue.label} (backup)`;
        }
      }
      if (watchingPrime && state.ready && result.match) {
        primedPosition = state.index;
        debug("Detector", `${prime[1]} matched. Watching the next cue for ${route.segments[cueId]}.`);
      }
      $("ocr").textContent = result.match ? result.text
        : $("raw").checked ? result.text || "Frame received · no readable text."
        : "Frame received · expected cue absent.";
      debug("Detector", result.started ? "Start confirmed."
        : result.split ? "Split confirmed."
        : watchingSkip && result.match ? (canConfirm ? "Skip matched · LiveSplit was no longer reset." : "Skip is still visible.")
        : result.match ? (canConfirm ? "Cue matched · waiting for confirmation." : "Cue matched in preview.")
        : result.text ? "Frame checked · cue absent." : "Frame checked · no readable text.", {changeOnly: true});
      if ($("raw").checked && result.text && performance.now() - lastRawAt >= 1000) {
        debug("Raw read", result.text);
        lastRawAt = performance.now();
      }
      if (watchingSkip && startedOnSkip && !result.match) {
        startedOnSkip = false;
        debug("Start", "Skip cleared. Autostart is ready again.");
      }
      if (!result.match && canConfirm && !state.error) {
        cachedStatus = {state, revision, mode, until: statusUntil};
      }
      if (result.started) {
        startedOnSkip = true;
        lastPhase = "Running";
        $("status").textContent = "LiveSplit started · Skip prompt";
        debug("Start", "LiveSplit started on the Skip prompt.");
      }
      if (result.split) {
        cashSeen = false;
        primedPosition = undefined;
        $("status").textContent = "Split recorded · " + matchedCue;
        debug("Split", `Position ${state.index + 1} · ${matchedCue} · LiveSplit advanced.`);
      }
    } else {
      previousMatch = false;
      previousBackupMatch = false;
    }
    await waitForNextScan(passStartedAt, {
      active: activeScan,
      fast: watchingSkip ? !startedOnSkip : activeScan && imageRegions.has(captureRegion)
    });
    } catch (error) {
      // One slow or failed request must not end a run. A lost capture still disarms.
      if (run !== generation) return;
      if (obs && obs.readyState !== WebSocket.OPEN) throw error;
      previousMatch = previousBackupMatch = false;
      cachedStatus = undefined;
      $("status").textContent = "Retrying · " + error.message;
      if (performance.now() - lastErrorAt > 5000) debug("Capture", "Scan failed, retrying. " + error.message);
      lastErrorAt = performance.now();
      await wait(250);
    }
  }
}
$("start").onclick = async () => {
  prepareSound();
  $("start").disabled = true;
  $("connect").disabled = true;
  const run = ++generation;
  $("capture-label").textContent = "Window share";
  connectionStatus("obs-status", "pending", "Choose a window…");
  resetDebugState();
  debug("Capture", "Requesting window share.");
  try {
    const shared = await navigator.mediaDevices.getDisplayMedia({video:true,audio:false});
    if (run !== generation) {
      shared.getTracks().forEach(track => track.stop());
      return;
    }
    stream = shared;
    stream.getVideoTracks()[0].addEventListener("ended", () => disarm("Gameplay share ended."));
    video.srcObject = stream;
    await video.play();
    if (run !== generation) return;
    video.hidden = false;
    $("capture-label").textContent = "Window shared";
    connectionStatus("obs-status", "ok", "Active");
    debug("Capture", "Window share started.");
    $("stop").disabled = false;
    await scan(run);
  } catch (error) {
    if (run === generation) disarm(error.message);
  }
};
$("connect").onclick = async () => {
  prepareSound();
  obsSource = $("obs-source").value.trim();
  if (!obsSource) {
    $("status").textContent = "Enter the exact OBS source name.";
    debug("OBS", "Capture source name missing.");
    return;
  }
  $("start").disabled = $("connect").disabled = true;
  $("stop").disabled = false;
  $("status").textContent = "Connecting to OBS…";
  connectionStatus("obs-status", "pending", "Connecting…");
  const run = ++generation;
  resetDebugState();
  debug("OBS", "Connecting to WebSocket.");
  let receivedFrame = false;
  try {
    const socket = new WebSocket($("obs-url").value.trim());
    obs = socket;
    socket.addEventListener("close", () => {
      if (run === generation) connectionStatus("obs-status", "error", "Disconnected");
    });
    const hello = await obsMessage(socket, 0);
    const auth = hello.authentication;
    const authentication = auth ? await digest(await digest($("obs-password").value + auth.salt) + auth.challenge) : undefined;
    if (run !== generation) return;
    const identified = obsMessage(socket, 2);
    socket.send(JSON.stringify({op: 1, d: {rpcVersion: 1, authentication}}));
    await identified;
    if (run !== generation) return;
    debug("OBS", "Connected. Requesting the first source frame.");
    await obsFrame(socket, obsSource);
    if (run === generation) {
      receivedFrame = true;
      connectionStatus("obs-status", "ok", "Connected · " + obsSource);
      debug("OBS", "First source frame received.");
      $("snapshot").disabled = false;
      await scan(run);
    }
  } catch (error) {
    if (run === generation) disarm(error.message, !receivedFrame || obs?.readyState !== WebSocket.OPEN);
  }
};
$("stop").onclick = () => disarm();
$("snapshot").onclick = async () => {
  const socket = obs;
  if (!socket) return;
  $("snapshot").disabled = true;
  try {
    const image = await obsFrame(socket, obsSource, true);
    if (socket !== obs) return;
    const link = document.createElement("a");
    link.href = image.src;
    link.download = "lucia-obs-" + Date.now() + ".png";
    link.click();
    debug("OBS", "Saved a native-resolution source frame.");
  } catch (error) {
    if (socket === obs) {
      $("ocr").textContent = error.message;
      debug("OBS", "Could not save frame. " + error.message);
    }
  } finally {
    if (socket === obs) $("snapshot").disabled = false;
  }
};
