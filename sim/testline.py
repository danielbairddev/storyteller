"""The line of test cases the test page has asked for: which ones are being played, which are waiting, and in what order."""
import os, subprocess, sys, threading, time
import model

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


class Line:
    def __init__(self, start=None):
        self.lock, self.items, self.error, self.worker = threading.RLock(), [], "", None
        self.start = start or self.play

    @staticmethod
    def play(q):
        return subprocess.Popen([sys.executable, os.path.join(ROOT, "sim", "scenes.py"), "--only", q["id"], *(["--real"] if q["real"] else [])], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)

    def add(self, ids, first=False, again=True):
        """ids: [(case, whether Qwen decides)]. first: ahead of everything that is waiting. again: one that is being played starts over."""
        with self.lock:
            self.error, new = "", []
            for id, real in ids:
                q = next((q for q in self.items if (q["id"], q["real"]) == (id, real)), None)
                if q and q["proc"]:
                    if not again:
                        continue
                    self.halt(q)
                if q:
                    self.items.remove(q)
                new.append({"id": id, "real": real, "proc": None, "began": None, "now": first})
            busy = [q for q in self.items if q["proc"]]
            rest = [q for q in self.items if not q["proc"]]
            self.items = busy + (new + rest if first else rest + new)
            if not self.worker or not self.worker.is_alive():
                self.worker = threading.Thread(target=self.work, daemon=True)
                self.worker.start()

    @staticmethod
    def halt(q):
        q["proc"].terminate()
        try:
            q["proc"].wait(5)
        except subprocess.TimeoutExpired:
            q["proc"].kill()

    def stop(self):
        """Forget everything that is waiting, and break off what is being played."""
        with self.lock:
            for q in self.items:
                if q["proc"]:
                    self.halt(q)
            self.items = []

    def held(self, q):
        """Qwen is needed in the village first."""
        return q["real"] and model.lately("around")

    def work(self):
        while True:
            with self.lock:
                for q in [q for q in self.items if q["proc"] and q["proc"].poll() is not None]:
                    said = q["proc"].returncode and q["proc"].stderr.read().strip()  # a case that failed says nothing here, one that couldn't be played does
                    if said:
                        self.error = said.split("\n")[-1]
                    self.items.remove(q)
                for q in [q for q in self.items if not q["proc"]]:
                    on = [w for w in self.items if w["proc"] and w["real"] == q["real"]]
                    if len(on) < (2 if q["real"] else 3) + q["now"] and not self.held(q):  # whatever somebody has just opened doesn't have to wait
                        q["began"], q["proc"], q["now"] = time.time(), self.start(q), False
                        break
                if not self.items:
                    self.worker = None
                    return
            time.sleep(.15)

    def state(self):
        with self.lock:
            out, place = [], 0
            for q in self.items:
                run, ready = f"test-case-{q['id']}" + ("-real" if q["real"] else ""), False
                if q["proc"]:  # it can be watched as soon as its first moments are written down
                    try:
                        ready = os.path.getmtime(os.path.join(ROOT, "recordings", run, "manifest.json")) >= q["began"]
                    except OSError:
                        pass
                else:
                    place += 1
                out.append({"id": q["id"], "real": q["real"], "on": bool(q["proc"]), "place": 0 if q["proc"] else place, "held": not q["proc"] and self.held(q), "began": q["began"], "for": round(time.time() - q["began"]) if q["proc"] else 0, "run": run, "ready": ready})
            return out
