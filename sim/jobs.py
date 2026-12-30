"""Which programs are using Qwen, and who goes first. Every program writes down what it is doing. The start page shows it, and writes down what should wait."""
import contextlib, json, os, sys, threading, time

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "recordings", ".seats", "jobs")
KINDS = ("recording", "tests", "world", "other")
FRESH = 6  # seconds after which a program that says it is waiting, but doesn't say so again, no longer holds anybody up


class Desk:
    """What this program has to do with Qwen at the moment. n: requests at work and waiting, for the quick model and the larger one."""
    def __init__(self, folder=FOLDER, pid=None):
        self.folder, self.pid, self.lock = folder, pid or os.getpid(), threading.RLock()
        self.kind, self.name, self.began = "other", os.path.basename(sys.argv[0] or "python"), time.time()
        self.n, self.done, self.told = {"quick": [0, 0], "large": [0, 0]}, [], 0.0
        self.rules, self.read = {"paused": [], "first": None}, 0.0
        self.since, self.sum = None, 0.0

    @property
    def key(self):
        return key_of(self.kind, self.name)

    def tell(self):
        with self.lock:
            now = self.told = time.time()
            self.done = [t for t in self.done if now - t < 60]
            write(os.path.join(self.folder, f"{self.pid}.json"), {"pid": self.pid, "kind": self.kind, "name": self.name, "key": self.key, "began": self.began, "n": self.n, "done": self.done, "at": now})

    def orders(self):
        """What the start page wants, looked up a few times a second at most."""
        with self.lock:
            if time.time() - self.read > .3:
                self.rules, self.read = orders(self.folder), time.time()
            return self.rules

    def paused(self):
        """Whether this program has to wait. A world somebody can walk around in never does, because its clock would run on without anybody thinking."""
        on = self.kind != "world" and self.key in self.orders()["paused"]
        with self.lock:
            if on and self.since is None:
                self.since = time.time()
            elif not on and self.since is not None:
                self.sum, self.since = self.sum + time.time() - self.since, None
        return on

    def held(self):
        """How long it has been paused altogether, so that nobody counts that as thinking time."""
        with self.lock:
            return self.sum + (time.time() - self.since if self.since is not None else 0)

    def hold(self):
        """Wait here while this program is paused."""
        while self.paused() and threading.main_thread().is_alive():
            time.sleep(.3)

    def give_way(self, model="quick"):
        """Whether a free slot is for somebody else: the one who goes first has a request waiting. If they have none, nobody leaves the slot empty for them."""
        first = self.orders()["first"]
        if not first or first == self.key:
            return False
        return any(j["key"] == first and j["n"][model][1] and time.time() - j["at"] < FRESH for j in running(self.folder))

    def first(self):
        return self.orders()["first"] == self.key

    @contextlib.contextmanager
    def asking(self, model):
        """Around every request. What it gives is called once a slot is found."""
        n, at = self.n[model], [1]
        def step(to):
            with self.lock:
                if at[0] is not None:
                    n[at[0]] -= 1
                if to is not None:
                    n[to] += 1
                at[0] = to
                self.tell()
        with self.lock:
            n[1] += 1
            self.tell()
        try:
            yield lambda: step(0)
            self.done.append(time.time())
        finally:
            step(None)

    def still_waiting(self):
        if time.time() - self.told > 1:
            self.tell()


class Pulse:
    """Whether a model that has work to do gets anywhere. It can hang while the desktop still answers, and then every slot looks busy."""
    LONG = 30  # seconds without a single new word in any slot

    def __init__(self):
        self.last, self.at = None, 0.0

    def see(self, slots, now):
        """slots: as the desktop describes them. Gives how many seconds nothing has moved, or 0 if that is too short to mean anything."""
        words = lambda s: (n[0] if isinstance(n := s.get("next_token"), list) and n else n or {}).get("n_decoded")
        busy = [s for s in slots if s.get("is_processing")]
        look = [(s.get("id"), s.get("id_task"), words(s)) for s in busy]
        if look != self.last or not busy or any(w is None for *_, w in look):
            self.last, self.at = look, now
        return round(now - self.at) if now - self.at >= self.LONG else 0


def key_of(kind, name):
    """What is paused or put first as one thing. All test cases go together."""
    return kind if kind in ("tests", "world") else name


def write(path, d):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(f"{path}.{threading.get_ident()}", "w") as f:
            json.dump(d, f)
        os.replace(f.name, path)
    except OSError:  # a full disk must not stop the village
        pass


def orders(folder=FOLDER):
    try:
        with open(os.path.join(folder, "orders")) as f:
            d = json.load(f)
        return {"paused": [str(k) for k in d["paused"]], "first": d["first"]}
    except (OSError, ValueError, KeyError, TypeError):
        return {"paused": [], "first": None}


ORDERING = threading.Lock()  # two clicks right after each other must both count


def order(what, key, folder=FOLDER):
    """what: pause, resume, first, or level to put nobody first any more."""
    with ORDERING:
        return change(what, key, folder)


def change(what, key, folder):
    d = orders(folder)
    d["paused"] = [k for k in d["paused"] if k != key] + ([key] if what == "pause" else [])
    if what == "first":
        d["first"] = key
    elif what == "level" or what == "pause" and d["first"] == key:
        d["first"] = None
    write(os.path.join(folder, "orders"), d)
    return d


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except OSError:
        return True


def running(folder=FOLDER):
    """Every program that has asked Qwen something and is still going."""
    out = []
    try:
        names = os.listdir(folder)
    except OSError:
        return out
    for f in names:
        if f.endswith(".json"):
            try:
                with open(os.path.join(folder, f)) as g:
                    d = json.load(g)
            except (OSError, ValueError):
                continue
            if alive(d["pid"]):
                out.append(d)
            else:
                with contextlib.suppress(OSError):
                    os.remove(os.path.join(folder, f))
    return out


HERE = Desk()


def i_am(kind, name):
    HERE.kind, HERE.name = kind, name


def board(slots, going=(), waiting=0, folder=FOLDER):
    """What the start page shows. slots: {model: [how many, how many busy]} as the desktop says. going: recordings that are being made. waiting: test cases still in line."""
    now, rules, rows = time.time(), orders(folder), {}
    for j in running(folder):
        r = rows.setdefault(j["key"], {"key": j["key"], "kind": j["kind"], "names": [], "quick": 0, "large": 0, "waiting": 0, "minute": 0, "controls": True})
        if j["name"] not in r["names"]:
            r["names"].append(j["name"])
        for k in ("quick", "large"):
            r[k] += j["n"][k][0]
            r["waiting"] += j["n"][k][1]
        r["minute"] += sum(now - t < 60 for t in j["done"])
    known = {k: sum(r[k] for r in rows.values()) for k in ("quick", "large")}
    for name in going:  # one that was started before programs wrote down what they do
        rows.setdefault(name, {"key": name, "kind": "recording", "names": [name], "controls": False})
    for k in rules["paused"]:
        rows.setdefault(k, {"key": k, "kind": "tests" if k == "tests" else "recording", "names": [], "quick": 0, "large": 0, "waiting": 0, "minute": 0, "controls": True})
    for r in rows.values():
        r.update(paused=r["key"] in rules["paused"] and r["kind"] != "world", first=r["key"] == rules["first"], inline=waiting if r["key"] == "tests" else 0)
    return {"slots": slots, "jobs": sorted(rows.values(), key=lambda r: (not r["first"], KINDS.index(r["kind"]), r["key"])), "first": rules["first"],
            "others": {k: max(0, slots[k][1] - known[k]) for k in slots or {}}}
