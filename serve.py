"""Serves the viewer on this Mac only.  python3 serve.py  then open http://localhost:8420"""
import json, os, random, re, signal, subprocess, sys, threading, time, urllib.parse, urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "sim"))
from drive import DRIVE
import compare
import jobs
import scenes
import testline
KINDS = {b"\x89PNG": "png", b"\xff\xd8\xff": "jpeg", b"RIFF": "webp"}


def sheets():
    out = {}
    for f in sorted(os.listdir(os.path.join(ROOT, "sprites"))):
        m = re.fullmatch(r"(\d{1,2})\.(png|jpe?g|webp)", f)
        if m:
            out[int(m[1])] = f"/sprites/{f}?v={int(os.path.getmtime(os.path.join(ROOT, 'sprites', f)))}"
    return out


def live_world():
    """The live world that is open now, if there is one."""
    try:
        with urllib.request.urlopen("http://127.0.0.1:8421/live/info", timeout=1) as r:
            return json.load(r)
    except (OSError, ValueError):
        return None


def close_world():
    """Close the live world, even one that is stuck. Returns it if it is still there afterwards."""
    live = live_world()
    if not live:
        return None
    try:
        urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8421/live/quit", b"{}"), timeout=3).read()
    except OSError:
        pass
    for n in range(20):
        time.sleep(.25)
        if not live_world():
            return None
        if n == 10 and live.get("pid"):
            try:
                os.kill(live["pid"], signal.SIGTERM)
            except OSError:
                pass
    return live


def my_world():
    """The world the player lives in: the last one that was opened."""
    base = os.path.join(ROOT, "recordings")
    good = lambda d: re.fullmatch(r"[\w-]+", d) and all(os.path.exists(os.path.join(base, d, f)) for f in ("save.pickle", "lore.json"))
    try:
        name = open(os.path.join(base, ".world")).read().strip()
        if good(name):
            return name
    except OSError:
        pass
    return max((d for d in os.listdir(base) if good(d) and "-visit" in d and not d.startswith("test-")), key=lambda d: os.path.getmtime(os.path.join(base, d, "save.pickle")), default=None)


def worlds():
    """The two places to go, Alderford and the first floor: the newest world of each, and which one is open now."""
    base, live, got = os.path.join(ROOT, "recordings"), live_world(), {"village": None, "floor": None}
    last = my_world()
    for d in os.listdir(base):
        if not re.fullmatch(r"[\w-]+", d) or d.startswith("test-") or not all(os.path.exists(os.path.join(base, d, f)) for f in ("save.pickle", "lore.json", "manifest.json")):
            continue
        if d != last and not re.match(r"(fresh|floor)\d+$", d) and "-visit" not in d:  # a season without the player
            continue
        try:
            m = json.load(open(os.path.join(base, d, "manifest.json")))
        except (OSError, ValueError):
            continue
        k, at = "floor" if m.get("floor") else "village", os.path.getmtime(os.path.join(base, d, "save.pickle"))
        if d == last or not got[k] or got[k]["run"] != last and at > got[k]["at"]:
            folk = [p for p in m.get("people", []) if p["race"] not in ("beast", "goblin") and p["died"] is None and p["left"] is None and not p["player"]]
            got[k] = {"run": d, "at": at, "people": len(folk), "cleared": m.get("cleared"), "open": bool(live) and live.get("name") == d}
    return {**got, "open": live and live.get("name")}


def recording(run):
    """The process that is still working on this recording, if there is one."""
    try:
        pid = int(open(os.path.join(ROOT, "recordings", run, "run.pid")).read())
        what = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True).stdout
        return pid if "run.py" in what and re.search(rf"--name {re.escape(run)}(\s|$)", what) else None  # after a crash the number may belong to something else by now
    except (OSError, ValueError):
        return None


def recordings():
    """The recordings made from the start page, the newest first."""
    base, out = os.path.join(ROOT, "recordings"), []
    for d in os.listdir(base):
        if re.fullmatch(r"record\d+", d):
            try:
                m = json.load(open(os.path.join(base, d, "manifest.json")))
            except (OSError, ValueError):
                m = {}
            out.append({"run": d, "going": bool(recording(d)), "place": "floor" if m.get("floor") else "village", "days": round((m.get("goal") or 0) / 24), "hours": m.get("upto") or m.get("end") or 0, "saved": m.get("chunks") or 0, "complete": bool(m.get("complete")), "waiting": bool(m.get("waiting")), "paused": bool((m.get("waiting") or {}).get("paused")), "broken": bool(m.get("broken")),
                        "alive": sum(p["died"] is None and p["left"] is None and p["race"] not in ("beast", "goblin") for p in m.get("people", []))})
    return sorted(out, key=lambda r: -int(r["run"][6:]))


def record(d):
    """Start a recording, stop one, or carry on with it. Only one at a time, since they would share the model."""
    run, base, all_ = str(d.get("run", "")), os.path.join(ROOT, "recordings"), recordings()
    here, going = next((r for r in all_ if r["run"] == run), None), next((r["run"] for r in all_ if r["going"]), None)
    if d.get("stop"):
        if here and (pid := recording(run)):
            os.kill(pid, signal.SIGTERM)
            for _ in range(20):
                time.sleep(.1)
                if not recording(run):
                    break
        return {"run": run}
    if going:
        return {"error": f"{going} is still being recorded. Stop it first, or wait until it is done."}
    days = max(1, min(48, int(d.get("days") or 1)))
    if d.get("more"):
        if not here or not here["saved"]:
            return {"error": "This recording has no finished day to carry on from. Start a new one."}
        args = ["--days", str(here["saved"] + (days if here["complete"] else max(1, (here["days"] or 1) - here["saved"]))), "--resume"]
    else:
        run = f"record{1 + max([int(r['run'][6:]) for r in all_], default=0)}"
        args = ["--days", str(days), "--seed", str(random.randrange(1, 10_000)), *(["--floor"] if d.get("place") == "floor" else [])]
    log = open(os.path.join(base, ".record.log"), "w")
    p = subprocess.Popen([sys.executable, os.path.join(ROOT, "sim", "run.py"), "--minds", MINDS, *args, "--name", run], stdout=log, stderr=log, start_new_session=True)
    for _ in range(100):  # until there is something to look at
        time.sleep(.1)
        if p.poll() is not None or os.path.exists(os.path.join(base, run, "manifest.json")) and recording(run):
            break
    return {"error": "The recording didn't start. See recordings/.record.log."} if p.poll() else {"run": run}


MINDS = "qwen"  # who decides in recordings started from the page
TELLERS = {}  # the storytellers started from the page, by recording


def teller(run):
    """Whether a storyteller is busy with this recording, and what went wrong if it stopped early."""
    p = TELLERS.get(run)
    if not p:
        return {"running": False}
    code = p.poll()
    return {"running": True} if code is None else {"running": False, **({"error": "The storyteller stopped early. See recordings/.story.log."} if code else {})}


TESTER = []  # the test of a model that is going on, or the last one, and what went wrong


def tester():
    if not TESTER:
        return {"running": False}
    code = TESTER[0].poll()
    if code:
        TESTER[1] = TESTER[1] or (TESTER[0].stderr.read().strip().split("\n") or [""])[-1]
    return {"running": code is None, "error": TESTER[1]}


LINE = testline.Line()  # the test cases that are being played or waiting for their turn


def cases():
    """Every test case, how it went last time, and what is being played or waiting now."""
    done, code_at = scenes.results(), max(os.path.getmtime(os.path.join(ROOT, "sim", f)) for f in os.listdir(os.path.join(ROOT, "sim")) if f.endswith(".py"))
    for q in done.values():
        for r in q.values():
            r["stale"] = r.get("ts", 0) < code_at  # from before the last change to the simulation
    return {"line": LINE.state(), "paused": "tests" in jobs.orders()["paused"], "error": LINE.error, "cases": [{"id": s.id, "title": s.title, "now": s.now, "should": s.should, "hours": s.hours, "limit": s.limit, "free": bool(s.free), **done.get(s.id, {})} for s in scenes.SCENES]
            + [{"id": k, "title": t, **done.get(k, {})} for k, (t, _) in scenes.PLAIN.items()]}


PULSE = {"/slots": jobs.Pulse(), "/plan/slots": jobs.Pulse()}
SLOTS = {"at": 0.0, "got": None, "lock": threading.Lock()}


def slots():
    """How many slots the two models have on the desktop, how many are busy, whoever is using them, and for how long they have been stuck. None if it can't be reached."""
    def count(path):
        with urllib.request.urlopen(base + path, timeout=3) as r:
            d = json.load(r)
        return [len(d), sum(bool(s.get("is_processing")) for s in d), PULSE[path].see(d, time.time())]
    with SLOTS["lock"]:
        if time.time() - SLOTS["at"] > 1.5:  # several open pages ask only once
            base = compare.model.address().rstrip("/").removesuffix("/v1")
            try:
                got = {"quick": count("/slots"), "large": [0, 0, 0]}
                try:
                    got["large"] = count("/plan/slots")
                except (OSError, ValueError, TypeError, AttributeError):  # the larger model isn't loaded
                    pass
            except (OSError, ValueError, TypeError, AttributeError):
                got = None
            SLOTS.update(got=got, at=time.time())
        return SLOTS["got"]


def board():
    """The programs that share Qwen, for the start page."""
    base = os.path.join(ROOT, "recordings")
    going = [d for d in os.listdir(base) if re.fullmatch(r"record\d+", d) and recording(d)]
    return jobs.board(slots(), going, sum(not q["on"] for q in LINE.state()))


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, *a):
        pass

    def reply(self, data, code=200):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urllib.parse.unquote(self.path.split("?")[0])
        if path == "/api/sprites":
            return self.reply(sheets())
        if path == "/api/recordings":
            base = os.path.join(ROOT, "recordings")
            return self.reply([d for d in sorted(os.listdir(base)) if os.path.exists(os.path.join(base, d, "manifest.json"))])
        if path == "/api/record":
            return self.reply({"recordings": recordings()})
        if path == "/api/jobs":
            return self.reply(board())
        if path == "/api/worlds":
            return self.reply(worlds())
        if path == "/api/story":
            return self.reply(teller(urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("run", [""])[0]))
        if path == "/api/models":
            return self.reply({**compare.results(), **tester(), "available": compare.available()})
        if path == "/api/tests":
            return self.reply(cases())
        if path == "/api/rules":  # the part of every request that is the same for everybody
            return self.reply({"rules": DRIVE})
        if path == "/":
            self.path = "/viewer/index.html" if "run=" in self.path else "/viewer/enter.html"
        elif not re.match(r"/(viewer|recordings|sprites|samples)/[^.]", path) or path.endswith((".pickle", ".gz")):
            return self.reply({"error": "not found"}, 404)
        super().do_GET()

    def from_here(self):
        """Only this server's own pages may change anything, not some other site open in the browser."""
        ours = {f"{h}:{self.server.server_port}" for h in ("localhost", "127.0.0.1")}
        return self.headers.get("Host") in ours and self.headers.get("Origin", "http://" + self.headers["Host"]).removeprefix("http://") in ours

    def do_POST(self):
        """Open the world you live in, or start a new one that branches off a recording."""
        if self.path not in ("/api/world", "/api/record", "/api/jump", "/api/story", "/api/models", "/api/tests", "/api/jobs") or not self.from_here():
            return self.reply({"error": "not found"}, 404)
        try:
            d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 10_000)) or b"{}")
            run, day = str(d.get("run", "")), int(d.get("day", 0))
        except (ValueError, TypeError, AttributeError):
            return self.reply({"error": "That request couldn't be read."}, 400)
        base = os.path.join(ROOT, "recordings")
        if self.path == "/api/record":
            return self.reply(record(d))
        if self.path == "/api/jobs":
            key = str(d.get("key", ""))
            if d.get("do") not in ("pause", "resume", "first", "level") or not re.fullmatch(r"[\w.-]{1,60}", key):
                return self.reply({"error": "That can't be done."}, 400)
            jobs.order(d["do"], key)
            return self.reply(board())
        if self.path == "/api/tests":
            only = str(d.get("only", ""))
            if only and only not in [s.id for s in scenes.SCENES] + list(scenes.PLAIN):
                return self.reply({"error": "There is no such test case."}, 400)
            real = lambda id: bool(d.get("real")) and any(s.id == id and s.free for s in scenes.SCENES)
            if d.get("stop"):
                LINE.stop()
            elif only:
                LINE.add([(only, real(only))], first=True, again=not d.get("opened"))
            else:
                LINE.add([(i, real(i)) for i in [s.id for s in scenes.SCENES] + list(scenes.PLAIN)])
            return self.reply(cases())
        if self.path == "/api/models":
            think, form, m = d.get("think", "none"), d.get("form", "free"), next((m for m in compare.available() if m["id"] == d.get("model")), None)
            if not m or think not in ("none", "low", "medium", "high") or form not in compare.FORMS:
                return self.reply({"error": "Pick one of the models first."}, 400)
            if not m["on"]:
                return self.reply({"error": f"{m['id']} isn't loaded on the desktop right now."}, 400)
            if not tester()["running"]:
                TESTER[:] = [subprocess.Popen([sys.executable, os.path.join(ROOT, "sim", "compare.py"), "--label", compare.label_of(m["id"], think, form), "--think", think, "--form", form,
                                               "--url", compare.model.address().rstrip("/").removesuffix("/v1") + m["path"]], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True), ""]
            return self.reply(tester())
        if self.path == "/api/story":
            if not re.fullmatch(r"[\w-]+", run) or not os.path.exists(os.path.join(base, run, "minds.json")):
                return self.reply({"error": "There is nothing to tell about this recording."}, 400)
            if not teller(run)["running"]:
                with open(os.path.join(base, ".story.log"), "a") as log:
                    TELLERS[run] = subprocess.Popen([sys.executable, os.path.join(ROOT, "sim", "story.py"), "--name", run, "--once"], stdout=log, stderr=log)
            return self.reply(teller(run))
        live = live_world()
        place = d.get("place") if d.get("place") in ("village", "floor") else None
        there = worlds()[place] if place and self.path == "/api/world" else None
        if there and not d.get("fresh") and live and live.get("name") != there["run"]:
            live = close_world()
            if live:
                return self.reply({"error": "The other world doesn't want to close."}, 500)
        if self.path == "/api/world" and (d.get("fresh") or place and not there):  # the old world stays among the recordings
            run = there["run"] if there else "" if place else my_world()
            try:
                seed = json.load(open(os.path.join(base, run, "manifest.json")))["seed"]
            except (OSError, ValueError, KeyError, TypeError):
                seed = 27
            live = close_world()
            if live:
                return self.reply({"error": "The old world doesn't want to close."}, 500)
            args = ["--floor" if place == "floor" else "--fresh", str(seed)]
        elif self.path == "/api/world":
            run = there["run"] if there else my_world()
            if not run and not live:
                return self.reply({"error": "There is no world yet. Start one with: python3 sim/run.py --days 2 --minds qwen --name first"}, 400)
            args = ["--name", run]
        else:
            if not re.fullmatch(r"[\w-]+", run) or not os.path.exists(os.path.join(base, run, "save.pickle")):
                return self.reply({"error": "This recording has no save to start from."}, 400)
            if not os.path.exists(os.path.join(base, run, "lore.json")):
                return self.reply({"error": "This recording is from before people had minds, so there's nobody to talk to. Pick a newer one."}, 400)
            if live and not d.get("switch"):
                return self.reply({"open": live.get("name"), "error": "Another world is open. It goes back to its last midnight if you switch now."}, 409)
            if live:
                live = close_world()
            args = ["--copy", run, "--day", str(day)]
        if not live:
            log = open(os.path.join(base, ".live.log"), "w")
            subprocess.Popen([sys.executable, os.path.join(ROOT, "sim", "live.py"), *args], stdout=log, stderr=log, start_new_session=True)
            for _ in range(80):
                time.sleep(.25)
                live = live_world()
                if live:
                    break
        self.reply(live or {"error": "The world didn't open. See recordings/.live.log."}, 200 if live else 500)

    def do_PUT(self):
        if not self.from_here():
            return self.reply({"error": "not found"}, 404)
        m = re.fullmatch(r"/api/sprites/(\d{1,2})", self.path)
        size = int(self.headers.get("Content-Length") or 0)
        if not m or not 1 <= int(m[1]) <= 18 or not 0 < size < 40_000_000:
            return self.reply({"error": "That isn't one of the 18 sheets."}, 400)
        data = self.rfile.read(size)
        ext = next((e for k, e in KINDS.items() if data.startswith(k)), None)
        if not ext:
            return self.reply({"error": "Use a PNG, JPEG or WebP picture."}, 400)
        folder = os.path.join(ROOT, "sprites")
        for f in os.listdir(folder):  # keep the old one, so a bad sheet can be undone
            if re.fullmatch(rf"0?{int(m[1])}\.(png|jpe?g|webp)", f):
                os.replace(os.path.join(folder, f), os.path.join(folder, "previous-" + f))
        with open(os.path.join(folder, f"{int(m[1]):02d}.{ext}"), "wb") as f:
            f.write(data)
        self.reply(sheets())


if __name__ == "__main__":
    print("Open http://localhost:8420")
    ThreadingHTTPServer(("127.0.0.1", 8420), Handler).serve_forever()
