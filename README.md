# GTA VI Lucia% LiveSplit Companion

The companion watches your gameplay for eight Lucia% cues and advances LiveSplit. You can start the timer manually or opt into starting on the **Skip** prompt. The final white-screen split is manual.

## Portable ZIP on 64-bit Windows

Right-click the ZIP, choose **Extract All**, and open the extracted folder. The portable ZIP includes Python, Pillow, and English Tesseract OCR. Follow **Connect and run** below. You need LiveSplit Desktop and either OBS or a gameplay window you can share.

## First-time setup for the source ZIP on Windows(only needed if you do not use Portable Zip)

1. Right-click the downloaded companion ZIP, choose **Extract All**, and open the extracted folder. Keep `Start.cmd` and the other files together.
2. Install **Python 3.10 or later**. If the Python download installs the Python Install Manager, open PowerShell and run `py install 3.13`. With a traditional Python installer, enable **Add python.exe to PATH** if offered. Close and reopen PowerShell after installation. [Python for Windows](https://www.python.org/downloads/windows/)
3. In PowerShell, check Python and install **Pillow** with the following commands. The last line should print a version number.

   ```powershell
   py -3 --version
   py -3 -m pip install Pillow
   py -3 -c "import PIL; print(PIL.__version__)"
   ```

   If `py -3 --version` fails but `python --version` works, replace `py -3` with `python` on all three lines.
4. Install **Tesseract 5** using the **UB Mannheim Windows installer** linked in the Tesseract documentation. Keep English language data enabled and use the standard `C:\Program Files\Tesseract-OCR` location if possible. Verify that `eng` appears in the list. [Tesseract Windows installation](https://tesseract-ocr.github.io/tessdoc/Installation.html#windows)

   ```powershell
   & "C:\Program Files\Tesseract-OCR\tesseract.exe" --list-langs
   ```

   If your installer used a different folder, add that folder to your Windows **Path**, reopen PowerShell, and run `tesseract --list-langs`.
5. Install **LiveSplit Desktop** and **OBS Studio** if you don’t already have them. OBS Studio 28 and later includes the WebSocket server. [LiveSplit download](https://livesplit.org/downloads/) · [OBS download](https://obsproject.com/download) · [OBS WebSocket setup](https://obsproject.com/kb/remote-control-guide)

## Automatic updates

`Start.cmd` checks the latest public GitHub release for the repository in `update-repo.txt`. A newer release with a verified app update is applied before the companion opens. If GitHub is unavailable, the installed copy can still open. To run without update checks, clear `update-repo.txt`.

Existing installs keep settings, split files, Python, and OCR during updates. New runners should download the Portable Win64 ZIP from the latest release.

## Publishing an update

Commit and push to `main` in GitHub Desktop. Every push to `main` triggers a public release. Use another branch for work in progress. GitHub Actions checks the code, increments the highest patch version, stamps `version.txt` inside both ZIPs, and publishes them together. No version edit, tag, or manual upload is needed. The source checkout keeps its base version.

Keep the original `launch` release and its v0.1.0 portable ZIP available. The build verifies its checksum and reuses the bundled Python and OCR files. For build errors, see [Publish companion](https://github.com/baconfm/GTA6-Autosplit/actions/workflows/release.yml).

## Connect and run

1. Keep the companion folder together. Open the included [Lucia%.lss](Lucia%25.lss) in LiveSplit, or use your own splits in the same order. The companion uses split positions, so you can name them however you like. Using your own file keeps your PB and history.
2. Right-click LiveSplit and select **Control → Start TCP Server**. Leave it on port **16834**.
3. In OBS, confirm gameplay is visible. Open **Tools → WebSocket Server Settings**, check **Enable WebSocket server**, and leave the port at **4455**. If authentication is enabled, use **Show Connect Info** to find the password.
4. Double-click `Start.cmd` and leave the command window open. The browser should open to `http://127.0.0.1:8796/`. Leave **OBS URL** at `ws://127.0.0.1:4455` for the default local setup. Copy the exact name from the OBS **Sources** list into **Source name**. For example, replace **Elgato** with **Capture Card** if that is what your OBS source is called. If **Enable Authentication** is unchecked in OBS, leave **OBS password** blank. Otherwise, enter the WebSocket password. Click **Connect OBS and arm**.
5. Keep the page open and start LiveSplit manually or use the optional start below. **Watching for** means the companion is looking for a cue. **Preview only** means it can read frames while automatic splitting is disabled.

To start automatically, enable **Auto-start LiveSplit** and arm capture before the opening prompt. For Lucia%, Chapter 1 and Multichapter, one image match of **Skip** in the bottom-right crop starts it. The start detector runs without Tesseract. Use **Save settings** to remember the toggle, OBS address, and source name in `settings.json`. Enter the OBS password when connecting.

To use window capture, skip the OBS WebSocket setup and click **Share a window instead**. Select the gameplay window or an OBS projector. Gameplay can be windowed. It should fill the captured frame, with the bottom-right **Skip** prompt visible.

Under HUD color adjustments, pick the mode shown in the game's UI settings or leave Auto to check both pink and yellow objective highlights. This setting applies to Grab the cash and Get in Cal's truck. Click Save settings to remember it.

## First practice run

1. Arm capture with LiveSplit reset. With autostart enabled, the page should say **Watching for the Skip prompt**. Load the run and bring up the opening **Skip** prompt. A successful start logs **LiveSplit started on the Skip prompt**.
2. Reach Grab the cash, then bring up the next Skip prompt. LiveSplit should advance past Prologue. If either cue is missed, the bottom-right GONE FISHING title can still split Prologue. If Prologue has already split, the companion watches for Chuck’s Gun Shop without requiring this title.
3. To retry after an automatic start, reset LiveSplit and let the companion see a frame with **Skip** off-screen before bringing the prompt back. Look for **Skip cleared. Autostart is ready again** in **Debug logs**.

## Split order

Set **Category** to **Auto** to follow the LiveSplit category, or select a category manually. You can change categories and save mission order changes while capture stays armed. Click **Save settings** to remember the selection. Open the corresponding split file in LiveSplit. Chapter 1 uses [Grand Theft Auto VI - Chapter I.lss](Grand%20Theft%20Auto%20VI%20-%20Chapter%20I.lss) and defaults to **Pipework before Lab Fees**. Split **Just a Scratch** manually. **Island Dreams** waits for **Escort the bachelor party to the boat**, then splits on the right-side **+ $400** notification, followed by **Feng Shui**. **Coming Home** splits on the bottom-right **Donnie** call. **Clean Up After Donnie** splits on **Stash bag → Donnie's Trailer**. **Buck Me** splits on Brian's marina message at the start of **Down to Earth**. **Down to Earth** splits on Donnie's **SBW off Sunbelt Highway** message at the start of **Clear Skies**. **Clear Skies** splits on Lucia's yacht-party message at the start of **Day Release**. **Day Release** splits when the bottom-right **SWAMPED** title appears, even without the Skip prompt. **Swamped** splits on the upper-right **Mention Brian's Retirement** prompt to move to **Done Gone**. **Done Gone** waits for **Pack Donnie’s belongings**, then splits on Brian’s **Bucked You $200** notification. **Recalibration** ends on the **Tourist Trap** title alone, **Tourist Trap** ends on the **Home Sweet Home** title, and **Home Sweet Home** ends on the **Discharge Time** title. Finish **Discharge Time** manually. Each category saves its mission order separately.

For standalone Chapter 1, finish Discharge Time manually. In Multichapter, use the Chapter 1 order followed by Chapter 2. Map updated splits Discharge Time into Just Moved in. For standalone Chapter 2, open [Grand Theft Auto VI - Chapters (Chapter 2).lss](Grand%20Theft%20Auto%20VI%20-%20Chapters%20%28Chapter%202%29.lss) in LiveSplit. Enable auto-start and arm capture with LiveSplit reset before Map updated appears. The first matching notification starts the timer. Just Moved in splits on the bottom-right GIRLS' TRIP title. Girls' Trip splits on the MOSES title alone. Moses ends on the bottom-right Scooter Bros Installed notification. Overnight Charges splits on the right-side Retrieved Boxing Glove Pendant notification. Daily Driver ends on the ’82 Crawler → Moses notification while Daily Driver is active. How Do I Look? ends on the SLAM DUNK title. Split Slam Dunk manually. New Look ends on the BREAKFAST RUN title. Split Breakfast Run manually. Coffee Break ends when two of the three location labels match (Bowling Alley, Pawn Shop, Mud Club). The AFTERNOON DELIGHT title starts Afternoon Delight if Coffee Break is still active. Once LiveSplit reaches Afternoon Delight, that title cannot split it again. Finish Afternoon Delight manually. With Prepare for Vice City active, the CHECKING OUT title starts Checking Out. Older split files need Prepare for Vice City inserted immediately before Checking Out. While Checking Out is active, the bottom-right WELCOME TO VICE CITY title starts Welcome to Vice City. Finish the chapter manually. Auto reads the Chapter variable for the Chapters category. If your server cannot report it, select Chapter 2 manually. Existing installations can get the split file from the portable ZIP. Auto recognizes Chapter 2, Chapter II, Multichapter and Chapter 1 & 2.

Fresh installs default to Chapter 1 with Skip autostart, first-detection splits, and the Gear Up truck backup enabled. HUD colors default to Auto. Saved choices override these defaults. Both bundled routes put Pipework before Lab Fees.

| Active LiveSplit segment | Split cue |
| --- | --- |
| Prologue | **Grab the cash**, then the next **Skip** prompt. Bottom-right **GONE FISHING** title as a fallback. |
| Gone Fishing | **Chuck’s Gun Shop** caller name |
| Gear Up | **Ammu-Nations** stock tutorial. **Get in Cal’s truck** can also trigger the split when the Gear Up backup is enabled. |
| Unwanted Attention | **Leave when ready** objective |
| Pipeworks | **Mandy’s Rent** |
| Lab Fees | **Stash bag → Brian’s Lockup**. The **Dropped that stuff from the boutique** message is the backup. |
| Hey Arnold | **Strength Workout** |
| Feng Shui | **Hamlet Correctional** caller name |
| Coming Home | Manual split on the final white screen |

Enable Split on first detection in Run settings to skip the second match. Multi-step cues still require their earlier cue. Click Save settings to remember the option.

## Practice and troubleshooting

- Practice with your own capture before a timed run. Most automatic splits require two consecutive matches. The Gone Fishing title fallback can split Prologue on one image match. Chuck's Gun Shop can split Gone Fishing on one full caller-name match. If a cue appears briefly, leave it visible for about a second while testing. **Leave when ready** has been confirmed in a live practice pass. Several other cues have screenshot checks, and **Mandy’s Rent** and **Strength Workout** still need live calibration.
- If a cue appears on the wrong split, compare your segment order against the table. **Gear Up** is third, directly before **Unwanted Attention**. Extra or missing splits shift the cues.
- If `Start.cmd` reports `No module named 'PIL'`, repeat the Pillow install with the same Python command used above. If OCR fails with a Tesseract error, run the language check and make sure `eng` is listed.
- If OBS connects but LiveSplit stays in preview or the log reports a TCP timeout, confirm **Control → Start TCP Server** is enabled on port **16834**. A timeout can delay detection. If OBS itself fails to connect, verify port **4455**, the password, and the exact source name.
- If a cue misses, use your normal LiveSplit split hotkey. Expand **Debug logs** and click **Copy log** to share the recent OBS, LiveSplit, and detection events. Enable **Include raw OCR guesses** before reproducing the miss to log what the detector reads. With OBS connected, click **Save OBS frame** while the cue is on screen to save the source at its native resolution.
- **Recover after a missed split** is on by default. While a split is active, the companion also watches for the next three distinctive cues in your order. Seeing one twice skips the missed rows in LiveSplit, splits the right one and plays a warning sound. Skipped rows have no time. Turn it off if you do missions in a different order from your split file.
- The browser can be covered or minimized while armed. Scanning keeps its normal pace.
- For an `app.js` hotfix, click **Save settings**, close the companion command window and browser tab, and replace `app.js` in the folder beside `Start.cmd`. Double-click `Start.cmd` and reconnect. If you see **HTTP 400** from `/scan/skip`, use the latest full ZIP so the server and page are from the same build.

## Future cue candidates

- **Just a Scratch** · The left-side tutorial says **“Call Joey from your Contacts”** and mentions having the **Ganado repaired or delivered**. The panel runs from approximately **(43, 383)** to **(595, 542)** on the **2560 × 1440** reference and **(32, 287)** to **(446, 407)** at **1920 × 1080** with the same framing. The normalized crop is `[0.017, 0.266, 0.216, 0.110]` in `[x, y, width, height]` order. Verify when this prompt appears and whether it repeats before choosing a split point.

[LiveSplit server reference](https://github.com/LiveSplit/LiveSplit#the-livesplit-server)

## Editing the companion

- `route.py` holds the split order and expected cues. `regions.js` holds the normalized capture rectangles.
- `detectors.py` holds OCR and visual matching. `obs.js` handles the OBS connection and screenshots.
- `app.js` runs the browser scan loop. `companion.py` serves the page, saves settings, and talks to LiveSplit.
