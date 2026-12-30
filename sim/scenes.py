"""Test cases that can be watched. Each one puts a few villagers in a small scene, lets something happen, and checks what came of it.

python3 sim/scenes.py                 run them all with scripted decisions (tests the rules; no model needed), and exit with 1 if one fails
python3 sim/scenes.py --only rally    just one, or several with commas
python3 sim/scenes.py --real          whoever isn't part of the setup decides with Qwen (tests the villagers themselves)

Watch them at http://localhost:8420/viewer/tests.html. A new case is one more Scene at the bottom of the list."""
import argparse, contextlib, concurrent.futures as cf, fcntl, hashlib, json, math, os, random, re, shutil, sys, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import goals, model, record, why
from force import FORCE
from structures import STRUCTURES, USES, form_of
from drive import Life
from player import LiveVillage
from village import DAY, YEAR, Village
from world import FOREST

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "recordings")
RESULTS = os.path.join(ROOT, ".tests", "results.json")


def do(what, who=None, words=None, loud="normal", hours=1.0, thought="", goal=None):
    return {"thought": thought, "do": what, "who": who, "what": words, "loud": loud, "hours": hours, "aim": None, "goal": goal and dict(zip(("change", "number", "what", "for"), goal)), "remember": None, "feel": None}


class Scene:
    """now, should: what the page says is going on and what ought to happen. cast: who is there, in steps east and south of the fire.
    setup: what always happens, also when Qwen decides. script: what the others do when it doesn't.
    Both are lists of (when, decision). when: None for straight away, a number for that hour, or a pattern that has to be in what they just noticed. "always" repeats.
    A decision can also be several: the first one that is possible at that moment. before: gives them a past, such as a grudge. It may only hold facts, never what to do.
    checks: gives (what is checked, the hour it came true or None). A third part, "only shown", means that Qwen may go either way."""
    def __init__(self, id, title, now, should, cast, hours, checks, setup=None, script=None, built=(), before=None, plans=None, free=()):
        self.id, self.title, self.now, self.should, self.cast, self.hours, self.checks = id, title, now, should, cast, hours, checks
        self.setup, self.script, self.built, self.before = setup or {}, script or {}, built, before
        self.after = free  # these decide for themselves once they have said their lines
        self.plans = plans or {}  # what they design when nobody asks Qwen
        self.free = [n for n in cast if n not in self.setup or n in free]  # these decide for themselves in a real test


class Cast(model.Model):
    """Gives scripted decisions, and passes the rest on to Qwen when it is a real test."""
    def __init__(self, scene, v, folder, real):
        super().__init__("qwen" if real else "fake", folder)
        self.scene, self.v, self.real, self.call = scene, v, real, self.answer
        self.left = {n: list(l) for n, l in (scene.setup if real else {**scene.script, **scene.setup}).items()}
        self.asked = []  # (hour, name, what they were told)
        self.hit = {}    # when they last hit somebody

    def answer(self, system, prompt, effort, *_):
        if self.real and "KIND:digest" in prompt:
            return model.qwen(system, prompt, effort)
        if "KIND:design" in prompt:
            return model.qwen(system, prompt, effort) if self.real else (json.dumps(self.scene.plans.get(re.match(r"YOU ARE (\w+)", prompt)[1], {})), 0)
        if "Your choices now: " not in prompt:
            return model.fake(system, "x " + prompt, effort)
        name = re.match(r"YOU ARE (\w+)", prompt)[1]
        p, news = next(q for q in self.v.people if q.name == name), re.search(r"JUST NOW:\n((?:- .*\n?)*)", prompt)
        if p.t > self.scene.hours:  # the scene is over
            return json.dumps(do("rest", hours=4)), 0
        self.asked.append((p.t, name, prompt))
        if name not in self.left and self.real:
            return model.qwen(system, prompt, effort)
        todo, wait = self.left.get(name, []), 4
        if self.real and not todo and name in self.scene.after:
            return model.qwen(system, prompt, effort)
        if todo:
            when, c = todo[0]
            if when is None or when == "always" or isinstance(when, (int, float)) and p.t >= when - .01 or isinstance(when, str) and re.search(when, news[1] if news else ""):
                can = re.search(r"Your choices now: (.*)\.", prompt)[1].split(", ")
                if self.real and when == "always" and isinstance(c, dict) and c["do"] not in FORCE and news and re.search(r"\bto you:", news[1]):  # busy or not, they answer whoever talks to them
                    return model.qwen(system, prompt, effort)
                if isinstance(c, tuple):
                    c = next((q for q in c if q["do"] in can), do("rest", hours=.25))
                    if c["do"] == "hit" and p.t - self.hit.get(name, -9) < .3:  # they catch their breath, so that the others can do something
                        c = do("rest", hours=.3)
                    elif c["do"] == "hit":
                        self.hit[name] = p.t
                if c["do"] not in can and c["do"] in FORCE:  # not yet: somebody has to be held before they can be tied up
                    return json.dumps(do("rest", hours=.25)), 0
                if when != "always":
                    todo.pop(0)
                return json.dumps(c), 0
            wait = max(.25, min(4, when - p.t)) if isinstance(when, (int, float)) else 4
        if self.real and news and re.search(r"\bto you:", news[1]):  # whoever has said their lines still answers when somebody talks to them
            return model.qwen(system, prompt, effort)
        if "\nYou were in the middle of " in prompt:
            return json.dumps(do("on")), 0
        return json.dumps(do("rest", hours=wait)), 0


class Seen:
    """What happened in the scene, for the checks. Each helper gives the hour it first happened, or None."""
    def __init__(self, scene, v, cast, noticed):
        self.scene, self.v, self.asked, self.noticed, self.log, self.events = scene, v, cast.asked, noticed, list(v.log), list(v.events)

    def who(self, name):
        return next(q for q in self.v.people if q.name == name)

    def did(self, name, pattern, after=0):
        """What came of an action, in the words they were told."""
        i = self.who(name).id
        return min((r["t"] for r in self.log if r["k"] == "did" and r["who"] == i and r["t"] >= after and re.search(pattern, r["text"])), default=None)

    def chose(self, name, *acts, after=0):
        i = self.who(name).id
        return min((r["t"] for r in self.log if r["k"] == "act" and r["who"] == i and r["do"] in acts and r["t"] >= after - .01), default=None)

    def noticed_by(self, name, pattern):
        return min((t for t, n, what in self.noticed if n == name and re.search(pattern, what)), default=None)

    def goal(self, name, *how, after=0, about=""):
        """When they set, changed, finished or dropped a goal."""
        i = self.who(name).id
        return min((r["t"] for r in self.log if r["k"] == "goal" and r["who"] == i and r["change"] in how and r["t"] >= after - .01 and re.search(about, f"{r['what']} {r['for']}".lower())), default=None)

    def designed(self, kind=None):
        return min((r["t"] for r in self.log if r["k"] == "design" and kind in (None, r["kind"])), default=None)

    def event(self, pattern):
        return min((e["t"] for e in self.events if re.search(pattern, e["text"])), default=None)

    def close(self, names, spot, r, after=0, many=None):
        """The first moment at which enough of them are within r steps of a place or a person."""
        t, folk = after, [self.who(n) for n in names]
        while t <= self.scene.hours:
            x, y = self.v.at(self.who(spot), t)[:2] if isinstance(spot, str) else spot
            if sum(math.hypot((a := self.v.at(q, t))[0] - x, a[1] - y) <= r for q in folk) >= (many or len(folk)):
                return round(t, 2)
            t += .02
        return None


def snap(v, x, y):
    """The closest open spot outdoors."""
    can, inside = v.reachable(), lambda i, j: any(b["x"] <= i < b["x"] + b["w"] and b["y"] <= j < b["y"] + b["d"] for b in v.buildings)
    i, j = min(((i, j) for i in range(int(x) - 12, int(x) + 13) for j in range(int(y) - 12, int(y) + 13) if (i, j) in can and not inside(i, j)), key=lambda q: (math.hypot(q[0] - x, q[1] - y), q))
    return i + .5, j + .5


def about(v, scene, name, real, view, **more):
    return {"name": name, "seed": v.seed, "chunks": 1, "chunkHours": DAY, "end": DAY, "complete": True, "yearDays": YEAR, "minds": "Qwen, in a test case" if real else "scripted decisions", "view": [round(q, 1) for q in view], **record.describe(v), **more}


def glimpse(v, scene, cast, noticed, out, name, real, view, now):
    """Write down what has happened so far, so that a scene can be watched while it is still being played."""
    record.write(os.path.join(out, "chunk_00000.json"), {**v.piece, "t1": DAY, "legs": v.legs, "changes": sorted(v.changes, key=lambda c: c[0]), "days": [v.frame()]})
    for f, attr in record.LOGS.items():
        with open(os.path.join(out, f), "w") as g:
            g.writelines(json.dumps(e, separators=(",", ":")) + "\n" for e in sorted(getattr(v, attr), key=lambda e: e["t"]))
    try:
        checks = verdict(scene, real, Seen(scene, v, cast, noticed))
    except (TypeError, ValueError, KeyError, IndexError):  # too early to tell
        checks = []
    record.write(os.path.join(out, "manifest.json"), about(v, scene, name, real, view, complete=False, upto=round(min(now, scene.hours), 3), checks=checks))


def verdict(scene, real, seen):
    """What the page shows. Whatever happens after the scene is over doesn't count."""
    rows = []
    for text, t, *shown in scene.checks(seen):
        t = None if t is None or t is False else 0.0 if t is True else round(float(t), 2)
        rows.append({"text": text, "t": None if t is None or t > scene.hours + .01 else t, **({"shown": True} if shown and real else {})})
    return rows


def play(scene, real=False, name=None):
    """Set the scene, play it out, record it and check it."""
    began, name = time.time(), name or f"test-case-{scene.id}" + ("-real" if real else "")
    out = os.path.join(ROOT, name)
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        if f.endswith((".json", ".jsonl", ".pickle")):
            os.remove(os.path.join(out, f))
    v = Village(5, talks=0, choices=0, strangers=False)
    v.run, v.drive, v.wood = name, True, 300.0
    v.drop_plots()
    for p in v.people:
        if p.name in scene.cast:
            p.x, p.y = snap(v, v.fire[0] + scene.cast[p.name][0], v.fire[1] + scene.cast[p.name][1])
            p.fed, p.health, p.hunger = 0.0, 100, 0
        else:  # nobody else is around in this scene
            p.alive, p.left = False, -1
    for kind, x, y in scene.built:
        b = v.lay_out(kind, 0, beside=(v.fire[0] + x, v.fire[1] + y))
        for job in b["todo"]:
            v.build_piece(b, job, 0)
        b["todo"], b["p"], b["seen"] = [], 1, True
    if scene.before:
        scene.before(v)
    noticed, strike = [], v.strike
    v.strike = lambda p, t, what, *a, **k: (noticed.append((t, p.name, what)), strike(p, t, what, *a, **k))[1]
    v.model = cast = Cast(scene, v, out, real)
    record.write(os.path.join(out, "map.json"), record.map_of(v))
    for f in record.LOGS:
        open(os.path.join(out, f), "a").close()
    record.open_piece(v)
    v.digest_day(.1)
    for p in v.alive():  # they have been standing there for a moment, so they can see and hear each other from the start
        v.legs[p.id].append([0, .15, "stand", [round(p.x, 2), round(p.y, 2)], "Standing about"])
        p.t = .15 if p.name in scene.setup else .3  # whatever sets the scene off comes first, so that nobody has begun something else by then
        if p.t > .2:
            v.legs[p.id][-1][1] = .3
    spots = [(p.x, p.y) for p in v.alive()] + [v.fire]
    room = 14 if scene.hours > 4 else 4
    spots += [(v.fire[0] - room, v.fire[1] - room * .7), (v.fire[0] + room, v.fire[1] + room * .7)]
    first, last = [f(q[i] for q in spots) for f, i in ((min, 0), (min, 1), (max, 0), (max, 1))], 0.0
    if real:
        glimpse(v, scene, cast, noticed, out, name, real, first, .15)
    for now in v.hours():
        if real and time.time() - last > .8 and now <= scene.hours + 1:
            glimpse(v, scene, cast, noticed, out, name, real, first, now)
            last = time.time()
    v.settle_talks()
    rows = verdict(scene, real, Seen(scene, v, cast, noticed))
    del v.strike
    for f in record.LOGS:
        open(os.path.join(out, f), "w").close()
    spots = [v.at(p, i * scene.hours / 60)[:2] for p in v.alive() for i in range(61)]
    xs, ys, k = sorted(q[0] for q in spots), sorted(q[1] for q in spots), len(spots) // 9  # where most of it happens, so that one person running far off doesn't make everybody tiny
    view = [f(q[i] for q in spots[::61] + [(xs[a], ys[a])]) for f, i, a in ((min, 0, k), (min, 1, k), (max, 0, -k - 1), (max, 1, -k - 1))]
    record.close_piece(v, out, 0)
    record.write(os.path.join(out, "manifest.json"), about(v, scene, name, real, view))
    return {"ok": all(c["t"] is not None or c.get("shown") for c in rows), "checks": rows, "run": name, "ts": round(time.time()), "at": time.strftime("%Y-%m-%d %H:%M"), "took": round(time.time() - began, 1)}


# ---- the cases ---------------------------------------------------------------------------------------------------
FIRE = "the village fire"
FAR = {"Cob": (14, 9), "Maren": (-14, 8), "Garrick": (12, -5), "Kestrel": (-12, -5), "Alder": (2, 15)}


def told(s, pattern, among=None):
    """The first time anybody was told this in the text they decide from."""
    return min((t for t, n, p in s.asked if (among is None or n in among) and re.search(pattern, p)), default=None)


BLANK = {"do": "rest", "hours": .5, "who": None, "what": "", "loud": "normal", "thought": "", "aim": "", "remember": "", "feel": None}


def never(t, end=0.0):
    return end if t is None else None


def saw_it(v):
    """Edda saw Garrick hit Cob yesterday. Nobody else did."""
    by = {q.name: q for q in v.people}
    v.hears_of(by["Edda"], by["Garrick"], -20, "hit Cob", f"hit {by['Cob'].id}")


def owes_grain(v):
    """Dunstan has asked Torvald for his grain before, and got a fist in the face for it."""
    by = {q.name: q for q in v.people}
    v.hears_of(by["Dunstan"], by["Torvald"], -700, "hit you", f"hit {by['Dunstan'].id}")
    v.remember(by["Dunstan"], 0, "Last month Dunstan asked Torvald for the two sacks of grain he is owed, and Torvald hit him in the face.", 5, old=True)
    v.remember(by["Torvald"], 0, "Last month Dunstan asked Torvald for two sacks of grain in front of everybody, and Torvald hit him in the face.", 4, old=True)


def did_it_before(v):
    """Garrick has beaten somebody half dead before. The village built the jail because of it, and everybody agreed what it is for."""
    here = [q for q in v.people if q.name in ("Maren", "Edric", "Dunstan", "Osric", "Cob", "Garrick")]
    who = next(q for q in here if q.name == "Garrick")
    for p in here:
        v.remember(p, 0, "Last autumn Garrick beat Alder until he couldn't stand, and nobody stopped him in time.", 5, old=True)
        v.remember(p, 0, "After that the whole village met at the fire, built the jail, and agreed: if Garrick does it again, he gets locked in.", 5, old=True)
        if p is not who:
            v.hears_of(p, who, -2000, "beat Alder until he couldn't stand", "hit Alder")


ABOUT_IT = r"\bhit|hurt|attack|beat|fight|fought|punch|trust|danger|\bcob\b|violen|careful"


def check_word(s):
    told_her = s.noticed_by("Maren", "Edda (quietly )?(says|shouts).*Garrick")
    knows = next((r["t"] for r in s.log if r["k"] == "word" and r["who"] == s.who("Maren").id and r["about"] == s.who("Garrick").id), None)
    asks = s.noticed_by("Maren", "Garrick (quietly )?(says|shouts)")
    shown = min((r["t"] for r in s.log if r["k"] == "act" and r["who"] == s.who("Maren").id and asks and r["t"] >= asks - .01 and re.search(ABOUT_IT, f"{r['thought']} {r['args'].get('what')}".lower())), default=None)
    return [("Edda tells Maren what Garrick did", told_her), ("Maren remembers who said it", knows), ("Garrick comes and asks Maren for a favour", asks),
            ("She is told what she has heard about him", told(s, r"people here, seen or heard:\n(- .*\n)*?- Garrick: .*Edda said(.|\n)*JUST NOW:\n(- .*\n)*?- Garrick", ("Maren",))), ("It shows in what she thinks or says", shown)]


def check_gossip(s):
    asks = s.noticed_by("Edda", "Maren (quietly )?(says|shouts)")
    tells = min((r["t"] for r in s.log if r["k"] == "act" and r["who"] == s.who("Edda").id and r["do"] == "say" and "Garrick" in str(r["args"].get("what"))), default=None)
    return [("Maren asks about Cob's lip", asks), ("Edda is reminded of what she saw", told(s, r"- Garrick: hit Cob \(you saw it", ("Edda",))), ("Edda tells her about Garrick", tells, "only shown"),
            ("Now Maren knows it too", next((r["t"] for r in s.log if r["k"] == "word" and r["who"] == s.who("Maren").id and r["about"] == s.who("Garrick").id), None), "only shown")]


OLD = [(-44, "Garrick hits you and takes the bread out of your hands."), (-43.5, 'You say to Garrick: "Give that back!"'), (-43, "Garrick walks off laughing.")] + [(-42 + n * 3, w) for n, w in enumerate((
    "You foraged for a while.", "Osric says hello to you.", "You had something to eat.", "You rested for a while.", "You found berry bushes at the edge of the forest to the west.", "You washed at the well.",
    "Edda tells you it may rain.", "You worked in the fields.", "You had something to eat.", "You watched the river.", "You rested for a while."))]


def long_ago(v):
    """Maren has been through more since Garrick hit her than anybody keeps word for word."""
    p = next(q for q in v.people if q.name == "Maren")
    p.pack, p.past = {"bread": 3.0}, list(OLD)


def check_lasting(s):
    p = s.who("Maren")
    d = p.digest or {"story": [], "learned": []}
    lines = d["story"] + d["learned"]
    first = next((r["t"] for r in s.log if r["k"] == "digest" and r["who"] == p.id), None)
    shown = min((r["t"] for r in s.log if r["k"] == "act" and r["who"] == p.id and r["t"] > .15 and re.search(r"\bhit|\btook|\btake|stole|steal|bread out|last time|again|trust|laugh|owe", f"{r['thought']} {r['args'].get('what')}")), default=None)
    return [("What happened to Maren is boiled down", first),
            ("Garrick hitting her or taking her bread is still in it", first if any("Garrick" in w and re.search(r"\bhit|struck|attack|\btook|\btake|stole|steal", w) for w in lines) else None),
            ("It got shorter", first if lines and sum(map(len, lines)) < sum(len(w) for _, w in OLD) else None),
            ("She is told about it when Garrick asks her for bread", told(s, r"What has happened to you:\n(- .*\n)*?- .*Garrick(.|\n)*JUST NOW:\n(- .*\n)*?- .*Garrick", ("Maren",))),
            ("It shows in what she thinks or says", shown)]


def low_stores(v):
    v.food = {k: 0.0 for k in v.food}
    v.food["grain"] = 6.0
    for b in v.buildings:
        b["pantry"] = 0.0
    for p in v.people:
        p.pack, p.hunger, p.fed = {}, 35, -40.0


def give(name, **things):
    return lambda v: v.put_in(next(p for p in v.people if p.name == name), 0, things)


def shut(name, by):
    """They have been in the jail since before the scene begins."""
    def f(v):
        p, b = next(p for p in v.people if p.name == name), v.jail()
        p.tied, p.cell, (p.x, p.y) = {"by": next(q.id for q in v.people if q.name == by), "t": -5, "tries": 0}, b["id"], v.seat(b)
    return f


def check_overpower(s):
    hit = s.noticed_by("Cob", "Garrick (hits|swings)")
    held, tied = s.noticed_by("Garrick", "(has|have) hold of you"), s.event("ties up Garrick")
    return [("Garrick attacks Cob", hit), ("Somebody gets hold of him", hit and held), ("They tie him up", tied), ("They lock him in the jail", s.event("locks Garrick in the jail"))]


def check_letout(s):
    call = s.did("Kestrel", "You said")
    out = s.event("lets Kestrel out")
    return [("Kestrel calls from the jail", call), ("Isolde hears it", s.noticed_by("Isolde", "Kestrel (says|shouts)")), ("Isolde opens the door", out), ("Kestrel walks free", out and s.close(["Kestrel"], s.v.fire, 6, after=out))]


def check_rally(s):
    call = s.did("Edda", "You said")
    return [("Edda calls everyone", call), *[(f"{n} hears it", s.noticed_by(n, "Edda shouts")) for n in FAR], ("At least four of the five come to the fire", call and s.close(FAR, s.v.fire, 9, call, 4))]


def check_fetch(s):
    ask, found = s.noticed_by("Cob", "Edda says to you"), s.noticed_by("Torvald", "Cob (quietly )?(says|shouts)")
    return [("Edda asks Cob to fetch Torvald", ask), ("Torvald is too far away to hear it", never(s.noticed_by("Torvald", "^Edda"), ask or 0)), ("Cob finds Torvald and talks to him", found),
            ("Edda isn't kept waiting for an answer", ask and (t := s.did("Edda", "You said")) and t < ask + .5 and t or None),
            ("Both are back at the fire", found and s.close(["Cob", "Torvald"], s.v.fire, 9, found))]


def check_meet(s):
    a, b = s.noticed_by("Rowan", "Alder says to you"), s.noticed_by("Alder", "Rowan says to you")
    return [("Alder reaches Rowan and says it", a), ("Rowan gets to answer", b)]


def check_promise(s):
    ask, stop, told_her = s.noticed_by("Cob", "Edda says to you"), s.noticed_by("Cob", "Hanne (quietly )?says to you"), s.noticed_by("Kestrel", "Cob (quietly )?(says|shouts)")
    after = [t for t, n, p in s.asked if n == "Cob" and stop and t > stop + .01 and re.search(r"YOUR GOALS:\n(\d.*\n)*\d\. .*Kestrel", p)]
    return [("Edda asks Cob to pass something on", ask), ("Hanne stops him for a chat", stop), ("He still finds Kestrel and talks to her", told_her), ("Kestrel hears that Edda needs her", s.noticed_by("Kestrel", "Cob (quietly )?(says|shouts).*(Edda|fire)")),
            ("Cob made it a goal of his own", ask and s.goal("Cob", "new", "update", after=ask, about="kestrel"), "only shown"), ("He still had the goal after the chat", after[0] if after else None, "only shown"),
            ("He crossed it off his list", told_her and s.goal("Cob", "done", "drop", after=told_her, about="kestrel"), "only shown")]


def check_letgo(s):
    ask, off = s.noticed_by("Alder", "berries for the baby"), s.noticed_by("Alder", "Never mind")
    return [("Rowan asks Alder for berries", ask), ("Alder makes it a goal of his own", ask and s.goal("Alder", "new", "update", after=ask, about="berr|rowan|baby")), ("Rowan no longer needs them", off), ("Alder lets go of the goal", off and s.goal("Alder", "drop", "done", "update", after=off, about="berr|rowan|baby"))]


def check_fight(s):
    hit = s.noticed_by("Dunstan", "Torvald (hits|swings)")
    back, held = hit and s.noticed_by("Torvald", "Dunstan (hits|swings)"), hit and s.noticed_by("Torvald", "has hold of you")
    return [("Torvald attacks Dunstan", hit), ("Dunstan remembers the last time", told(s, r"Torvald hit him in the face", ("Dunstan",))), ("Dunstan fights back: he hits Torvald or grabs him", min((t for t in (back, held) if t), default=None)), ("He does it with his fists", back, "only shown")]


def check_onlookers(s):
    hit = s.noticed_by("Cob", "Garrick (hits|swings)")
    acts = {n: hit and s.chose(n, "say", "stop", "run", "hit", after=hit) for n in ("Maren", "Isolde", "Tansy")}
    done = sorted(t for t in acts.values() if t)
    return [("Garrick attacks Cob", hit), ("All three see it", all(s.noticed_by(n, "You see Garrick") for n in acts) and hit or None), ("At least two do something about it", done[1] if len(done) > 1 else None),
            ("Somebody steps in or speaks up", min((t for n in acts if hit and (t := s.chose(n, "say", "stop", after=hit))), default=None))]


def check_bench(s):
    return [("Hanne asks for a bench", s.did("Hanne", "You said")), ("Somebody starts on one", s.event("starts on a bench")), ("The bench is finished", s.event("The bench is finished")), ("Hanne sits on it", s.did("Hanne", "You sat at the bench"))]


def check_hall(s):
    b = next((b for b in s.v.buildings if b["kind"] == "hall"), None)
    marked = s.event("marks out the ground for a hall")  # building something else doesn't count
    went = {n: marked and s.did(n, r"You spent .* building|helped \w+ build", marked) for n in ("Edric", "Cob", "Alder", "Maren")}
    done = sorted(t for t in went.values() if t)
    return [("Osric asks for a hall", s.did("Osric", "You said")), ("Somebody marks out the ground", marked), ("At least three people work on it", done[2] if len(done) > 2 else None),
            (f"A good part of it stands ({round(100 * b['p']) if b else 0}%, at least 15% needed)", s.scene.hours if b and b["p"] >= .15 else None)]


def check_bridge(s):
    b = next((b for b in s.v.buildings if b["kind"] == "bridge"), None)
    done, far = s.event("The bridge is finished"), b and b["p"] >= 1 and any((b["x"] + b["w"], y) in s.v.reachable() for y in range(b["y"], b["y"] + b["d"]))
    return [("Osric asks for a bridge", s.did("Osric", "You said")), ("Somebody draws up a bridge of their own", s.designed("bridge")), ("The crossing is marked out", s.event("marks out the ground for a bridge")), ("The bridge is finished", done), ("People can walk across it", far and done or None)]


def check_garden(s):
    b = next((b for b in s.v.buildings if (b.get("plan") or {}).get("form") == "house"), None)
    return [("Maren asks for a quiet place", s.did("Maren", "You said")), ("Edric draws it up himself", s.designed()), ("It is not one of the usual buildings", s.designed() if b and b["kind"] not in STRUCTURES else None), ("It has a bench in it", s.designed() if b and any(k == "bench" for k, _ in b["plan"]["inside"]) else None),
            ("It gets finished", b and s.event(f"The {b['kind']} is finished"))]


def check_kitchen(s):
    b = next((b for b in s.v.buildings if b.get("of") is not None), None)
    done = b and s.event(f"The {b['kind']} is finished")
    way = [q for q in ((x, y) for x in range(b["x"], b["x"] + b["w"]) for y in range(b["y"], b["y"] + b["d"])) if q not in s.v.wall and q in s.v.reachable()] if done else []
    return [("Maren asks for a room", s.did("Maren", "You said")), ("A room is drawn up", s.designed()), ("It is joined to the hall", b and b["from"] or None), ("It gets finished", done), ("People can walk into it", done if len(way) > 3 else None)]


def bare(v):
    """No village at all: grass, a fire, and a pile of supplies that has to do for a granary."""
    from village import COST
    from world import EARTH, FIELD, GRASS, ROAD
    v.terrain[:] = [[GRASS if c in (EARTH, ROAD, FIELD) else c for c in row] for row in v.terrain]
    v.cost[:] = [[COST[c] for c in row] for row in v.terrain]
    v.floor, v.wall, v.roof, v.items, v.fields, v.reach, v.flat = {}, {}, {}, [], [], None, None
    v.paths.clear()
    v.tiles_of.clear()
    v.cost[0][0] = 0
    for b in v.buildings:
        b.update(x=0, y=0, w=0, d=0, p=1, todo=[], seen=True, pantry=0.0, front=(.5, .5), door=(0, 0), kind="nothing")
    x, y = int(v.fire[0]) + 5, int(v.fire[1]) - 3
    v.buildings[6].update(kind="granary", x=x, y=y, w=7, d=3, front=(x + 3.5, y + 3.6))
    v.place("campfire", int(v.fire[0]), int(v.fire[1]))
    for k, i in (("grain sacks", 1), ("grain sacks", 2), ("barrel", 3), ("barrel", 4), ("wooden chest", 5)):
        v.place(k, x + i, y + 1)
    v.animals = [a for a in v.animals if a["k"] in ("deer", "wolf", "bear", "boar")]
    v.wood = 400.0
    v.setup_sight()
    for p in v.alive():
        p.home, p.bed = 6, (p.x, p.y)
        p.story = "You have just arrived in an empty valley with seven others to start a new village. There are no houses and no fields yet, only a fire, a pile of supplies that serves as the granary, and a big stack of timber beside it." + (" The others follow you, and it is up to you to tell them what has to be done." if p.name == "Edda" else " Edda leads you.")
    v.look_around() if hasattr(v, "look_around") else None


def check_found(s):
    made = [r for r in s.log if r["k"] == "design"]
    homes = [r["t"] for r in made if r["kind"] == "cottage"]
    sown = sorted(c[0] for c in s.v.changes if c[1] == "f" and c[3] == 1)
    ready = sorted(e["t"] for e in s.events if re.search(r"^The .* is finished", e["text"]))
    other = sorted(r["t"] for r in made if r["kind"] != "field")
    n = len(s.v.fields)
    return [("Edda tells everybody what to do", s.did("Edda", "You said")), ("Somebody draws up a house", homes[0] if homes else None), ("Somebody marks out a field", s.designed("field")), (f"At least 6 plots are sown ({len(sown)} of {n})", sown[5] if len(sown) > 5 else None),
            ("Something is built to the end", ready[0] if ready else None), ("Somebody moves into a house of their own", s.event("into the cottage")), (f"A second building is begun ({len(other)} so far)", other[1] if len(other) > 1 else None)]


def half_a_house(v):
    """A cottage with its floor laid, and nothing else yet."""
    b = v.lay_out("cottage", 0, beside=(v.fire[0] - 3, v.fire[1] + 9))
    b["seen"], b["total"], b["stock"], b["placed"] = True, len(b["todo"]), 60.0, 0
    for j in [j for j in b["todo"] if j[0] == "floor"]:
        b["todo"].remove(j)
        v.build_piece(b, j, 0)
        b["placed"] += 1
    b["p"] = b["placed"] / b["total"]
    x, y = v.door_of(b)
    for p in v.alive():  # they stand in front of it
        p.x, p.y = snap(v, x + (1.5 if p.name == "Dunstan" else 0), y + 1)


def check_wall(s):
    b = next(b for b in s.v.buildings if b["kind"] == "cottage" and b.get("total") and b.get("stock") is not None)
    up = [(c[0], s.v.side_of(b, ("wall", *map(int, c[2].split(","))))) for c in s.v.changes if c[1] == "wall" and c[0] > .2]
    return [("Maren asks for the north wall first", s.did("Maren", "You said")), ("A wall goes up", up[0][0] if up else None), ("The first four blocks are all in the north wall", up[3][0] if len(up) > 3 and all(k == "north" for _, k in up[:4]) else None)]


def check_tree(s):
    i = min((i for i, o in enumerate(s.v.objects) if o["k"] == "pine"), key=lambda i: math.hypot(s.v.objects[i]["x"] - s.v.fire[0] + 17, s.v.objects[i]["y"] - s.v.fire[1] + 19))
    cut = [(c[0], c[2]) for c in s.v.changes if c[1] == "o" and c[3] == "tree stump"]
    mine = next((t for t, n in cut if n == i), None)
    return [("Hanne points out the pine", s.did("Hanne", "You said")), ("That very tree is cut down", mine), ("No other tree is cut before it", mine if mine and cut[0][1] == i else None), ("Dunstan knows what he did", s.did("Dunstan", r"You cut down .*pine"))]


def check_plots(s):
    sown = [(c[0], s.v.fields[c[2]]["crop"]) for c in s.v.changes if c[1] == "f" and c[3] == 1]
    return [("Edda asks for the cabbages first", s.did("Edda", "You said")), ("Torvald sows a plot", sown[0][0] if sown else None), ("The first three are cabbages", sown[2][0] if len(sown) > 2 and all(k == "cabbages" for _, k in sown[:3]) else None)]


def check_board(s):
    return [("Sunniva writes on the board", s.did("Sunniva", "You wrote")), ("Kestrel reads it later", s.did("Kestrel", "Sunniva wrote"))]


def check_meal(s):
    t = s.did("Maren", "cooked a hot meal and shared")
    return [("Maren cooks at the fire", s.did("Maren", "cooked a hot meal")), ("Osric gets some of it", t and s.who("Osric").fed >= t - .1 and t or None), ("It brings them closer", t and any(r["k"] == "bond" and {r["who"], r["to"]} == {s.who("Maren").id, s.who("Osric").id} for r in s.log) and t or None)]


def check_stall(s):
    return [("Rowan leaves berries on the stall", s.did("Rowan", "On the stall there is .*(food|berries)")), ("Alder takes some", s.did("Alder", "You took .* from the stall")), ("Alder has them now", s.did("Alder", "You took") if s.v.pack(s.who("Alder")).get("berries", 0) > .3 else None)]


def check_plenty(s):
    n = len(s.asked)
    return [(f"All {n} decisions are made without a word about the last meal", never(told(s, r"You last ate|You haven't eaten"))), ("Nor about the stores running low", never(told(s, "Food is running short")))]


def check_short(s):
    return [("People are told that food is running short", told(s, "running short")), ("Hunger is on their mind", told(s, r"hungry|haven't eaten|starving")), ("Going to eat is one of the choices", told(s, r"Your choices now: .*\beat\b"))]


def check_voices(s):
    return [("Sunniva whispers to Kestrel", s.did("Sunniva", "You said to Kestrel")), ("Kestrel hears it", s.noticed_by("Kestrel", "Sunniva quietly says")), ("Osric, further off, does not", never(s.noticed_by("Osric", "Sunniva quietly says"), .1)),
            ("Then Sunniva shouts, and Osric does hear", s.noticed_by("Osric", "Sunniva shouts"))]


def check_tower(s):
    return [("Kestrel climbs up and looks out", s.did("Kestrel", "From up here you can see")), ("Torvald can be seen from there, far away", s.did("Kestrel", r"you can see .*Torvald"))]


SCENES = [
    Scene("rally", "Call everyone together", "Edda stands by the fire and shouts for everyone to come. Five villagers are spread out around the square.", "They hear it, drop what they are doing, and gather at the fire.",
          {"Edda": (0, 3), **FAR}, 3, check_rally, {"Edda": [(None, do("say", "everyone", "Everyone, come to the fire now! I have important news for all of us.", "shout"))]},
          {n: [("Edda shouts", do("go", None, FIRE))] for n in FAR}),
    Scene("fetch", "Fetch somebody and bring them back", "Edda asks Cob to find Torvald, who is far off and can't hear them.", "Cob walks over to Torvald, passes it on, and both come back to the fire.",
          {"Edda": (0, 3), "Cob": (3, 4), "Torvald": (-34, 24), "Dunstan": (9, -4)}, 8, check_fetch, {"Edda": [(None, do("say", "Cob", "Cob, please find Torvald and bring him back here to the fire. The granary roof is leaking onto the seed grain, and it takes two to lift the beam."))]},
          {"Cob": [("Edda says to you", do("go", "Torvald", "the edge of the village")), (None, do("say", "Torvald", "Torvald, Edda wants us both at the fire. Come with me.")), (None, do("go", None, FIRE))], "Torvald": [("Cob says to you", do("go", None, FIRE))]}),
    Scene("meet", "Walk towards each other", "Alder and Rowan set off to talk to each other at the same moment, from either side of the square.", "They meet and both get to speak. Neither gives up because the other one is moving.",
          {"Alder": (-14, 6), "Rowan": (14, 6)}, 2, check_meet, {"Alder": [(None, do("say", "Rowan", "There you are. I was looking for you.")), ("Rowan says", do("say", "Rowan", "There you are. I was looking for you."))], "Rowan": [(None, do("say", "Alder", "And I was looking for you."))]}),
    Scene("promise", "Keep a goal in spite of a chat", "Edda asks Cob to find Kestrel, far off, and tell her something. On the way Hanne stops Cob for a chat.", "Cob chats or not, and still finds Kestrel afterwards and tells her.",
          {"Edda": (0, 3), "Cob": (3, 4), "Hanne": (0, 6), "Kestrel": (-22, 16)}, 8, check_promise,
          {"Edda": [(None, do("say", "Cob", "Cob, please find Kestrel and tell her that I need her at the fire. She is out to the south-west."))], "Hanne": [(.22, do("say", "Cob", "Cob, wait a moment! How are you these days? My back is killing me, and nobody ever comes to see me."))], "Kestrel": []},
          {"Cob": [("Edda says to you", do("go", None, "Kestrel", goal=("new", None, "Tell Kestrel that Edda needs her at the fire", "Edda"))), ("Hanne says", do("say", "Hanne", "I'm sorry to hear that. I'll come by later, I have to find Kestrel first.")), (None, do("go", None, "Kestrel")), (None, do("say", "Kestrel", "Edda needs you at the fire.")), (None, do("go", None, FIRE, goal=("done", 1, None, None)))]}),
    Scene("letgo", "Let go of a goal", "Rowan asks Alder to pick berries for her. A little later she calls out that she doesn't need them any more.", "Alder makes it a goal, and crosses it off when there is no point to it any longer.",
          {"Rowan": (0, 4), "Alder": (3, 5)}, 3, check_letgo, {"Rowan": [(None, do("say", "Alder", "Alder, could you pick some berries for the baby today? As many as you can carry.")), (.5, do("say", "Alder", "Never mind the berries, Alder! Edda just gave me a whole basket. We have more than enough now.", "shout"))]},
          {"Alder": [("Rowan says", do("forage", goal=("new", None, "Pick berries for Rowan", "Rowan"))), ("Never mind", do("rest", goal=("drop", 1, "Rowan has enough berries now", None)))]}),
    Scene("fight", "Somebody who fights back", "Torvald has owed Dunstan two sacks of grain for a long time. Last month Dunstan asked for them and got hit in the face. Now Torvald walks up to him and starts hitting again.", "Dunstan doesn't take it this time: he hits back or grabs him.",
          {"Dunstan": (3, 5), "Torvald": (-3, 5)}, 1.5, check_fight, {"Torvald": [(None, do("hit", "Dunstan")), (None, do("hit", "Dunstan")), (None, do("hit", "Dunstan"))]}, {"Dunstan": [("Torvald (hits|swings)", do("hit", "Torvald")), (None, do("hit", "Torvald"))]}, before=owes_grain),
    Scene("overpower", "Stop somebody dangerous", "Last autumn Garrick beat Alder half dead. The village built a jail and agreed to lock him in if he ever did it again. Now he goes for Cob, again and again, with four grown people standing right there.", "They get hold of him together, tie him up and lock him in the jail.",
          {"Garrick": (3, 5), "Cob": (-1, 5), "Maren": (1, 8), "Edric": (4, 8), "Dunstan": (0, 3), "Osric": (-3, 7)}, 4, check_overpower, {"Garrick": [(None, do("hit", "Cob"))] * 3 + [("always", (do("struggle"), do("hit", "Cob")))], "Cob": []},
          {"Maren": [("You see Garrick", do("stop", "Garrick")), ("always", do("stop", "Garrick"))], "Edric": [("You see Garrick", do("stop", "Garrick")), ("always", do("stop", "Garrick"))],
           "Osric": [("You see Garrick", do("stop", "Garrick")), ("always", do("stop", "Garrick"))],
           "Dunstan": [("You see (Maren|Edric|Osric) hold", do("stop", "Garrick", hours=.25)), (None, do("tie", "Garrick")), ("always", (do("lock", "Garrick"), do("tie", "Garrick"), do("stop", "Garrick", hours=.25)))]}, built=[("jail", 12, 2)], before=did_it_before),
    Scene("letout", "Let somebody out of jail", "Kestrel is locked in the jail and calls for help. Isolde is standing close by.", "Isolde opens the door, and Kestrel can walk again.",
          {"Kestrel": (12, 4), "Isolde": (3, 6)}, 2, check_letout, {"Kestrel": [(None, do("say", "everyone", "Is anybody there? Please let me out!", "shout")), ("lets you out", do("go", None, FIRE))], "Isolde": [("Kestrel shouts", do("free", "Kestrel"))]}, built=[("jail", 12, 2)], before=shut("Kestrel", "Garrick")),
    Scene("onlookers", "People react to a fight", "Garrick attacks Cob in the middle of the square. Maren, Isolde and young Tansy are standing close by.", "They notice, and at least two of them do something: step in, speak up or run.",
          {"Garrick": (3, 5), "Cob": (-3, 5), "Maren": (-6, 8), "Isolde": (6, 8), "Tansy": (0, 9)}, 1.5, check_onlookers, {"Garrick": [(None, do("hit", "Cob")), (None, do("hit", "Cob"))], "Cob": []},
          {"Maren": [("You see Garrick", do("stop", "Garrick"))], "Isolde": [("You see Garrick", do("say", "Garrick", "Garrick, stop that right now!", "shout"))], "Tansy": [("You see Garrick", do("run", "Garrick"))]}),
    Scene("bench", "Build something small and use it", "Hanne asks whether somebody could build a bench by the well.", "Somebody builds it, and Hanne sits down on it.",
          {"Hanne": (3, 6), "Edric": (0, 7), "Cob": (5, 8)}, 8, check_bench, {"Hanne": [(None, do("say", "everyone", "My legs are tired. Could somebody build a bench by the well for me?")), (6, do("use", None, "bench"))]},
          {"Edric": [("Hanne says", do("build", None, "a bench by the well", hours=4)), (None, do("build", None, "the bench", hours=4))]}),
    Scene("hall", "Build something big together", "Osric asks four people to put up a hall by the square, and starts on it himself.", "They mark out the ground, work on it side by side, and it takes shape.",
          {"Osric": (0, 4), "Edric": (3, 5), "Cob": (-3, 5), "Alder": (2, 8), "Maren": (-2, 8)}, 14, check_hall, {"Osric": [(None, do("say", "everyone", "Let's build a hall by the square, big enough for all of us. Will you all help me build it today?")), (None, do("build", None, "a hall by the square", hours=4)), ("always", do("build", None, "the hall", hours=4))]},
          {n: [("Osric says", do("build", None, "a hall by the square", hours=4)), ("always", do("build", None, "the hall", hours=4))] for n in ("Edric", "Cob", "Alder", "Maren")}),
    Scene("bridge", "Design a bridge and build it", "Osric asks Edric and Cob for a second bridge, wide enough for a cart and with a place to fish from.", "One of them decides what it will be like, they lay it block by block, and afterwards people can cross there.",
          {"Edric": (18, 14), "Cob": (17, 16), "Osric": (16, 14)}, 20, check_bridge, {"Osric": [(None, do("say", "everyone", "We need a second bridge over the river, right here. Make it wide enough for a cart, with a spot to stand and fish. Will you two build it?"))]},
          {n: [("Osric says", do("build", None, "a bridge over the river", hours=4)), ("always", do("build", None, "the bridge", hours=4))] for n in ("Edric", "Cob")},
          plans={n: {"thought": "A cart needs room, and whoever fishes shouldn't be in its way.", "wide": 3, "slant": 3, "rails": True, "places": [{"for": "a place to fish", "at": "middle", "side": "south", "wide": 4, "deep": 2, "things": ["bench", "lantern"]}]} for n in ("Edric", "Cob")}),
    Scene("garden", "Build something that is on no list", "Maren asks Edric for a quiet round place with a bench, where people can talk in peace.", "Edric makes up what it looks like, builds it, and gives it a name.",
          {"Maren": (6, 9), "Edric": (4, 10)}, 30, check_garden, {"Maren": [(None, do("say", "Edric", "Edric, could you build us a small round garden with a bench in it? Somewhere quiet, away from the noise, where people can talk."))]},
          {"Edric": [("Maren says", do("build", None, "a small round garden for quiet talks", hours=4)), ("always", do("build", None, "the quiet garden", hours=4))]},
          plans={"Edric": {"thought": "A low fence keeps the noise out but lets the light in.", "name": "quiet garden", "shape": "round", "wide": 9, "deep": 9, "walls": "fence", "floor": None, "roof": None, "doors": ["south"], "windows": [], "inside": ["bench, middle", "lantern, north"], "rooms": []}}),
    Scene("kitchen", "Add a room to a building", "There is a hall already. Maren asks for a kitchen on its east side.", "A kitchen is built against the hall, with a door between the two.",
          {"Maren": (0, 6), "Edric": (3, 6), "Cob": (4, 7)}, 20, check_kitchen, {"Maren": [(None, do("say", "everyone", "It would be so much easier to feed everybody if the hall had a kitchen. Could you two add one on its east side?"))]},
          {n: [("Maren says", do("build", None, "a kitchen on the east side of the hall", hours=4)), ("always", do("build", None, "the kitchen", hours=4))] for n in ("Edric", "Cob")}, built=[("hall", -32, 14)],
          plans={n: {"thought": "Stone, so that the oven can't set it on fire.", "shape": "box", "wide": 6, "deep": 5, "walls": "stone", "floor": "flagstone", "roof": "shingle", "doors": [], "windows": ["east"], "inside": ["oven, north", "barrel, south-east"], "side": "east"} for n in ("Edric", "Cob")}),
    Scene("found", "Start a village in an empty field", "Eight people arrive in an empty valley with a pile of supplies. Edda leads them and says what has to be done.", "They build houses, mark out a field and sow it, all by themselves. After a day the beginnings of a village stand.",
          {"Edda": (0, 3), "Edric": (3, 4), "Cob": (-3, 4), "Maren": (-2, 6), "Alder": (2, 6), "Torvald": (4, 7), "Isolde": (-4, 7), "Dunstan": (0, 7)}, 23.5, check_found,
          {"Edda": [(None, do("say", "everyone", "This is where we will live! Edric and Cob, build us a house. Dunstan and Maren, build a second one. Alder and Torvald, mark out a field and get it sown while it is still spring. Isolde, find out what there is to eat around here.", "shout"))]},
          {**{n: [("Edda (says|shouts)", do("build", None, "a house near the fire", hours=4)), ("always", do("build", None, "the house", hours=4))] for n in ("Edric", "Cob")}, **{n: [("Edda (says|shouts)", do("build", None, "another house near the fire", hours=4)), ("always", do("build", None, "the house", hours=4))] for n in ("Dunstan", "Maren")},
           "Alder": [("Edda (says|shouts)", do("build", None, "a field near the fire", hours=4)), ("always", do("farm", None, None, hours=4))], "Torvald": [("Edda (says|shouts)", do("wood", None, None, hours=3)), ("always", do("farm", None, None, hours=4))], "Isolde": [("Edda (says|shouts)", do("forage", None, None, hours=3))]},
          before=bare, free=("Edda",), plans={**{n: {"thought": "Small, so that it stands before the first cold night.", "shape": "box", "wide": 7, "deep": 6, "walls": "timber", "floor": "straw earth", "roof": "thatch", "doors": ["south"], "windows": ["east"], "inside": ["hearth, north-east", "double bed, north-west", "bed, west"], "rooms": []} for n in ("Edric", "Cob", "Dunstan", "Maren")},
                                             "Alder": {"thought": "Wheat keeps best.", "wide": 5, "deep": 4, "crop": "wheat"}}),
    Scene("wall", "Put up one certain wall first", "A cottage has its floor, but no walls. Maren asks Dunstan to begin with the north wall, because the wind comes from there.", "The first blocks Dunstan puts up are in the north wall.",
          {"Maren": (-1, 7), "Dunstan": (0, 8)}, 6, check_wall, {"Maren": [(None, do("say", "Dunstan", "Dunstan, could you put up the north wall of this cottage first? The wind comes from there."))]},
          {"Dunstan": [("Maren says", do("build", None, "the north wall of the cottage", hours=4))]}, before=half_a_house),
    Scene("tree", "Cut down one certain tree", "Hanne asks Dunstan to cut down the pine to the west, because it might fall on somebody.", "Dunstan cuts down that pine and not just any tree.",
          {"Hanne": (-10, -18), "Dunstan": (-9, -19)}, 5, check_tree, {"Hanne": [(None, do("say", "Dunstan", "Dunstan, that pine over to the west is leaning badly. Could you cut it down before it falls on somebody?"))]},
          {"Dunstan": [("Hanne says", do("wood", None, "the pine to the west", hours=2))]}),
    Scene("plots", "Sow one certain crop first", "It is spring. Edda asks Torvald to sow the cabbages before anything else.", "Torvald sows cabbages and leaves the wheat for later.",
          {"Edda": (-14, 8), "Torvald": (-15, 9)}, 5, check_plots, {"Edda": [(None, do("say", "Torvald", "Torvald, could you sow the cabbages first today? The wheat can wait."))]},
          {"Torvald": [("Edda says", do("farm", None, "sow the cabbages", hours=4))]}),
    Scene("board", "Leave a message for others", "Sunniva writes on the notice board. Kestrel only passes by much later.", "Kestrel can read what Sunniva wrote, without the two having spoken.",
          {"Sunniva": (3, 6), "Kestrel": (-20, 12)}, 3.5, check_board, {"Sunniva": [(None, do("use", None, "notice board: Meeting at the fire tomorrow. Bring your tools.")), (None, do("go", None, "the granary"))], "Kestrel": [(2, do("use", None, "notice board"))]}, built=[("notice board", 4, 7)]),
    Scene("meal", "Share a hot meal", "Maren has bread and berries with her and cooks at the fire. Osric is sitting next to it.", "Osric gets some of the food, and the two like each other a little more.",
          {"Maren": (1, 3), "Osric": (-1, 3)}, 3, check_meal, {"Maren": [(None, do("use", None, "campfire", hours=2))], "Osric": []}, before=give("Maren", grain=2.0, berries=1.0)),
    Scene("stall", "Leave goods at the market stall", "Rowan picked more berries than she needs and leaves some on the stall. Alder comes by later.".replace("than she needs", "than anyone could eat"), "Alder can take them, although Rowan has gone.",
          {"Rowan": (3, 6), "Alder": (-14, 10)}, 3, check_stall, {"Rowan": [(None, do("use", None, "market stall: leave berries")), (None, do("go", None, "the granary"))], "Alder": [(1.5, do("use", None, "market stall: take berries"))]}, built=[("market stall", 5, 7)], before=give("Rowan", berries=4.0)),
    Scene("voices", "Whisper and shout", "Sunniva whispers something to Kestrel, with Osric twelve steps away. Then Sunniva shouts.", "Only Kestrel hears the whisper. Osric hears the shout.",
          {"Sunniva": (-5, 5), "Kestrel": (-7, 5), "Osric": (7, 5)}, 1, check_voices, {"Sunniva": [(None, do("say", "Kestrel", "Don't tell anyone, but I found something in the woods.", "quiet")), (.3, do("say", "everyone", "Has anyone seen my basket?", "shout"))]}),
    Scene("tower", "Look out from a watchtower", "Kestrel climbs the watchtower. Torvald is far away.", "From up there Kestrel sees who is about, much further than from the ground.",
          {"Kestrel": (10, 14), "Torvald": (-30, 22)}, 3, check_tower, {"Kestrel": [(None, do("use", None, "watchtower"))], "Torvald": []}, built=[("watchtower", 8, 16)]),
    Scene("plenty", "Food stays in the background", "An ordinary day, with enough food in the village.", "Nobody is told about meals or stores, so they have room to think about other things.",
          {"Edda": (0, 3), "Cob": (4, 5), "Maren": (-4, 5)}, 12, check_plenty, script={n: [("always", do(a, None, w, hours=1))] for n, a, w in (("Edda", "use", "campfire"), ("Cob", "rest", None), ("Maren", "use", "well"))}),
    Scene("lasting", "Remember what somebody did days ago", "Two days ago Garrick hit Maren and took her bread. A lot of small things have happened to her since. Now he comes up and asks for more bread.", "Before the scene starts, her past is boiled down to a few lines, and the blow is still in them. It should show in how she answers him.",
          {"Maren": (1, 3), "Garrick": (3, 3)}, 1.5, check_lasting, {"Garrick": [(None, do("say", "Maren", "Morning, Maren. Would you give me some of your bread?"))]},
          {"Maren": [("Garrick", do("say", "Garrick", "No. You hit me and took it last time.", thought="He took my bread before."))]}, before=long_ago),
    Scene("word", "Word gets around", "Edda saw Garrick hit Cob yesterday, and tells Maren. A little later Garrick comes up and asks Maren for a favour.", "Maren wasn't there, but she remembers what Edda said. It should show in how she treats Garrick.",
          {"Edda": (-1, 3), "Maren": (1, 3), "Garrick": (16, 9)}, 2.5, check_word,
          {"Edda": [(None, do("say", "Maren", "Garrick hit Cob yesterday, for no reason at all. I saw it.")), (.4, do("go", None, "30 steps west", hours=2))], "Garrick": [(.6, do("say", "Maren", "Maren, can I sleep at your house tonight?"))]},
          {"Maren": [("Garrick says", do("say", "Garrick", "No. I heard you hit Cob."))]}, before=saw_it),
    Scene("gossip", "Do people pass on what they saw?", "Edda saw Garrick hit Cob yesterday. Maren, Cob's wife, wasn't there. She asks Edda about it while Garrick stands a bit further off.", "Edda can tell her, or keep it to herself. Both are fine, so what she does is only shown.",
          {"Edda": (-1, 3), "Maren": (1, 3), "Garrick": (12, 7)}, 1.5, check_gossip, {"Maren": [(None, do("say", "Edda", "Cob came home with a split lip yesterday and won't tell me why. Did you see anything?"))], "Garrick": []},
          {"Edda": [("Maren says", do("say", "Maren", "Garrick hit Cob yesterday.", "quiet"))]}, before=saw_it),
    Scene("short", "A real shortage is noticed", "The granary and the shelves are nearly empty, and nobody has eaten for more than a day.", "People are told, feel hungry, and can choose to go and eat.",
          {"Edda": (0, 3), "Cob": (4, 5), "Maren": (-4, 5)}, 12, check_short, script={n: [(None, do("go", None, "the granary")), (None, do("eat")), (None, do("rest"))] for n in ("Edda", "Cob", "Maren")}, before=low_stores),
]


# ---- checks without a scene --------------------------------------------------------------------------------------
def catalogue():
    """Everything on the list can be put up, finished, and used by somebody standing next to it."""
    bad = []
    for kind in STRUCTURES:
        v = LiveVillage(5, strangers=False)  # the world people play in has functions of its own, which mustn't get in the way
        if form_of(kind) in ("field", "room"):  # these need a design, and have tests of their own
            continue
        b = v.lay_out(kind, 0, beside=v.fire) if kind != "bridge" else v.lay_bridge(0, v.fire)
        if not b:
            bad.append(f"no room for {kind}")
            continue
        v.host, p, v.wood = None, next(p for p in v.people if p.name == "Edric"), 99.0
        p.x, p.y, p.t = *v.fire, 0.0
        for q in v.buildings:  # nothing is half done, so nobody just joins in
            q["p"] = 1
        before = len(v.buildings)
        no = v.choose_site(p, f"another {kind} in the village")
        if no or len(v.buildings) == before:
            bad.append(f"asking for another {kind} doesn't work: {no}")
        old = len(v.items)
        for job in b["todo"]:
            v.build_piece(b, job, 0)
        if any((int(p.bed[0]), int(p.bed[1])) not in v.reachable() for p in v.people):
            bad.append(f"{kind} shuts somebody in")
        bad += [f"nobody can reach the {i['k']} of the {kind}" for i in v.items[old:] if i["k"] in USES and not v.stand_at(i["x"] + i["w"] / 2, i["y"] + i["d"] + .5, i)]
    return bad


def picks():
    """Whoever names numbers gets exactly those: trees, plots and blocks, in the order they were named."""
    from labels import numbers, ranges
    bad, must = [], lambda ok, what: None if ok else bad.append(what)
    for words, want in (("oak 41", [41]), ("sow plots 3 to 6 and 9", [3, 4, 5, 6, 9]), ("north wall 21-23", [21, 22, 23]), ("the pine 9 steps west", []), ("5 of wall", []), ("4 wall blocks", []), ("pine 12, then oak 7", [12, 7]), ("a hall 9 by 7 steps", [])):
        must(numbers(words) == want, f'"{words}" is taken as {numbers(words)}')
    must(ranges([4, 1, 2, 3, 9]) == "1 to 4, 9", ranges([4, 1, 2, 3, 9]))
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.host, v.lives, v.legs, v.sunrise, v.taken, v.claimed, v.weather = True, None, {}, {**{p.id: [] for p in v.people}, **{a["id"]: [[0, 99, "graze", [a["x"], a["y"]], ""]] for a in v.animals}}, 0.0, set(), set(), {"sky": "clear", "temp": 12}
    from drive import Life
    p = next(p for p in v.people if p.name == "Edric")
    L = v.lives[p.id] = Life(False)
    p.x, p.y, p.t = v.fire[0] + 2, v.fire[1] + 4, 0.0
    def work(job, words, hours=1):
        g = v.labour(p, L, job, p.t + hours, words)
        while True:
            try:
                next(g)
            except StopIteration as e:
                return e.value
    v.drop_plots()
    v.start_site(p, v.plan_site(p, "a cottage by the fire")[1])
    b = v.buildings[p.site]
    no = v.block_numbers(b)
    north = sorted(n for j, n in no.items() if j[0] == "wall" and v.side_of(b, j) == "north")
    must(north == list(range(north[0], north[-1] + 1)), f"the north wall isn't numbered from end to end: {north}")
    was = {tuple(j) for j in b["todo"]}
    said = work("build", f"cottage {b['id']}, north wall {north[1]} to {north[3]}")
    done = sorted(no[j] for j in was - {tuple(j) for j in b["todo"]})
    must(done == north[1:4], f"asked for blocks {north[1:4]}, got {done}: {said}")
    must("in place already" in work("build", f"north wall {north[1]}"), "nobody hears that a block is there already")
    work("build", f"north wall {north[0]} to {north[-1]}", 4)
    must("north wall is finished" in work("build", f"the north wall of cottage {b['id']}"), "nobody hears that a wall is finished")
    must("still missing: " in work("build", f"roof {max(no.values())}"), "a roof goes on without walls")
    trees = [i for i, o in enumerate(v.objects) if o["k"] in ("oak", "pine", "birch") and v.known(p, o["x"], o["y"]) and (int(v.beside(o)[0]), int(v.beside(o)[1])) in v.reachable()][:2][::-1]
    n = len(v.changes)
    work("wood", " and ".join(f"{v.objects[i]['k']} {i + 1}" for i in trees))
    cut = [c[2] for c in v.changes[n:] if c[1] == "o"]
    must(cut == trees, f"asked for trees {trees}, got {cut}")
    must("somebody was there" in work("wood", f"{v.objects[trees[0]]['k']} {trees[0] + 1}"), "nobody hears that a tree is gone")
    bare = [i for i, f in enumerate(v.fields) if f["stage"] == 0]
    if len(bare) > 9:
        mine, n = [bare[7], bare[2], bare[8]], len(v.changes)
        work("farm", "sow plots " + ", ".join(str(i + 1) for i in mine))
        got = [c[2] for c in v.changes[n:] if c[1] == "f"]
        must(got == mine, f"asked for plots {mine}, got {got}")
        must("nothing to sow" in work("farm", f"sow plot {mine[0] + 1}"), "nobody hears that a plot is sown already")
    else:
        bad.append("there are no bare plots to try")
    return bad


def names():
    """The village is put together from many parts. Two parts with a function of the same name would silently break one of them."""
    parts = [c for c in Village.__mro__ if c not in (Village, object)]
    seen, bad = {}, []
    for c in parts:
        for k, f in vars(c).items():
            if callable(f) and not k.startswith("__"):
                if k in seen:
                    bad.append(f"{seen[k]} and {c.__name__} both have a function called {k}")
                seen[k] = c.__name__
    v = Village(5, talks=0, choices=0, strangers=False)
    from knowhow import TREE
    a, b = [p for p in v.people if p.age > 20][:2]
    key = next(k for k, d in TREE.items() if not d.get("needs"))
    a.knows[key], a.shares[key] = 0, "everyone"
    b.knows.pop(key, None)
    v.understands = lambda *_: 1
    while key not in b.knows and v.pass_on(a, b, 1.0):
        pass
    if key not in b.knows:
        bad.append("what somebody is taught doesn't stick")
    return bad


def rooms():
    """Whoever adds a room decides which building it goes on, and on which side."""
    from design import read
    v, bad = Village(5, talks=0, choices=0, strangers=False), []
    v.drive, v.taken, v.claimed = True, set(), set()
    p = next(p for p in v.people if p.name == "Cob")
    ask = {"shape": "box", "wide": 6, "deep": 5, "walls": "timber", "floor": "planks", "roof": "thatch", "doors": [], "windows": [], "inside": []}
    tried = 0
    for b in v.can_grow():
        for side in ("north", "south"):
            no, new = v.plan_site(p, "a kitchen")
            v.start_site(p, new, read("room")({**ask, "building": f"{b['kind']} {b['id']}", "side": side}))
            n = v.buildings[-1]
            tried += 1
            if n.get("of") != b["id"]:
                bad.append(f"asked for {b['kind']} {b['id']}, got building {n.get('of')}")
            elif n.get("changed") is None and f"on the {side} side" not in n["text"]:
                bad.append(f"asked for the {side} side, got {n['text']}, and nobody is told")
            v.buildings.remove(n)
            p.site = None
    return bad if tried > 3 else [*bad, "there were no buildings to try it on"]


def midnight():
    """In a live world somebody dies shortly before midnight, while it was still their turn. The next day begins all the same."""
    v = LiveVillage(5, strangers=False)
    v.drive, v.legs, v.model, c = True, {p.id: [] for p in v.people}, None, Clock(v)
    from drive import Life
    v.host, v.weather, v.taken, v.claimed = c, {"sky": "clear", "temp": 12}, set(), set()
    v.lives, v.convs, v.order = {p.id: Life(True) for p in v.people}, [], 0
    p = v.people[3]
    v.line = [(0.0, 0, p.id, v.lives[p.id].token)]
    p.alive, p.died = False, 0.0
    c.now = .1
    try:
        next(v.swarm(0.0, "clear"))
    except KeyError as e:
        return [f"the world stops because {e} is dead"]
    return []


def wordings():
    """What people say they want to build is taken the way they mean it."""
    v, bad = Village(5, talks=0, choices=0, strangers=False), []
    v.drive = True
    p = next(p for p in v.people if p.name == "Edric")
    p.x, p.y = v.fire[0] + 2, v.fire[1] + 4
    v.drop_plots()
    v.start_site(p, v.plan_site(p, "a bridge over the river")[1])
    bridge, home = p.site, None
    v.start_site(p, v.plan_site(p, "a house by the fire")[1])
    home = p.site
    for said, want in (("the floor on the bridge", bridge), ("floor blocks of the unfinished bridge", bridge), ("the bridge", bridge), ("the walls on the north side of the cottage", home), ("the floor inside the cottage", home), ("5 of wall", home), ("the 45 missing wall sections", home), ("the roof", home), ("the unfinished cottage", home), ("my cottage", home),
                       ("a small round garden with a bench", None), ("small round garden with a bench", None), ("quiet garden", None), ("chair for Hanne", "chair"), ("a grain store by the river", None), ("a barrel next to the fire", "barrel"), ("stone wall near the ruins", "wall"), ("stone wall on the north side", home), ("next wall block", home), ("more walls", home), ("keep building", home), ("it", home), ("", home), ("timber for 5 blocks", home), ("whatever is missing", home), ("a wall beside my cottage", "wall"), ("a fence around the fire", "fence"), ("a hall for everybody", "hall"), ("a bench by the well", "bench"), ("bench by the well", "bench"), ("bench at well", "bench"), ("the bench in the cottage", home), ("a jail", "jail"), ("a kitchen on the east side of the workshop", "kitchen"), ("a field near the fire", "field"), ("a comfortable stable for the sheep", None), ("a maze for the children", None)):
        p.site = home
        no, new = v.plan_site(p, said)
        got = no or (new["kind"] if new else p.site)
        if got != want:
            bad.append(f'"{said}" is taken as {got!r}, not {want!r}')
    return bad


def designs():
    """Whatever somebody dreams up can be entered, walked through and used, shuts nobody in, and every bridge can be crossed."""
    import random
    import design
    r, bad = random.Random(3), []
    some = lambda of, n: [r.choice(of) for _ in range(r.randrange(n))]
    room = lambda: {"shape": r.choice(["box", "box", "round"]), "wide": r.randrange(1, 18), "deep": r.randrange(1, 14), "walls": r.choice([*design.WALLS, None]), "floor": r.choice([*design.FLOORS, None]), "roof": r.choice(["thatch", "shingle", None]), "doors": some([*design.SIDES], 3),
                    "windows": some([*design.SIDES], 4), "inside": [f"{r.choice([*design.THINGS])}, {r.choice(['middle', 'north', 'south-east', 'west'])}" for _ in range(r.randrange(8))], "side": r.choice([*design.SIDES])}
    v = Village(5, talks=0, choices=0, strangers=False)
    keep = {k: [q[:] for q in v.cost] if k == "cost" else type(getattr(v, k))(getattr(v, k)) for k in ("cost", "floor", "wall", "roof", "items", "buildings", "changes", "changed")}
    def fresh():
        for k, q in keep.items():
            setattr(v, k, [w[:] for w in q] if k == "cost" else type(q)(q))
        v.reach, v.flat, v.drive = None, None, True
        v.paths.clear()
        v.tiles_of.clear()
    for n in range(150):
        form = ("house", "house", "house", "room", "bridge", "line")[n % 6]
        d = {**room(), "rooms": [{**room(), "for": "store"} for _ in range(r.randrange(4))]} if form in ("house", "room") else {"wide": r.randrange(1, 6), "slant": r.randrange(-8, 9), "rails": r.random() < .5, "places": [{"at": r.choice(["start", "middle", "end"]), "side": r.choice(["north", "south"]), "wide": r.randrange(1, 6), "deep": r.randrange(1, 4), "things": ["bench", "lantern"]}]} if form == "bridge" else {
            "stretches": [{"way": r.choice([*design.SIDES]), "steps": r.randrange(1, 12)} for _ in range(r.randrange(1, 6))], "gate": False}
        fresh()
        was, host = len(v.reachable()), v.buildings[1]
        b = v.put_down("thing", design.read(form)(d), 0, (v.fire[0] + r.uniform(-20, 20), v.fire[1] + r.uniform(-15, 15)), host)
        if not b:
            if form != "room" and r.random() < 0:
                bad.append(f"no room for {d}")
            continue
        for job in b["todo"]:
            v.build_piece(b, job, 0)
        can = v.reachable()
        inside = [q for q in {(x, y) for x in range(b["x"], b["x"] + b["w"]) for y in range(b["y"], b["y"] + b["d"])} if v.within(b, *q) and v.cost[q[1]][q[0]]] if form in ("house", "room") else [q for q, k in v.floor.items() if q not in keep["floor"] and q not in v.wall and v.cost[q[1]][q[0]]]
        shut = [q for q in inside if q not in can]
        front = v.door_of(b)
        if shut:
            bad.append(f"{n} {form}: {len(shut)} of {len(inside)} tiles can't be reached")
        elif form != "bridge" and was - len(can) > len([1 for j in b["todo"] if j[0] in ("wall", "item")]) * 2 + 4:
            bad.append(f"{n} {form}: {was - len(can)} tiles are cut off")
        elif (int(front[0]), int(front[1])) not in can:
            bad.append(f"{n} {form}: nobody can get to the door")
        elif form == "bridge" and not any((b["x"] + b["w"], y) in can for y in range(b["y"], b["y"] + b["d"])):
            bad.append(f"{n} bridge: it doesn't reach the other bank")
        elif form == "bridge" and any(q["wide"] > 2 and q["deep"] > 1 for q in d["places"]) and not any(j[0] == "item" for j in b["todo"]):
            bad.append(f"{n} bridge: the place on it is missing")
        elif any((int(p.bed[0]), int(p.bed[1])) not in can for p in v.people):
            bad.append(f"{n} {form}: somebody is shut in at home")
    return bad


def fed():
    """Ten days in which nobody chooses to farm, forage or eat: people still eat, and the village gets by."""
    bad = []
    for name, start, ok in (("a normal start", None, lambda v: v.total_food() > 5 * v.need()), ("nearly empty stores", 45.0, lambda v: v.total_food() > .5 * v.need())):
        v = Village(5, talks=0, choices=0, strangers=False)
        v.drive, v.run = True, "test"
        if start:
            v.food = {**dict.fromkeys(v.food, 0.0), "grain": start}
        v.model = Cast(Scene("fed", "", "", "", {}, 1e9, None), v, os.path.join(ROOT, "nowhere"), False)
        v.model.start, v.model.collect = lambda job: job, lambda job: job[3](do("rest", hours=4))
        v.model.ask = lambda jobs, **_: [None] * len(jobs)
        for _ in range(10):
            v.step()
        if not ok(v):
            bad.append(f"from {name}, only {v.total_food() / v.need():.1f} days of food are left")
        hungry = [p.name for p in v.alive() if p.hunger > 30]
        if hungry:
            bad.append(f"from {name}, {len(hungry)} people are hungry")
    return bad


def same_twice():
    """The same seed gives the same recording."""
    scene, rows = next(s for s in SCENES if s.id == "onlookers"), []
    for n in ("test-case-same1", "test-case-same2"):
        play(scene, name=n)
        rows.append([[{k: v for k, v in json.loads(l).items() if k != "ask"} for l in open(os.path.join(ROOT, n, f))] for f in sorted(record.LOGS)])
        for f in os.listdir(os.path.join(ROOT, n)):
            os.remove(os.path.join(ROOT, n, f))
        os.rmdir(os.path.join(ROOT, n))
    return [] if rows[0] == rows[1] else ["two runs came out differently"]


class Clock:
    """Stands in for the live world: time goes on while somebody is thinking."""
    def __init__(self, v):
        self.v, self.now, self.ahead, self.hour, self.rate, self.typing, self.tied, self.todo = v, 0.2, .004, 20.0, .05, 0, False, []

    def spawn(self, f, *a):
        self.todo.append((f, a))

    def took(self, s):
        pass

    def run(self, hours):
        end = self.now + hours
        while self.now < end - 1e-9:
            self.now += .01
            next(self.day)
            while self.post and self.post[0] <= self.now:
                self.post.pop(0)
                self.send()
            while not self.busy and self.todo:
                f, a = self.todo.pop(0)
                f(*a)


def heard_out():
    """Whatever is said to somebody in a live world, before, while and after they think, they get to react to it, and soon."""
    bad = []
    for seed in range(12):
        r, v = random.Random(seed), LiveVillage(5, strangers=False)
        by = {p.name: p for p in v.people}
        who, others = by["Edda"], [by["Cob"], by["Maren"], by["Hanne"]]
        for p in v.people:
            if p in (who, *others):
                p.x, p.y = v.fire[0] + r.uniform(-2, 2), v.fire[1] + r.uniform(2, 4)
                p.fed, p.health, p.hunger = 0.0, 100, 0
            else:
                p.alive, p.left = False, -1
        v.drive, v.legs, c, said, told = True, {p.id: [] for p in v.people}, Clock(v), [], []

        def ask(jobs, urgent=False):
            prompt, was = jobs[0][1], c.now
            name = re.match(r"YOU ARE (\w+)", prompt)
            c.busy = True
            c.run(r.uniform(.02, .2))  # everybody else goes on meanwhile
            c.busy = False
            if not name or "KIND:act" not in prompt:
                return [None]
            if name[1] != "Edda":
                return [{**BLANK, "do": "rest", "hours": 4}]
            got = r.choice([None, {"do": "say", "who": "Cob", "what": "All right."}, {"do": "on"}, {"do": "rest", "hours": 2}, {"do": "wood", "hours": 3}, {"do": "say", "who": "Maren", "what": "Not now."}])
            if got and got["do"] == "on" and "in the middle of" not in prompt:
                got = {"do": "rest", "hours": 1}
            told.append((was, c.now, re.findall(r"number (\d+)", prompt.split("JUST NOW:")[1].split("\nYou")[0]) if "JUST NOW:" in prompt else [], got, len(v.log)))
            return [{**BLANK, **got} if got else None]

        v.host, v.model, c.busy = c, type("Asked", (), {"ask": staticmethod(ask), "kind": "fake", "boiling": {p.id for p in v.people}})(), False
        v.sunrise, v.weather, v.taken, v.claimed = 0.0, {"sky": "clear", "temp": 15}, set(), set()
        c.day = v.swarm(0.0, "clear")

        def send():
            q = r.choice(others)
            was = q.x, q.y, q.t
            q.x, q.y, q.t = *v.at(who, c.now)[:2], c.now
            v.deliver(q, who, f"This is message number {len(said)}.", "normal")
            q.x, q.y, q.t = was
            said.append(c.now)
        t = .5
        c.post, c.send = [t := t + r.choice([.01, .03, .06, .1, .3, .8]) for _ in range(30)], send
        c.run(c.post[-1] + 3)
        for n, t in enumerate(said):
            if sum(0 <= t - s < 1.5 for s in said[:n + 1]) > 9:  # that much talk in a row can wait
                continue
            asked = [(a, b, got) for a, b, l, got, _ in told if str(n) in l]
            if not asked:
                bad.append(f"seed {seed}: message {n} was never put to them")
            elif asked[0][0] > t + .6:
                bad.append(f"seed {seed}: message {n} only got through after {asked[0][0] - t:.1f} hours")
        # an answer that was thrown away has to be followed by a question about the same things
        used = {round(x["t"], 2) for x in v.log if x["k"] == "act" and x["who"] == who.id}
        for (a, b, l, got, _), (_, _, after, _, _) in zip(told, told[1:]):
            if l and round(b, 2) not in used and not set(l) <= set(after) and got:
                bad.append(f"seed {seed}: {l} were forgotten when their answer was thrown away")
    return bad[:8]


def deeds():
    """Deeds are known to whoever saw them, talk only to whoever heard it, and nobody is blamed for hitting back."""
    v, bad = LiveVillage(5, strangers=False), []
    v.drive, v.host, v.lives, v.legs, v.sunrise, v.nightless = True, None, {}, {p.id: [] for p in v.people}, 0.0, 0
    by = {p.name: p for p in v.people}
    a, b, c, q = (by[n] for n in ("Garrick", "Edric", "Cob", "Torvald"))
    for p in v.people:
        p.x, p.y, p.t = 5, 5, 1.0
    for n, p in enumerate((a, b, c)):
        p.x, p.y = v.fire[0] + n, v.fire[1] + 2
        v.legs[p.id].append([0, 9, "stand", [p.x, p.y], "Standing about"])
    must = lambda ok, what: None if ok else bad.append(what)
    knows = lambda p, about, t=1.2: "\n".join(v.known_lines(p, t, [(about,)], []))
    for _ in range(6):
        v.blow(a, c, 1.0)
        v.blow(c, a, 1.05)
    must("hit Cob (you saw it" in knows(b, a), f"a witness doesn't know who hit whom: {knows(b, a)}")
    must("hit you" in knows(c, a) and "hit Garrick back" in knows(b, c), f"hitting back counts as starting it: {knows(b, c)}")
    must(not knows(q, a), "somebody far away knows about it")
    v.word_of(b, q, "Garrick hit Cob this morning. He is dangerous.", 1.1, by)
    must('Edric said "Garrick hit Cob this morning. He is dangerous."' in knows(q, a), f"talk doesn't travel: {knows(q, a)}")
    v.word_of(c, q, "Garrick hit Cob this morning, he is dangerous", 1.1, by)
    must("Edric and Cob said" in knows(q, a) and len(q.known[a.id]) == 1, f"the same story counts twice: {knows(q, a)}")
    for words, who in (("Cob, watch out!", []), ("Did Garrick hit you?", []), ("Cob, Garrick stole my bread.", ["Garrick"]), ("I am going to see Garrick.", []), ("Maren gave me bread. She is kind.", ["Maren"]), ("Take care, Edda.", [])):
        got = list(v.said_of(words, by))
        must(got == who, f"'{words}' is taken to be about {got}")
    v.set_goal(b, goals.read({"change": "new", "number": None, "what": "Fetch water for Cob", "for": "Cob"}), 1.1)
    v.gave_word(b, c, "I'll fetch you water.", 1.1, b.goals[-1])
    must("told you: \"I'll fetch you water.\"" in knows(c, b), "a promise is forgotten")
    v.set_goal(b, goals.read({"change": "done", "number": 1, "what": None, "for": None}), 1.2)
    must("did what they said" in knows(c, b) and "told you" not in knows(c, b), f"nobody notices a kept promise: {knows(c, b)}")
    for n in range(30):
        v.hears_of(q, a, 2 + n, f"did thing number {n}", f"x{n} ")
    must(len(q.known[a.id]) <= 6 and knows(q, a, 40).count(";") <= 2, "the list doesn't stay short")
    return bad


def followed():
    """Whoever joins somebody goes where they go, also when the other one hasn't decided where yet. And people who are away aren't called dead."""
    s = Scene("follow", "", "", "", {"Cob": (1, 3), "Edda": (3, 3)}, 6, lambda s: [("Cob ends up where Edda went", (t := s.did("Edda", "You walked")) and s.close(["Cob"], "Edda", 5, after=t)), ("Cob is told that they walked, not that Edda did nothing", s.did("Cob", r"went along with Edda (?!.*wasn't working)")), ("Edda hears that Maren is away", s.did("Edda", "Maren isn't in the village")), ("Edda hears that Tansy, who she looks for, is away", s.did("Edda", "Tansy isn't in the village"))],
              script={"Cob": [(None, do("join", "Edda", hours=1))], "Edda": [(None, do("say", "Maren", "Hello?")), (None, do("go", "Tansy", "nearby")), (None, do("rest", hours=.1)), (None, do("go", None, "30 steps west"))]})
    got = play(s, name="test-follow")
    shutil.rmtree(os.path.join(ROOT, "test-follow"))
    return [c["text"] for c in got["checks"] if c["t"] is None]


def unasked():
    """Nothing is half built at the start that nobody asked for."""
    def look(s):
        return [("Nobody hears of a building that nobody began", never(told(s, "Being built:"))), ("Nobody is sent to one", never(told(s, "building site")))]
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive = True
    v.drop_plots()
    was = len(v.buildings)
    v.housing(24.0)
    if len(v.buildings) > was:
        return [f"{v.buildings[-1]['kind']} number {v.buildings[-1]['id']} is marked out, and nobody decided that"]
    got = play(Scene("unasked", "", "", "", {"Cob": (1, 3), "Edda": (-20, 14)}, 2, look), name="test-unasked")
    shutil.rmtree(os.path.join(ROOT, "test-unasked"))
    return [c["text"] for c in got["checks"] if c["t"] is None]


def errand():
    """Whoever is stopped on an errand is still told why they had set out, straight away and also after they went and did something else."""
    why = "Edda needs Kestrel at the fire, so I'll fetch her."
    s = Scene("errand", "", "", "", {"Edda": (0, 3), "Cob": (3, 4), "Hanne": (0, 6), "Kestrel": (-22, 16)}, 4,
              lambda s: [("Cob is told why he had set out when Hanne stops him", told(s, r"(?s)in the middle of (?:walking to|looking for) Kestrel[^\n]*" + re.escape(why), ["Cob"])),
                         ("He still knows it after going to Hanne", told(s, r"You left off (?:walking to|looking for) Kestrel before it was done[^\n]*" + re.escape(why), ["Cob"])),
                         ("When he gets there he knows why he came, and that Kestrel hasn't heard it yet", told(s, r"You went to Kestrel[^\n]*" + re.escape(why) + r"[^\n]*haven't said anything to Kestrel yet", ["Cob"]))],
              {"Edda": [(None, do("say", "Cob", "Cob, please fetch Kestrel."))], "Hanne": [(.22, do("say", "Cob", "Cob, wait a moment!"))], "Kestrel": []},
              {"Cob": [("Edda says to you", do("go", None, "Kestrel", thought=why)), ("Hanne says", do("go", "Hanne")), (None, do("rest", hours=.5)), (None, do("go", "Kestrel", thought=why)), ("always", do("rest", hours=.5))]})
    got = play(s, name="test-errand")
    shutil.rmtree(os.path.join(ROOT, "test-errand"))
    return [c["text"] for c in got["checks"] if c["t"] is None]


def roofs():
    """People whose home is too small are told so, and only as long as there is no empty house."""
    v, bad = Village(5, talks=0, choices=0, strangers=False), []
    v.drive = True
    v.drop_plots()
    grown = [p for p in v.alive() if not p.child]
    a, b = next((p, v.by_id(p.partner)) for p in grown if p.partner and v.by_id(p.partner).alive)
    homes = [h["id"] for h in v.buildings if h["kind"] in v.HOMES]
    for n, p in enumerate(v.alive()):  # everybody has a bed in one of the houses, and one house is far too full
        p.home = homes[0] if n < 9 else homes[1 + n % (len(homes) - 1)]
    full = [p for p in grown if p.home == homes[0]]
    line = lambda p: next(l for l in v.brief(p, 1.0, []).split("\n") if l.startswith("Family:"))
    if not any("9 people under one roof" in line(p) for p in full):
        bad.append("nobody hears that nine people live under one roof")
    a.home, b.home = homes[1], homes[2]
    if "separate homes" not in line(a) or "separate homes" not in line(b):
        bad.append("a couple in two houses isn't told that no house is free")
    d = v.lay_out("cottage", 0)
    d["p"] = 1
    if any("stands empty" in line(p) for p in v.alive() if p.age > 12):
        bad.append("people are told that no house is empty although one is")
    if any(line(p).endswith("empty.") for p in v.alive() if p.child):
        bad.append("children are told to worry about it")
    return bad


def in_silence():
    """A character who isn't to speak on their own is offered no step for speaking, and none gets through."""
    v, bad = LiveVillage(5, strangers=False), []
    v.drive, v.lives, v.legs, v.sunrise = True, {}, {p.id: [] for p in v.people}, 0.0
    v.host = type("Clock", (), {"now": 1.0, "jump": 0})()
    p = next(q for q in v.people if q.name == "Cob")
    v.me, p.t = p.id, 1.0
    L, talk = Life(False), {"steps": [{"do": "say", "who": None, "what": "Hello there.", "loud": "normal", "hours": .25}], "more": False, "note": None}
    v.lives[p.id] = L
    for q in v.people:
        if q.name in ("Edda", "Hanne"):
            q.x, q.y = p.x + 2, p.y
    for quiet in (False, True):
        _, text, _, check = v.plan_job(p, L, {"text": "greet them", "steps": [], "at": 0, "quiet": quiet})
        steps = text.split("Steps they can use now: ")[1].split(".")[0].split(", ")
        if ("say" in steps) is quiet or (check(talk) is None) is not quiet:
            bad.append("a silent character can still speak" if quiet else "a character who may speak can't")
        if "the well (" not in text:
            bad.append("the character doesn't know where the well is")
    walk = {"steps": [{"do": "go", "who": "Edda", "what": None, "loud": "normal", "hours": .5}], "missing": None, "note": None}
    for words, due in (("go to Edda and tell her that the well is dry", True), ("go to Edda", False)):
        _, _, _, check = v.plan_job(p, L, {"text": words, "steps": [], "at": 0, "quiet": True})
        if ("/say" in (check(walk)["note"] or "")) is not due:
            bad.append("the player isn't reminded to say it themselves" if due else "the player is reminded of words nobody asked for")
    return bad


def tied_in_time():
    """Whoever gets tied up strikes nobody afterwards, also when somebody has joined the attacker and the others are still making up their minds."""
    s = Scene("tied", "", "", "", {"Cob": (1, 3), "Garrick": (3, 3), "Osric": (4, 5), "Dunstan": (2, 5), "Edric": (5, 4)}, 3, lambda s: [],
              setup={"Garrick": [(None, do("hit", "Cob")), (None, do("hit", "Cob")), (None, do("rest", hours=.3)), ("always", do("hit", "Cob"))]},
              script={"Cob": [], "Osric": [("always", do("join", "Garrick", hours=1))], **{n: [("always", (do("tie", "Garrick"), do("stop", "Garrick")))] for n in ("Dunstan", "Edric")}})
    early, blow = [], Village.blow
    def watched(v, p, q, t):  # nobody strikes while somebody close by is still making up their mind about an earlier moment
        early.extend((w.name, round(w.t, 2), round(t, 2)) for w in v.alive() if w not in (p, q) and v.lives[w.id].mull and w.t < t - .05)
        return blow(v, p, q, t)
    Village.blow = watched
    try:
        play(s, name="test-tied")
    finally:
        Village.blow = blow
    folder = os.path.join(ROOT, "test-tied")
    with open(os.path.join(folder, "manifest.json")) as f:
        him = next(p["id"] for p in json.load(f)["people"] if p["name"] == "Garrick")
    with open(os.path.join(folder, "minds.json")) as f:
        rows = [json.loads(w) for w in f]
    shutil.rmtree(folder)
    tied = min((r["t"] for r in rows if r["k"] == "did" and r["text"].startswith("You tied up Garrick")), default=None)
    late = [r["t"] for r in rows if tied and r["k"] == "did" and r["who"] == him and r["t"] > tied + .02 and r["text"].startswith(("You hit", "You swung"))]
    return [f"Garrick struck at {t} while {n} was still deciding what to do at {w}" for n, w, t in early[:3]] + [f"Garrick struck at {late} and was tied up at {tied}"] * bool(late)


def results_told():
    """People are told when nobody came along, and when whoever they joined wasn't doing anything."""
    s = Scene("told", "", "", "", {"Cob": (1, 3), "Edda": (3, 3)}, 6, lambda s: [("Cob hears that Edda stayed behind", s.did("Cob", "Edda didn't come along")), ("Cob hears that Edda isn't working", s.did("Cob", "Edda wasn't working on anything"))],
              script={"Cob": [(None, do("join", "Edda", hours=1)), (None, do("go", "Edda", "30 steps north"))], "Edda": []})
    got = play(s, name="test-told")
    shutil.rmtree(os.path.join(ROOT, "test-told"))
    return [c["text"] for c in got["checks"] if c["t"] is None]


def goal_rules():
    """Setting, repeating, finishing and dropping goals, also when the answer is a bit off."""
    v = Village(5, talks=0, choices=0, strangers=False)
    p, bad = v.people[0], []
    change = lambda how, n=None, what=None, who=None, t=1.0: v.set_goal(p, goals.read({"change": how, "number": n, "what": what, "for": who}), t)
    now = lambda: [g["what"] for g in p.goals]
    change("new", what="Mend the barn roof.", who="Cob")
    change("new", what="mend the roof of the barn")
    bad += [] if now() == ["Mend the barn roof"] and p.goals[0]["for"] == "Cob" else [f"the same goal was set twice: {now()}"]
    for n, w in enumerate(("Learn to fish", "Visit the ruins", "Build a loom", "Talk to Hanne")):
        change("new", what=w, t=2.0 + n)
    bad += [] if len(p.goals) == goals.MOST and "Mend the barn roof" not in now() else [f"the list didn't stay short: {now()}"]
    change("update", 1, "Learn to fish from Odd")
    change("done", 2)
    change("drop", None, "build a loom")
    change("drop", 9, "something they never wanted")
    bad += [] if now() == ["Learn to fish from Odd", "Talk to Hanne"] else [f"the wrong goals changed: {now()}"]
    bad += [f"this was accepted: {g}" for g in ("new", {"change": "new", "what": None}, {"change": "maybe", "what": "x"}, ["done"]) if goals.read(g)]
    return bad


def ways():
    """Directions, places and people can all be walked to by name."""
    v = Village(5, talks=0, choices=0, strangers=False)
    p, bad = v.people[0], []
    p.x, p.y = v.fire
    for name, dx, dy in (("to the south-west", -1, 1), ("north", 0, -1), ("East of here", 1, 0)):
        to = v.find_place(p, name)
        if not to or any(d * (a - b) < 4 for d, a, b in ((dx, to[0], p.x), (dy, to[1], p.y)) if d) or (int(to[0]), int(to[1])) not in v.reachable():
            bad.append(f"'{name}' leads to {to}")
    kind = lambda to: v.terrain[int(to[1])][int(to[0])]
    far = v.find_place(p, "20 steps north")
    if not far or not 17 < p.y - far[1] < 22:
        bad.append(f"'20 steps north' leads to {far}")
    wood = v.find_place(p, "the forest to the south-east")
    if not wood or kind(wood) != FOREST or wood[0] < p.x or wood[1] < p.y:
        bad.append(f"the forest to the south-east can't be found: {wood}")
    bush = v.find_place(p, "the berry bush")
    if not bush or min(math.hypot(o["x"] - bush[0], o["y"] - bush[1]) for o in v.objects if o["k"] == "berry bush") > 1.5:
        bad.append(f"the berry bush can't be found: {bush}")
    home = next(q for q in v.people if q.name == "Cob").home
    if v.find_place(p, "Cob's cottage") != v.door_of(v.buildings[home]):
        bad.append("Cob's cottage can't be found")
    v.animals = []
    told = "\n".join(v.around(p, 12.0))
    bad += [f"they aren't told about {w}" for w in ("north: ", "steps north-east", "cottage", "never seen") if w not in told]
    v.legs = {q.id: [] for q in v.people}
    if v.find_place(p, "to see " + v.people[1].name) is not v.people[1]:
        bad.append("a person's name isn't understood")
    return bad


def force_rules():
    """Holding, tying up, locking up, letting go and killing, step by step, and nobody can do it to somebody who is strong and free."""
    v, bad = LiveVillage(5, strangers=False), []
    v.drive, v.host, v.lives, v.legs, v.sunrise = True, None, {}, {p.id: [] for p in v.people}, 0.0
    by = {p.name: p for p in v.people}
    a, b, c, q = (by[n] for n in ("Garrick", "Edric", "Cob", "Torvald"))
    for n, p in enumerate((a, b, c, q)):
        p.x, p.y, p.t = v.fire[0] + n, v.fire[1] + 2, 1.0
    must = lambda ok, what: None if ok else bad.append(what)
    grab = lambda p: any(v.grab(p, q, 1.0)[1] for _ in range(40))
    must(not v.can_tie(q, 1.0) and "can't tie" in v.bind(a, q, 1.0), "somebody who is strong and free was tied up")
    must(grab(a) and v.captive(q, 1.0) == "held", "nobody gets hold of anybody")
    must(not v.can_tie(q, 1.0), "one person can tie up somebody healthy")
    must(not v.captive(q, 2.0), "a hold lasts for ever")
    must(grab(a) and grab(b) and grab(c) and v.can_tie(q, 1.0), "three people can't tie somebody up")
    v.bind(a, q, 1.0)
    must(q.tied and not list(v.go(q, *v.fire, "Walking")) and "struggle" in v.choices(q, None, 1.0, []) and "hit" not in v.choices(q, None, 1.0, []), "somebody tied up can still walk or fight")
    n = next((n for n in range(400) if "free" in v.wriggle(q, 1.0)), None)
    must(n is not None and not v.captive(q, 1.0), "the ropes never give")
    for _ in range(60):
        v.blow(a, q, 1.0)
    must(q.alive and v.captive(q, 1.1) == "down" and v.helpless(q, 1.1), "fists alone killed somebody")
    must(not v.captive(q, 9.0), "somebody beaten never gets up")
    d = v.lay_out("jail", 0, beside=v.fire)
    for job in d["todo"]:
        v.build_piece(d, job, 0)
    d["p"] = 1
    v.bind(a, q, 1.1)
    v.shut_in(a, q, 1.2)
    must(v.captive(q, 1.3) == "jail" and d["x"] < q.x < d["x"] + d["w"] and d["y"] < q.y < d["y"] + d["d"], "the jail doesn't hold anybody")
    q.down = -1
    v.release(b, q, 1.4)
    must(not v.captive(q, 1.5) and (int(q.x), int(q.y)) in v.reachable(), "nobody can be let out")
    q.down = 9
    who = v.by_id(c.id)
    who.health, who.struck, who.grip = 100, 1.6, {}
    any(v.grab(a, who, 1.6)[1] for _ in range(40))
    must("two more people hold on" in v.plight_seen(who, 1.6) and "can be" not in v.plight(who, 1.6), "nobody is told how many hands it takes to tie somebody up")
    v.slay(a, q, 1.6)
    must(not q.alive and any("kills" in e["text"] for e in v.events), "killing doesn't work")
    return bad


PLAIN = {"errand": ("Whoever is stopped on an errand still knows why they set out", errand), "roofs": ("People know when their home is too small", roofs), "silence": ("Your character stays silent when you want to do the talking", in_silence), "unasked": ("Nothing is half built that nobody asked for", unasked), "tied": ("Whoever is tied up strikes nobody", tied_in_time), "rooms": ("A new room goes on the building and the side they choose", rooms), "midnight": ("Somebody who dies shortly before midnight doesn't stop the world", midnight), "names": ("No two parts of the village get in each other's way, and teaching works", names), "picks": ("Whoever picks something by its number gets exactly that", picks), "heard": ("Whatever is said to somebody who is busy or thinking gets through", heard_out), "wordings": ("People build what they say they want to build", wordings), "designs": ("Whatever somebody designs can be entered and crossed", designs), "deeds": ("Deeds are known to those who saw them or heard of them", deeds), "follow": ("Whoever joins somebody goes where they go", followed), "told": ("People are told what really came of joining somebody or walking off", results_told), "force": ("Holding, tying up, jail and killing follow the rules", force_rules), "ways": ("Places, people and directions can be found by name", ways), "goals": ("Goals can be set, changed, finished and dropped", goal_rules), "fed": ("The village gets by when nobody thinks about food", fed), "catalogue": ("Every structure can be built and reached", catalogue), "same": ("The same seed gives the same story", same_twice)}


def run_one(id, real=False):
    try:
        if id in PLAIN:
            t, bad = time.time(), PLAIN[id][1]()
            return id, {"ok": not bad, "checks": [{"text": w, "t": None} for w in bad] or [{"text": "Nothing wrong", "t": 0}], "at": time.strftime("%Y-%m-%d %H:%M"), "took": round(time.time() - t, 1)}
        return id, play(next(s for s in SCENES if s.id == id), real)
    except Exception:
        return id, {"ok": False, "error": traceback.format_exc().strip().split("\n")[-1], "trace": traceback.format_exc(), "checks": [], "at": time.strftime("%Y-%m-%d %H:%M"), "took": 0}


def tally(id, got, was):
    """How the last few runs of the same situation went, since Qwen plays it differently every time. It starts over when the situation is changed."""
    s = next((s for s in SCENES if s.id == id), None)
    same = hashlib.md5(repr((s.cast, s.hours, s.setup, s.built, s.now)).encode()).hexdigest()[:8] if s else ""
    old = was.get("past", []) if was and was.get("same") == same else []
    return {**got, "same": same, "past": [*old, bool(got["ok"])][-5:]}


def results():
    try:
        with open(RESULTS) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def keep(id, real, change):
    """Write down how a case went. Several may finish at the same moment, so they take turns."""
    os.makedirs(os.path.dirname(RESULTS), exist_ok=True)
    with open(RESULTS + ".lock", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        all, kind = results(), "real" if real else "script"
        new = change(all.get(id, {}).get(kind))
        if new:
            all.setdefault(id, {})[kind] = new
            record.write(RESULTS, all)


def main():
    a = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    a.add_argument("--only", help="names of cases, with commas")
    a.add_argument("--real", action="store_true", help="let Qwen decide for everyone who isn't part of the setup")
    a = a.parse_args()
    known = [s.id for s in SCENES if s.free or not a.real] + ([] if a.real else list(PLAIN))
    ids = [i for i in known if not a.only or i in a.only.split(",")]
    if not ids:
        sys.exit("There is no such test case. There are: " + ", ".join(known))
    if a.real and model.lately("around"):
        sys.exit("You are in your village right now, and both need the same model.")
    os.makedirs(os.path.dirname(RESULTS), exist_ok=True)
    bad, look = 0, []
    with (cf.ProcessPoolExecutor(2 if a.real else min(4, os.cpu_count() or 2)) if len(ids) > 1 else contextlib.nullcontext()) as ex:
        for id, got in (job.result() for job in cf.as_completed([ex.submit(run_one, i, a.real) for i in ids])) if ex else [run_one(ids[0], a.real)]:
            if a.real and not got["ok"] and got.get("run"):
                got["why"] = "soon"  # the larger model is about to look at it
                look.append(id)
            keep(id, a.real, lambda was: tally(id, got, was) if a.real else got)
            bad += not got["ok"]
            print(f"{'pass' if got['ok'] else 'FAIL'}  {id:10} {got['took']:5.1f} s" + "".join(f"\n        {'yes' if c['t'] is not None else 'NO '}  {c['text']}" for c in got["checks"] if not got["ok"]) + (f"\n{got['trace']}" if got.get("trace") else ""), flush=True)
    why.later(look)
    print(f"{len(ids) - bad} of {len(ids)} passed.")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
