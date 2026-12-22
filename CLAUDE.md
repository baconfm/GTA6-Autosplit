# GTA6-Autosplit · Claude developer guide

**This is Bacon’s GTA VI LiveSplit Companion.** It reads gameplay frames from OBS or a shared window, recognizes mission-specific cues and talks to LiveSplit Desktop over its local TCP server. It does not read game memory. Platinum Router’s counters, checklists and in-browser timer are a different application.

## Get oriented before changing anything

The Windows development checkout is `%USERPROFILE%\Documents\Codex\PlatinumRouter\GTA6-Autosplit`, linked to [baconfm/GTA6-Autosplit](https://github.com/baconfm/GTA6-Autosplit). Run Git commands from inside this directory. The enclosing folder is a separate Git worktree. There are also old trials and a second `GTA6-Autosplit` under `PlatinumRouter-main`. The latter has a much older Git base and local edits. Do not publish from it.

**Handoff snapshot, 22 December 2026**

- The active checkout and its tracking ref `origin/main` reached `ba11bf3`, “Update app.js”. This follows `965375b`, the Daily Driver change in v0.1.13. The installed portable copy in Downloads now reports **v0.1.14**. The other 11 files in the updater allowlist matched this checkout after line-ending normalization. The folder itself is still called `GTA-VI-LiveSplit-Portable-Win64-v0.1.0`.
- **Scan retries are already included.** Bacon’s supplied `Downloads\app.js` was applied verbatim to both source copies. The installed v0.1.14 app.js is also byte-for-byte identical. The change adds 13 lines of scan retry handling. Inspect `git show ba11bf3 -- app.js` before modifying it. Verify the current version on a new machine instead of reapplying a downloaded file.
- The checkout’s `version.txt` reads `0.1.1`. Release packaging stamps the ZIP version. A locally served badge can therefore look old while running newer code. Check the actual file, launch path and `/cues`. Recheck the latest release before assuming these snapshot versions are current.
- The personal Chapter 2 `.lss` in Downloads has 13 rows and lacks **Prepare for Vice City**. The repo template has 14. The updater intentionally preserves personal split files. This is the first thing to check when late Chapter 2 autosplits fail.

## Start the right build

```powershell
Set-Location "$HOME\Documents\Codex\PlatinumRouter\GTA6-Autosplit"
git rev-parse --show-toplevel
git status -sb
git log -1 --oneline
git diff --stat
Get-Content version.txt
python -B -c "import PIL,detectors; print(PIL.__version__,detectors.tesseract())"
& '.\Start Local.cmd'
```

Source needs Python 3.10+, Pillow and Tesseract 5 with English data. For missing Pillow use `python -m pip install Pillow` with the interpreter that launches the app. `Start Local.cmd` prefers `runtime\python.exe`, then `py -3`, then `python`. `detectors.tesseract()` checks the bundled OCR executable, PATH and the Program Files installation. Use `tesseract --list-langs` to check for `eng`. Node is useful for checks. No frontend build is required.

| Purpose | Use |
|---|---|
| Develop or test local changes | `Start Local.cmd` in the development checkout, or `python companion.py`. Both skip updates. |
| Reproduce the runner’s experience | `Start.cmd` in an extracted portable copy. It runs `update.py` before the server. Keep that copy separate. |
| Protect local work | Avoid `Start.cmd` in the source checkout. Its low base version can cause it to install a release over edited files. Inspect the diff before and after any unexpected change. |

Disarm the old page, close its command window and stale tabs before switching builds. One process owns the port. A browser refresh alone does not reload imported Python modules. Use `Get-NetTCPConnection -LocalPort 8796 -State Listen` to identify a listener if needed. Avoid stopping unrelated Python processes.

1. Open a practice copy of the correct `.lss` in LiveSplit Desktop. Select **Control → Start TCP Server**, port **16834**. Keep the route and order consistent with the companion.
2. Open [the companion](http://127.0.0.1:8796/). POST requests require this exact origin. Select the category. Auto resolves the category name and the `Chapter` variable for `Chapters`. Older servers can time out on these queries. Select the specific category manually when the companion cannot identify it.
3. For OBS, enable WebSocket, normally `ws://127.0.0.1:4455`. Select the exact gameplay **Source** name, often `Elgato` here. Use clean gameplay with its HUD and no stream overlay, desktop border or scaling bars added by the capture layout. Enter the password in the UI only. Alternatively choose **Share a window instead**. It should show **Window shared** and **Active**.
4. Save settings, arm once and monitor status. A fresh setup defaults to Chapter 1 with auto-start, first detection and the Gear Up truck backup enabled. `settings.json` is local to that folder. It holds settings and saved orders. The companion does not persist the OBS password there. Switching folders can change these settings.
5. For a safe read-only fingerprint in a second terminal, run the following. Expect 31 cues, 30 segment IDs and a Daily Driver end cue of 30 for this revision. Both v0.1.13 and v0.1.14 have those counts.

```powershell
$base = 'http://127.0.0.1:8796'
$r = Invoke-RestMethod "$base/cues"
$r.cues.Count
$r.segments.Count
$r.events.'Daily Driver'
(Invoke-WebRequest "$base/app.js" -UseBasicParsing).Content.Contains('Scan failed, retrying.')
```

The last check should be true for the v0.1.14 retry build. A tab still executing an old module needs to be reloaded.

## How a split happens

| File | Responsibility |
|---|---|
| `route.py` | `CUES` pairs detector labels with region names. `SEGMENTS` gives stable mission IDs. `MISSION_EVENTS` assigns starts and ends. `PRIMING_CUES` defines prerequisites. `PROFILES` defines orders, fixed manuals and tails. |
| `route-editor.js` | Restores and validates saved order, renders the list, inserts fixed positions and resolves `plan(order, position)` for the active row. |
| `index.html`, `app.js` | Controls, category, LiveSplit polling, capture, crop/scaling, confirmation, priming, backups, disarming, status and retry handling. |
| `obs.js`, `regions.js` | OBS WebSocket operations and source screenshots. Region coordinates are fractions `[x,y,width,height]` of the full gameplay image. |
| `companion.py` | Loopback HTTP server, browser launch, settings, cue data, scan dispatch, OCR and guarded LiveSplit commands. The server explicitly lists the JS files it serves. |
| `detectors.py` | Pillow reference templates, similarity scores, HUD color masks, OCR helpers and text matching. |
| `debug.js` | Recent browser log, filtering and redaction. Timestamps are ISO UTC. Only the latest 150 lines are kept. |
| `update.py`, `build_release.py`, `.github/workflows/release.yml` | Update validation, packaging and public deployment. |

### Mission semantics

LiveSplit owns timer phase and current **zero-based row**. A mission owns its start and end signals. For a numeric active row, `plan.end` belongs to that row and `plan.start` belongs to the **next** row. An explicit end is primary. A next start can advance into that mission if its predecessor is still active. If the timer already advanced, seeing that title cannot finish the mission it just started.

Example: With Coffee Break active, the choice menu ends it. If that menu was missed, the AFTERNOON DELIGHT title can advance into Afternoon Delight. Once Afternoon Delight is active, its title does nothing. That row ends manually. Preserve this distinction in both routing and UI descriptions.

- Keep three different numbers separate. In standalone Chapter 2, position **4** is Daily Driver, its segment ID is **29**, and its end cue ID is **30**. The ordinary endpoint is `/scan/4/30` and confirmation adds `/confirm`. Never assume the cue ID equals the segment ID.
- Keep existing indices stable. Append new entries instead of renumbering. Stored mission orders refer to `SEGMENTS`, while `MISSION_EVENTS` refers to `CUES`. Several dispatch paths still use numeric cue IDs directly. ID 0 is valid.
- `profile.order` is the movable prefix. `fixedManual` inserts Just a Scratch at index 7. `chapter2Order` is a fixed suffix containing numeric IDs, manual strings and a leading null for the Multi boundary. `profile.manual` holds trailing manual rows. A manual entry must be promoted to a numeric segment to acquire an automatic end in the current design.
- The current model handles a configured order. It does **not** infer arbitrary free routing or reorder LiveSplit dynamically. Different routes require matching split layouts and explicit testing. Chapter 2 has no editable prefix in this version.

## Default run reference

The tables describe what advances each active row. “Next title” identifies a start owned by the mission being entered. Manual rows are deliberate unless a new cue is agreed.

### Lucia%, Chapter 1 and Multichapter

With auto-start enabled, the initial **Skip** prompt starts these profiles. It is separate from the later primed Prologue Skip. Lucia% has rows 1–7 below, then Feng Shui, then a manual Coming Home finish on the white screen. Chapter 1 has all 22 rows. Multi uses the chapter boundary described below.

| Row | Active mission | Advance when |
|---|---|---|
| 1 | Prologue | Prime on **Grab the cash**, then the next Skip. GONE FISHING title is the fallback in the default order. No Paradise cue. |
| 2 | Gone Fishing | Chuck’s Gun Shop caller name. No title prerequisite after Prologue already split. |
| 3 | Gear Up | Ammu-Nations stock tutorial, with optional “Get in Cal’s truck” backup. |
| 4 | Unwanted Attention | Leave When Ready. |
| 5 | Pipeworks | Mandy’s Rent. |
| 6 | Lab Fees | Stash bag → Brian’s Lockup. Boutique message is the backup. |
| 7 | Hey Arnold | Strength Workout. |
| 8 | Just a Scratch | Manual. |
| 9 | Island Dreams | Prime on escorting the bachelor party to the boat, then + $400. |
| 10 | Feng Shui | Hamlet Correctional caller name. |
| 11 | Coming Home | Donnie in Chapter 1 or Multi. Lucia% finishes manually. |
| 12 | Clean Up After Donnie | Stash bag → Donnie’s Trailer. |
| 13 | Buck Me | Jason, need you down at the marina. |
| 14 | Down To Earth | SBW off Sunbelt Highway. |
| 15 | Clear Skies | Lucia’s yacht party message. |
| 16 | Day Release | Next title SWAMPED. |
| 17 | Swamped | Mention Brian’s Retirement. |
| 18 | Done Gone | Prime on Pack Donnie’s belongings, then Brian Bucked You $200. |
| 19 | Recalibration | Next title TOURIST TRAP only. Skip was removed. |
| 20 | Tourist Trap | Next title HOME SWEET HOME. |
| 21 | Home Sweet Home | Next title DISCHARGE TIME. |
| 22 | Discharge Time | Manual for Chapter 1. In Multi, Map updated advances into Just Moved in. |

The template `Grand Theft Auto VI - Chapter I.lss` has historical spelling differences such as `Prolouge`, `Pipework` and `Hey Arnold!`. Most routing is positional. Avoid global exact-name comparisons without handling these cases.

### Chapter 2

**Map updated** alone starts a reset Chapter 2 timer when auto-start is enabled. In Multi the same cue advances the running timer at index 21. Motel-sign priming and the fire extinguisher were retired after unreliable trials. Do not restore them as requirements. The UI can also start tracking a manually started timer.

| Row | Active mission | Advance when |
|---|---|---|
| 1 | Just Moved in | Next title GIRLS’ TRIP. |
| 2 | Girls’ Trip | Next title MOSES alone. |
| 3 | Moses | **Scooter Bros Installed** notification. Require both text lines. |
| 4 | Overnight Charges | Retrieved Boxing Glove Pendant. Clean capture verification is still useful. |
| 5 | Daily Driver | **’82 Crawler → Moses** handoff. Require Daily Driver as the current LiveSplit name. |
| 6 | How Do I Look? | Next title SLAM DUNK. |
| 7 | Slam Dunk | Manual. |
| 8 | New Look | Next title BREAKFAST RUN. |
| 9 | Breakfast Run | Manual. |
| 10 | Coffee Break ($15k) | At least two of Bowling Alley, Pawn Shop and Mud Club. Next title AFTERNOON DELIGHT is a fallback. |
| 11 | Afternoon Delight | Manual. |
| 12 | Prepare for Vice City | Next title CHECKING OUT. |
| 13 | Checking Out | Next title WELCOME TO VICE CITY. |
| 14 | Welcome To Vice City | Manual chapter finish. |

For a personal legacy layout, back it up and work on a copy. Insert **Prepare for Vice City** directly between **Afternoon Delight** and **Checking Out** in LiveSplit if absent. Verify PB, comparisons, icons and history before adopting the copy. Never replace a personal `.lss` with the blank template to fix a missing row. The UI checks the current name for the two final title transitions. A mismatch suppresses those cues. The server also checks Daily Driver’s name, ignoring case and surrounding whitespace. Multi needs a combined LiveSplit layout with 36 rows. No combined template is bundled.

## Capture, confirmation and failure recovery

1. `app.js` reads `/status` or `/status?category=1`. Auto mode waits for a supported category and sends `X-Expected-Profile`. A miss can reuse status for up to 100 ms. Generation and route revision checks discard stale work. Keep cancellation, pause, category switching and timer reset in the test plan.
2. OBS `GetSourceScreenshot` supplies a single source frame. Window share uses the video element. Most OBS captures are 1600 px wide. Tested regions can request JPEG at quality 95. Map updated uses 1280 px JPEG at 90. Unsupported JPEG falls back to PNG. Leave color-sensitive and untested crops lossless. The saved OBS snapshot is native resolution.
3. Canvas crops and preprocesses before posting PNG to Python. Reproduce the actual scale, threshold and region when testing. `mapFrame` is special and uses a 232 × 40 reference area at (2224, 368) on a 2560 × 1440 frame. The regular image and text paths use different preprocessing. Keep `imageRegions`, `jpegRegions` and the text-detail filter consistent.
4. Image scans target 30 passes/s, regular active scans 15, with a 220 ms idle delay. Capture, OCR and network latency count toward each pass. These are targets, not measured FPS or CPU use. No overlapping scans. Avoid running Tesseract for every mission on every frame.
5. On ordinary scans, first detection allows same-pass confirmation. With it disabled, most cues need consecutive matches. Skip, Gone Fishing and Chuck’s have special handling. Priming still applies. Track backup confirmations separately. A mission start should never cause two splits if its title persists.
6. `companion.py` validates the request and locks the TCP interaction. It rechecks timer phase and index before sending `split`, checks the expected profile where provided, and verifies the returned index. `starttimer` requires a reset timer. Do not retry a timer command blindly after a lost response. Re-read state first.
7. The v0.1.14 `app.js` patch catches errors inside the scan loop, clears match history and cached status, shows **Retrying**, then waits 250 ms. Disarming invalidates the run. An OBS socket that is no longer open propagates the error. A window share ending uses the track’s `ended` handler. Some status failures are handled separately by `liveStatus()`. The patch does not add a timeout for a request that never settles. It catches persistent errors too. Its log timestamp resets on each error, so continuous failures can be quiet after the first line. Watch the page status.
8. Recovery (22 December 2026, unreleased) checks one of the next three `recoveryRegions` cues about every 400 ms, also on manual rows. Two sightings at least 300 ms apart post `/scan/recover/<active row>/<later row>/<cue>/confirm`. The server sends `skipsplit` up to the later row, checks the row name where one is supplied, sends `unsplit` for each skip if it differs, then splits. Leave repeatable cues such as caller names, rent, workouts and + $400 out of `recoveryRegions`.
9. Hidden tabs slow `setTimeout` and `canvas.toBlob` to about one per second. Use `wait()` and `canvasPng()` in the scan loop.
10. `detectors.matches()` tolerates one to three wrong letters in cues of 11 or more letters. Shorter cues must match exactly.

**Important endpoint distinction.** Regular `/scan/<position>/<cue>` without `/confirm` is recognition only. Special `/scan/chapter2/start`, `/scan/chapter2/split` and `/scan/prologue/skip/<position>` can act directly. Do offline detector tests or mock LiveSplit instead of posting test frames into a real run.

## Diagnose a miss before tuning thresholds

- Check the served build, active profile, exact segment, saved order, capture label, source and HUD settings. Only one companion should be armed. A stale server and a newer browser module can give inconsistent behavior.
- Keep the run moving with a manual split when necessary. Note the manual action and approximate time. In the debug log a new `[LiveSplit] Running · position …` line alone cannot prove automatic detection. Look for `[Split] … LiveSplit advanced` or a chapter start confirmation. The UI logs positions from 1. The API uses zero-based indices.
- Expand Debug logs, enable raw reads before reproducing, and copy a short interval. Compare UTC logs with the recording’s actual timezone, start and elapsed time. Protect passwords, local paths and unrelated video. Capture clean gameplay with **Save OBS frame** if possible. Test nearby frames without the cue, a look-alike, an obscured HUD and the whole visible cue duration.
- Girls’ Trip is a useful regression case. The title flashes white and settles to pink. The latest detector has both appearances and translated-crop checks. The local recording `2026-12-21 20-57-20.mkv`, if retained under `E:\Runs`, showed the title around 3:46–3:50 from the beginning of the file. The replay check used 224–242 s at 4 samples/s and a bottom-right area beginning at (2316, 1358) in a 2560 × 1440 recording. That larger inspection area is different from the detector’s exact crop. Earlier tests matched all 16 visible samples at each of four simulated widths after tuning. This is a regression example, not independent evidence for all runners.
- Daily Driver uses the lower portion of the vehicle name plus the full arrow and destination because some layouts obscure the top left of the notice. “Moses” by itself is insufficient. Verify that Moses, other vehicle handoffs and a lone arrow remain negative. The two-line Scooter Bros notice belongs only to Moses.
- Prior screenshot checks and stubbed timers are development evidence. No permanent screenshot fixture suite is bundled in this checkout. Repeat live tests of the retry patch, alternative HUDs, manual changes, the pendant, Daily Driver and the late Chapter 2 transitions before calling them reliable. Record evidence separately for OBS and window share.

## Changing a cue

1. Establish which mission owns the start or end, the category, any prime, and the intended behavior if LiveSplit was advanced manually. Obtain clean positives and negatives.
2. Add or reuse a normalized region in `regions.js`. Append the label and region to `CUES`, attach the ID in `MISSION_EVENTS` and check the route entry. Keep `.lss` row order and fixed manual positions aligned. Avoid shifting saved IDs.
3. Implement detection in `detectors.py` and dispatch in `companion.py`. Choose a specific template for stable artwork or a constrained OCR rule for changing text. Test shape, color, partial visibility and false positives. Update the frontend preprocessing and timing lists if needed.
4. Confirm route display, status text, logging, primary/backup behavior, stale-frame handling and no duplicate on the next row. If changing a prime, check both `PRIMING_CUES` and server endpoint restrictions.
5. Keep `README.md` and `README.txt` consistent. Older runner notes focus on Lucia% and omit some name guards. Use the actual profile, mission plan and server checks for the current behavior.

## Offline smoke test

Run this from the source checkout in PowerShell with Python, Pillow and recent Node. It checks syntax and the real route planner with a minimal DOM stub. It does not open a port, send commands or access recordings. The v0.1.14 baseline is `31 30 21 35` followed by four OK lines. The last two values are the zero-based chapter boundary and maximum scan position count. Change expected values deliberately when the layout changes.

```powershell
git status -sb
python -B -c "import ast,pathlib,companion,route; [ast.parse(p.read_text(encoding='utf-8-sig')) for p in pathlib.Path('.').glob('*.py')]; print(len(route.CUES),len(route.SEGMENTS),companion.CHAPTER_BOUNDARY,companion.SCAN_POSITIONS)"
if ($LASTEXITCODE) { throw 'Python check failed' }
Get-ChildItem -File *.js | ForEach-Object {
    node --check $_.FullName
    if ($LASTEXITCODE) { throw "Syntax failed in $($_.Name)" }
}
git -c core.whitespace=cr-at-eol diff --check
@'
import {execFileSync} from "node:child_process";
import assert from "node:assert/strict";
import {routeEditor} from "./route-editor.js";
const code = "import route as r,json;print(json.dumps(dict(cues=r.CUES,segments=r.SEGMENTS,events=r.MISSION_EVENTS,profiles=r.PROFILES,primingCues=r.PRIMING_CUES)))";
const data = JSON.parse(execFileSync("python", ["-B","-c",code], {encoding:"utf8"}));
const el = () => ({dataset:{},append(){},replaceChildren(){},setAttribute(){}});
global.document = {createElement:el,getElementById:el};
for (const [key, profile] of Object.entries(data.profiles)) {
  const ui = routeEditor(data,profile);
  const order = ui.order();
  const plans = order.map((_,i) => ui.plan(order,i));
  const find = name => plans.find(p => p.name === name);
  assert.equal(order.length + profile.manual.length,
    {lucia:9,chapter1:22,chapter2:14,multi:36}[key]);
  for (const p of plans) for (const id of [p.start,p.end]) {
    if (typeof id === "number") assert.ok(data.cues[id]);
  }
  if (key !== "chapter2") {
    assert.equal(find("Prologue").end,"cashSkip");
    assert.equal(find("Prologue").start,0);
    assert.equal(find("Gone Fishing").end,1);
  }
  if (profile.chapter2Order) {
    assert.equal(find("Just Moved in").start,20);
    assert.equal(find("Moses").end,29);
    assert.equal(find("Daily Driver").end,30);
    assert.equal(find("Coffee Break ($15k)").end,25);
    assert.equal(find("Coffee Break ($15k)").start,26);
    assert.equal(find("Afternoon Delight").start,undefined);
    assert.equal(find("Prepare for Vice City").start,27);
    assert.equal(find("Checking Out").start,28);
    assert.equal(ui.plan(order,order.length).end,undefined);
  }
  console.log(key,"OK");
}
'@ | node --input-type=module -
if ($LASTEXITCODE) { throw 'Route check failed' }
```

For scan-loop changes also simulate one failed request followed by success, OBS disconnect, a stopped share, a route change while waiting and a response lost after a successful split. Check that the next timer state is fetched and that no stale confirmation advances a second row. The supplied retry patch passed simulated OBS retry, window retry, closed socket and disarm checks. A full live session is still outstanding.

## Publication and updater

**A push to `main` publishes to runners automatically**, including a documentation-only push. Keep experiments on a branch and local handoff notes out of a release unless Bacon requests publication. Do not create a tag or upload a source ZIP by hand for the normal release process.

- `.github/workflows/release.yml` runs syntax checks and calls `build_release.py`. It finds the highest semantic version among tags and the base version file, normally increments the patch, or reuses the highest tag if already on HEAD. It stamps both archives. Keep the `launch` release and its original `GTA-VI-LiveSplit-Portable-Win64-v0.1.0.zip` available. The builder checks its hash and reuses the Windows runtime and OCR.
- The two required assets are `GTA-VI-LiveSplit-AppUpdate.zip` and `GTA-VI-LiveSplit-Portable-Win64-vX.Y.Z.zip`. The app updater checks GitHub’s latest release, version, digest, size and the exact allowlist in `update.FILES`. The patch limit is 5 MiB. Preserve compatibility with already-installed updaters. Adding a new required file to the patch can cause older versions to reject the whole archive.
- App updates leave settings, `.lss` files, runtime, OCR, launcher and updater in place. `Start Local.cmd` is tracked in source and is outside the current portable builder’s file list. A runner needing a new split template must get it separately from the portable ZIP and preserve their own history.
- If an update appears stuck, close the running companion first. `update.py` checks whether port 8796 is occupied. Inspect `update-repo.txt`, launch output, the latest **release** and both assets. Compare installed files and restart the correct process. A tag or commit alone does not deliver an update.
- After an authorized release, check [Actions](https://github.com/baconfm/GTA6-Autosplit/actions/workflows/release.yml) and [the latest release](https://github.com/baconfm/GTA6-Autosplit/releases/latest). Verify a clean portable install and an upgrade on disposable copies. Preserve the runner’s own Downloads setup.
