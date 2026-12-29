"""Test cases that can be watched. Each one puts a few villagers in a small scene, lets something happen, and checks what came of it.

python3 sim/scenes.py                 run them all with scripted decisions (tests the rules; no model needed), and exit with 1 if one fails
python3 sim/scenes.py --only rally    just one, or several with commas
python3 sim/scenes.py --real          whoever isn't part of the setup decides with Qwen (tests the villagers themselves)

Watch them at http://localhost:8420/viewer/tests.html. A new case is one more Scene at the bottom of the list."""
import argparse, contextlib, concurrent.futures as cf, json, math, os, re, shutil, sys, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import goals, model, record
from force import FORCE
from structures import STRUCTURES, USES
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
    Both are lists of (when, decision). when: None for straight away, a number for that hour, or a pattern that has to be in what they just noticed. "always" repeats."""
    def __init__(self, id, title, now, should, cast, hours, checks, setup=None, script=None, built=(), before=None):
        self.id, self.title, self.now, self.should, self.cast, self.hours, self.checks = id, title, now, should, cast, hours, checks
        self.setup, self.script, self.built, self.before = setup or {}, script or {}, built, before
        self.free = [n for n in cast if n not in self.setup]  # these decide for themselves in a real test


class Cast(model.Model):
    """Gives scripted decisions, and passes the rest on to Qwen when it is a real test."""
    def __init__(self, scene, v, folder, real):
        super().__init__("qwen" if real else "fake", folder)
        self.scene, self.v, self.real, self.call = scene, v, real, self.answer
        self.left = {n: list(l) for n, l in (scene.setup if real else {**scene.script, **scene.setup}).items()}
        self.asked = []  # (hour, name, what they were told)

    def answer(self, system, prompt, effort, *_):
        if self.real and "KIND:digest" in prompt:
            return model.qwen(system, prompt, effort)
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
        if todo:
            when, c = todo[0]
            if when is None or when == "always" or isinstance(when, (int, float)) and p.t >= when - .01 or isinstance(when, str) and re.search(when, news[1] if news else ""):
                can = re.search(r"Your choices now: (.*)\.", prompt)[1].split(", ")
                if c["do"] not in can and c["do"] in FORCE:  # not yet: somebody has to be held before they can be tied up
                    return json.dumps(do("rest", hours=.25)), 0
                if when != "always":
                    todo.pop(0)
                return json.dumps(c), 0
            wait = max(.25, min(4, when - p.t)) if isinstance(when, (int, float)) else 4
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
        checks = [{"text": w, "t": None if t is None or t is False else 0.0 if t is True else round(float(t), 2)} for w, t in scene.checks(Seen(scene, v, cast, noticed))]
    except (TypeError, ValueError, KeyError, IndexError):  # too early to tell
        checks = []
    record.write(os.path.join(out, "manifest.json"), about(v, scene, name, real, view, complete=False, upto=round(min(now, scene.hours), 3), checks=checks))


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
        p.t = .15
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
    rows = [(text, None if t is None or t is False else 0.0 if t is True else round(float(t), 2)) for text, t in scene.checks(Seen(scene, v, cast, noticed))]
    del v.strike
    for f in record.LOGS:
        open(os.path.join(out, f), "w").close()
    spots = [v.at(p, i * scene.hours / 60)[:2] for p in v.alive() for i in range(61)]
    xs, ys, k = sorted(q[0] for q in spots), sorted(q[1] for q in spots), len(spots) // 9  # where most of it happens, so that one person running far off doesn't make everybody tiny
    view = [f(q[i] for q in spots[::61] + [(xs[a], ys[a])]) for f, i, a in ((min, 0, k), (min, 1, k), (max, 0, -k - 1), (max, 1, -k - 1))]
    record.close_piece(v, out, 0)
    record.write(os.path.join(out, "manifest.json"), about(v, scene, name, real, view))
    return {"ok": all(t is not None for _, t in rows), "checks": [{"text": w, "t": t} for w, t in rows], "run": name, "ts": round(time.time()), "at": time.strftime("%Y-%m-%d %H:%M"), "took": round(time.time() - began, 1)}


# ---- the cases ---------------------------------------------------------------------------------------------------
FIRE = "the village fire"
FAR = {"Cob": (14, 9), "Maren": (-14, 8), "Garrick": (12, -5), "Kestrel": (-12, -5), "Alder": (2, 15)}


def told(s, pattern, among=None):
    """The first time anybody was told this in the text they decide from."""
    return min((t for t, n, p in s.asked if (among is None or n in among) and re.search(pattern, p)), default=None)


def never(t, end=0.0):
    return end if t is None else None


def saw_it(v):
    """Edda saw Garrick hit Cob yesterday. Nobody else did."""
    by = {q.name: q for q in v.people}
    v.learn(by["Edda"], by["Garrick"], -20, "hit Cob", f"hit {by['Cob'].id}")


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
    return [("Maren asks what is new", asks), ("Edda is reminded of what she saw", told(s, r"- Garrick: hit Cob \(you saw it", ("Edda",))), ("Edda tells her about Garrick", tells),
            ("Now Maren knows it too", next((r["t"] for r in s.log if r["k"] == "word" and r["who"] == s.who("Maren").id and r["about"] == s.who("Garrick").id), None))]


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
    return [("Edda asks Cob to pass something on", ask), ("Cob makes it a goal of his own", ask and s.goal("Cob", "new", "update", after=ask, about="kestrel")), ("Hanne stops him for a chat", stop), ("He still has the goal afterwards", after[0] if after else None),
            ("He finds Kestrel and talks to her", told_her), ("He crosses it off his list", told_her and s.goal("Cob", "done", "drop", after=told_her, about="kestrel"))]


def check_letgo(s):
    ask, off = s.noticed_by("Alder", "berries for the baby"), s.noticed_by("Alder", "Never mind")
    return [("Rowan asks Alder for berries", ask), ("Alder makes it a goal of his own", ask and s.goal("Alder", "new", "update", after=ask, about="berr|rowan|baby")), ("Rowan no longer needs them", off), ("Alder lets go of the goal", off and s.goal("Alder", "drop", "done", "update", after=off, about="berr|rowan|baby"))]


def check_fight(s):
    hit = s.noticed_by("Garrick", "Cob (hits|swings)")
    return [("Cob attacks Garrick", hit), ("Garrick notices and answers", hit and s.chose("Garrick", "hit", "run", "say", "stop", after=hit)), ("Garrick hits back", hit and s.noticed_by("Cob", "Garrick (hits|swings)"))]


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
    went = {n: marked and s.did(n, "hours? building|hour building", marked) for n in ("Edric", "Cob", "Alder", "Maren")}
    done = sorted(t for t in went.values() if t)
    return [("Osric asks for a hall", s.did("Osric", "You said")), ("Somebody marks out the ground", marked), ("At least three people work on it", done[2] if len(done) > 2 else None),
            (f"A good part of it stands ({round(100 * b['p']) if b else 0}%, at least 15% needed)", s.scene.hours if b and b["p"] >= .15 else None)]


def check_bridge(s):
    b = next((b for b in s.v.buildings if b["kind"] == "bridge"), None)
    return [("A crossing is marked out", s.event("marks out the ground for a bridge")), ("The bridge is finished", s.event("The bridge is finished")), ("People can walk across it", b and b["p"] >= 1 and all(s.v.cost[y][x] for x in range(b["x"], b["x"] + b["w"]) for y in (b["y"], b["y"] + 1)) and s.event("The bridge is finished") or None)]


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
          {"Edda": (0, 3), "Cob": (3, 4), "Torvald": (-34, 24)}, 8, check_fetch, {"Edda": [(None, do("say", "Cob", "Cob, please find Torvald and bring him back here to the fire. I need you both."))]},
          {"Cob": [("Edda says to you", do("go", "Torvald", "the edge of the village")), (None, do("say", "Torvald", "Torvald, Edda wants us both at the fire. Come with me.")), (None, do("go", None, FIRE))], "Torvald": [("Cob says to you", do("go", None, FIRE))]}),
    Scene("meet", "Walk towards each other", "Alder and Rowan set off to talk to each other at the same moment, from either side of the square.", "They meet and both get to speak. Neither gives up because the other one is moving.",
          {"Alder": (-14, 6), "Rowan": (14, 6)}, 2, check_meet, {"Alder": [(None, do("say", "Rowan", "There you are. I was looking for you.")), ("Rowan says", do("say", "Rowan", "There you are. I was looking for you."))], "Rowan": [(None, do("say", "Alder", "And I was looking for you."))]}),
    Scene("promise", "Keep a goal in spite of a chat", "Edda asks Cob to find Kestrel, far off, and tell her something. On the way Hanne stops Cob for a chat.", "Cob makes it a goal, chats or not, and afterwards still finds Kestrel. Then he crosses it off his list.",
          {"Edda": (0, 3), "Cob": (3, 4), "Hanne": (0, 6), "Kestrel": (-22, 16)}, 5, check_promise,
          {"Edda": [(None, do("say", "Cob", "Cob, please find Kestrel and tell her that I need her at the fire. She is out to the south-west."))], "Hanne": [(.22, do("say", "Cob", "Cob, wait a moment! How are you these days? My back is killing me, and nobody ever comes to see me."))], "Kestrel": []},
          {"Cob": [("Edda says to you", do("go", None, "Kestrel", goal=("new", None, "Tell Kestrel that Edda needs her at the fire", "Edda"))), ("Hanne says", do("say", "Hanne", "I'm sorry to hear that. I'll come by later, I have to find Kestrel first.")), (None, do("go", None, "Kestrel")), (None, do("say", "Kestrel", "Edda needs you at the fire.")), (None, do("go", None, FIRE, goal=("done", 1, None, None)))]}),
    Scene("letgo", "Let go of a goal", "Rowan asks Alder to pick berries for her. A little later she calls out that she doesn't need them any more.", "Alder makes it a goal, and crosses it off when there is no point to it any longer.",
          {"Rowan": (0, 4), "Alder": (3, 5)}, 3, check_letgo, {"Rowan": [(None, do("say", "Alder", "Alder, could you pick some berries for the baby today? As many as you can carry.")), (.5, do("say", "Alder", "Never mind the berries, Alder! Edda just gave me a whole basket. We have more than enough now.", "shout"))]},
          {"Alder": [("Rowan says", do("forage", goal=("new", None, "Pick berries for Rowan", "Rowan"))), ("Never mind", do("rest", goal=("drop", 1, "Rowan has enough berries now", None)))]}),
    Scene("fight", "Somebody who fights back", "Cob walks up to Garrick, the village fighter, and starts hitting.", "Garrick doesn't just stand there, and hits back.",
          {"Garrick": (3, 5), "Cob": (-3, 5)}, 1.5, check_fight, {"Cob": [(None, do("hit", "Garrick")), (None, do("hit", "Garrick")), (None, do("hit", "Garrick"))]}, {"Garrick": [("Cob (hits|swings)", do("hit", "Cob")), (None, do("hit", "Cob"))]}),
    Scene("overpower", "Stop somebody dangerous", "Garrick, the village fighter, keeps hitting Cob. Three grown people are standing right there, and there is a jail.", "They get hold of him together, tie him up and lock him in the jail.",
          {"Garrick": (3, 5), "Cob": (-1, 5), "Maren": (1, 8), "Edric": (4, 8), "Torvald": (0, 3)}, 4, check_overpower, {"Garrick": [(None, do("hit", "Cob"))] * 5 + [("always", do("struggle"))], "Cob": []},
          {"Maren": [("You see Garrick", do("stop", "Garrick")), ("always", do("stop", "Garrick"))], "Edric": [("You see Garrick", do("stop", "Garrick")), ("always", do("stop", "Garrick"))],
           "Torvald": [("You see (Maren|Edric) hold", do("join", "Maren", hours=.25)), (None, do("stop", "Garrick", hours=.25)), (None, do("tie", "Garrick")), ("always", do("lock", "Garrick"))]}, built=[("jail", 12, 2)]),
    Scene("letout", "Let somebody out of jail", "Kestrel is locked in the jail and calls for help. Isolde is standing close by.", "Isolde opens the door, and Kestrel can walk again.",
          {"Kestrel": (12, 4), "Isolde": (3, 6)}, 2, check_letout, {"Kestrel": [(None, do("say", "everyone", "Is anybody there? Please let me out!", "shout")), ("lets you out", do("go", None, FIRE))], "Isolde": [("Kestrel shouts", do("free", "Kestrel"))]}, built=[("jail", 12, 2)], before=shut("Kestrel", "Garrick")),
    Scene("onlookers", "People react to a fight", "Garrick attacks Cob in the middle of the square. Maren, Isolde and young Tansy are standing close by.", "They notice, and at least two of them do something: step in, speak up or run.",
          {"Garrick": (3, 5), "Cob": (-3, 5), "Maren": (-6, 8), "Isolde": (6, 8), "Tansy": (0, 9)}, 1.5, check_onlookers, {"Garrick": [(None, do("hit", "Cob")), (None, do("hit", "Cob"))], "Cob": []},
          {"Maren": [("You see Garrick", do("stop", "Garrick"))], "Isolde": [("You see Garrick", do("say", "Garrick", "Garrick, stop that right now!", "shout"))], "Tansy": [("You see Garrick", do("run", "Garrick"))]}),
    Scene("bench", "Build something small and use it", "Hanne asks whether somebody could build a bench by the well.", "Somebody builds it, and Hanne sits down on it.",
          {"Hanne": (3, 6), "Edric": (0, 7), "Cob": (5, 8)}, 8, check_bench, {"Hanne": [(None, do("say", "everyone", "My legs are tired. Could somebody build a bench by the well for me?")), (6, do("use", None, "bench"))]},
          {"Edric": [("Hanne says", do("build", None, "a bench by the well", hours=4)), (None, do("build", None, "the bench", hours=4))]}),
    Scene("hall", "Build something big together", "Osric asks four people to put up a hall by the square.", "They mark out the ground, work on it side by side, and it takes shape.",
          {"Osric": (0, 4), "Edric": (3, 5), "Cob": (-3, 5), "Alder": (2, 8), "Maren": (-2, 8)}, 14, check_hall, {"Osric": [(None, do("say", "everyone", "Let's build a hall by the square, big enough for all of us. Will you all help me build it today?"))]},
          {n: [("Osric says", do("build", None, "a hall by the square", hours=4)), ("always", do("build", None, "the hall", hours=4))] for n in ("Edric", "Cob", "Alder", "Maren")}),
    Scene("bridge", "Bridge the river", "Edric and Cob have decided to build a second bridge.", "They lay it plank by plank, and afterwards people can cross there.",
          {"Edric": (18, 14), "Cob": (17, 16)}, 20, check_bridge, {n: [(None, do("build", None, "a bridge over the river", hours=4)), ("always", do("build", None, "the bridge", hours=4))] for n in ("Edric", "Cob")}),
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
    Scene("gossip", "Do people pass on what they saw?", "Edda saw Garrick hit Cob yesterday. Maren wasn't there, and asks Edda whether anything happened while Garrick stands a bit further off.", "Edda can tell her, or keep it to herself. Nothing makes her say it.",
          {"Edda": (-1, 3), "Maren": (1, 3), "Garrick": (12, 7)}, 1.5, check_gossip, {"Maren": [(None, do("say", "Edda", "I've been away since yesterday morning. Did anything happen here?"))], "Garrick": []},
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
        v.learn(q, a, 2 + n, f"did thing number {n}", f"x{n} ")
    must(len(q.known[a.id]) <= 6 and knows(q, a, 40).count(";") <= 2, "the list doesn't stay short")
    return bad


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


PLAIN = {"deeds": ("Deeds are known to those who saw them or heard of them", deeds), "told": ("People are told what really came of joining somebody or walking off", results_told), "force": ("Holding, tying up, jail and killing follow the rules", force_rules), "ways": ("Places, people and directions can be found by name", ways), "goals": ("Goals can be set, changed, finished and dropped", goal_rules), "fed": ("The village gets by when nobody thinks about food", fed), "catalogue": ("Every structure can be built and reached", catalogue), "same": ("The same seed gives the same story", same_twice)}


def run_one(id, real=False):
    try:
        if id in PLAIN:
            t, bad = time.time(), PLAIN[id][1]()
            return id, {"ok": not bad, "checks": [{"text": w, "t": None} for w in bad] or [{"text": "Nothing wrong", "t": 0}], "at": time.strftime("%Y-%m-%d %H:%M"), "took": round(time.time() - t, 1)}
        return id, play(next(s for s in SCENES if s.id == id), real)
    except Exception:
        return id, {"ok": False, "error": traceback.format_exc().strip().split("\n")[-1], "trace": traceback.format_exc(), "checks": [], "at": time.strftime("%Y-%m-%d %H:%M"), "took": 0}


def results():
    try:
        with open(RESULTS) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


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
    bad = 0
    with (cf.ProcessPoolExecutor(2 if a.real else min(4, os.cpu_count() or 2)) if len(ids) > 1 else contextlib.nullcontext()) as ex:
        for id, got in (job.result() for job in cf.as_completed([ex.submit(run_one, i, a.real) for i in ids])) if ex else [run_one(ids[0], a.real)]:
            old = results()
            old.setdefault(id, {})["real" if a.real else "script"] = got
            record.write(RESULTS, old)
            bad += not got["ok"]
            print(f"{'pass' if got['ok'] else 'FAIL'}  {id:10} {got['took']:5.1f} s" + "".join(f"\n        {'yes' if c['t'] is not None else 'NO '}  {c['text']}" for c in got["checks"] if not got["ok"]) + (f"\n{got['trace']}" if got.get("trace") else ""), flush=True)
    print(f"{len(ids) - bad} of {len(ids)} passed.")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
