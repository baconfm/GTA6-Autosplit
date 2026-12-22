import json
import re
import socket
import subprocess
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from detectors import daily_driver_finish, scooter_bros_installed, welcome_vice_city_title, checking_out_title, afternoon_delight_title, coffee_choices, breakfast_run_title, slam_dunk_title, moses_title, girls_trip_title, chapter2_trigger, OBJECTIVE_COLORS, cash_objective, matches, gone_fishing_title, read_boutique, swamped_title, read_leave, read_prompt, skip_prompt, truck_objective
from route import MISSION_EVENTS, CUES, PRIMING_CUES, PROFILES, SEGMENTS

ROOT = Path(__file__).resolve().parent
SETTINGS_FILE = ROOT / "settings.json"
WEB_PORT = 8796
LIVE_PORT = 16834
CHAPTER_BOUNDARY = len(PROFILES["multi"]["order"]) + len(PROFILES["multi"]["fixedManual"])
SCAN_POSITIONS = max(len(profile["order"]) + len(profile.get("fixedManual", [])) + len(profile.get("chapter2Order", []))
                     for profile in PROFILES.values())
LOCK = threading.Lock()
# How long to wait for a split LiveSplit has not confirmed before sending it again.
SPLIT_CONFIRM_SECONDS = 10
# (row, time sent) of a split without a confirmed result. Guarded by LOCK.
unconfirmed_split = None


def category_profile(category):
    label = category.strip().casefold()
    if label == "lucia%":
        return "lucia"
    if label in {"chapter 1", "chapter i"}:
        return "chapter1"
    if label in {"chapter 2", "chapter ii", "chapters (chapter 2)", "ch2", "ch 2"}:
        return "chapter2"
    if re.match(r"^(?:multi[ -]?chapter|(?:chapters?|ch)\s*(?:1|i)\s*(?:&|and|\+|/|-|→)\s*(?:(?:chapter|ch)\s*)?(?:2|ii))\b", label):
        return "multi"
    return None


def livesplit(expected=None, *, expected_name=None, start=False, detect_category=False, expected_profile=None,
              skip_to=None, target_name=None):
    global unconfirmed_split
    with LOCK, socket.create_connection(("127.0.0.1", LIVE_PORT), timeout=1.5) as conn:
        with conn.makefile("rb") as stream:
            def read(command):
                conn.sendall(command.encode("ascii") + b"\r\n")
                line = stream.readline(2048)
                if not line:
                    raise ValueError("LiveSplit closed the connection.")
                return line.decode("utf-8-sig").strip()

            phase = read("getcurrenttimerphase")
            category = read("getcategoryname") if detect_category or expected_profile else ""
            # Chapter-specific runs share the category "Chapters" in LiveSplit.
            if category.strip().casefold() == "chapters":
                metadata = json.loads(read("getcategoryvariables"))
                variables = metadata.get("Variables") or metadata.get("variables") or {}
                category = variables.get("Chapter") or variables.get("chapter") or category
            profile = category_profile(category)
            if start:
                if phase != "NotRunning" or (expected_profile and profile != expected_profile):
                    return {"started": False}
                conn.sendall(b"starttimer\r\n")
                if read("getcurrenttimerphase") != "Running":
                    raise ValueError("LiveSplit did not start.")
                return {"started": True}
            index = int(read("getsplitindex"))
            if unconfirmed_split:
                row, sent_at = unconfirmed_split
                if index != row or phase == "NotRunning" or time.monotonic() - sent_at >= SPLIT_CONFIRM_SECONDS:
                    unconfirmed_split = None
            name = read("getcurrentsplitname") if phase == "Running" else ""
            ready = 0 <= index < SCAN_POSITIONS and phase == "Running"
            sent = (expected is not None and ready and index == expected
                    and not unconfirmed_split
                    and (not expected_name or name.strip().casefold() == expected_name.casefold())
                    and (not expected_profile or profile == expected_profile))
            if sent and skip_to is not None:
                # Skip the missed rows first. A skip is guarded like a split, so a late reply cannot repeat it.
                while index < skip_to:
                    unconfirmed_split = (index, time.monotonic())
                    conn.sendall(b"skipsplit\r\n")
                    if int(read("getsplitindex")) != index + 1:
                        raise ValueError("LiveSplit did not skip the missed split.")
                    unconfirmed_split = None
                    index += 1
                name = read("getcurrentsplitname")
                if target_name and name.strip().casefold() != target_name.casefold():
                    # The split file has different rows. Put the timer back where it was.
                    while index > expected:
                        conn.sendall(b"unsplit\r\n")
                        if int(read("getsplitindex")) != index - 1:
                            raise ValueError("LiveSplit did not undo a skipped split.")
                        index -= 1
                    return {"phase": phase, "index": index, "name": name, "ready": ready, "split": False,
                            "blocked": True, "category": category, "profile": profile}
                expected = skip_to
            if sent:
                # A frozen LiveSplit can apply this after the reply times out. Do not send it twice.
                unconfirmed_split = (index, time.monotonic())
                conn.sendall(b"split\r\n")
                index = int(read("getsplitindex"))
                if index != expected + 1:
                    raise ValueError("LiveSplit did not advance. Check the timer before retrying.")
                unconfirmed_split = None
            return {"phase": phase, "index": index, "name": name, "ready": ready, "split": sent,
                    "category": category, "profile": profile}


class Handler(BaseHTTPRequestHandler):
    def reply(self, body, content_type="application/json", status=200):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def json(self, data, status=200):
        self.reply(json.dumps(data).encode(), status=status)

    def do_GET(self):
        if self.path == "/":
            try:
                version = (ROOT / "version.txt").read_text(encoding="utf-8-sig").strip()
            except (OSError, UnicodeError):
                version = ""
            match = re.fullmatch(r"v?([0-9]+[.][0-9]+[.][0-9]+)", version)
            label = f"v{match[1]}" if match else "Version unavailable"
            page = (ROOT / "index.html").read_bytes().replace(b"{{VERSION}}", label.encode())
            self.reply(page, "text/html; charset=utf-8")
        elif self.path in {"/app.js", "/regions.js", "/obs.js", "/debug.js", "/route-editor.js"}:
            self.reply((ROOT / self.path[1:]).read_bytes(), "text/javascript; charset=utf-8")
        elif self.path == "/cues":
            self.json({"cues": CUES, "segments": SEGMENTS, "events": MISSION_EVENTS, "profiles": PROFILES,
                       "autoStart": True, "prologueSequence": True, "recovery": True, "primingCues": PRIMING_CUES})
        elif self.path == "/settings":
            try:
                self.json(json.loads(SETTINGS_FILE.read_text(encoding="utf-8")))
            except FileNotFoundError:
                self.json({})
            except (OSError, ValueError):
                self.json({"error": "Could not read settings.json."}, 500)
        elif self.path in {"/status", "/status?category=1"}:
            try:
                auto = self.path.endswith("?category=1")
                try:
                    state = livesplit(detect_category=auto)
                except (TimeoutError, ValueError):
                    if not auto:
                        raise
                    # Older servers may answer timer queries only. Never guess a route.
                    state = livesplit()
                    state["category"] = "LiveSplit did not report a category"
                self.json(state)
            except (OSError, ValueError) as error:
                self.json({"error": "Check LiveSplit's TCP server on port 16834.",
                           "detail": str(error)}, 503)
        else:
            self.send_error(404)

    def do_POST(self):
        if self.headers.get("Origin") != f"http://127.0.0.1:{WEB_PORT}":
            self.send_error(403)
            return
        if self.path == "/settings":
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 1 <= size <= 4096:
                    raise ValueError("Invalid settings size.")
                data = json.loads(self.rfile.read(size))
                if "missionOrder" in data:
                    order = data["missionOrder"]
                    profile = data.get("profile", "lucia")
                    if profile not in {"lucia", "chapter1", "multi"}:
                        raise ValueError("Choose a supported category.")
                    if not isinstance(order, list) or any(type(i) is not int for i in order) or sorted(order) != sorted(PROFILES[profile]["order"]):
                        raise ValueError("Include each automatic split exactly once.")
                    key = "missionOrder" if profile == "lucia" else profile + "MissionOrder"
                    update = {key: order}
                else:
                    url, source = data["obsUrl"].strip(), data["obsSource"].strip()
                    if not url.startswith(("ws://", "wss://")) or not source or len(url) > 1024 or len(source) > 512:
                        raise ValueError("Enter a WebSocket URL and OBS source name.")
                    update = {"obsUrl": url, "obsSource": source}
                    if "profile" in data:
                        if data["profile"] != "auto" and data["profile"] not in PROFILES:
                            raise ValueError("Choose a supported category.")
                        update["profile"] = data["profile"]
                    if "autoStart" in data:
                        if type(data["autoStart"]) is not bool:
                            raise ValueError("Invalid autostart setting.")
                        update["autoStart"] = data["autoStart"]
                    if "hudColors" in data:
                        if data["hudColors"] not in OBJECTIVE_COLORS:
                            raise ValueError("Choose a supported HUD color mode.")
                        update["hudColors"] = data["hudColors"]
                    if "gearTruck" in data:
                        if type(data["gearTruck"]) is not bool:
                            raise ValueError("Invalid Gear Up setting.")
                        update["gearTruck"] = data["gearTruck"]
                    if "recoverMissed" in data:
                        if type(data["recoverMissed"]) is not bool:
                            raise ValueError("Invalid missed-split setting.")
                        update["recoverMissed"] = data["recoverMissed"]
                    if "firstDetection" in data:
                        if type(data["firstDetection"]) is not bool:
                            raise ValueError("Invalid first-detection setting.")
                        update["firstDetection"] = data["firstDetection"]
                with LOCK:
                    try:
                        settings = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
                    except (FileNotFoundError, ValueError):
                        settings = {}
                    if not isinstance(settings, dict):
                        settings = {}
                    settings.update(update)
                    temporary = SETTINGS_FILE.with_suffix(".tmp")
                    temporary.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
                    temporary.replace(SETTINGS_FILE)
                self.json({"saved": True})
            except (AttributeError, KeyError, TypeError, ValueError) as error:
                self.json({"error": str(error)}, 400)
            except OSError:
                self.json({"error": "Could not write settings.json in the companion folder."}, 500)
            return
        route = re.fullmatch(r"/scan/([0-9]{1,2})/([0-9]{1,2})(?:/(confirm))?", self.path)
        # /scan/recover/<active row>/<later row>/<cue>: skip the missed rows, then split the later one.
        recover_route = re.fullmatch(r"/scan/recover/([0-9]{1,2})/([0-9]{1,2})/([0-9]{1,2})(?:/(confirm))?", self.path)
        chapter_route = re.fullmatch(r"/scan/chapter2/(start|split)", self.path)
        start_route = self.path in {"/scan/skip", "/scan/skip/confirm"}
        cash_route = self.path == "/scan/prologue/cash"
        prime_route = re.fullmatch(r"/scan/prime/(island|bucked)", self.path)
        prologue_skip = re.fullmatch(r"/scan/prologue/skip/([0-9]{1,2})", self.path)
        valid_split = route and int(route[1]) < SCAN_POSITIONS and int(route[2]) < len(CUES)
        valid_recovery = (recover_route and int(recover_route[1]) < int(recover_route[2]) < SCAN_POSITIONS
                          and int(recover_route[3]) < len(CUES))
        if not (valid_recovery or chapter_route or start_route or cash_route or prime_route or prologue_skip or valid_split):
            self.json({"error": "Unknown scan route. Restart Start.cmd from the current folder and refresh the page."}, 400)
            return
        if self.headers.get_content_type() != "image/png":
            self.json({"error": "The scan request did not contain a PNG image."}, 400)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 8 <= size <= 3_000_000:
                raise ValueError("Invalid capture size.")
            frame = self.rfile.read(size)
            if not frame.startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError("Expected a PNG capture.")
            objective_color = OBJECTIVE_COLORS.get(self.headers.get("X-HUD-Colors"), "auto")
            expected_profile = self.headers.get("X-Expected-Profile")
            profile_guard = {"expected_profile": expected_profile} if expected_profile else {}
            if chapter_route:
                action = chapter_route[1]
                required = "chapter2" if action == "start" else "multi"
                text = chapter2_trigger(frame)
                state = {}
                if text and expected_profile in (None, required):
                    if action == "start":
                        state = livesplit(start=True, **profile_guard)
                    else:
                        state = livesplit(CHAPTER_BOUNDARY, **profile_guard)
                self.json({"match": bool(text), "text": text or "Watching for Map updated", **state})
                return
            if cash_route:
                self.json({"match": cash_objective(frame, objective_color)})
                return
            if prime_route:
                _, objective = PRIMING_CUES[prime_route[1]]
                text = read_prompt(frame, "7")
                self.json({"text": text, "match": matches(text, objective)})
                return
            if prologue_skip:
                hit = skip_prompt(frame, raw=True)
                state = livesplit(int(prologue_skip[1]), **profile_guard) if hit else {}
                self.json({"match": hit, **state})
                return
            if start_route:
                if expected_profile == "chapter2":
                    self.json({"match": False, "text": "Start Chapter 2 manually."})
                    return
                hit = skip_prompt(frame)
                text = "Image matched · Skip" if hit else ""
                state = livesplit(start=True, **profile_guard) if hit and self.path.endswith("/confirm") else {}
                self.json({"text": text, "match": hit, **state})
                return
            if recover_route:
                position, target, index = (int(recover_route[n]) for n in (1, 2, 3))
                confirm = recover_route[4]
            else:
                position, target, index, confirm = int(route[1]), None, int(route[2]), route[3]
            if index == 0:
                hit = gone_fishing_title(frame)
                text = "Prologue fallback matched · Gone Fishing title" if hit else "Looking for the Gone Fishing title at bottom right."
            elif index == 2 and self.headers.get("X-Gear-Up") == "truck":
                hit = truck_objective(frame, objective_color)
                text = "Objective matched · Get in Cal's truck" if hit else "Looking for Cal's truck objective."
            elif index == 2:
                text = read_prompt(frame, "6")
                hit = all(matches(text, phrase) for phrase in
                          ("Ammu-Nations", "will expand", "their stock as you purchase more weapons"))
            elif CUES[index][1] == "coffee_choices":
                hit = coffee_choices(frame)
                text = "Coffee Break choices matched" if hit else "Looking for the three location choices."
            elif CUES[index][1] == "welcome_vice_city":
                hit = welcome_vice_city_title(frame)
                text = "Welcome to Vice City title matched" if hit else "Looking for the Welcome to Vice City title at bottom right."
            elif CUES[index][1] == "checking_out":
                hit = checking_out_title(frame)
                text = "Checking Out title matched" if hit else "Looking for the Checking Out title at bottom right."
            elif CUES[index][1] == "afternoon_delight":
                hit = afternoon_delight_title(frame)
                text = "Afternoon Delight title matched" if hit else "Looking for the Afternoon Delight title at bottom right."
            elif CUES[index][1] == "breakfast_run":
                hit = breakfast_run_title(frame)
                text = "Breakfast Run title matched" if hit else "Looking for the Breakfast Run title at bottom right."
            elif CUES[index][1] == "slam_dunk":
                hit = slam_dunk_title(frame)
                text = "Slam Dunk title matched" if hit else "Looking for the Slam Dunk title at bottom right."
            elif CUES[index][1] == "daily_driver":
                hit = daily_driver_finish(frame)
                text = "Daily Driver handoff matched" if hit else "Looking for '82 Crawler → Moses."
            elif CUES[index][1] == "scooter_bros":
                hit = scooter_bros_installed(frame)
                text = "Scooter Bros Installed matched" if hit else "Looking for Scooter Bros Installed at bottom right."
            elif CUES[index][1] == "moses":
                hit = moses_title(frame)
                text = "Moses title matched" if hit else "Looking for the Moses title at bottom right."
            elif CUES[index][1] == "girls_trip":
                hit = girls_trip_title(frame)
                text = "Girls' Trip title matched" if hit else "Looking for the Girls' Trip title at bottom right."
            elif CUES[index][1] == "swamped":
                hit = swamped_title(frame)
                text = "Swamped title matched" if hit else "Looking for the Swamped title at bottom right."
            elif CUES[index][1] == "tourist":
                text = read_prompt(frame, "7")
                hit = matches(text, "Tourist Trap", whole=True)
            elif index == 4 and self.headers.get("X-Lab-Fees") == "boutique":
                cue = "Dropped that stuff from the boutique"
                text = read_boutique(frame, cue)
                hit = matches(text, cue)
            else:
                region = CUES[index][1]
                if region == "leave":
                    text = read_leave(frame)
                elif region in {"island", "donnie", "stash", "mission_title", "retirement", "pendant"}:
                    text = read_prompt(frame, "7")
                elif region in {"marina", "sunbelt", "yacht"}:
                    text = read_prompt(frame, "6")
                else:
                    text = read_prompt(frame, "7" if region == "strength" else "11")
                # Tesseract can read $ as S and 0 as O. Keep the plus and the 4.
                hit = (bool(re.fullmatch(r"\+\s*[$S]\s*4[0O]{2}\s*[:.]?", text.strip()))
                       if region == "island" else matches(text, CUES[index][0]))
                if region == "donnie":
                    hit = text.strip().casefold() == "donnie"
                if region in {"stash", "retirement"}:
                    hit = matches(text.replace("\ufffd", ""), CUES[index][0])
                if region == "marina":
                    hit = hit or matches(text, "Jason, need you down at marina")
                if region == "yacht":
                    hit = all(matches(text, phrase) for phrase in ("Kat and", "throwing a party", "yacht"))
                if region == "bucked":
                    amount = re.fullmatch(r"(.+?)\s*[$S]\s*2[0O]{2}\s*[.]?", text.strip(), re.IGNORECASE | re.DOTALL)
                    hit = bool(amount) and matches(amount[1], "Brian Bucked You", whole=True)
                if region == "mission_title":
                    title = CUES[index][0].removesuffix(" title")
                    hit = matches(text, title)
                    if title == "Home Sweet Home":
                        hit = hit or bool(re.fullmatch(r"home\s+sweet\s+hom[^a-z0-9]*", text.strip(), re.IGNORECASE))
            if recover_route:
                target_name = "Daily Driver" if CUES[index][1] == "daily_driver" else self.headers.get("X-Expected-Split")
                profile_guard.update(skip_to=target, target_name=target_name)
            elif CUES[index][1] == "daily_driver":
                profile_guard["expected_name"] = "Daily Driver"
            state = livesplit(position, **profile_guard) if hit and confirm else {}
            self.json({"text": text, "match": hit, **state})
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            self.json({"error": f"Scan stopped. Check LiveSplit and Tesseract. {error}"}, 503)

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", WEB_PORT), Handler) as server:
        url = f"http://127.0.0.1:{WEB_PORT}/"
        print(f"GTA VI Lucia% companion is running at {url}")
        webbrowser.open(url)
        server.serve_forever()
