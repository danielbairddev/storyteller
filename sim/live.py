"""Walk into the village yourself. The world runs against a clock, and stands still while nobody has the page open.

python3 sim/live.py --copy alderford3                 a new timeline that starts where that recording was last saved
python3 sim/live.py --copy alderford3 --day 6         or at an earlier save, if the recording kept them
python3 sim/live.py --name alderford3-visit           go back into a world you left open
Then open http://localhost:8421/play
"""
import argparse, fcntl, base64, gzip, hashlib, json, os, pickle, re, shutil, signal, sys, threading, time, traceback, zlib
from http.server import ThreadingHTTPServer
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
import numpy as np
import record
from floors import first_floor
from model import KINDS, PLAYING, URGENT, Model, player_is
from player import LiveVillage
from serve import Handler
from village import DAY, YEAR, Village

RECORDINGS = os.path.join(ROOT, "recordings")
HOUR = 20.0   # real seconds in an hour of village time at normal speed: people walk a metre and a half a second, and a day takes eight minutes
SLOW = .125   # with --rules: how much of that is left while you are in a conversation
AWAY = 240    # real seconds without a key or the mouse before time stops
LISTEN = .25  # with --rules: and while you are close enough to hear others talk
PORT = 8421


class LiveModel(Model):
    """Several conversations ask at the same time. The world's lock is free while an answer is on its way."""
    def __init__(self, kind, folder, used, host, retry=8):
        super().__init__(kind, folder, used, None, host.offline, retry)
        self.kept = {}  # the last few thousand requests and answers, for the debug view
        self.going = {}  # what Qwen is working on right now, and since when
        self.host, self.pen, self.saved = host, threading.Lock(), self.saved[:used]
        with open(self.path, "w") as f:
            f.writelines(json.dumps(r) + "\n" for r in self.saved)
        self.n, self.saved = len(self.saved), []

    def ask(self, jobs, urgent=False):
        out, jobs = [None] * len(jobs), [self.worded(j) for j in jobs]

        def one(i):
            key, URGENT.on = object(), urgent and not PLAYING["behind"]
            self.going[key] = (jobs[i][1].rsplit("KIND:", 1)[-1].split()[0], time.time())
            try:
                out[i] = self.one(*jobs[i])
            finally:
                self.going.pop(key, None)
                URGENT.on = False
        self.host.lock.release()
        try:
            more = [threading.Thread(target=one, args=(i,), daemon=True) for i in range(1, len(jobs))]
            for m in more:
                m.start()
            if jobs:
                one(0)
            for m in more:
                m.join()
            with self.pen, open(self.path, "a") as f:
                for (s, p, *_), (got, sec, tok, bad, no) in zip(jobs, out):
                    self.kept[hashlib.md5((s + p).encode()).hexdigest()[:12]] = {"got": got, "sec": round(sec, 1), "tok": tok, "bad": bad, "no": no, "prompt": p}
                    while len(self.kept) > 3000:
                        self.kept.pop(next(iter(self.kept)))
                    f.write(json.dumps({"mark": hashlib.md5((s + p).encode()).hexdigest()[:12], "got": got, "sec": round(sec, 2), "tok": tok, "bad": bad, **({"no": no} if no else {}), "prompt": p}) + "\n")
                    self.n, self.fresh, self.bad, self.seconds, self.tokens = self.n + 1, self.fresh + 1, self.bad + bad, self.seconds + sec, self.tokens + tok
        finally:
            self.host.lock.acquire()
        return [o[0] if o else None for o in out]


class Host:
    """Keeps the time, moves the world along just ahead of it, and answers the page."""
    def __init__(self, a):
        self.lock, self.name, self.out = threading.Lock(), a.name, os.path.join(RECORDINGS, a.name)
        with open(os.path.join(self.out, "save.pickle"), "rb") as f:
            v, self.n, used, sizes, self.chunk = pickle.load(f)
        record.trim(self.out, sizes)
        if not isinstance(v, LiveVillage):
            v.__class__ = LiveVillage
        self.v, self.waiting = v, None
        v.model, v.host, v.run = LiveModel(a.minds, self.out, used if a.resumed else 0, self), self, a.name
        v.model.words = v.local_words if v.level else None
        self.qwen = a.minds == "qwen"  # the world is without its model for a moment while it is being saved
        v.drive = v.drive or not a.rules  # everyone decides for themselves
        if v.drive:
            v.drop_plots()
        if v.drive and not v.eased:
            v.ease()
        self.origin = v.origin = getattr(v, "origin", None) if a.resumed else a.origin
        self.all = {k: [json.loads(l) for l in open(os.path.join(self.out, k)) if l.strip()] for k in record.LOGS}
        self.pos, self.days = dict.fromkeys(record.LOGS, 0), list(v.frames)
        if not v.piece:
            record.open_piece(v)
        self.base, self.changes, self.nchanges = v.piece, [], 0
        self.pump()
        self.now = v.day * DAY + (0 if v.player is None else .001)
        self.limit, self.speed, self.skip, self.seen, self.rate = self.now, 1.0, v.day * DAY + 5.5 if not v.player and not v.drive else 0, 0.0, 0.0
        self.hour, self.ahead, self.times = HOUR, .004, []  # times: how long the last decisions took, in real seconds
        self.swung = 0.0
        self.tied = False  # the player's own pace follows the village's clock
        self.away = False  # nobody has touched the page for a while
        self.mind, self.mindver, self.mindat = None, 0, 0.0
        self.news = None  # something the player has to be told, such as the death of whoever they took over
        self.slow, self.stuck, self.driver = None, 0.0, None
        self.sent, self.typing, self.state, self.jump, self.walk, self.walkver, self.walkat = {}, 0.0, "open", 0, "", 0, 0.0
        self.manifest, self.mver, self.dmap = {}, 0, ""
        self.tell()
        threading.Thread(target=self.guard, args=(self.clock,), daemon=True).start()
        threading.Thread(target=self.guard, args=(self.world,), daemon=True).start()

    # ---- helpers ---------------------------------------------------------------------------------------
    def guard(self, f, *a):
        try:
            f(*a)
        except Exception:
            traceback.print_exc()
            self.state = "broken"

    def spawn(self, f, *a):
        def go():
            with self.lock:
                try:
                    f(*a)
                except Exception:  # one conversation going wrong shouldn't end the world
                    traceback.print_exc()
        threading.Thread(target=go, daemon=True).start()

    def offline(self, why):
        self.waiting = why or None

    def earshot(self):
        """Villagers' conversations the player is close enough to hear."""
        v, me = self.v, self.v.player
        here = lambda p: (lambda a: a[2] == "talk" and abs(a[0] - me.x) < 7 and abs(a[1] - me.y) < 7 and v.clear(me.x, me.y, a[0], a[1]))(v.at(p, self.now))
        return [c for c in v.open if c is not v.chat and any(here(p) for p in c["speakers"])] if me else []

    def pace(self):
        """Time slows down for conversations, because Qwen needs a few seconds for every reply. Returns how much, and why."""
        c, near = self.v.chat, self.earshot()
        if self.v.drive:
            self.slow = None  # the clock waits for nobody: whoever is thinking stands there or carries on, and pulse() says how many do
        elif c:
            self.slow = (SLOW, f"waiting for {c['asking'].name} to answer" if c["asking"] else f"you are talking with {c['q'].name}")
        elif near:
            who = next((x["asking"].name for x in near if x["asking"]), None)
            self.slow = (LISTEN, f"{who} is thinking of what to say" if who else "you are listening to a conversation")
        else:
            self.slow = None

    def busy(self):
        """What is being waited for, in words, for the page to show."""
        going = list(self.v.model.going.values())
        words = {"line": ("reply", "replies"), "act": ("decision", "decisions"), "think": ("private thought", "private thoughts"), "idea": ("suggestion", "suggestions"), "order": ("plan", "plans"), "after": ("second thought", "second thoughts"), "decide": ("decision", "decisions"), "year": ("look back over the season", "looks back over the season"), "name": ("name for a discovery", "names for discoveries")}
        n = {}
        for k, _ in going:
            n[k] = n.get(k, 0) + 1
        return {"what": ", ".join(f"{c} {words.get(k, (k, k))[c > 1]}" for k, c in n.items()), "sec": round(time.time() - min(t for _, t in going))} if going else None

    def pump(self):
        """Copy whatever is new in the logs, so the page can catch up from wherever it was."""
        for name, attr in record.LOGS.items():
            rows = getattr(self.v, attr)
            self.all[name] += [record.row(self.v, e) for e in rows[self.pos[name]:]]
            self.pos[name] = len(rows)
        self.changes += self.v.changes[self.nchanges:]
        self.nchanges = len(self.v.changes)

    def tell(self, **more):
        v = self.v
        self.manifest = {"name": self.name, "seed": v.seed, "chunks": self.n, "chunkHours": self.chunk * DAY, "end": self.n * self.chunk * DAY, "complete": False, "stopped": True, "yearDays": YEAR, "minds": v.model.label if v.model else None,
                         "goal": self.n * self.chunk * DAY, **record.describe(v), **more}
        return self.manifest

    # ---- time ----------------------------------------------------------------------------------------------
    def clock(self):
        last, told = time.monotonic(), 0
        while True:
            time.sleep(.015)
            if time.time() - told > .5 and time.time() - self.seen < 6 and self.state == "open" and not self.away and self.qwen:
                told = time.time()
                if not PLAYING["behind"]:
                    player_is("around")
                if not PLAYING["behind"] and (self.v.chat or self.v.model and self.v.model.going):  # tests and the storyteller wait until this world needs nothing
                    player_is("talking")
            now = time.monotonic()
            dt, last = min(.2, now - last), now
            if self.state != "open" or time.time() - self.seen > 6 or self.away or self.waiting and self.v.drive:  # without the model everybody would only stand about
                self.rate = 0.0
                continue
            v = self.v
            if self.skip and self.now >= self.skip:
                self.skip = 0
            rate = (4.0 if v.player else 9.0) if self.skip else self.slow[0] / HOUR if self.slow else self.speed / HOUR
            t = min(self.now + dt * rate, self.limit, self.skip or 1e9)
            self.rate = rate if t > self.now else 0.0
            self.stuck = 0.0 if t > self.now or self.skip and t >= self.skip else self.stuck + dt
            self.now = max(self.now, t)

    def world(self):
        while self.state == "open":
            v = self.v
            with self.lock:
                self.limit = v.day * DAY + .01
            day, when = v.hours(), v.day * DAY
            while True:
                with self.lock:
                    if self.state == "done":  # cut short
                        return
                    if self.state != "open":
                        self.finish(day)
                        return
                    ahead = self.ahead = max(.004 if v.drive else .05, self.rate * .4)
                    v.tick(self.now, ahead)
                    self.pace()
                    until, over = time.monotonic() + .012, False
                    while when <= self.now + ahead and time.monotonic() < until:
                        when = next(day, None)
                        if when is None:
                            over = True
                            break
                        self.limit = max(self.limit, when)
                    if over:
                        self.midnight()
                        break
                time.sleep(.02)

    def midnight(self, last=False):
        v = self.v
        p = v.by_id(v.me)
        if p and not p.alive and v.host:  # whoever was taken over died in the night
            v.let_go(self.now)
            self.jump += 1
            self.news = f"{p.name} has died. You are back outside."
        self.pump()
        if v.frames:
            self.days.append(v.frames[-1])
        if v.day % self.chunk == 0:
            record.close_piece(v, self.out, self.n)
            self.n, self.pos, self.nchanges = self.n + 1, dict.fromkeys(record.LOGS, 0), 0
            if not last:
                record.open_piece(v)
        self.write()

    def write(self):
        v = self.v
        record.write(os.path.join(self.out, "manifest.json"), self.tell())
        record.save(v, self.out, self.n, v.model.n, self.chunk, keep=v.day % self.chunk == 0)

    def cut(self, title):
        """Stop at this very moment and keep what happened as a short recording. This world can't be carried on afterwards."""
        v, now = self.v, self.now
        if v.lives is not None:
            v.close_talks(1e9)
        v.legs = {k: [[l[0], min(l[1], round(now, 3)), *l[2:]] for l in L if l[0] < now] for k, L in v.legs.items()}
        for attr in [*record.LOGS.values()]:
            setattr(v, attr, [r for r in getattr(v, attr) if r["t"] <= now + .01])
        v.changes, v.frames = [c for c in v.changes if c[0] <= now], [*v.frames, v.frame()]
        record.close_piece(v, self.out, self.n)
        self.n, self.state = self.n + 1, "done"
        record.write(os.path.join(self.out, "manifest.json"), self.tell(end=round(now, 3), goal=round(now, 3), title=title))
        for f in ("save.pickle",):  # nothing to carry on from
            if os.path.exists(os.path.join(self.out, f)):
                os.remove(os.path.join(self.out, f))

    def finish(self, day):
        """After the goodbye: live the rest of the day, and the next if need be, at full speed, so the recording ends on a whole piece."""
        v = self.v
        for c in list(v.open):
            c["order"] = c["order"][:len(c["lines"])] or c["order"][:1]
        for L in (v.lives or {}).values():
            if L.aside:
                L.mull = L.aside = L.urgent = L.late = False
        v.host = None  # from here on it is an ordinary season: talks are worked out each evening, side by side
        for _ in day:
            pass
        self.midnight()
        while v.day % self.chunk:
            v.step()
            self.midnight(last=True)
        self.state = "done"

    def took(self, sec):
        """A villager was asked and has answered."""
        self.times = [*self.times, sec][-40:]

    def pulse(self):
        """How well the model keeps up: how many are thinking this moment, and how long that usually takes."""
        L = [L for L in (self.v.lives or {}).values() if not L.auto and not L.gone]
        return {"thinking": sum(l.mull for l in L), "of": len(L), "idle": sum(l.mull and not l.aside for l in L), "sec": round(sorted(self.times)[len(self.times) // 2], 1) if self.times else None}

    # ---- the page ------------------------------------------------------------------------------------------
    def tail(self, key, whole=False):
        L = self.v.legs.get(key) or []
        return L if whole else [l for l in L[-8:] if l[1] > self.now - .5] or L[-1:]

    def legs(self, cid, whole=False):
        out, sent = {}, self.sent.setdefault(cid, {})
        for key in self.v.legs:
            if key == self.v.me and not whole and not (self.v.player and self.v.led(self.v.player)):
                continue
            t = record.worded(self.v, {key: self.tail(key, whole)})[key]
            mark = json.dumps(t[-4:])
            if whole or sent.get(key) != mark:
                sent[key], out[key] = mark, t
        return out

    def walkable(self):
        """Where feet can go, refreshed once a second."""
        if time.time() - self.walkat > 1:
            self.walkat = time.time()
            w = base64.b64encode(np.packbits(np.array(self.v.cost) > 0, bitorder="little").tobytes()).decode()
            if w != self.walk:
                self.walk, self.walkver = w, self.walkver + 1
            mind = self.v.inside()
            if mind != self.mind:
                self.mind, self.mindver = json.loads(json.dumps(mind)), self.mindver + 1
            m = json.dumps(self.tell())
            if m != self.dmap:
                self.dmap, self.mver = m, self.mver + 1

    def hello(self, cid):
        self.sent = {cid: {}}
        self.pump()
        self.walkable()
        return {"manifest": self.manifest, "map": record.map_of(self.v), "base": self.base, "changes": sorted(self.changes, key=lambda c: c[0]), "days": self.days, "legs": self.legs(cid, True),
                "rows": self.all, "have": {**{k: len(r) for k, r in self.all.items()}, "changes": len(self.changes)}, "hour": HOUR, **self.brief()}

    def brief(self):
        v, me = self.v, self.v.player
        talks = [v.heard_as(c) for c in self.earshot()]
        slow = {"to": 0, "why": "nobody has touched this page for a few minutes. Move the mouse to carry on"} if self.away else {"to": 0, "why": f"the model isn't answering ({self.waiting}). Everything waits until it is back"} if self.waiting and v.drive else {"to": 0, "why": "the village is working out what happens next"} if self.stuck > .4 and self.state == "open" else {"to": self.slow[0], "why": self.slow[1]} if self.slow and not self.skip else None
        chat = v.chat or v.said_last
        return {"now": round(self.now, 4), "rate": self.rate, "speed": self.speed, "skip": bool(self.skip), "busy": self.busy(), "pulse": self.pulse() if v.drive else None, "slow": slow, "state": self.state, "waiting": self.waiting, "today": v.frame(), "day": v.day,
                "me": me and {"id": me.id, "x": v.at(me, self.now)[0], "y": v.at(me, self.now)[1], "jump": self.jump, "home": v.buildings[me.home]["kind"], "bed": me.bed, "villager": not me.player}, "mindver": self.mindver, "news": self.news, "talks": talks, "chat": v.heard_as(chat) if chat else None, "drive": v.drive, "feed": list(v.feed), "hint": v.idea, "plan": v.plan_seen() if v.drive else None, "deciding": [p.id for p in v.near_minds(self.now)], "health": round(me.health) if me else None, "carry": v.carrying(me) if me and v.drive else None, "hands": v.hands(self.now) if me and v.drive else [], "spirits": v.spirits_line(me, self.now).strip() if me else "", "jobs": v.jobs(self.now) if me and v.drive else [], "force": v.force_hands(self.now) if me else [], "bound": {"how": v.captive(me, self.now), "text": v.plight(me, self.now).split(" and could")[0], "led": me.led is not None} if me and v.drive and v.captive(me, self.now) else None, "walkver": self.walkver, "mver": self.mver}

    looked = None

    def tick(self, d):
        v = self.v
        back = self.seen and time.time() - self.seen > 6
        self.seen, self.away = time.time(), float(d.get("idle") or 0) > AWAY
        self.tied = bool(d.get("tied"))
        if v.player and v.led(v.player):  # the village walks them, and they look about on the way
            x, y, _ = v.at(v.player, self.now)
            if (int(x), int(y)) != self.looked:
                self.looked = (int(x), int(y))
                v.look(v.player, x, y, self.now)
        elif v.player and self.state == "open" and not self.skip and d.get("jump") == self.jump and "x" in d:
            if not v.moved(float(d["x"]), float(d["y"]), bool(d.get("moving")), self.now):
                self.jump += 1
        c = v.chat
        if c and c["speakers"][0] is c["q"]:  # someone who came up to the player gives up if they get no answer
            if d.get("typing") or c["asking"] or len(c["lines"]) != 1 or back or not c["stamp"]:
                c["stamp"] = time.time()
            elif time.time() - c["stamp"] > 45:
                v.end_chat(f"{c['q'].name} gives up waiting for an answer.")
        if v.player and v.driven(v.player) and not c and not self.skip and self.state == "open" and not self.away and v.thinking and self.now - v.thinking["t"] > 1.5:
            v.wonder()  # their mind doesn't stand still
        if d.get("typing"):
            self.typing = time.time() + 1.5
        self.pump()
        self.walkable()
        have, out = d.get("have") or {}, {**self.brief(), "legs": self.legs(d.get("cid")), "rows": {}}
        for k, rows in {**self.all, "changes": self.changes}.items():
            if have.get(k, 0) < len(rows):
                out["rows"][k] = rows[have.get(k, 0):]
        out["have"] = {**{k: len(r) for k, r in self.all.items()}, "changes": len(self.changes)}
        if d.get("walkver") != self.walkver:
            out["walk"] = self.walk
        if d.get("mindver") != self.mindver:
            out["mind"] = self.mind
        if d.get("mver") != self.mver:
            out["manifest"] = self.manifest
        gone = v.by_id(v.me)
        if gone and not gone.alive and gone.left is None:
            self.news, self.jump = f"{gone.name} has died.", self.jump + 1
            v.let_go(self.now)
            v.me = None
        me = v.player
        if me and me.seen != getattr(me, "told", None) or d.get("walkver") is None and me:
            me.told, w = me.seen, len(v.cost[0]) * len(v.cost)
            out["seen"] = base64.b64encode(zlib.compress(me.seen.to_bytes((w + 7) // 8, "little"), 1)).decode()
        return out

    def do(self, what, d):
        v = self.v
        if what == "quit":  # another world is being opened. This one goes back to its last midnight
            threading.Timer(.2, lambda: os._exit(0)).start()
            return {"ok": True}
        if what == "hello":
            self.seen, self.driver = time.time(), d.get("cid")
            return self.hello(d.get("cid"))
        if d.get("cid") != self.driver:
            return {"elsewhere": True}
        if what == "ask":  # debug view: exactly what somebody was told, and what came back
            return v.model.kept.get(str(d.get("mark"))) or {"error": "This request is from before the world was last opened, so its text isn't at hand."}
        if what == "tick":
            return self.tick(d)
        if what == "speed":
            self.speed = min(10.0, max(1.0, float(d["speed"])))
        elif what == "join":
            name = str(d.get("name", "")).strip().capitalize()
            if v.guest:
                return {"error": "You are already here."}
            v.let_go(self.now)
            old = v.by_id(d["back"]) if d.get("back") else None
            if old and old.player and not old.alive and old.died is None and not self.skip and self.state == "open":
                v.come_back(old, self.now)
                self.jump, self.walkat = self.jump + 1, 0.0
                return {"ok": True}
            if not re.fullmatch(r"[A-Za-z]{2,14}", name):
                return {"error": "Use one word of 2 to 14 plain letters."}
            if any(p.name.lower() == name.lower() for p in v.people) or name.lower() in {x.lower() for x in v.names_known()}:
                return {"error": f"Somebody here is already called {name}, or used to be."}
            if self.skip:
                return {"error": "The village isn't up yet. Try again in a moment."}
            v.join(name, "m" if d.get("sex") == "m" else "f", max(18, min(70, int(d.get("age") or 25))), d.get("race") if d.get("race") in ("human", "elf", "dwarf", "orc") else "human", self.now, "god" if d.get("standing") == "god" else "trusted" if d.get("trusted") else "")
            self.jump, self.walkat = self.jump + 1, 0.0
        elif self.state != "open" or self.skip:
            return {"error": "Not just now. Try again in a moment."}
        elif what == "leave":
            v.end_chat("")
            v.leave(self.now)  # the world stays open, so they can walk back in
            self.jump, self.walkat = self.jump + 1, 0.0
        elif what == "cut":
            self.cut(str(d.get("title", ""))[:120])
        elif what == "close":
            v.end_chat("")
            v.leave(self.now)
            self.state = "leaving"
        elif what == "possess":
            why = v.take_over(next((p for p in v.people if p.id == d.get("to")), None), self.now)
            if why:
                return {"error": why}
            self.jump, self.walkat = self.jump + 1, 0.0
        elif not v.player:
            return {"error": "You aren't in the village."}
        elif what == "release":
            v.end_chat("")
            v.let_go(self.now)
            self.jump, self.walkat = self.jump + 1, 0.0
        elif what == "think":
            v.wonder()
        elif what == "suggest":
            v.hint() if v.drive else v.suggest()
        elif what == "say" and v.drive:
            words, loud = " ".join(str(d.get("text", "")).split())[:400], d.get("loud") if d.get("loud") in ("quiet", "normal", "shout") else "normal"
            why = v.speak(words, d.get("to"), loud, self.now) if words else None
            if why:
                return {"error": why}
        elif what == "plan" and v.drive:
            words = " ".join(str(d.get("text", "")).split())[:400]
            why = v.take_orders(words, self.now, bool(d.get("quiet"))) if words else None
            if why:
                return {"error": why}
        elif what == "halt":
            v.stop_plan(self.now)
        elif what == "work" and v.drive:
            v.stop_plan(self.now)
            why = v.do_job(str(d.get("do")), str(d.get("what") or "")[:60], self.now)
            if why:
                return {"error": why}
        elif what == "hand" and v.drive:
            v.stop_plan(self.now)
            why = v.by_hand(str(d.get("do")), str(d.get("what") or "")[:60], d.get("to"), self.now)
            if why:
                return {"error": why}
        elif what == "force" and v.drive:
            if d.get("do") != "struggle":
                v.stop_plan(self.now)
            if time.time() - self.swung < .5:
                return {"ok": True}
            self.swung = time.time()
            why = v.by_force(str(d.get("do")), d.get("to") or None, self.now)
            if why:
                return {"error": why}
        elif what == "hit" and v.drive:
            v.stop_plan(self.now)
            if time.time() - self.swung < .8:
                return {"ok": True}
            self.swung = time.time()
            why = v.swing(d.get("to"), self.now)
            if why:
                return {"error": why}
        elif what == "talk":
            why = v.greet(next((p for p in v.people if p.id == d.get("to")), v.player), self.now)
            if why:
                return {"error": why}
        elif what == "say":
            v.say(" ".join(str(d.get("text", "")).split())[:400])
        elif what == "bye":
            v.end_chat("")
        elif what == "sleep":
            me, h = v.player, self.now % DAY
            if v.drive:
                return {"error": "There is no night to sleep through any more."}
            if 5 <= h < 18:
                return {"error": "It's too early to go to bed."}
            v.end_chat("")
            v.stop_plan(self.now)
            me.x, me.y = me.bed
            v.legs[me.id].append([round(self.now, 3), round(self.now - h + (6.6 if h < 5 else 30.6), 3), "sleep", list(me.bed), "Asleep"])
            self.skip, self.jump = self.now - h + (6.6 if h < 5 else 30.6), self.jump + 1
        else:
            return {"error": "Unknown request."}
        return {"ok": True}


class Page(Handler):
    protocol_version = "HTTP/1.1"
    host = None

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/live/info":
            return self.reply({"name": self.host.name, "state": self.host.state, "origin": self.host.origin, "seed": self.host.v.seed, "pid": os.getpid()})
        if path == "/" and "run=" not in self.path:  # the front page belongs to serve.py. Here there is only the village itself
            self.send_response(302)
            self.send_header("Location", "/play")
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if path in ("/viewer/tests.html", "/viewer/tracker.html"):  # there is one line of tests, and serve.py keeps it
            self.send_response(302)
            self.send_header("Location", f"http://localhost:8420{path}")
            self.send_header("Content-Length", "0")
            return self.end_headers()
        if path == "/play":
            self.path = "/viewer/index.html"
        super().do_GET()

    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(min(size, 100_000))
        if not self.from_here():
            return self.reply({"error": "Only this Mac's own page may do that."}, 403)
        if not self.path.startswith("/live/"):
            return self.reply({"error": "not found"}, 404)
        try:
            with self.host.lock:
                out = self.host.do(self.path[6:], json.loads(body or b"{}"))
        except (ValueError, KeyError, TypeError):
            traceback.print_exc()
            return self.reply({"error": "That request couldn't be read."}, 400)
        self.reply(out)
        if self.host.state == "done" and self.path == "/live/tick":
            threading.Timer(3, lambda: os._exit(0)).start()


def fork(source, name, day):
    """Copy a recording up to one of its saves. The original is only read."""
    src, out = os.path.join(RECORDINGS, source), os.path.join(RECORDINGS, name)
    path = os.path.join(src, "save.pickle")
    chunk = json.load(open(os.path.join(src, "manifest.json")))["chunkHours"] / DAY
    if day is not None:
        kept = sorted(f for f in os.listdir(os.path.join(src, "saves")) if f.endswith(".gz")) if os.path.isdir(os.path.join(src, "saves")) else []
        best = [f for f in kept if int(f[:5]) * chunk <= day]
        path = os.path.join(src, "saves", best[-1]) if best else path
    data = (gzip.open if path.endswith(".gz") else open)(path, "rb").read()
    v, n, used, sizes, chunk = pickle.loads(data)
    os.makedirs(out)
    for i in range(n):
        shutil.copy2(os.path.join(src, f"chunk_{i:05d}.json"), out)
    for f in ("map.json", "story.json", *record.LOGS):
        if os.path.exists(os.path.join(src, f)):
            shutil.copy2(os.path.join(src, f), out)
    record.trim(out, sizes)
    m = json.load(open(os.path.join(src, "manifest.json")))
    m.pop("waiting", None)
    record.write(os.path.join(out, "manifest.json"), {**m, "name": name, "chunks": n, "end": n * chunk * DAY, "complete": False, "stopped": True, "origin": {"run": source, "day": v.day}})
    with open(os.path.join(out, "save.pickle"), "wb") as f:
        f.write(data)
    return {"run": source, "day": v.day}


def fresh(name, seed, floor=False):
    """A new village on its first day of spring: everybody healthy, the stores full and nothing remembered yet. Or the first morning on a floor."""
    out = os.path.join(RECORDINGS, name)
    os.makedirs(out)
    v = LiveVillage(seed, strangers=not floor, floor=floor)
    v.drive, v.run, v.origin = True, name, None
    if floor:
        first_floor(v)
    record.write(os.path.join(out, "map.json"), record.map_of(v))
    for f in record.LOGS:
        open(os.path.join(out, f), "w").close()
    record.write(os.path.join(out, "manifest.json"), {"name": name, "seed": seed, "chunks": 0, "chunkHours": 2 * DAY, "end": 0, "complete": False, "stopped": True, "yearDays": YEAR, "minds": "Qwen", "goal": 0, **record.describe(v)})
    record.save(v, out, 0, 0, 2)


def main():
    a = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    a.add_argument("--copy", help="the recording to start from")
    a.add_argument("--fresh", type=int, metavar="SEED", help="start a new village on its first day. The same number always gives the same people")
    a.add_argument("--floor", type=int, metavar="SEED", help="start on the first morning of the first floor, a land with monsters and a boss")
    a.add_argument("--day", type=int, help="start from the last save at or before this day")
    a.add_argument("--name", help="what to call the new timeline")
    a.add_argument("--minds", choices=list(KINDS), default="qwen")
    a.add_argument("--rules", action="store_true", help="simple rules pick everyday work, as in older seasons")
    a.add_argument("--behind", action="store_true", help="for tests: only use Qwen's spare slots while somebody is playing elsewhere")
    a.add_argument("--port", type=int, default=PORT)
    a = a.parse_args()
    seed, sort = (a.fresh, "fresh") if a.floor is None else (a.floor, "floor")
    if not a.name and seed is not None:
        i = 1
        while os.path.exists(os.path.join(RECORDINGS, f"{sort}{i}")):
            i += 1
        a.name = f"{sort}{i}"
    if seed is not None and not os.path.exists(os.path.join(RECORDINGS, a.name)):
        fresh(a.name, seed, sort == "floor")
    if not a.name:
        i = 1
        while os.path.exists(os.path.join(RECORDINGS, f"{a.copy}-visit{i}")):
            i += 1
        a.name = f"{a.copy}-visit{i}"
    if not re.fullmatch(r"[\w-]+", a.name) or not (a.copy or os.path.exists(os.path.join(RECORDINGS, a.name, "save.pickle"))):
        sys.exit("Say which recording to start from with --copy.")
    a.resumed = os.path.exists(os.path.join(RECORDINGS, a.name))
    a.origin = None if a.resumed else fork(a.copy, a.name, a.day)
    a.lock = open(os.path.join(RECORDINGS, a.name, ".open"), "w")
    try:
        fcntl.flock(a.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(f"{a.name} is already open in another program.")
    PLAYING["here"], PLAYING["behind"] = not a.behind, a.behind
    if a.port == PORT:  # this is now the world the front page opens
        with open(os.path.join(RECORDINGS, ".world"), "w") as f:
            f.write(a.name)
    Page.host = Host(a)
    signal.signal(signal.SIGTERM, lambda *_: os._exit(0))
    print(f"{a.name}: open http://localhost:{a.port}/play", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), Page).serve_forever()


if __name__ == "__main__":
    main()
