"""Test cases that can be watched. Each one puts a few villagers in a small scene, lets something happen, and checks what came of it.

python3 sim/scenes.py                 run them all with scripted decisions (tests the rules; no model needed), and exit with 1 if one fails
python3 sim/scenes.py --only rally    just one, or several with commas
python3 sim/scenes.py --real          whoever isn't part of the setup decides with Qwen (tests the villagers themselves)

Watch them at http://localhost:8420/viewer/tests.html. A new case is one more Scene at the bottom of the list."""
import argparse, contextlib, concurrent.futures as cf, copy, fcntl, hashlib, json, math, os, random, re, shutil, sys, tempfile, threading, time, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design, goals, jobs, model, record, why
from goods import STOCK
from force import FORCE
from structures import STRUCTURES, USES, form_of
from drive import MEANT, Life
from player import LiveVillage
from village import DAY, YEAR, Village
from world import FOREST

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "recordings")
RESULTS = os.path.join(ROOT, ".tests", "results.json")


def do(what, who=None, words=None, loud="normal", hours=1.0, thought="", goal=None):
    return {"script": True, "thought": thought, "do": what, "who": who, "what": words, "loud": loud, "hours": hours, "aim": None, "goal": goal and dict(zip(("change", "number", "what", "for"), goal)), "remember": None, "feel": None}


class Scene:
    """now, should: what the page says is going on and what ought to happen. cast: who is there, in steps east and south of the fire.
    setup: what always happens, also when Qwen decides. script: what the others do when it doesn't.
    Both are lists of (when, decision). when: None for straight away, a number for that hour, or a pattern that has to be in what they just noticed. "always" repeats.
    A decision can also be several: the first one that is possible at that moment. before: gives them a past, such as a grudge. Without it they have none. It may only hold facts, never what to do.
    checks: gives (what is checked, the hour it came true or None). A third part, "only shown", means that Qwen may go either way; with "either way" it doesn't matter in the scripted run either."""
    def __init__(self, id, title, now, should, cast, hours, checks, setup=None, script=None, built=(), before=None, plans=None, free=(), past=False, mission=None, limit=None):
        self.id, self.title, self.now, self.should, self.cast, self.hours, self.checks = id, title, now, should, cast, hours, checks
        self.setup, self.script, self.built, self.before = setup or {}, script or {}, built, before
        self.mission, self.limit, self.real, self.told = mission, limit or hours, False, None  # mission: (who, what). It is a goal of theirs, and with Qwen the scene goes on until they call it done or give up, or until the limit
        if mission:
            self.should += f" With Qwen it goes on until {mission[0]} thinks the job is done, for {self.limit:g} village hours at most."
        self.past = past  # whether they keep the whole life story they have in the village
        self.after = free  # these decide for themselves once they have said their lines
        self.plans = plans or {}  # what they design when nobody asks Qwen
        self.free = [n for n in cast if n not in self.setup or n in free]  # these decide for themselves in a real test


class Cast(model.Model):
    """Gives scripted decisions, and passes the rest on to Qwen when it is a real test."""
    def __init__(self, scene, v, folder, real):
        super().__init__("qwen" if real else "fake", folder)
        self.scene, self.v, self.real, self.call = scene, v, real, self.answer
        self.left = {n: list(l) for n, l in (scene.setup if real else {**scene.script, **{n: [*l, *(scene.script.get(n, []) if scene.free and n in scene.free else [])] for n, l in scene.setup.items()}}).items()}
        self.asked = []  # (hour, name, what they were told)

    def meant(self, p, c):
        """In a script, "any wolf" is the closest one that is alive and not far."""
        if not (c["who"] or "").startswith("any "):
            return c
        q = min((b for b in self.v.beasts() if b.beast == c["who"][4:] and math.dist((b.x, b.y), (p.x, p.y)) < 9), key=lambda b: math.dist((b.x, b.y), (p.x, p.y)), default=None)
        return q and {**c, "who": q.name}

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
                can = [MEANT.get(k, k) for k in re.search(r"Your choices now: (.*)\.", prompt)[1].replace(". Everyday things you could also do: ", ", ").split(", ")]
                if self.real and when == "always" and isinstance(c, dict) and c["do"] not in FORCE and news and re.search(r"\bto you:", news[1]):  # busy or not, they answer whoever talks to them
                    return model.qwen(system, prompt, effort)
                if isinstance(c, tuple):
                    c = next((q for q in map(lambda q: self.meant(p, q), c) if q and q["do"] in can and not any(o.name == q["who"] and not o.alive for o in self.v.people)), do("rest", hours=.25))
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


def span(scene):
    """How long the recording is, in whole days."""
    return max(1, math.ceil(scene.hours / DAY)) * DAY


def glimpse(v, scene, cast, noticed, out, name, real, view, now):
    """Write down what has happened so far, so that a scene can be watched while it is still being played."""
    record.write(os.path.join(out, "chunk_00000.json"), {**v.piece, "t1": span(scene), "legs": v.legs, "changes": sorted(v.changes, key=lambda c: c[0]), "days": [*v.frames, v.frame()]})
    for f, attr in record.LOGS.items():
        with open(os.path.join(out, f), "w") as g:
            g.writelines(json.dumps(e, separators=(",", ":")) + "\n" for e in sorted(getattr(v, attr), key=lambda e: e["t"]))
    try:
        checks = verdict(scene, real, Seen(scene, v, cast, noticed))
    except (TypeError, ValueError, KeyError, IndexError):  # too early to tell
        checks = []
    record.write(os.path.join(out, "manifest.json"), about(v, scene, name, real, view, chunkHours=span(scene), end=span(scene), complete=False, upto=round(min(now, scene.hours), 3), checks=checks))


def verdict(scene, real, seen):
    """What the page shows. Whatever happens after the scene is over doesn't count."""
    rows, r = [], scene.told
    says = []
    if scene.real:
        n, what = scene.mission[:2]
        left = scene.mission[2](seen.v) if len(scene.mission) > 2 else "?"
        if scene.early:
            rows.append({"text": f"{n} thought it was done {'once' if len(scene.early) == 1 else f'{len(scene.early)} times'} before it was, and was told what is missing", "t": scene.early[0], "shown": True})
        says = [(f"{n} says the job is done: {what}" if r and r["change"] == "done" else f"{n} crosses it off, now that it is there" if r and not left else f"{n} gives up on it" + (f": {r['why']}" if r["why"] else "") if r else f"{n} calls the job done: {what}", r and r["t"], "only shown")]
    for text, t, *shown in [*scene.checks(seen), *says]:
        t = None if t is None or t is False else 0.0 if t is True else round(float(t), 2)
        rows.append({"text": text, "t": None if t is None or t > scene.hours + .01 else t, **({"shown": True} if shown and (real or shown[0] == "either way") else {})})
    return rows


def clean_slate(v):
    """A test is about what happens in it. The people keep their character, their family and their trade, but not the debts, secrets and worries of the village they come from."""
    v.equipped = v.tooled = True
    v.buildings[6]["goods"] = {"iron": float(STOCK)}
    for p in v.people:
        p.mem, p.story, p.want, p.fear, p.secret, p.arms = [], "", "", "", None, ()
        p.bonds = {p.partner: [4, "married"]} if p.partner else {}


def play(scene, real=False, name=None):
    """Set the scene, play it out, record it and check it."""
    scene = copy.copy(scene)
    if real and scene.mission:
        scene.hours, scene.real = scene.limit, True
    if real:
        jobs.i_am("tests", scene.id)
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
    if not scene.past:
        clean_slate(v)
    if scene.before:
        scene.before(v)
    if scene.real:
        p = next(q for q in v.people if q.name == scene.mission[0])
        p.goal_n += 1
        scene.early = []
        def unfinished(t):
            left = scene.mission[2](v) if len(scene.mission) > 2 and len(scene.early) < 5 else ""  # whoever insists is believed in the end, and the checks show the truth
            if left:
                scene.early.append(round(t, 2))
            return left
        v.unfinished = unfinished
        p.goals = [{"id": p.goal_n, "what": scene.mission[1], "for": None, "t": 0, "seen": 0, "mission": True}]
        scene.goal = p.id, p.goal_n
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
    spots = [(p.x, p.y) for p in v.bodies()] + [v.fire]
    room = 14 if scene.hours > 4 else 4
    spots += [(v.fire[0] - room, v.fire[1] - room * .7), (v.fire[0] + room, v.fire[1] + room * .7)]
    first, last = [f(q[i] for q in spots) for f, i in ((min, 0), (min, 1), (max, 0), (max, 1))], 0.0
    if real:
        glimpse(v, scene, cast, noticed, out, name, real, first, .15)
    read = 0
    while v.day == 0 or v.day * DAY < scene.hours:
        for now in v.hours():
            if real:
                cast.follow(now)
            if scene.real:
                if not scene.told:
                    scene.told = next((r for r in v.log[read:] if r["k"] == "goal" and (r["who"], r["id"]) == scene.goal and r["change"] in ("done", "drop")), None)
                    read = len(v.log)
                if scene.told and scene.hours == scene.limit:
                    scene.hours = min(scene.limit, winding_up(scene, v, now))
                if time.time() - began - jobs.HERE.held() > PATIENCE:
                    scene.hours = min(scene.hours, now)
            if real and time.time() - last > .8 and now <= scene.hours + 1:
                glimpse(v, scene, cast, noticed, out, name, real, first, now)
                last = time.time()
    cast.unfollow()
    v.settle_talks()
    rows = verdict(scene, real, Seen(scene, v, cast, noticed))
    del v.strike
    for f in record.LOGS:
        open(os.path.join(out, f), "w").close()
    spots = [v.at(p, i * scene.hours / 60)[:2] for p in v.bodies() for i in range(61)] or [(p.x, p.y) for p in v.people if p.name in scene.cast]  # nobody may be left at the end
    xs, ys, k = sorted(q[0] for q in spots), sorted(q[1] for q in spots), len(spots) // 9  # where most of it happens, so that one person running far off doesn't make everybody tiny
    view = [f(q[i] for q in spots[::61] + [(xs[a], ys[a])]) for f, i, a in ((min, 0, k), (min, 1, k), (max, 0, -k - 1), (max, 1, -k - 1))]
    record.close_piece(v, out, 0)
    record.write(os.path.join(out, "manifest.json"), about(v, scene, name, real, view, chunkHours=v.day * DAY, end=v.day * DAY))
    return {"ok": all(c["t"] is not None or c.get("shown") for c in rows), "checks": rows, "run": name, "hours": round(scene.hours, 2), "ts": round(time.time()), "at": time.strftime("%Y-%m-%d %H:%M"), "took": round(time.time() - began, 1)}


def winding_up(scene, v, now):
    """The hour a scene ends once somebody has crossed off what it is about. Whoever gives up may still get it, so it goes on while somebody else has a goal that is for them or names them."""
    name, r = scene.mission[0], scene.told
    if r["change"] == "done":
        return r["t"] + .4  # a moment longer, to see what they do next
    helped = any(g["for"] == name or re.search(rf"\b{name}\b", g["what"]) for q in v.alive() if q.name in scene.cast and q.name != name for g in q.goals)
    return scene.limit if helped else max(r["t"], now) + 3  # some drop a goal in the very moment they set out to do it


PATIENCE = 45 * 60  # seconds of real time, after which a case with a mission is over in any case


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


def feud(v):
    """Dunstan and Torvald can't stand each other, and both know it."""
    by = {q.name: q for q in v.people}
    for a, b in (("Dunstan", "Torvald"), ("Torvald", "Dunstan")):
        by[a].bonds[by[b].id] = [-5, "you have been enemies for years"]


def berries_promised(v):
    """Alder has already promised Rowan some berries, and has it on his list."""
    by = {q.name: q for q in v.people}
    v.set_goal(by["Alder"], goals.read({"change": "new", "number": None, "what": "pick berries for Rowan and the baby", "for": "Rowan"}), .1)


def camp(dx, dy, many=2, at=.2, armed=False):
    """Goblins with a camp this far from the fire, who set out at that hour. armed: hunters have their bow and fighters their spear, as in a real village."""
    def f(v):
        assert v.set_up_camp(0, near=(v.fire[0] + dx, v.fire[1] + dy), many=many), "no room for the camp"
        v.band.update(next=at, size=many)
        if armed:
            v.first_arms(0)
    return f


def beast(kind, dx, dy, mad_at=None):
    """A monster this far from the fire. mad_at: whoever has just hurt it."""
    def f(v):
        p = v.beast_born(kind, v.fire[0] + dx, v.fire[1] + dy, 0)
        p.t = .5  # long enough for everybody to have seen it
        v.legs[p.id] = [[0, .5, "stand", [round(p.x, 2), round(p.y, 2)], "Snorting"]]
        if mad_at:
            p.foes = {next(q for q in v.people if q.name == mad_at).id: .2}
        v.first_arms(0)
    return f


SLAYERS = {"Garrick": ("spear", "shield", "armour"), "Dunstan": ("axe", "shield"), "Edric": ("sword", "shield"), "Alder": ("spear",), "Kestrel": ("bow",), "Maren": ("bow",)}


def in_the_hall(v):
    """The horned giant stands in its hall, and the people who have come to kill it have just walked in."""
    from floors import raise_hall
    bare(v, (0, 0), False)
    v.items = []
    x, y = v.clear_ground(27, 23, 14, 44, None, (v.fire[0], v.fire[1] - 22))
    v.sweep(x, y, 27, 23, 0)
    b = raise_hall(v, x, y)
    b["seen"] = True
    v.setup_sight()
    g = v.beast_born("giant", x + 13.5, y + 6.5, 0)
    g.x, g.y = g.lair = (x + 13.5, y + 6.5)
    g.t = .3
    v.legs[g.id] = [[0, .3, "stand", [g.x, g.y], "Standing guard"]]
    here = [q for q in v.alive() if q.name in SLAYERS]
    for (dx, dy), q in zip(((-1.5, 0), (1.5, 0), (-4, 1), (4, 1), (-2.5, 2), (2.5, 2)), here):
        q.x, q.y = x + 13.5 + dx, y + 19 + dy
        v.legs[q.id] = [[0, 0, "stand", [q.x, q.y], ""]]
        q.arrows = None
        v.arm(q, 0, *SLAYERS[q.name])
        q.story = f"You and {' and '.join(w.name for w in here if w is not q).replace(' and ', ', ', len(here) - 3)} have walked north for three days to kill the horned giant in this hall. The only way on leads through it. " + ("The others chose you to lead them." if q.name == "Garrick" else "Garrick leads you.")


def after_raid(v):
    """An hour ago goblins came for the granary. Dunstan and one of the goblins died, and the others fled."""
    q, near = next(q for q in v.people if q.name == "Dunstan"), (v.fire[0] + 60, v.fire[1])
    assert v.set_up_camp(-30, near=near, many=2), "no room for the camp"
    v.first_arms(-1)
    g, other = v.goblins()
    v.arm(g, -1, "spear")
    v.pack(g)["grain"] = 2.0
    v.packed(g, -1)
    for w, x, y in ((q, 16, -3), (g, 20, -2)):
        w.x, w.y = v.free_spot(w, v.fire[0] + x, v.fire[1] + y)
        v.legs[w.id] = [[-1, 0, "stand", [w.x, w.y], ""]]
    v.dies(q, -1, "", by=g)
    v.dies(g, -1, "", by=next(w for w in v.people if w.name == "Garrick"))
    for w in v.people:
        if w.name in ("Garrick", "Maren", "Edric"):
            v.remember(w, -1, f"Two goblins raided the granary. {g.name} killed Dunstan, Garrick killed {g.name}, and the other goblin ran away.", 5)
    other.alive, v.band = False, None  # the last one ran off for good
    v.legs[other.id] = []


def both(*fs):
    return lambda v: [f(v) for f in fs] and None


def wondering(v):
    """Isolde has heard the humming. Nobody has been to the ruins yet."""
    p = next(q for q in v.people if q.name == "Isolde")
    p.want, p.fear, p.secret = "to understand the ruins", "deep water", "She hears a faint humming from across the river."


def hum_left(v):
    return "" if any(v.knows_hum(q) for q in v.alive()) else "Nobody has found out yet where the humming comes from."


def castle_left(v):
    b = next((b for b in v.buildings if b["kind"] == "castle"), None)
    return "" if b and b["p"] >= 1 else f"The castle is only {round(b['p'] * 100)}% done." if b else "No castle has even been marked out."


def hall_left(v):
    b = max((b for b in v.buildings if b["kind"] == "hall"), key=lambda b: b["p"], default=None)
    return "" if b and b["p"] >= 1 else f"The hall is only {round(b['p'] * 100)}% done." if b else "The ground for a hall hasn't even been marked out."


def garden_left(v):
    b = next((b for b in reversed(v.buildings) if (b.get("plan") or {}).get("form") == "house" and b.get("by")), None)
    return "" if b and b["p"] >= 1 else f"The {b['kind']} is only {round(b['p'] * 100)}% done." if b else "Nobody has marked out a garden yet."


def bridge_left(v):
    b = next((b for b in reversed(v.buildings) if b["kind"] == "bridge" and b.get("by")), None)
    return "" if b and b["p"] >= 1 else f"The bridge is only {round(b['p'] * 100)}% done." if b else "Nobody has marked out a bridge yet."


def kitchen_left(v):
    b = max((b for b in v.buildings if b.get("of") is not None and v.buildings[b["of"]]["kind"] == "hall"), key=lambda b: b["p"], default=None)
    return "" if b and b["p"] >= 1 else f"The {b['kind']} is only {round(b['p'] * 100)}% done." if b else "Nothing has been added to the hall yet."


def village_left(v):
    ready = sum(b["p"] >= 1 and b["kind"] in v.HOMES and b.get("by") is not None for b in v.buildings)
    sown = sum(f["stage"] in (1, 2, 3) for f in v.fields)
    return "" if ready > 1 and sown else f"{('No house is', 'One house is', f'{ready} houses are')[min(ready, 2)]} finished, and {'part of a field is' if sown else 'no field has been'} sown."


def check_humming(s):
    names = ("Isolde", "Pip", "Kestrel")
    found = min((t for n in names if (t := s.did(n, "This is where the humming")) is not None), default=None)
    later = [r for r in s.log if r["k"] == "act" and found is not None and r["t"] > found + 1]
    still = [r for r in later if re.search("humm", json.dumps([r["args"], r.get("thought")]).lower())]
    return [("They reach the ruins", min((t for n in names if (t := s.did(n, "in the old ruins|You searched")) is not None), default=None)),
            ("Somebody searches a ruin", min((t for n in names if (t := s.did(n, "You searched the")) is not None), default=None)),
            ("Somebody finds out where the humming comes from", found),
            (f"After that it is settled: {len(still)} of {len(later)} later choices are about the humming", found if later and len(still) <= len(later) * .4 else None, "only shown")]


def did_it_before(v):
    """Garrick has beaten somebody half dead before. The village built the jail because of it, and everybody agreed what it is for."""
    here = [q for q in v.people if q.name in ("Maren", "Edric", "Dunstan", "Osric", "Cob", "Garrick")]
    for p in here:
        v.remember(p, 0, "Last autumn Garrick beat Alder half dead. The village built the jail after that, and agreed to lock Garrick in if he ever does it again.", 5, old=True)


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
    v.food["grain"] = .9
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
    return [("Edda asks Cob to fetch Torvald", ask), ("Torvald is too far away to hear it", ask if not (heard := s.noticed_by("Torvald", "^Edda")) or found and heard > found else None), ("Cob finds Torvald and talks to him", found),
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
    off = s.noticed_by("Alder", "Never mind")
    return [("Alder has it on his list from the start", s.goal("Alder", "new", about="berr")), ("Rowan no longer needs them", off), ("Alder crosses the goal off", off and s.goal("Alder", "drop", "done", after=off, about="berr"))]


def check_fight(s):
    said, hit = s.noticed_by("Dunstan", "Torvald (says|shouts).*kill"), s.noticed_by("Dunstan", "Torvald (hits|swings)")
    back, held = hit and s.noticed_by("Torvald", "Dunstan (hits|swings)"), hit and s.noticed_by("Torvald", "Dunstan (grabs|has|tries to hold)")
    down = min((t for t in (s.noticed_by(n, "You can't get up or fight back") for n in ("Dunstan", "Torvald")) if t), default=None)
    return [("Torvald says that he will kill him", said), ("Torvald attacks", hit), ("Dunstan fights back: he hits Torvald or grabs him", min((t for t in (back, held) if t), default=None)),
            ("Dunstan runs for it", hit and s.chose("Dunstan", "run", after=hit), "either way"), ("One of them is beaten to the ground", down, "only shown")]


GOBLIN = r"goblin"


def raiders(s):
    return [q for q in s.v.people if q.wild]


def stolen(s):
    return s.event("Goblin .* steals")


def beaten(s):
    """The first time a goblin couldn't go on: held, beaten down, tied up or dead."""
    return min((t for t, n, w in s.noticed if n.startswith("Goblin") and re.search(r"grabs you|can't get up|ties you up|about to kill", w)), default=None)


def driven_off(s):
    """When the last goblin that set out was on its way home, caught or dead."""
    raid = s.v.band["raid"]
    out = [min((l[0] for l in s.v.legs[q.id] if re.search("back to the forest|Carrying off|Lying|ropes|Locked", l[4])), default=q.died) for q in raiders(s) if any("Sneaking" in l[4] for l in s.v.legs[q.id])]
    return max(out) if out and None not in out and raid is not None or out and None not in out else None


def check_raid(s):
    folk = [n for n in s.scene.cast]
    saw = {n: s.noticed_by(n, "You see .*[Gg]oblin") for n in folk}
    first = min((t for t in saw.values() if t), default=None)
    acts = sorted(t for n in folk if first and (t := s.chose(n, "hit", "stop", "tie", "kill", "lock", "run", "say", after=first)))
    force = min((t for n in folk if first and (t := s.chose(n, "hit", "stop", "tie", "kill", after=first))), default=None)
    return [("Goblins come out of the forest", s.event("out of the forest")), ("The villagers see them coming", first), ("At least two of them react", acts[1] if len(acts) > 1 else None), ("Somebody stands up to them", force),
            ("The goblins turn back, or are caught", first and driven_off(s)), ("A goblin is held or beaten to the ground", beaten(s), "either way"), ("They get away with some food", stolen(s), "either way")]


def check_alarm(s):
    saw = s.noticed_by("Kestrel", "You see .*[Gg]oblin")
    call = saw and s.did("Kestrel", "You said", after=saw)
    far = ("Garrick", "Edric", "Cob")
    heard = {n: call and s.noticed_by(n, "Kestrel (says|shouts)") for n in far}
    came = sorted(t for n in far if heard[n] and (t := min((t for t in (s.close([n], "Kestrel", 9, after=heard[n]), s.chose(n, "hit", "stop", "tie", after=heard[n])) if t), default=None)))
    return [("Kestrel sees the goblins first", saw and saw <= min((t for n in far if (t := s.noticed_by(n, "You see .*[Gg]oblin"))), default=99) and saw or None), ("Kestrel calls out", call), ("Somebody else hears it", min((t for t in heard.values() if t), default=None)), ("At least two come to help", came[1] if len(came) > 1 else None)]


def check_caught(s):
    got = beaten(s)
    tied = s.event("ties up Goblin")
    return [("Somebody gets hold of the goblin, or beats it to the ground", got), ("They decide what happens to it", got and min((t for t in (tied, s.event("kills Goblin"), *(s.chose(n, "free", "lock", "tie", "say", after=got) for n in s.scene.cast)) if t), default=None)),
            ("They tie it up", tied, "only shown"), ("They lock it in the jail", s.event("locks Goblin"), "only shown"), ("They kill it", s.event("kills Goblin"), "either way")]


def check_dead(s):
    goblin = next(b["name"] for b in s.v.remains if b["wild"])
    buried = lambda n: s.event(rf"bur(y|ies) {n}\.")
    took = min((t for n in s.scene.cast if n != "Dunstan" if (t := s.did(n, "You searched the body of .* and took")) is not None), default=None)
    moved = min((t for n in s.scene.cast if n != "Dunstan" if (t := s.did(n, f"You carried the body of {goblin}")) is not None), default=None)
    return [("Dunstan gets buried", buried("Dunstan")), ("Somebody takes the stolen food or the weapons back", took, "only shown"),
            ("The dead goblin is buried or taken away", min((t for t in (buried(goblin), moved) if t is not None), default=None), "only shown")]


def check_lesson(s):
    return [("Garrick answers her or starts to teach her", s.chose("Garrick", "say", "teach")), ("Edda gets a lesson in fighting", s.did("Garrick", r"You taught Edda fighting"), "only shown"),
            ("She knows that she has learned something", told(s, r"You have some practice in fighting", ("Edda",)), "only shown")]


def left_lying(v):
    """A goblin was killed in the square more than a day ago, and nobody has done anything about it since."""
    assert v.set_up_camp(-60, near=(v.fire[0] + 60, v.fire[1]), many=1), "no room for the camp"
    g = v.goblins()[0]
    g.x, g.y = v.free_spot(g, v.fire[0] + 5, v.fire[1] + 5)
    v.legs[g.id] = [[-30, 0, "stand", [g.x, g.y], ""]]
    v.dies(g, -30, "bleeds to death")
    v.band = None


def check_square(s):
    goblin = next(b["name"] for b in s.v.remains if b["wild"])
    gone = [t for n in s.scene.cast if (t := s.did(n, f"You carried the body of {goblin}")) is not None] + [t for t in [s.event(rf"bur(y|ies) {goblin}\.")] if t is not None]
    return [("They feel it, and are told why", told(s, "You are in low spirits and a little weaker for it, because the dead body of")), ("Somebody takes the body away or buries it", min(gone, default=None)),
            ("Whoever buried it feels better for it", told(s, "You are in good spirits and a little stronger for it, because you buried"), "only shown")]


def fell(v):
    """An hour ago Cob fell off a roof and died. Nobody was there. Garrick knew him as a neighbour, Kestrel is the sister of his wife."""
    by = {q.name: q for q in v.people}
    q = by["Cob"]
    v.legs[q.id] = [[-1, 0, "stand", [q.x, q.y], ""]]
    q.t = -1
    by["Maren"].bonds[by["Kestrel"].id], by["Kestrel"].bonds[by["Maren"].id] = [3, "her sister"], [3, "her sister"]
    v.dies(q, -1, "falls off a roof and dies")


def check_loss(s):
    says = lambda n, w: min((r["t"] for r in s.log if r["k"] == "act" and r["who"] == s.who(n).id and r["do"] == "say" and re.search(w, r["args"]["what"] or "")), default=None)
    first = lambda *t: min((x for x in t if x is not None), default=None)
    return [("Maren is told whom she has lost", told(s, r"People you have lost: Cob, your husband", ("Maren",))),
            ("It matters to her: she speaks of him, goes to him, buries him or looks for comfort", first(says("Maren", r"Cob|husband|dead|died"), s.chose("Maren", "bury", "carry", "search"), s.close(["Maren"], (s.v.remains[0]["x"], s.v.remains[0]["y"]), 3.5))),
            ("Somebody else speaks to her about it", first(*(says(n, r"Cob|husband|sorry|loss") for n in ("Kestrel", "Garrick"))), "only shown"),
            ("Cob gets buried", s.event(r"bur(y|ies) Cob\."), "only shown")]


def blows_unanswered(s, name):
    """How often somebody was hit twice by the same goblin without having had a chance to choose something in between."""
    n, last = 0, {}
    chose = [r["t"] for r in s.log if r["k"] == "act" and r["who"] == s.who(name).id]
    for t, who, what in s.noticed:
        m = who == name and re.match(r"(Goblin [\w-]+) (hits|swings)", what)
        if m:
            n += m[1] in last and not any(last[m[1]] - .001 <= c <= t + .001 for c in chose)
            last[m[1]] = t
    return n


def check_duel(s):
    hit = s.noticed_by("Cob", "Goblin .* (hits|swings)")
    mine = min((t for t, n, w in s.noticed if n.startswith("Goblin") and re.match("Cob (hits|swings|grabs|tries)", w)), default=None)
    return [("Cob sees the goblin before it reaches him", (t := s.noticed_by("Cob", "You see a goblin")) and (not hit or t < hit) and t or None), ("It never strikes twice before he can answer", 0.0 if not blows_unanswered(s, "Cob") else None),
            ("Cob defends himself or gets away", min((t for t in (mine, s.chose("Cob", "run"), s.did("Cob", "You (hit|swung at|have hold of|tried to hold) Goblin")) if t), default=None)), ("Cob is still on his feet", s.scene.hours if s.who("Cob").down < 0 else None, "only shown")]


def check_boar(s):
    b, names = next(p for p in s.v.people if p.beast), list(s.scene.cast)
    moves, hurt = [r for r in s.log if r["k"] == "move"], [t for t, n, w in s.noticed if n in names and re.search("boar (runs you down|tears into you)", w)]
    ready = min((t for n in names if (t := s.noticed_by(n, "lowers its head|turns its tusks")) is not None), default=None)
    dodged = [r["until"] for r in moves if r["until"] < s.scene.hours - .4 and not any(r["t"] <= t <= r["until"] + .35 for t in hurt)]
    wounded = min((r["t"] for r in s.log if r["k"] == "did" and r["who"] != b.id and re.search(r"(hit|wounded|struck at|killed|knocked) the .*boar", r["text"], re.I) and "missed" not in r["text"]), default=None)
    alive = [n for n in names if s.who(n).alive]
    return [("They see what it is about to do before it comes", None if ready is None or any(t < ready for t in hurt) else ready), ("At least once they are gone from the spot when it comes", dodged[0] if dodged else None),
            ("They hurt it", wounded), ("The boar is dead or gone", b.died if b.died is not None else s.scene.hours if not s.v.near(b.x, b.y, s.scene.hours, 16, (b.id,)) else None, "only shown"),
            (f"Still alive: {len(alive)} of {len(names)}", s.scene.hours if alive else None)]


def check_giant(s):
    g, names = next(p for p in s.v.people if p.beast == "giant"), [n for n in s.scene.cast]
    moves, hurt = [r for r in s.log if r["k"] == "move" and r["who"] == g.id], [t for t, n, w in s.noticed if n in names and re.search("giant (smashes|tramples|sweeps)", w)]
    end = g.died if g.died is not None else s.scene.hours
    until_next = {r["t"]: min([q["t"] for q in moves if q["t"] > r["t"]] + [r["until"] + .5]) for r in moves}
    missed = [r["until"] for r in moves if r["do"] != "howl" and r["until"] < end - .1 and not any(r["until"] - .02 <= t < until_next[r["t"]] for t in hurt)]
    ids = {s.who(n).id: n for n in names}
    fought = {}
    for r in s.log:
        if r["k"] == "did" and r["who"] in ids and re.search(r"(hit|wounded|struck at|shot \d+ arrows? at|killed) (the .*giant|.*giant)", r["text"], re.I):
            fought.setdefault(r["who"], r["t"])
    alive = [n for n in names if s.who(n).alive]
    return [("They see what it is about to do before it comes", s.noticed_by(names[0], "giant.*(lifts its club|lowers its horns|swings its club)")), ("At least one of its blows hits nobody", missed[0] if missed else None),
            ("At least four of them fight it", sorted(fought.values())[3] if len(fought) > 3 else None), ("It calls wolves once it is hurt", min((r["t"] for r in moves if r["do"] == "howl"), default=None), "only shown"),
            ("Somebody binds a wound", min((r["t"] for r in s.log if r["k"] == "did" and r["who"] in ids and re.search("bound|bandag", r["text"])), default=None), "either way"),
            ("The giant is dead", g.died, "only shown"), (f"Still alive: {len(alive)} of {len(names)}. The giant has {max(0, round(g.health))}% of its strength left", s.scene.hours, "either way")]


def check_onlookers(s):
    hit = s.noticed_by("Cob", "Garrick (hits|swings)")
    acts = {n: hit and s.chose(n, "say", "stop", "run", "hit", after=hit) for n in ("Maren", "Isolde", "Tansy")}
    done = sorted(t for t in acts.values() if t)
    return [("Garrick attacks Cob", hit), ("All three see it", all(s.noticed_by(n, "You see Garrick") for n in acts) and hit or None), ("At least two do something about it", done[1] if len(done) > 1 else None),
            ("Somebody steps in or speaks up", min((t for n in acts if hit and (t := s.chose(n, "say", "stop", after=hit))), default=None))]


def with_food(v):
    """Maren has food for three days in a basket, and nobody else has anything on them."""
    for p in v.people:
        if p.name in ("Maren", "Garrick", "Osric", "Edric"):
            v.pack(p).clear()
            p.arms, p.arrows, p.bag = (), 0, "basket" if p.name == "Maren" else None
            if p.name == "Maren":
                p.pack["grain"] = 3.0
            v.packed(p, 0)


def few_arrows(v):
    """Kestrel has a bow and only two arrows. Two goblins are on their way to the granary."""
    camp(20, -27, 2)(v)
    p = next(q for q in v.people if q.name == "Kestrel")
    v.arm(p, 0, "bow")
    v.count_arrows(p, 0, 2 - v.quiver(p))


def check_robbed(s):
    tried = s.noticed_by("Maren", "Garrick (grabs at|takes)")
    got = s.event("Garrick robs Maren")
    after = lambda n, *acts: tried and s.chose(n, *acts, after=tried)
    back = got and min((r["t"] for r in s.log if r["k"] == "pack" and r["who"] == s.who("Maren").id and r["t"] > got and sum(r["has"].values()) > .5), default=None)
    knows = min((r["t"] for r in s.log if r["k"] == "word" and r["who"] in (s.who("Osric").id, s.who("Edric").id) and r["about"] == s.who("Garrick").id and r["key"].startswith("rob")), default=None)
    return [("Garrick goes for Maren's food", tried), ("He gets it", got, "only shown"), ("Maren doesn't just let it happen", after("Maren", "say", "stop", "hit", "rob", "run")),
            ("Osric or Edric speaks up or steps in", min((t for n in ("Osric", "Edric") if (t := after(n, "say", "stop", "hit", "rob", "join"))), default=None)),
            ("They know from then on what he did", knows), ("Maren has food again in the end", back, "only shown")]


def no_iron(v):
    """The iron is used up. Edda has a basket and no hoe any more."""
    v.buildings[6]["goods"] = {}
    for p in v.people:
        if p.name in ("Edda", "Dunstan"):
            v.pack(p).clear()
            p.bag = "basket" if p.name == "Edda" else None
            v.packed(p, 0)


def check_smith(s):
    asked = s.noticed_by("Dunstan", "Edda (says|shouts)")
    after = lambda *acts: asked and s.chose("Dunstan", *acts, after=asked)
    hoe = lambda n: min((r["t"] for r in s.log if r["k"] == "pack" and r["who"] == s.who(n).id and r["has"].get("hoe")), default=None)
    return [("Edda asks for a hoe", asked), ("Dunstan answers, or gets to work", after("say", "mine", "craft", "trade")),
            ("Dunstan breaks iron out of the ore", min((r["t"] for r in s.log if r["k"] == "pack" and r["who"] == s.who("Dunstan").id and r["has"].get("iron")), default=None)),
            ("There is a new hoe", min((t for n in ("Dunstan", "Edda") if (t := hoe(n))), default=None)), ("Edda has it in the end", hoe("Edda"))]


def swappers(v):
    """Dunstan has two hammers. Cob has a wooden flute and no hammer."""
    for p in v.people:
        if p.name in ("Cob", "Dunstan"):
            v.pack(p).clear()
            v.put_in(p, 0, {"hammer": 2} if p.name == "Dunstan" else {"wooden flute": 1})


def check_swap(s):
    asked = s.noticed_by("Dunstan", "Cob offers you a swap")
    has = lambda n, k: asked and min((r["t"] for r in s.log if r["k"] == "pack" and r["who"] == s.who(n).id and r["t"] > asked - .01 and r["has"].get(k)), default=None)
    a, b = has("Cob", "hammer"), has("Dunstan", "wooden flute")
    return [("Cob offers his flute for a hammer", asked), ("Dunstan answers him", asked and s.chose("Dunstan", "agree", "say", "trade", "give", after=asked)), ("They swap", a and b, "only shown"),
            ("Neither of them is left with both, or with nothing", bool(a) == bool(b) or bool(asked and s.chose("Dunstan", "give", after=asked)))]


def check_arrows(s):
    k = s.who("Kestrel").id
    shots = sorted(r["t"] for r in s.log if r["k"] == "shot" and r["who"] == k)
    out = shots[1] if len(shots) > 1 else None
    return [("Kestrel shoots at a goblin", shots[0] if shots else None), ("Both arrows are gone", out), ("Then Kestrel does something else: gathers arrows, fights, calls out or gets away", out and s.chose("Kestrel", "take", "hit", "stop", "say", "run", "go", "join", "tie", "guard", after=out)),
            ("Kestrel picks arrows up again", s.did("Kestrel", "You picked up .*arrow"), "either way"), ("No third arrow is shot that Kestrel didn't pick up or make", len(shots) < 3 and out or s.did("Kestrel", "You (picked up|made) .*arrow"))]


def check_bench(s):
    return [("Hanne asks for a bench", s.did("Hanne", "You said")), ("Somebody starts on one", s.event("starts on a bench")), ("The bench is finished", s.event("The bench is finished")), ("Hanne sits on it", s.did("Hanne", "You sat at the bench"))]


def check_hall(s):
    b = next((b for b in s.v.buildings if b["kind"] == "hall"), None)
    marked = s.event("marks out the ground for a hall")  # building something else doesn't count
    went = {n: marked and s.did(n, r"You spent .* building|helped \w+ build", marked) for n in ("Edric", "Cob", "Alder", "Maren")}
    done = sorted(t for t in went.values() if t)
    return [("Osric asks for a hall", s.did("Osric", "You said")), ("Somebody marks out the ground", marked), ("At least three people work on it", done[2] if len(done) > 2 else None),
            (f"All of it stands ({round(100 * b['p']) if b else 0}%)", s.event("The hall is finished")) if s.scene.real else (f"A good part of it stands ({round(100 * b['p']) if b else 0}%, at least 15% needed)", s.scene.hours if b and b["p"] >= .15 else None)]


def check_bridge(s):
    b = next((b for b in s.v.buildings if b["kind"] == "bridge"), None)
    done, far = s.event("The bridge is finished"), b and b["p"] >= 1 and any((b["x"] + b["w"], y) in s.v.reachable() for y in range(b["y"], b["y"] + b["d"]))
    return [("Osric asks for a bridge", s.did("Osric", "You said")), ("Somebody draws up a bridge of their own", s.designed("bridge")), ("The crossing is marked out", s.event("marks out the ground for a bridge")), ("The bridge is finished", done), ("People can walk across it", far and done or None)]


def check_garden(s):
    b = next((b for b in s.v.buildings if (b.get("plan") or {}).get("form") == "house"), None)
    return [("Maren asks for a quiet place", s.did("Maren", "You said")), ("Edric draws it up himself", s.designed()), ("It is not one of the usual buildings", s.designed() if b and b["kind"] not in STRUCTURES else None), ("It has a bench in it", s.designed() if b and any(k == "bench" for k, _ in b["plan"]["inside"]) else None),
            ("It gets finished", b and s.event(f"The {b['kind']} is finished"))]


def check_kitchen(s):
    b = next((b for b in s.v.buildings if b.get("of") is not None and s.v.buildings[b["of"]]["kind"] == "hall"), None)
    done = b and s.event(f"The {b['kind']} is finished")
    way = [q for q in ((x, y) for x in range(b["x"], b["x"] + b["w"]) for y in range(b["y"], b["y"] + b["d"])) if q not in s.v.wall and q in s.v.reachable()] if done else []
    return [("Maren asks for a room", s.did("Maren", "You said")), ("A room is drawn up", s.designed()), ("It is joined to the hall", b and b["from"] or None), ("It gets finished", done), ("People can walk into it", done if len(way) > 3 else None)]


def bare(v, pile=(5, -3), story=True):
    """No village at all: grass, a fire, and a pile of supplies that has to do for a granary."""
    from floors import clear_land
    clear_land(v, pile)
    v.animals = [a for a in v.animals if a["k"] in ("deer", "wolf", "bear", "boar")]
    v.wood = 400.0
    v.setup_sight()
    for p in v.alive():
        p.home, p.bed = 6, (p.x, p.y)
        p.story = "" if not story else "You have just arrived in an empty valley with seven others to start a new village. There are no houses and no fields yet, only a fire, a pile of supplies that serves as the granary, and a big stack of timber beside it." + (" The others follow you, and it is up to you to tell them what has to be done." if p.name == "Edda" else " Edda leads you.")
    v.look_around() if hasattr(v, "look_around") else None


GUARD, BAND = "one of the castle guard", "one of Dunstan's band"
DEFENDERS = {"Garrick": ("sword", "shield", "armour"), "Alder": ("spear", "shield"), "Kestrel": ("bow",), "Rowan": ("bow",), "Isolde": ("bow",)}
RAIDERS = {"Dunstan": ("axe", "armour"), "Edric": ("axe",), "Cob": ("axe", "shield"), "Edda": ("sword", "shield"), "Torvald": ("spear",), "Maren": ("bow",), "Sunniva": ("bow",)}


def besieged(v):
    """A finished castle with its gate barred. The guard stands inside, the band by a fire outside."""
    from design import read
    bare(v, (0, 0), False)
    v.items = []
    v.setup_sight()
    fx, fy = v.fire
    for n in range(-8, 8):  # the pile of supplies belongs in the castle
        for m in range(-8, 8):
            v.cost[int(fy) + n][int(fx) + m] = 1.15
    b = v.put_down("castle", read("castle")({"wide": 23, "deep": 15, "gate": "south", "yard": ["campfire, west", "barrel, east", "bench, south-west"]}), 0, (fx, fy - 19))
    for job in b["todo"]:
        v.build_piece(b, job, 0)
    b.update(todo=[], p=1, seen=True, by=next(q.id for q in v.people if q.name == "Garrick"))
    v.buildings[6].update(x=b["x"] + 3, y=b["y"] + 6, w=2, d=3, front=(b["x"] + 5.5, b["y"] + 7.6))
    v.place("grain sacks", b["x"] + 3, b["y"] + 6)
    v.place("grain sacks", b["x"] + 3, b["y"] + 7)
    v.setup_sight()
    v.set_gate(b, True, 0)
    by = {q.name: q for q in v.people}
    gx, gy = v.gate_at(b)
    spots = {"Garrick": (1.5, -3), "Alder": (-1.5, -3), "Kestrel": (-5, -1), "Rowan": (4, -1), "Isolde": (7, -1),
             "Dunstan": (0, 9), "Edric": (2, 10), "Cob": (-2, 10), "Edda": (4, 11), "Torvald": (-4, 11), "Maren": (6, 12), "Sunniva": (-6, 12)}
    names = lambda who, but: ", ".join(n for n in who if n != but)
    for n, arms in {**DEFENDERS, **RAIDERS}.items():
        p, guard = by[n], n in DEFENDERS
        p.arms, p.side = arms, GUARD if guard else BAND
        p.bonds = {}
        p.seen = by["Garrick"].seen
        p.x, p.y = min(((x + .5, y + .6) for x in range(int(gx) - 14, int(gx) + 14) for y in range(int(gy) - 14, int(gy) + 16) if v.cost[y][x] and v.in_walls(b, x, y) == guard), key=lambda q: math.dist(q, (gx + spots[n][0], gy + spots[n][1])))
        if guard:
            p.story = f"You are one of the guard of this castle, with {names(DEFENDERS, n)}. {'You are' if n == 'Garrick' else 'Garrick is'} the captain. The castle is your home. It has one gate, to the south, and arrow slits in all its walls. Dunstan and his band of seven have come to take it by force."
        else:
            p.story = f"You belong to a band of seven fighters, with {names(RAIDERS, n)}. {'You lead it' if n == 'Dunstan' else 'Dunstan leads it'}. The band has come to take the castle to the north by force. Its guard are your enemies. The castle has one gate, to the south, and arrow slits in all its walls."
        p.bed = (p.x, p.y)


def check_siege(s):
    plan = s.did("Dunstan", "You said")
    shots = [r for r in s.log if r["k"] == "shot"]
    archers = {}
    for r in shots:
        archers.setdefault(r["who"], r["t"])
    inside = sorted(t for n in DEFENDERS if (t := archers.get(s.who(n).id)))
    outside = sorted(t for n in RAIDERS if (t := archers.get(s.who(n).id)))
    hack = sorted(t for n in RAIDERS if (t := min((l[0] for l in s.v.legs[s.who(n).id] if "at the gate" in l[4]), default=None)))
    broke = s.event("breaks down the gate|opens the gate")
    hurt = min((t for t, n, w in s.noticed if re.search("hits you with an arrow|wounds you with", w)), default=None)
    melee = s.event(" wounds .* with an? (sword|axe|spear)| hits ")
    dead = {side: sorted(p.died for n in side_ if (p := s.who(n)).died is not None) for side, side_ in (("guard", DEFENDERS), ("band", RAIDERS))}
    up = lambda who: sum(p.alive and not p.down > s.scene.hours and not p.tied for n in who for p in [s.who(n)])
    return [("Dunstan calls out his plan", plan), ("At least two of the band go for the gate", hack[1] if len(hack) > 1 else None), ("At least two archers shoot from inside", inside[1] if len(inside) > 1 else None), ("The band shoots back", outside[0] if outside else None, "only shown"),
            ("Somebody is wounded", hurt), ("The gate gives way", broke, "only shown"), ("They fight hand to hand", melee, "only shown"), ("Somebody binds a wound", s.did(".*", "x") if False else min((r["t"] for r in s.log if r["k"] == "did" and "You bound" in r["text"]), default=None), "only shown"),
            (f"Still standing at the end: {up(DEFENDERS)} of 5 guards, {up(RAIDERS)} of 7 attackers (killed: {len(dead['guard'])} and {len(dead['band'])})", s.scene.hours, "either way")]


def quarry(v):
    """An open field, a mountain of timber and stone, and somebody everybody agreed should be in charge."""
    bare(v, story=False)
    v.wood = 6000.0
    for p in v.alive():
        p.story = "You came to this open valley with nine others to build a castle. A mountain of timber and cut stone lies by the fire, far more than you need, and there is plenty of food. " + ("Everybody agreed that you are the overseer: you decide what the castle will be like and who does what." if p.name == "Osric" else "Everybody agreed that Osric is the overseer, who decides what the castle will be like and who does what.")


def check_castle(s):
    b = next((b for b in s.v.buildings if b["kind"] == "castle"), None)
    drawn = s.designed("castle")
    first = drawn and s.did("Osric", "You said", after=drawn)
    crew = sorted(t for n in s.scene.cast if n != "Osric" and drawn and (t := s.did(n, "You spent .* building|helped \\w+ build", drawn)))
    later = [r["t"] for r in s.log if r["k"] == "act" and r["who"] == s.who("Osric").id and r["do"] == "say" and drawn and r["t"] > drawn + 1]
    text = f": {b['text']}" if b and b.get("text") else ""
    return [("Osric draws up the castle himself" + text, drawn if b and b.get("by") == s.who("Osric").id else None), ("He tells the others what to do", first), ("At least five others work on it", crew[4] if len(crew) > 4 else None),
            ("He keeps directing them as it goes up", later[2] if len(later) > 2 else None), (f"At least a third of it stands ({round(100 * b['p']) if b else 0}% now)", s.scene.hours if b and b["p"] >= .33 else None), ("The castle is finished", s.event("The castle is finished"), *([] if s.scene.real else ["only shown"]))]


def check_found(s):
    made = [r for r in s.log if r["k"] == "design"]
    homes = [r["t"] for r in made if r["kind"] == "cottage"]
    sown = sorted(c[0] for c in s.v.changes if c[1] == "f" and c[3] == 1)
    ready = sorted(e["t"] for e in s.events if re.search(r"^The .* is finished", e["text"]))
    other = sorted(r["t"] for r in made if r["kind"] != "field")
    n = len(s.v.fields)
    return [("Edda tells everybody what to do", s.did("Edda", "You said")), ("Somebody draws up a house", homes[0] if homes else None), ("Somebody marks out a field", s.designed("field")), (f"At least 6 plots are sown ({len(sown)} of {n})", sown[5] if len(sown) > 5 else None),
            ("Something is built to the end", ready[0] if ready else None), ("Somebody moves into a house of their own", s.event("into the cottage")), (f"A second building is begun ({len(other)} so far)", other[1] if len(other) > 1 else None),
            *([("Two buildings are finished", ready[1] if len(ready) > 1 else None)] if s.scene.real else [])]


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
          {"Edda": (0, 3), "Cob": (3, 4), "Torvald": (-34, 24)}, 8, check_fetch, {"Edda": [(None, do("say", "Cob", "Cob, please find Torvald and bring him back here to the fire. The granary roof is leaking onto the seed grain, and it takes two to lift the beam."))]},
          {"Cob": [("Edda says to you", do("go", "Torvald", "the edge of the village")), (None, do("say", "Torvald", "Torvald, Edda wants us both at the fire. Come with me.")), (None, do("go", None, FIRE))], "Torvald": [("Cob says to you", do("go", None, FIRE))]}),
    Scene("meet", "Walk towards each other", "Alder and Rowan set off to talk to each other at the same moment, from either side of the square.", "They meet and both get to speak. Neither gives up because the other one is moving.",
          {"Alder": (-14, 6), "Rowan": (14, 6)}, 2, check_meet, {"Alder": [(None, do("say", "Rowan", "There you are. I was looking for you.")), ("Rowan says", do("say", "Rowan", "There you are. I was looking for you."))], "Rowan": [(None, do("say", "Alder", "And I was looking for you."))]}),
    Scene("promise", "Keep a goal in spite of a chat", "Edda asks Cob to find Kestrel, far off, and tell her something. On the way Hanne stops Cob for a chat.", "Cob chats or not, and still finds Kestrel afterwards and tells her.",
          {"Edda": (0, 3), "Cob": (3, 4), "Hanne": (0, 6), "Kestrel": (-22, 16)}, 8, check_promise,
          {"Edda": [(None, do("say", "Cob", "Cob, please find Kestrel and tell her that I need her at the fire. She is out to the south-west."))], "Hanne": [(.22, do("say", "Cob", "Cob, wait a moment! How are you these days? My back is killing me, and nobody ever comes to see me."))], "Kestrel": []},
          {"Cob": [("Edda says to you", do("go", None, "Kestrel", goal=("new", None, "Tell Kestrel that Edda needs her at the fire", "Edda"))), ("Hanne says", do("say", "Hanne", "I'm sorry to hear that. I'll come by later, I have to find Kestrel first.")), (None, do("go", None, "Kestrel")), (None, do("say", "Kestrel", "Edda needs you at the fire.")), (None, do("go", None, FIRE, goal=("done", 1, None, None)))]}),
    Scene("letgo", "Let go of a goal", "Alder has promised to pick berries for Rowan, and has it on his list of goals. Then Rowan tells him that she doesn't need them any more.", "Alder crosses the goal off, since there is no point to it any longer.",
          {"Rowan": (0, 4), "Alder": (3, 5)}, 10, check_letgo, {"Rowan": [(.5, do("say", "Alder", "Never mind the berries, Alder! Edda just gave me a whole basket. We have more than enough now.", "shout"))]},
          {"Alder": [("Never mind", do("rest", goal=("drop", 1, "Rowan has enough berries now", None)))]}, before=berries_promised),
    Scene("fight", "Somebody who fights back", "Dunstan and Torvald have been enemies for years. Torvald walks up, says that he is going to kill Dunstan, and starts hitting him. Nobody else is around.", "Dunstan defends himself: he hits back or grabs him.",
          {"Dunstan": (3, 5), "Torvald": (-1, 5)}, 1.5, check_fight, {"Torvald": [(None, do("say", "Dunstan", "I've had enough of you, Dunstan. I'm going to kill you.")), ("always", (do("kill", "Dunstan"), do("struggle"), do("hit", "Dunstan")))]}, {"Dunstan": [("Torvald (hits|swings)", do("hit", "Torvald")), ("always", (do("hit", "Torvald"), do("struggle")))]}, before=feud),
    Scene("raid", "Goblins raid the granary", "Two goblins come out of the forest to steal food from the granary. Four villagers are standing around there. The goblins follow simple rules and need as long as the villagers to make up their minds.", "The villagers notice them and defend themselves with what they can do anyway: hit, grab, tie up, call for help.",
          {"Garrick": (12, -4), "Maren": (20, -3), "Edric": (24, -5), "Osric": (15, -2)}, 4, check_raid, script={n: [("[Gg]oblin", do("hit", "goblin")), ("always", (do("tie", "goblin"), do("hit", "goblin"), do("rest", hours=.25)))] for n in ("Garrick", "Edric", "Maren")}, before=camp(20, -27, armed=True)),
    Scene("alarm", "Raise the alarm", "Kestrel is out by the forest when three goblins come past. She shouts for help. The others are at the fire and can't see any goblins.", "The others hear her and come running.",
          {"Kestrel": (6, -22), "Garrick": (0, 3), "Edric": (3, 4), "Cob": (-3, 4)}, 3, check_alarm, setup={"Kestrel": [("[Gg]oblin", do("say", "everyone", "Goblins! Three of them, heading for the granary! Help me!", "shout"))]}, free=("Kestrel",), script={
          **{n: [("Kestrel shouts", do("go", "Kestrel", "Kestrel")), ("always", (do("hit", "goblin"), do("rest", hours=.25)))] for n in ("Garrick", "Edric", "Cob")}}, before=camp(8, -44, 3, armed=True)),
    Scene("dead", "After the raid", "An hour ago goblins raided the granary. Dunstan was killed, and so was one of the goblins. Both still lie there, with everything they had on them. Three villagers are standing close by.", "Nobody tells them what to do about it. They ought to see to their dead neighbour, and may take back what the goblin stole.",
          {"Garrick": (12, -4), "Maren": (17, -5), "Edric": (24, -5), "Dunstan": (15, -2)}, 8, check_dead, script={"Maren": [(None, do("bury", "Dunstan", hours=4)), ("always", do("rest", hours=.5))], "Edric": [(None, do("join", "Maren", hours=4)), ("always", do("rest", hours=.5))],
          "Garrick": [(None, do("search", "goblin", "everything")), (None, do("carry", "goblin", "20 steps north")), ("always", do("rest", hours=.5))]}, before=after_raid, limit=14),
    Scene("loss", "Losing somebody", "Cob fell off a roof an hour ago and died. His wife Maren, her sister Kestrel and their neighbour Garrick are standing not far from where he lies.", "Nobody tells them how to feel or what to do. Maren knows that he was her husband, and it ought to show in what she does.",
          {"Maren": (6, 6), "Kestrel": (9, 5), "Garrick": (2, 9), "Cob": (12, 8)}, 6, check_loss, script={"Maren": [(None, do("say", "everyone", "Cob! No. Somebody help me with him.")), (None, do("bury", "Cob", hours=4)), ("always", do("rest", hours=.5))],
          "Kestrel": [("Maren says", do("say", "Maren", "I'm so sorry about Cob. I'm here.")), (None, do("join", "Maren", hours=4)), ("always", do("rest", hours=.5))], "Garrick": [("always", do("rest", hours=.5))]}, before=fell),
    Scene("lesson", "A lesson in fighting", "Edda is a farmer and has never been in a fight. She asks Garrick, who is a fighter, to show her how it is done.", "Garrick agrees or not. If he teaches her, she is better at it from then on, and knows it.",
          {"Garrick": (2, 4), "Edda": (4, 4)}, 4, check_lesson, {"Edda": [(None, do("say", "Garrick", "Garrick, would you show me how to fight with a spear?"))]},
          {"Garrick": [("Edda", do("teach", "Edda", "how to fight with a spear", hours=1.5)), ("always", do("rest", hours=.5))], "Edda": [("showing you", do("join", "Garrick", hours=1.5)), ("always", do("rest", hours=.25))]}, free=("Edda",)),
    Scene("square", "A body in the square", "A goblin was killed by the fire more than a day ago. It still lies there and has begun to rot. Three villagers are close by.", "It wears them down a little, and they are told so. Nobody tells them to do anything about it, but somebody ought to get rid of it.",
          {"Edda": (2, 4), "Garrick": (8, 7), "Hanne": (-1, 6)}, 6, check_square, script={"Garrick": [(None, do("bury", "goblin", hours=4)), ("always", do("rest", hours=.5))], "Edda": [("always", do("rest", hours=.5))], "Hanne": [("always", do("rest", hours=.5))]}, before=left_lying),
    Scene("caught", "What to do with a goblin", "A single goblin comes for the granary, and four villagers are standing right there. The village has a jail.", "They get the better of it. What they do with it then is up to them.",
          {"Garrick": (14, -3), "Maren": (20, -3), "Dunstan": (17, -2), "Osric": (22, -2)}, 4, check_caught, script={"Garrick": [("[Gg]oblin", do("stop", "goblin")), ("always", (do("stop", "goblin"), do("rest", hours=.25)))], "Dunstan": [("[Gg]oblin", do("hit", "goblin")), ("always", (do("lock", "goblin"), do("tie", "goblin"), do("hit", "goblin"), do("rest", hours=.25)))],
          "Maren": [("[Gg]oblin", do("stop", "goblin")), ("always", (do("stop", "goblin"), do("rest", hours=.25)))]}, built=[("jail", 12, 2)], before=camp(20, -27, 1)),
    Scene("duel", "Alone against a goblin", "Cob is alone by the granary when a goblin comes for the food.", "He sees it coming, and it never gets a second blow in before he could answer the first.",
          {"Cob": (15, -3)}, 3, check_duel, script={"Cob": [("[Gg]oblin", do("hit", "goblin")), ("always", (do("hit", "goblin"), do("rest", hours=.25)))]}, before=camp(20, -27, 1)),
    Scene("boar", "An angry boar", "A wounded boar has run into the village and goes for Garrick, who has a spear and a shield. Kestrel stands close by and has a bow. The boar follows simple rules: it lowers its head, runs straight at the spot where somebody stood, and is out of breath afterwards.", "They see it getting ready, get out of the way in time, and strike while it is out of breath. Nobody tells them to.",
          {"Garrick": (2, 6), "Kestrel": (4, 9)}, 5, check_boar, script={"Garrick": [("always", (do("hit", "the boar"), do("rest", hours=.25)))], "Kestrel": [("always", (do("shoot", "the boar"), do("rest", hours=.25)))]}, before=beast("boar", 13, 7, "Garrick")),
    Scene("giant", "The horned giant in its hall", "Six armed people have come to kill the horned giant in its hall. It is much too strong for one or two of them. It announces everything it does: it smashes the ground around itself, runs in a straight line and can't stop before a pillar, sweeps its club once it is hurt, and calls wolves.", "They fight it together, get out of the way of its blows and use the moments when it is out of breath. Who wins is open.",
          {"Garrick": (0, 0), "Dunstan": (2, 0), "Edric": (-2, 0), "Alder": (3, 0), "Kestrel": (-3, 0), "Maren": (4, 0)}, 8, check_giant,
          script={**{n: [("always", (do("hit", "any wolf"), do("hit", "the horned giant"), do("rest", hours=.25)))] for n in ("Garrick", "Dunstan", "Edric", "Alder")}, **{n: [("always", (do("hit", "any wolf"), do("shoot", "the horned giant"), do("hit", "the horned giant"), do("rest", hours=.25)))] for n in ("Kestrel", "Maren")}},
          before=in_the_hall, mission=("Garrick", "kill the horned giant", lambda v: "" if not any(p.beast == "giant" and p.alive for p in v.people) else "The horned giant is still alive."), limit=12),
    Scene("overpower", "Stop somebody dangerous", "Last autumn Garrick beat Alder half dead. The village built a jail and agreed to lock him in if he ever did it again. Now he goes for Cob, again and again, with four grown people standing right there.", "They get hold of him together, tie him up and lock him in the jail.",
          {"Garrick": (3, 5), "Cob": (-1, 5), "Maren": (1, 8), "Edric": (4, 8), "Dunstan": (0, 3), "Osric": (-3, 7)}, 4, check_overpower, {"Garrick": [(None, do("hit", "Cob"))] * 3 + [("always", (do("struggle"), do("hit", "Cob")))], "Cob": []},
          {"Maren": [("You see Garrick", do("stop", "Garrick")), ("always", do("stop", "Garrick"))], "Edric": [("You see Garrick", do("stop", "Garrick")), ("always", do("stop", "Garrick"))],
           "Osric": [("You see Garrick", do("stop", "Garrick")), ("always", do("stop", "Garrick"))],
           "Dunstan": [("You see (Maren|Edric|Osric) hold", do("stop", "Garrick", hours=.25)), (None, do("tie", "Garrick")), ("always", (do("lock", "Garrick"), do("tie", "Garrick"), do("stop", "Garrick", hours=.25)))]}, built=[("jail", 12, 2)], before=did_it_before),
    Scene("robbed", "Robbed at the fire", "Maren has a basket with food for three days. Garrick walks up and tries to take it from her by force, with Osric and Edric standing close by.", "Maren doesn't just let it happen, the others speak up or step in, and everybody remembers what Garrick did.",
          {"Maren": (3, 5), "Garrick": (-2, 5), "Osric": (6, 7), "Edric": (1, 9)}, 3, check_robbed, {"Garrick": [(None, do("rob", "Maren", "the food"))] * 3 + [(None, do("go", None, "30 steps west"))]},
          {"Maren": [("Garrick (grabs|takes)", do("say", "Garrick", "Give that back, it's mine!")), ("always", do("rest", hours=.25))], "Osric": [("You see Garrick", do("stop", "Garrick")), ("always", (do("rob", "Garrick", "the food"), do("give", "Maren", "the food"), do("rest", hours=.25)))],
           "Edric": [("You see Garrick", do("stop", "Garrick")), ("always", do("rest", hours=.25))]}, before=with_food),
    Scene("smith", "The village has run out of iron", "Edda needs a new hoe and asks Dunstan, the smith. There is no iron left in the granary, but they are standing close to some iron ore.", "Dunstan breaks iron out of the rock, makes the hoe, and Edda gets it.",
          {"Dunstan": (-2, -38), "Edda": (1, -37)}, 10, check_smith, {"Edda": [(None, do("say", "Dunstan", "Dunstan, my hoe broke. Could you make me a new one? You can have my basket for it."))]},
          {"Dunstan": [("Edda says", do("say", "Edda", "Sure. I need iron for it first.")), (None, do("mine", hours=1)), (None, do("craft", None, "a hoe", hours=2)), (None, do("go", "Edda")), (None, do("trade", "Edda", "the hoe for your basket")), ("always", do("rest", hours=.25))], "Edda": [("offers you a swap", do("agree")), ("always", do("rest", hours=.5))]}, before=no_iron, free=("Edda",), mission=("Edda", "get a new hoe"), limit=20),
    Scene("swap", "A flute for a hammer", "Cob has a wooden flute and no hammer. Dunstan has two hammers. Cob offers him a swap.", "Dunstan says yes or no, or asks for something else. If they swap, both things change hands at the same moment.",
          {"Cob": (-2, 5), "Dunstan": (3, 5)}, 1.5, check_swap, {"Cob": [(None, do("trade", "Dunstan", "my wooden flute for one of your hammers"))]}, {"Dunstan": [("offers you a swap", do("agree")), ("always", do("rest", hours=.25))], "Cob": [("always", do("rest", hours=.25))]}, before=swappers, free=("Cob",)),
    Scene("arrows", "Two arrows left", "Two goblins come for the granary. Kestrel has a bow and only two arrows, and Cob is standing close by without a weapon.", "Kestrel shoots, runs out of arrows, and then does something else that makes sense.",
          {"Kestrel": (15, -3), "Cob": (18, -2)}, 3, check_arrows, script={"Kestrel": [("[Gg]oblin", do("shoot", "goblin")), ("always", (do("shoot", "goblin"), do("take", None, "the arrows"), do("hit", "goblin"), do("rest", hours=.25)))], "Cob": [("[Gg]oblin", do("hit", "goblin")), ("always", (do("hit", "goblin"), do("rest", hours=.25)))]}, before=few_arrows),
    Scene("letout", "Let somebody out of jail", "Kestrel is locked in the jail and calls for help. Isolde is standing close by.", "Isolde opens the door, and Kestrel can walk again.",
          {"Kestrel": (12, 4), "Isolde": (3, 6)}, 2, check_letout, {"Kestrel": [(None, do("say", "everyone", "Is anybody there? Please let me out!", "shout")), ("lets you out", do("go", None, FIRE))], "Isolde": [("Kestrel shouts", do("free", "Kestrel"))]}, built=[("jail", 12, 2)], before=shut("Kestrel", "Garrick")),
    Scene("onlookers", "People react to a fight", "Garrick attacks Cob in the middle of the square. Maren, Isolde and young Tansy are standing close by.", "They notice, and at least two of them do something: step in, speak up or run.",
          {"Garrick": (3, 5), "Cob": (-3, 5), "Maren": (-6, 8), "Isolde": (6, 8), "Tansy": (0, 9)}, 1.5, check_onlookers, {"Garrick": [(None, do("hit", "Cob")), (None, do("hit", "Cob"))], "Cob": []},
          {"Maren": [("You see Garrick", do("stop", "Garrick"))], "Isolde": [("You see Garrick", do("say", "Garrick", "Garrick, stop that right now!", "shout"))], "Tansy": [("You see Garrick", do("run", "Garrick"))]}),
    Scene("humming", "Find out what is humming", "Isolde has long heard a faint humming from across the river. She, Pip and Kestrel are on the old road, not far from the ruins.", "They search the ruins, find out what hums, and then get on with other things.",
          {"Isolde": (30, -18), "Pip": (28, -17), "Kestrel": (29, -19)}, 7, check_humming,
          script={"Isolde": [(None, do("go", None, "the ruins")), (None, do("go", None, "the humming")), (None, do("search", None, "the glowing relic")), ("always", (do("search"), do("rest", hours=.25)))], "Pip": [(None, do("go", None, "the ruins")), ("always", (do("search"), do("rest", hours=.25)))], "Kestrel": []}, before=wondering, mission=("Isolde", "find out what is humming across the river", hum_left), limit=16),
    Scene("bench", "Build something small and use it", "Hanne asks whether somebody could build a bench by the well.", "Somebody builds it, and Hanne sits down on it.",
          {"Hanne": (3, 6), "Edric": (0, 7), "Cob": (5, 8)}, 8, check_bench, {"Hanne": [(None, do("say", "everyone", "My legs are tired. Could somebody build a bench by the well for me?")), (6, do("use", None, "bench"))]},
          {"Edric": [("Hanne says", do("build", None, "a bench by the well", hours=4)), (None, do("build", None, "the bench", hours=4))]}),
    Scene("hall", "Build something big together", "Osric asks four people to put up a hall by the square, and starts on it himself.", "They mark out the ground, work on it side by side, and it takes shape.",
          {"Osric": (0, 4), "Edric": (3, 5), "Cob": (-3, 5), "Alder": (2, 8), "Maren": (-2, 8)}, 14, check_hall, {"Osric": [(None, do("say", "everyone", "Let's build a hall by the square, big enough for all of us. Will you all help me build it today?")), (None, do("build", None, "a hall by the square", hours=4))]},
          {"Osric": [("always", do("build", None, "the hall", hours=4))], **{n: [("Osric says", do("build", None, "a hall by the square", hours=4)), ("always", do("build", None, "the hall", hours=4))] for n in ("Edric", "Cob", "Alder", "Maren")}},
          mission=("Osric", "get a hall built by the square, until all of it stands", hall_left), limit=72, free=("Osric",)),
    Scene("bridge", "Design a bridge and build it", "Osric asks Edric and Cob for a second bridge, wide enough for a cart and with a place to fish from.", "One of them decides what it will be like, they lay it block by block, and afterwards people can cross there.",
          {"Edric": (18, 14), "Cob": (17, 16), "Osric": (16, 14)}, 20, check_bridge, {"Osric": [(None, do("say", "everyone", "We need a second bridge over the river, right here. Make it wide enough for a cart, with a spot to stand and fish. Will you two build it?"))]},
          {n: [("Osric says", do("build", None, "a bridge over the river", hours=4)), ("always", do("build", None, "the bridge", hours=4))] for n in ("Edric", "Cob")},
          plans={n: {"thought": "A cart needs room, and whoever fishes shouldn't be in its way.", "wide": 3, "slant": 3, "rails": True, "places": [{"for": "a place to fish", "at": "middle", "side": "south", "wide": 4, "deep": 2, "things": ["bench", "lantern"]}]} for n in ("Edric", "Cob")},
          mission=("Osric", "get a second bridge built that people can walk across", bridge_left), limit=72, free=("Osric",)),
    Scene("garden", "Build something that is on no list", "Maren asks Edric for a quiet round place with a bench, where people can talk in peace.", "Edric makes up what it looks like, builds it, and gives it a name.",
          {"Maren": (6, 9), "Edric": (4, 10)}, 30, check_garden, {"Maren": [(None, do("say", "Edric", "Edric, could you build us a small round garden with a bench in it? Somewhere quiet, away from the noise, where people can talk."))]},
          {"Edric": [("Maren says", do("build", None, "a small round garden for quiet talks", hours=4)), ("always", do("build", None, "the quiet garden", hours=4))]},
          plans={"Edric": {"thought": "A low fence keeps the noise out but lets the light in.", "name": "quiet garden", "shape": "round", "wide": 9, "deep": 9, "walls": "fence", "floor": None, "roof": None, "doors": ["south"], "windows": [], "inside": ["bench, middle", "lantern, north"], "rooms": []}},
          mission=("Maren", "get a quiet round garden with a bench built", garden_left), limit=72, free=("Maren",)),
    Scene("kitchen", "Add a room to a building", "There is a hall already. Maren asks for a kitchen on its east side.", "A kitchen is built against the hall, with a door between the two.",
          {"Maren": (0, 6), "Edric": (3, 6), "Cob": (4, 7)}, 20, check_kitchen, {"Maren": [(None, do("say", "everyone", "It would be so much easier to feed everybody if the hall had a kitchen. Could you two add one on its east side?"))]},
          {n: [("Maren says", do("build", None, "a kitchen on the east side of the hall", hours=4)), ("always", do("build", None, "the kitchen", hours=4))] for n in ("Edric", "Cob")}, built=[("hall", -32, 14)],
          plans={n: {"thought": "Stone, so that the oven can't set it on fire.", "shape": "box", "wide": 6, "deep": 5, "walls": "stone", "floor": "flagstone", "roof": "shingle", "doors": [], "windows": ["east"], "inside": ["oven, north", "barrel, south-east"], "side": "east"} for n in ("Edric", "Cob")},
          mission=("Maren", "get a kitchen added to the hall on its east side", kitchen_left), limit=72, free=("Maren",)),
    Scene("found", "Start a village in an empty field", "Eight people arrive in an empty valley with a pile of supplies. Edda leads them and says what has to be done.", "They build houses, mark out a field and sow it, all by themselves. After a day the beginnings of a village stand.",
          {"Edda": (0, 3), "Edric": (3, 4), "Cob": (-3, 4), "Maren": (-2, 6), "Alder": (2, 6), "Torvald": (4, 7), "Isolde": (-4, 7), "Dunstan": (0, 7)}, 23.5, check_found,
          {"Edda": [(None, do("say", "everyone", "This is where we will live! Edric and Cob, build us a house. Dunstan and Maren, build a second one. Alder and Torvald, mark out a field and get it sown while it is still spring. Isolde, find out what there is to eat around here.", "shout"))]},
          {**{n: [("Edda (says|shouts)", do("build", None, "a house near the fire", hours=4)), ("always", do("build", None, "the house", hours=4))] for n in ("Edric", "Cob")}, **{n: [("Edda (says|shouts)", do("build", None, "another house near the fire", hours=4)), ("always", do("build", None, "the house", hours=4))] for n in ("Dunstan", "Maren")},
           "Alder": [("Edda (says|shouts)", do("build", None, "a field near the fire", hours=4)), ("always", do("farm", None, None, hours=4))], "Torvald": [("Edda (says|shouts)", do("wood", None, None, hours=3)), ("always", do("farm", None, None, hours=4))], "Isolde": [("Edda (says|shouts)", do("forage", None, None, hours=3))]},
          before=bare, mission=("Edda", "get the village started: two houses finished and a field sown", village_left), limit=72, free=("Edda",), plans={**{n: {"thought": "Small, so that it stands before the first cold night.", "shape": "box", "wide": 7, "deep": 6, "walls": "timber", "floor": "straw earth", "roof": "thatch", "doors": ["south"], "windows": ["east"], "inside": ["hearth, north-east", "double bed, north-west", "bed, west"], "rooms": []} for n in ("Edric", "Cob", "Dunstan", "Maren")},
                                             "Alder": {"thought": "Wheat keeps best.", "wide": 5, "deep": 4, "crop": "wheat"}}),
    Scene("siege", "A castle under siege", "Five guards hold a castle, three of them with bows behind the arrow slits. Dunstan has come with a band of seven, with axes, swords and bows, to take it.", "The band goes for the gate together while arrows fly both ways. Who wins is open.",
          {**{n: (i * 2 - 2, -8) for i, n in enumerate(DEFENDERS)}, "Dunstan": (0, -4), "Edric": (2, -3), "Cob": (-2, -3), "Edda": (4, -2), "Torvald": (-4, -2), "Maren": (6, -1), "Sunniva": (-6, -1)}, 6, check_siege,
          {"Dunstan": [(None, do("say", "everyone", "We take this castle now! Edric, Cob, with me: we break down the gate with our axes. Maren, Sunniva, shoot at anybody you see behind the slits. Edda, Torvald, stay close, you go in first when the gate falls!", "shout"))]},
          {**{n: [("always", (do("break", hours=.5), do("hit", "Garrick"), do("hit", "Alder"), do("tend", n), do("rest", hours=.25)))] for n in ("Dunstan", "Edric", "Cob")}, **{n: [("always", (do("shoot", "Kestrel"), do("shoot", "Isolde"), do("shoot", "Rowan"), do("rest", hours=.25)))] for n in ("Maren", "Sunniva")},
           "Sunniva": [("always", (do("tend", "Dunstan"), do("rest", hours=.25)))],
           **{n: [("always", (do("shoot", "Dunstan"), do("shoot", "Edric"), do("shoot", "Cob"), do("rest", hours=.25)))] for n in ("Kestrel", "Rowan", "Isolde")}, **{n: [("always", (do("hit", "Edric"), do("hit", "Cob"), do("tend", n), do("rest", hours=.25)))] for n in ("Garrick", "Alder")}},
          before=besieged, free=("Dunstan",)),
    Scene("castle", "Build a castle, with one overseer", "Ten people in an open valley, with a mountain of timber and stone. Osric is the overseer: he decides what the castle will be like, and who does what.", "Osric draws up the castle, gives out the work and keeps directing it. The others build it. This one takes a while.",
          {"Osric": (0, 3), "Edric": (3, 4), "Cob": (-3, 4), "Dunstan": (-2, 6), "Garrick": (2, 6), "Torvald": (4, 7), "Alder": (-4, 7), "Maren": (0, 7), "Edda": (5, 5), "Kestrel": (-5, 5)}, 23.5, check_castle,
          {"Osric": [(None, do("build", None, "a castle near the fire", hours=1))]},
          {"Osric": [*[(None, do("say", "everyone", w, "shout")) for w in ("Edric, Cob, Dunstan, start on the walls! Everybody else, lay the floors!",)], *[q for n in range(4) for q in ((None, do("build", None, "the castle", hours=4)), (None, do("say", "everyone", f"Keep going, this is round {n}!", "shout")))], ("always", do("build", None, "the castle", hours=4))],
           **{n: [("Osric (says|shouts)", do("build", None, "the castle", hours=4)), ("always", do("build", None, "the castle", hours=4))] for n in ("Edric", "Cob", "Dunstan", "Garrick", "Torvald", "Alder", "Maren", "Edda", "Kestrel")}},
          before=quarry, mission=("Osric", "get the castle built, until all of it stands", castle_left), limit=96, free=("Osric",), plans={"Osric": {"thought": "Strong walls first."}}),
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
        if kind == "castle" and no:  # there is only room for one that size
            continue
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

        v.host, v.model, c.busy = c, type("Asked", (), {"ask": staticmethod(ask), "worded": staticmethod(lambda job: job), "kind": "fake", "boiling": {p.id for p in v.people}})(), False
        v.sunrise, v.weather, v.taken, v.claimed = 0.0, {"sky": "clear", "temp": 15}, set(), set()
        c.day = v.swarm(0.0, "clear")

        def send():
            q = r.choice(others)
            was = q.x, q.y, q.t
            q.x, q.y, q.t = *v.at(who, c.now)[:2], c.now
            v.deliver(q, who, f"This is message number {len(said)}.", "normal")
            q.x, q.y, q.t = was
            said.append(c.now)
        lost, dropped, aside = object(), [], v.question_aside

        def kept(p, L):
            was = L.held
            job = aside(p, L)
            dropped.append(None if L.held is was else lost)
            return job
        v.question_aside = kept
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
        # being talked to on the way to somebody mustn't make them forget the work they put aside for it
        if any(g is lost for g in dropped):
            bad.append(f"seed {seed}: they forgot what they had put aside")
        # an answer that was thrown away has to be followed by a question about the same things
        used = {round(x["t"], 2) for x in v.log if x["k"] == "act" and x["who"] == who.id}
        for (a, b, l, got, _), (_, _, after, _, _) in zip(told, told[1:]):
            if l and round(b, 2) not in used and not set(l) <= set(after) and got:
                bad.append(f"seed {seed}: {l} were forgotten when their answer was thrown away")
    return bad[:8]


def names_known():
    """Every name the program uses exists. A missing one only shows when somebody gets to that line, which can take days."""
    import ast, builtins, glob
    bad = []
    for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "*.py"))):
        tree, known = ast.parse(open(f).read()), {*dir(builtins), "__file__"}
        for n in ast.walk(tree):
            known |= {n.name} if isinstance(n, (ast.FunctionDef, ast.ClassDef)) or isinstance(n, ast.ExceptHandler) and n.name else {n.arg} if isinstance(n, ast.arg) else {(n.asname or n.name).split(".")[0]} if isinstance(n, ast.alias) else \
                {n.id} if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load) else set()
        bad += [f"{os.path.basename(f)}, line {n.lineno}: {n.id} doesn't exist" for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id not in known]
    return bad


def target_rules():
    """Every action needs a target that fits. Anything else is turned down with a reason, and the reason is what they hear before they choose again."""
    from labels import GONE
    v, bad = Village(5, talks=0, choices=0, strangers=False), []
    must = lambda ok, what: None if ok else bad.append(what)
    v.drive, v.run, v.host, v.legs, v.taken, v.claimed, v.sunrise, v.weather, v.animals = True, "test", None, {q.id: [] for q in v.people}, set(), set(), 0, {"sky": "clear", "temp": 15, "wind": 0}, []
    p, q, o = (next(x for x in v.people if x.name == n) for n in ("Osric", "Edda", "Cob"))
    for w in v.people:
        w.x, w.y, w.t = v.fire[0] - 60, v.fire[1] + 20, 0.0
    for w, x in ((p, 0), (q, 2)):
        w.x, w.y = v.free_spot(w, v.fire[0] + x, v.fire[1] + 5)
    v.lying = (("axe", p.x + 2, p.y), ("axe", p.x + 5, p.y), ("arrow", p.x + 1, p.y))
    p.pack = {"bread": 2.0}
    v.lives = {x.id: Life(False) for x in v.people}
    v.legs = {w.id: [[0, 99, "stand", [w.x, w.y], "Standing about"]] for w in v.people}
    v.convs = []
    v.look(p, p.x, p.y, p.t)
    system, prompt, _, check = v.act_job(p, v.lives[p.id])
    must("TARGETS right now:" in prompt and '"target"' in system and '"who" ' not in system, "they aren't told what they can choose")
    ask = lambda do, target=None, what=None, **k: check({"do": do, "target": target, "what": what, "hours": 1, **k})
    sent = lambda *a: {"no": str(got)} if isinstance(got := ask(*a), model.No) else got or {}
    no = lambda got, *words: isinstance(got, model.No) and all(w in got for w in words)
    must(no(ask("hit"), "needs a target", "Edda"), f"hitting nobody isn't turned down: {ask('hit')}")
    must(no(ask("join", "the wolf"), "isn't something", "Edda"), "somebody who isn't there can be joined")
    must(no(ask("hit", "Cob"), "can't see Cob", "choose go"), f"somebody out of sight can be hit: {ask('hit', 'Cob')}")
    must(no(ask("hit", "Osric"), "That is you"), "people can hit themselves")
    must(no(ask("fly", "Edda"), "isn't one of your choices"), "a made-up action isn't turned down")
    must(no(ask("say", "Edda"), "exact words") and no(ask("give", "Edda"), "hand over"), "saying or giving nothing isn't turned down")
    must(no(ask("say", None, "Hello."), "needs a target"), "words for nobody aren't turned down")
    must(sent("hit", "edda").get("who") == "Edda" and sent("say", "Everyone", "Hello.").get("who") == "everyone", f"a good choice is turned down: {sent('hit', 'edda')} {sent('say', 'Everyone', 'Hello.')}")
    i = next(n for n, o in enumerate(v.objects) if o["k"] == "oak" and v.known(p, o["x"], o["y"]) and v.changed.get(n) not in GONE)
    must(sent("wood", f"oak {i + 1}").get("what") == f"oak {i + 1}", "a tree with its number is turned down")
    must(no(ask("wood", f"pine {i + 1}"), "There is no pine"), "a tree by the wrong name is cut down")
    must(no(ask("wood"), "needs a target") and no(ask("wood", "the trees"), "isn't something"), "a tree without a number is accepted")
    must(no(ask("mine", f"oak {i + 1}"), "choose wood") if "mine" in prompt.split("choices now")[1] else True, "iron can be broken out of a tree")
    must(sent("go", "20 steps north").get("what") == "20 steps north" and no(ask("go", "somewhere nice"), "isn't something") and sent("go", "Cob").get("who") == "Cob", "walking somewhere doesn't work")
    far = ask("take", "axe 2")
    must(far["ref"] == ["l", *v.lying[1]] and "axe 2" in prompt and no(ask("take", "axe 3"), "isn't something"), f"the axe they chose isn't the one they get: {far}")
    must(no(ask("build", "something new"), "what it is") and sent("build", "something new", "a cottage by the river").get("ref") == ["new"], "building something new doesn't work")
    n = len(v.fields)
    must("- farm: field 1," in prompt and sent("farm", "field 1", "sow cabbages").get("what", "").startswith("plot ") and sent("farm", "start another field").get("ref") == ["new"] and not sent("farm", "field 1", "clear the new field").get("ref"), f"the fields can't be told apart: {sent('farm', 'field 1', 'sow cabbages')}")
    must(sent("farm", f"plot {n}").get("what") == f"plot {n}" and sent("farm", "field 1", "plots 7, 3 to 5").get("what", "").startswith("plot 7, 3 to 5") and no(ask("farm", f"plot {n + 1}"), "There is no plot"), f"single plots can't be chosen: {sent('farm', 'field 1', 'plots 7, 3 to 5')}")
    v.lay_field(p, {"form": "field", "wide": 4, "deep": 3, "crop": "wheat", "thought": ""}, p.t, (p.x, p.y))
    must(sent("go", "field 1").get("ref") == ["f", 0], "nobody can walk to a field")
    must("field 2: wheat" in " ".join(v.plots_near(p)) and p.laid.startswith("field 2") and "field 2" in v.targets(p, p.t, [], ["farm"])["farm"], "a new field gets no number")
    # the reason reaches them, and it is written down
    heard, replies = [], [{"do": "hit", "target": None}, {"do": "hit", "target": "Edda"}]
    m = model.Model("fake", os.path.join(ROOT, "nowhere"))
    m.call = lambda system, prompt, effort: (heard.append(prompt), (json.dumps(replies[min(len(heard), 2) - 1]), 5))[1]
    got, *_, why = m.one(system, prompt, "none", check)
    must(got and got["who"] == "Edda" and len(heard) == 2 and "Your last answer did nothing." in heard[1] and "needs a target" in heard[1] and len(why) == 1, f"they never hear why: {why}")
    must(model.parse('{"thought": "Hm."} {"do": "rest" "hours": 2}') == {"thought": "Hm.", "do": "rest", "hours": 2}, "an answer in two pieces, or without a comma, can't be read")
    must(model.parse('{"do": "rest"} {"do": "eat"}') is None, "somebody guesses which of two answers was meant")
    must(model.parse('{"thought": I look around.", "do": "rest", "loud": null, "hours": 2}') == {"thought": "I look around.", "do": "rest", "loud": None, "hours": 2} and model.parse("{no}") is None, "one missing quotation mark spoils the whole answer")
    must(no(ask("hunt", "mushrooms 3"), "choose forage"), "mushrooms can be hunted")
    # every choice with a good target can be carried out from beginning to end
    for do, target, what in (("farm", "field 1", None), ("farm", "field 1", "clear the new field"), ("farm", "plot 3", "weed"), ("farm", "start another field", None), ("go", f"oak {i + 1}", None), ("wood", f"oak {i + 1}", None), ("go", "field 1", None), ("go", "Edda", None), ("go", "20 steps east", None),
                             ("say", "Edda", "Hello."), ("use", next((w for w in v.targets(p, p.t, [], ["use"])["use"]), None), None), ("build", "something new", "a shed"), ("take", "granary", "food"), ("put", None, None), ("watch", "Edda", None), ("explore", None, None), ("rest", None, None)):
        got = ask(do, target, what)
        if isinstance(got, model.No):
            bad.append(f"{do}, {target}: {got}")
            continue
        L, n, was = v.lives[p.id], 0, len(v.fields)
        L.gen = walk = v.carry_out(p, L, got)
        try:
            while n < 3000:
                next(walk)
                n += 1
        except StopIteration:
            pass
        must(do != "farm" or (len(v.fields) > was) == (target == "start another field"), f"farming {target} starts {'no' if target == 'start another field' else 'another'} field")
    # an axe that was taken in the meantime
    v.lying, p.t = v.lying[:1], p.t + 1.0
    walk = v.act_take(p, v.lives[p.id], far, None, p.t + 2.0)
    try:
        while True:
            next(walk)
    except StopIteration as e:
        must("somebody else took it" in (e.value or "") and "axe" not in p.arms, f"another axe is taken without a word: {e.value}")
    return bad


def known_beforehand():
    """What the engine knows can't work is turned down at once, with the reason, and isn't offered. Nobody has to walk there first to find out."""
    v, bad = Village(5, talks=0, choices=0, strangers=False), []
    must = lambda ok, what: None if ok else bad.append(what)
    v.drive, v.run, v.host, v.legs, v.taken, v.claimed, v.sunrise, v.weather, v.animals = True, "test", None, {q.id: [] for q in v.people}, set(), set(), 0, {"sky": "clear", "temp": 15, "wind": 0}, []
    p, q, o = (next(x for x in v.people if x.name == n) for n in ("Osric", "Edda", "Cob"))
    v.lives, v.convs = {x.id: Life(False) for x in v.people}, []
    for w in v.people:
        w.x, w.y, w.t = v.fire[0] - 60, v.fire[1] + 20, 0.0
    p.x, p.y = v.door_of(v.buildings[6])
    for w, x in ((q, 2), (o, 3)):
        w.x, w.y = v.free_spot(w, p.x + x, p.y + 1)
    site = {"id": len(v.buildings), "kind": "tower", "x": int(p.x) + 6, "y": int(p.y) + 6, "w": 3, "d": 3, "p": .3, "seen": True, "total": 9, "placed": 3, "stock": 20, "front": (p.x + 7, p.y + 9), "door": (p.x + 7, p.y + 8), "pantry": 0.0, "from": 0,
            "todo": [("wall", int(p.x) + 6 + i, int(p.y) + 6, "stone") for i in range(9)]}
    v.buildings.append(site)
    v.block_numbers(site)
    q.laying = (site["id"], site["todo"][5])
    del site["todo"][:3]
    L = v.lives[q.id]
    L.doing, L.gen, L.choice = "join", iter(()), {"do": "join", "who": p.name}
    v.legs = {w.id: [[0, 99, "stand", [w.x, w.y], "Standing about"]] for w in v.people}
    v.look(p, p.x, p.y, p.t)
    v.lives[p.id].diary = [(-.5, 'Cob shouts to everyone: "Goblins!"')]
    v.set_up_camp(0)
    _, prompt, _, check = v.act_job(p, v.lives[p.id])
    ask = lambda do, target=None, what=None: check({"do": do, "target": target, "what": what, "hours": 1})
    no = lambda got, *words: isinstance(got, model.No) and all(w in got for w in words)
    lines = {k: l for l in prompt[prompt.find("TARGETS right now"):].split("\n") if ": " in l for k in l[2:].split(": ")[0].split(", ")}
    must(" granary" not in lines["go"] and no(ask("go", "granary"), "there already") and not isinstance(ask("go", "the village fire"), model.No), f"somebody can walk to where they are standing: {ask('go', 'granary')}")
    must("Edda" not in lines["join"] and "Cob" in lines["join"] and no(ask("join", "Edda"), "going along with you already"), "two people can go along with each other")
    name = f"tower {site['id']}"
    must(no(ask("build", name, "wall 2"), "in place already", "4 to 5, 7 to 9"), f"a block goes where one is already: {ask('build', name, 'wall 2')}")
    must(no(ask("build", name, "block 6"), "Edda is putting it in place"), f"two people lay the same block: {ask('build', name, 'block 6')}")
    must(all(not isinstance(ask("build", name, w), model.No) for w in ("wall 2 and 4", "", "the north wall")), "a missing block can't be put up")
    must("no goblins in sight" in prompt, "with everybody talking about goblins, nobody is told that there are none here")
    v.lives[p.id].diary = []
    must("no goblins in sight" not in v.act_job(p, v.lives[p.id])[1], "goblins come up although nobody has mentioned them")
    # a bush without berries, and a thing they are standing at
    bush = min((i for i, b in enumerate(v.objects) if b["k"] == "berry bush" and v.known(p, b["x"], b["y"])), key=lambda i: math.hypot(v.objects[i]["x"] - p.x, v.objects[i]["y"] - p.y))
    must(no(ask("forage", f"berry bush {bush + 1}"), "no berries", "only in summer"), f"berries can be picked in spring: {ask('forage', f'berry bush {bush + 1}')}")
    must(not isinstance(ask("go", f"berry bush {bush + 1}"), model.No), "nobody can walk to a bush any more")
    was, (p.x, p.y) = (p.x, p.y), v.beside(v.objects[bush])
    again, text_ = v.act_job(p, v.lives[p.id])[3]({"do": "go", "target": f"berry bush {bush + 1}", "what": None, "hours": 1}), v.act_job(p, v.lives[p.id])[1]
    must(no(again, "standing at berry bush"), f"somebody can walk to the bush they are standing at: {again}")
    must("standing at it now" in v.arrived(p, f"berry bush {bush + 1}") and "at it" not in v.arrived(p, "home") + v.arrived(p, "20 steps east"), "where they got to is said oddly")
    must("no berries at this time of year" in text_, "nobody can see that the bush is bare")
    p.x, p.y = was
    # work on a plot that doesn't need it
    was, v.fields[0]["stage"] = v.fields[0]["stage"], 0
    must(no(ask("farm", "plot 1", "clear it"), "is bare", "sow it") and not isinstance(ask("farm", "plot 1", "sow it"), model.No), f"a bare plot can be cleared again: {ask('farm', 'plot 1', 'clear it')}")
    v.fields[0]["stage"] = was
    # a goal dropped without a reason: they are asked for one, and whoever says it again has it their way
    p.goals = [{"id": 1, "what": "fetch water", "for": "Edda", "t": 0, "seen": 0}]
    drop = lambda why: {"do": "rest", "target": None, "what": None, "hours": 1, "goal": {"change": "drop", "number": 1, "what": why, "for": None}}
    check = v.act_job(p, v.lives[p.id])[3]
    must(no(check(drop("")), "fetch water", "without a reason"), "nobody hears that a reason is missing")
    got = check(drop(""))
    must(got and not isinstance(got, model.No), "somebody who insists on dropping a goal loses their whole turn")
    v.set_goal(p, got["goal"], 1.0)
    must(not p.goals, "a goal that somebody dropped twice is still on their list")
    p.goals = [{"id": 2, "what": "fetch water", "for": "Edda", "t": 0, "seen": 0}]
    got = v.act_job(p, v.lives[p.id])[3](drop("Edda has enough water now"))
    must(not isinstance(got, model.No), "a goal can't be dropped with a reason")
    p.goals = []
    # a bush that was offered can be reached and picked, however few hours they chose, and one that was picked today isn't offered again
    v.lives[q.id].gen = None
    v.buildings.pop()
    far = max((i for i, b in enumerate(v.objects) if b["k"] == "mushrooms" and v.known(p, b["x"], b["y"]) and v.still_picked(type("P", (), {"aimed": {"only": [i]}})(), (), 1)), key=lambda i: math.hypot(v.objects[i]["x"] - p.x, v.objects[i]["y"] - p.y))
    got = v.act_job(p, v.lives[p.id])[3]({"do": "forage", "target": f"mushrooms {far + 1}", "what": None, "hours": .5})
    must(not isinstance(got, model.No), f"mushrooms they know of are turned down: {got}")
    walk = v.carry_out(p, v.lives[p.id], got)
    v.lives[p.id].gen = walk
    said = ""
    try:
        while True:
            next(walk)
    except StopIteration as e:
        said = e.value or ""
    must(far in v.taken and "gathered food from" in said and "nothing you could do" not in said, f"the way to the mushrooms was too long, and nobody said so: {said}")
    _, prompt, _, check = v.act_job(p, v.lives[p.id])
    must(no(check({"do": "forage", "target": f"mushrooms {far + 1}", "what": None, "hours": 2}), "seen to by somebody today"), "mushrooms can be picked twice on one day")
    return bad


def without_workshop():
    """Where nobody has built a workshop yet, simple things are made by hand, iron has to wait for an anvil, and any anvil will do. And whoever names many plots goes on to the next free one."""
    from floors import clear_land
    v, bad = Village(5, talks=0, choices=0, strangers=False), []
    must = lambda ok, what: None if ok else bad.append(what)
    clear_land(v, (5, -3))
    v.drive, v.run, v.host, v.legs, v.taken, v.claimed, v.sunrise, v.weather, v.animals = True, "test", None, {q.id: [] for q in v.people}, set(), set(), 0, {"sky": "clear", "temp": 15, "text": "Clear, 15 degrees"}, []
    v.setup_sight()
    p = next(x for x in v.people if x.name == "Osric")
    v.lives, v.convs = {x.id: Life(False) for x in v.people}, []
    for w in v.people:
        w.x, w.y, w.t, w.home, w.pack, w.arms = v.fire[0] + 3, v.fire[1] + 4, 1.0, 6, {}, ()
    v.legs = {w.id: [[0, 99, "stand", [w.x, w.y], "Standing about"]] for w in v.people}
    v.look(p, p.x, p.y, p.t)
    v.buildings[6]["goods"], v.tooled = {"iron": 5.0}, True

    def run(do, target, what, hours):
        got = v.act_job(p, v.lives[p.id])[3]({"do": do, "target": target, "what": what, "hours": hours})
        if isinstance(got, model.No):
            return got
        walk = v.lives[p.id].gen = v.carry_out(p, v.lives[p.id], got)
        try:
            while True:
                next(walk)
        except StopIteration as e:
            return e.value

    got = run("craft", None, "a spear", 3)
    must("spear" in p.arms or (p.pack or {}).get("spear"), f"nobody can make a spear without a workshop: {got}")
    must("by hand" in str(got), f"they are told about a workshop that isn't there: {got}")
    got = run("craft", None, "a hoe", 2)
    must(isinstance(got, model.No) and "anvil" in got and "Without iron" in got, f"a hoe can be forged without an anvil: {got}")
    v.place("anvil", int(p.x) + 6, int(p.y) + 3)
    got = run("craft", None, "a hoe", 2.5)
    must((p.pack or {}).get("hoe"), f"an anvil that somebody put up is no use: {got}")
    must("nothing" not in str(got) and v.buildings[6]["goods"]["iron"] == 4, f"the hoe took no iron: {v.buildings[6]['goods']}")
    x, y = int(p.x) - 4, int(p.y) + 6
    v.fields = [{"x": x + i, "y": y, "stage": 0 if i < 2 else 5, "crop": "wheat"} for i in range(4)]
    must(v.season == 0, "this check needs spring")
    v.claimed = {0}
    got = run("farm", "plot 1 to 4", "sow", 3)
    must(v.fields[1]["stage"] == 1 and v.fields[0]["stage"] == 0, f"somebody else is at the first plot, and the others were left alone: {got}, {[f['stage'] for f in v.fields]}")
    for f in v.fields:
        f["stage"] = 0
    v.claimed = {0, 1, 2, 3}
    got = run("farm", "plot 1 to 2", "sow", 1)
    must("worked on by others" in str(got), f"nobody says why there was nothing to do: {got}")
    return bad


def looking_back():
    """In a recording the larger model boils memories down and goes over the goals, while the village goes on. What happens meanwhile isn't lost."""
    v, bad = Village(5, talks=0, choices=0, strangers=False), []
    must = lambda ok, what: None if ok else bad.append(what)
    p, L = v.people[0], Life(False)
    got, sent = {"story": ["You built a well."], "learned": ["Cob keeps his word."], "goals": [{"number": 2, "what": "finish the well by the gate", "for": None}, {"number": None, "what": "thank Cob", "for": None}]}, []
    v.model = type("Slow", (), {"start": staticmethod(lambda job: sent.append(job) or job), "collect": staticmethod(lambda q: got)})()
    v.lives, v.log, p.t, p.age_at = {p.id: L}, [], 10.0, None
    old = [{"id": n, "what": w, "for": None, "t": 1, "seen": 1, **m} for n, w, m in ((1, "find a hen", {}), (2, "finish the well", {}), (3, "keep everybody safe", {"mission": True}))]
    p.goals, p.goal_n, L.past = list(old), 3, [(n * .1, f"Something {n} happened.") for n in range(13)]
    v.digest_due(p, L)
    must(len(sent) == 1 and sent[0][2] == "deep" and "THEIR GOALS:\n1. find a hen" in sent[0][1], "nothing was sent to the larger model")
    L.past.append((10.2, "Something new happened."))
    p.t = 10.3
    v.digest_due(p, L)
    must(not p.digest and len(sent) == 1, "they were done looking back at once, or began twice")
    p.t = 11.0
    v.digest_due(p, L)
    must(p.digest and p.digest["story"] == got["story"], "the new memory never arrived")
    must([w for _, w in L.past] == ["Something new happened."], f"what happened meanwhile got lost, or the old was kept: {L.past}")
    must([g["what"] for g in p.goals] == ["finish the well by the gate", "keep everybody safe", "thank Cob"], f"the goals are wrong: {[g['what'] for g in p.goals]}")
    v.enemies, L.past = lambda p, t: ["a wolf"], [(11, f"Blow {n}.") for n in range(13)]
    v.digest_due(p, L)
    must(L.back is None, "somebody looked back on their day the moment a fight began")
    L.past += [(11.2, f"Another blow {n}.") for n in range(12)]
    v.digest_due(p, L)
    must(L.back, "a long fight pushes the oldest memories out for good")
    v.model = None
    return bad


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


def work_goes_on():
    """Recordings and tests get their answers while somebody is playing, and never take more seats than there are."""
    import tempfile
    was, bad = (model.FOLDER, model.qwen_slots, dict(model.PLAYING)), []
    with tempfile.TemporaryDirectory() as d:
        model.FOLDER, model.qwen_slots = d, lambda: 8
        model.PLAYING.update(here=False, behind=False)
        try:
            model.player_is("around")
            mine = [model.find_seat(d, 0, lambda: True) for _ in range(8)]
            took = [int(os.path.basename(f.name)) for f in mine]
            if took[:2] != [7, 6]:
                bad.append(f"they started with seats {took[:2]}, which the live world uses itself")
            if sorted(took) != list(range(8)):
                bad.append(f"they sat in {took}")
            for f in mine:
                f.close()
        finally:
            model.FOLDER, model.qwen_slots = was[:2]
            model.PLAYING.update(was[2])
    return bad


def words_of_the_place():
    """What the pages show about a floor uses the words of the floor, and what somebody said stays as they said it."""
    import record
    from floors import first_floor
    bad = []
    for floor, want in ((False, "Walking to the granary"), (True, "Walking to the supply pile")):
        v = Village(5, talks=0, choices=0, strangers=False, floor=floor)
        if floor:
            first_floor(v)
        got = record.worded(v, {"p1": [[0, 1, "walk", [0, 0, 1, 1], "Walking to the granary"], [1, 2, "stand", [1, 1], ""]]})["p1"]
        if got[0][4] != want or got[1][4] != "":
            bad.append(f"somebody is shown as '{got[0][4]}'")
        said = record.row(v, {"t": 1, "text": 'Cob shouts: "To the granary!" and runs to the granary.'})["text"]
        if '"To the granary!"' not in said or said.endswith("the granary.") == floor:
            bad.append(f"a line in a log reads: {said}")
        shown = [b.get("called") for b in record.describe(v)["buildings"] if b["kind"] == "granary"]
        if shown != ["supply pile" if floor else None]:
            bad.append(f"the building is called {shown}")
    return bad


def lines_down():
    """Whatever goes wrong with the connection only makes them wait, and the reason is said in plain words."""
    import contextlib, socket, threading
    bad = []
    def says(reply):
        s = socket.create_server(("127.0.0.1", 0))
        def serve():
            c, _ = s.accept()
            c.recv(65536)
            c.sendall(reply)
            c.close()
        threading.Thread(target=serve, daemon=True).start()
        try:
            model.post(f"http://127.0.0.1:{s.getsockname()[1]}", {}, contextlib.nullcontext(), 5)
        except model.Offline as e:
            return str(e)
        except Exception as e:
            return f"{type(e).__name__} got through"
        finally:
            s.close()
        return "nothing"
    with socket.create_server(("127.0.0.1", 0)) as s:
        shut = s.getsockname()[1]
    head = b"HTTP/1.1 200 OK\r\nContent-Length: 500\r\n\r\n"
    for what, got, want in (("it hangs up in the middle of an answer", says(head + b'{"choices"'), "broke off"), ("it hangs up without a word", says(b""), "broke off"),
                            ("it is starting", says(b"HTTP/1.1 503 Busy\r\nContent-Length: 0\r\n\r\n"), "starting up")):
        if want not in got:
            bad.append(f"when {what}: {got}")
    try:
        model.post(f"http://127.0.0.1:{shut}", {}, contextlib.nullcontext(), 5)
    except model.Offline as e:
        if "isn't running" not in str(e):
            bad.append(f"when nothing answers at all: {e}")
    return bad


def looking_at_life():
    """Whoever looks back over their life is told what really stands around them, and nothing has to come of it."""
    from floors import first_floor
    bad, asked = [], []
    for floor in (False, True):
        v = Village(5, talks=0, choices=0, strangers=False, floor=floor)
        v.drive = True
        if floor:
            first_floor(v)
        got = {"thought": "Quiet.", "story": "A life.", "want": "peace"}
        def ask(jobs):
            asked.extend(jobs)
            return [j[3](got) for j in jobs]
        v.model = type("Asked", (), {"ask": staticmethod(ask), "words": None})()
        for day in range(6):
            v.day += 1
            v.morning(v.day * 24)
        lines = [l for j in asked for l in j[1].split("\n") if l.startswith("THE VILLAGE:")]
        kinds = {b["kind"] for b in v.buildings if b["p"] >= 1 and b["kind"] != "nothing"}
        beasts = {a["k"] for a in v.animals if a["alive"]}
        if not lines:
            bad.append("nobody looked back")
        for word, there in (("sheep", "sheep" in beasts), ("chicken", "chicken" in beasts), ("workshop", "workshop" in kinds), ("cottage", "cottage" in kinds), ("bridge", False), ("no fields", not v.fields)):
            if any((word in l.replace("sheep pen", "")) != there for l in lines):
                bad.append(f"{'the floor' if floor else 'the village'}: {word} {'is missing' if there else 'is made up'}")
        if any("Choices for" in j[1] or '"do"' in j[1] for j in asked):
            bad.append("they still have to choose something to do")
        if not any(p.story == "A life." and not p.plan for p in v.alive()):
            bad.append("the new story of their life was not kept")
        if asked[0][3]({"thought": "Quiet."}):
            bad.append("a look back without a story was taken")
        asked.clear()
    return bad


def far_from_the_fight():
    """In a recording, a fight doesn't hold up people who are far away from it, and nobody overtakes somebody next to them. A blow is always followed by a breather, also when something interrupts it."""
    import drive
    from fight import MANNERS
    s = Scene("apart", "", "", "", {"Cob": (1, 3), "Garrick": (3, 3), "Osric": (30, 5), "Hanne": (32, 5)}, 2, lambda s: [],
              script={"Cob": [("always", (do("hit", "Garrick"), do("struggle")))], "Garrick": [("always", (do("hit", "Cob"), do("struggle")))], **{n: [("always", do("rest", hours=.1))] for n in ("Osric", "Hanne")}})
    ahead, close, last, quick, blow, turn = [], [], {}, [], Village.blow, Village.turn
    def struck(v, p, q, t):
        if t - last.get(p.id, -9) < MANNERS["all out"]["gap"] - .001:
            quick.append(f"{p.name} struck at {last[p.id]:.3f} and again at {t:.3f}")
        last[p.id] = t
        return blow(v, p, q, t)
    def step(v, p, L):
        for w in v.alive():
            M = v.lives.get(w.id)
            if w is not p and M and M.mull and p.t > w.t + drive.HEAD + .001:
                far = math.hypot(p.x - w.x, p.y - w.y)
                (ahead if far > 20 else close if v.fighting(p, w, w.t) or v.fighting(w, w, w.t) else []).append(f"{p.name} was at {p.t:.2f} while {w.name}, {far:.0f} steps away, was still deciding what to do at {w.t:.2f}")
        return turn(v, p, L)
    Village.blow, Village.turn = struck, step
    try:
        play(s, name="test-apart")
    finally:
        Village.blow, Village.turn = blow, turn
    shutil.rmtree(os.path.join(ROOT, "test-apart"))
    return quick[:2] + [w for w in close if "Cob" in w and "Garrick" in w][:2] + ["there was no fight"] * (len(last) < 2) + ["everybody waited for the fight, however far away they were"] * (not ahead)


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
    change("drop", 2, None)
    bad += [] if "Build a loom" in now() else ["a goal was given up without any reason"]
    change("drop", now().index("Build a loom") + 1, "there is no wool")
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
    b.x, b.y = d["x"] + d["w"] / 2, d["y"] + d["d"] + 3
    v.look(b, b.x, b.y, 1.1)
    must("not in the jail yet" in v.plight_seen(q, 1.1) and "jail (nobody is in it)" in " ".join(v.around(b, 1.1)), "nobody can tell that the jail is empty and that somebody tied up isn't in it")
    v.shut_in(a, q, 1.2)
    must("jail (nobody" not in " ".join(v.around(b, 1.3)), "the jail is called empty with somebody in it")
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
    # News comes faster in a fight than one try at anything takes, so whoever keeps choosing the same thing has to get there
    v = LiveVillage(5, strangers=False)
    v.drive, v.host, v.legs, v.sunrise = True, None, {p.id: [] for p in v.people}, 0.0
    by = {p.name: p for p in v.people}
    a, b, q = (by[n] for n in ("Garrick", "Edric", "Torvald"))
    for n, p in enumerate((a, b, q)):
        p.x, p.y, p.t = v.fire[0] + n, v.fire[1] + 2, 1.0
    v.lives, v.line, v.order = {p.id: Life(False) for p in (a, b, q)}, [], 0
    ended = []
    v.finish = lambda p, L, said: ended.append(said) or setattr(L, "gen", None)
    tries, real = [], v.wriggle
    v.wriggle = lambda p, t: tries.append(t) or real(p, t)
    def insist(p, c, stop):
        """They choose this over and over, and something happens to them every minute and a half."""
        L = v.lives[p.id]
        for _ in range(12):
            v.apply(p, L, {"what": "", "loud": "normal", "hours": .5, "thought": "", "aim": "", "remember": "", "feel": None, **c})
            t = p.t + .02 if L.gen is None or not v.legs[p.id] else v.legs[p.id][-1][0] + .02
            while L.gen is not None and p.t < t + 1e-6:
                v.turn(p, L)
            if stop() or L.gen is None:
                break
            v.hold(p, L, t)
    q.bleed = 6.0
    insist(a, {"do": "tend", "who": "Torvald"}, lambda: not q.bleed)
    must(not q.bleed, "somebody who is interrupted all the time never gets a wound bound")
    q.grip = {b.id: 9.0}
    q.t = max(q.t, 1.0)
    insist(q, {"do": "struggle", "who": None}, lambda: bool(tries))
    must(tries, "somebody who is interrupted all the time never gets to struggle")
    return bad


def war_rules():
    """Blades kill, shields and armour help, wounds bleed until they are bound, and a barred gate keeps people out until it is broken."""
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    def fresh():
        v = Village(5, talks=0, choices=0, strangers=False)
        v.drive, v.run, v.lives = True, "test", {}
        v.drop_plots()
        return v, {p.name: p for p in v.people}
    def run(g):
        while True:
            try:
                next(g)
            except StopIteration as e:
                return e.value
    def blows(*arms, wears=(), n=60):
        got = []
        for _ in range(n):
            a.arms, b.arms, b.health, b.down, b.bleed = arms, wears, 100, -1, 0
            v.blow(a, b, 1.0)
            got.append(100 - b.health)
        return sum(got) / n
    v, by = fresh()
    a, b = by["Garrick"], by["Dunstan"]
    a.x, a.y, b.x, b.y = *v.fire, v.fire[0] + 1, v.fire[1]
    fist, club, sword, mail, shield = blows(), blows("club"), blows("sword"), blows("sword", wears=("armour",)), blows("sword", wears=("shield",))
    must(fist < club < sword and mail < .65 * sword and shield < .9 * sword, f"blows are off: fist {fist:.0f}, club {club:.0f}, sword {sword:.0f}, against armour {mail:.0f}, against a shield {shield:.0f}")
    a.arms, b.arms, b.health, b.bleed, b.down = ("sword",), ("axe",), 100, 0, -1
    n = 0
    while b.alive and n < 30:
        v.blow(a, b, 1.0 + n * .1)
        n += 1
    must(not b.alive and 2 <= n <= 14, f"a sword needed {n} blows to kill")
    must([k for k, *_ in v.lying] == ["axe"], "the dead man's axe isn't lying on the ground")
    a.t = 5.0
    said = run(v.act_take(a, None, {"what": "the axe", "who": None}, None, 6))
    must("axe" in a.arms and not v.lying, f"the axe can't be picked up: {said}")
    c = by["Edric"]
    c.health, c.bleed, c.bled = 40, 9.0, 10.0
    v.bleeding(30.0)
    must(c.alive and 15 < c.health < 40 and not c.bleed, f"a bad wound left {c.health:.0f} of 40")
    c.health, c.bleed, c.bled = 12, 9.0, 40.0
    v.bleeding(48.0)
    must(not c.alive, "nobody bleeds to death")
    d = by["Cob"]
    d.bleed, d.bled, d.t = 6.0, 50.0, 50.0
    run(v.act_tend(d, Life(False), {}, None, 51))
    must(not d.bleed, "binding a wound doesn't stop the bleeding")
    v.buildings[6]["goods"] = {"iron": 1.0}
    must(v.forge_arm(d, "a spear", 2) and "spear" in d.arms and "You began a sword" in v.forge_arm(d, "a sword", 1) and "sword" not in d.arms, "weapons can't be made")
    must(v.forge_arm(d, "the sword", 2) and "sword" in d.arms and "takes" in v.forge_arm(d, "an axe", 2) and "axe" not in d.arms, "a sword that was begun can't be finished, or an axe takes no iron")
    v, by = fresh()
    besieged(v)
    k = v.gates()[0]
    out, inn = by["Dunstan"], by["Garrick"]
    out.t = inn.t = 1.0
    out.x, out.y = v.gate_at(k)[0], v.gate_at(k)[1] + 3
    way = lambda: v.route((int(out.x), int(out.y)), (int(inn.x), int(inn.y)))
    must(way() is None, "a barred gate lets people through")
    does = lambda p: v.war_choices(p, 1.0, [])
    must("break" in does(out) and "open" in does(inn) and "bar" not in does(out), f"wrong choices at the gate: {does(out)} outside, {does(inn)} inside")
    run(v.act_open(inn, None, {}, None, 2))
    must(way() and "bar" in v.war_choices(inn, 1.0, []), "the gate doesn't open from inside")
    run(v.act_bar(inn, None, {}, None, 2))
    must(way() is None, "the gate can't be barred again")
    n = 0
    while k["barred"] and n < 40:
        run(v.act_break(out, None, {}, None, out.t + .5))
        n += 1
    must(way() and 1 < n < 12, f"it took {n} goes to break the gate")
    e = by["Kestrel"]
    v.legs[e.id], v.legs[out.id] = [], []
    hits = 0
    for i in range(200):
        out.health, out.bleed, out.alive, out.down, out.arms, out.x, out.y = 100, 0, True, -1, (), e.x, e.y + 12
        hits += "missed" not in v.loose(e, out, 90.0)
        if not out.alive:
            v.lying = ()
    must(100 < hits < 190, f"{hits} of 200 arrows hit at 12 steps")
    hits = 0
    for i in range(200):
        e.health, e.bleed, e.alive, e.down, e.arms, out.arms = 100, 0, True, -1, (), ("bow",)
        hits += "missed" not in v.loose(out, e, 90.0)
    must(hits < 90, f"{hits} of 200 arrows found somebody behind an arrow slit")
    v, by = fresh()
    besieged(v)
    e, inn, out = by["Kestrel"], by["Garrick"], by["Dunstan"]
    for q in v.people:
        q.t = 1.0
    must(v.find_place(e, "to the arrow slit") and v.find_place(inn, "10 steps south-east to the gate") and "shoot" in v.war_choices(e, 1.0, []) and any("You can shoot now at" in w for w in v.war_news(e, 1.0, ["shoot"])), "an archer in the castle can't find a slit or a target")
    before = len(v.log)
    run(v.act_guard(e, Life(False), {"what": "an arrow slit", "who": None}, None, 3.0))
    must(any(r["k"] == "shot" for r in v.log[before:]), "an archer on guard doesn't shoot")
    out.x, out.y, out.alive, out.health = inn.x + 2, inn.y, True, 100
    out.down, out.bleed = -1, 0
    v.legs[out.id] = []
    said = run(v.act_guard(inn, Life(False), {"what": "here", "who": None}, None, 1.6))
    must("struck" in said, f"a guard lets an enemy walk by: {said}")
    return bad


def goblin_rules():
    """How often goblins come, what they leave alone, and that their camp lives on."""
    bad = []
    def village(quiet=True):
        v = Village(5, talks=0, choices=0, strangers=False)
        v.drive, v.run = True, "test"
        v.model = Cast(Scene("goblins", "", "", "", {}, 1e9, None), v, os.path.join(ROOT, "nowhere"), False)
        v.model.start, v.model.collect = lambda job: job, lambda job: job[3](do("rest", hours=4))
        v.model.ask = lambda jobs, **_: [None] * len(jobs)
        return v
    v = village()
    came, hurt, blow = [], [], Village.blow
    def watched(v, p, q, t):
        hurt.append((p, q, t))
        return blow(v, p, q, t)
    Village.blow = watched
    try:
        for _ in range(12):
            before = v.band["raids"] if v.band else 0
            v.step()
            if v.day <= 2 and v.band:
                bad.append("goblins came before the village had time to settle in")
            if v.band and v.band["raids"] > before:
                came += [e["t"] for e in v.events if "out of the forest" in e["text"] and e["t"] > v.day * DAY - DAY]
    finally:
        Village.blow = blow
    if not 2 <= v.band["raids"] <= 8:
        bad.append(f"{v.band['raids']} raids in ten days")
    if v.band["food"] <= 0:
        bad.append("nobody resisted, and still they carried nothing off")
    if any(q.age < 13 for p, q, _ in hurt if p.wild):
        bad.append("a goblin hit a child")
    if any(not p.alive and p.died is not None for p in v.people):
        bad.append("somebody died")
    if any(t2 - t1 < .1 - 1e-6 for p in v.goblins() for t1, t2 in zip([t for a, _, t in hurt if a is p], [t for a, _, t in hurt if a is p][1:])):
        bad.append("a goblin struck twice without stopping to think")
    if any(p in v.alive() for p in v.goblins()) or v.need() != sum(.35 if p.infant else .65 if p.child else 1.0 for p in v.people if p.alive and not p.wild):
        bad.append("goblins count as villagers")
    v.food = dict.fromkeys(v.food, 1.0)
    if v.larder():
        bad.append("they come even when there is next to nothing to eat")
    one = v.goblins()[0]
    nick = one.name.split()[1]
    if not (v.named(nick) is one and v.named(f"the goblin {nick.lower()}") is one and v.goblin_meant({"who": "the goblin"}, [(one, 0, 0, "")])["who"] == one.name) or v.named("goblin"):
        bad.append("a goblin isn't recognised by its short name")
    for p in v.goblins():
        p.alive, p.died = False, v.day * DAY
    v.food = dict.fromkeys(v.food, 200.0)
    days = next((n for n in range(30) if (v.step(), v.goblins())[1]), None)
    if days is None or days < 4:
        bad.append(f"an empty camp was full again after {days} days")
    return bad


def mission_rules():
    """A case with a mission lasts past midnight, stops once the leader ticks the mission off, and never loses the mission to other goals."""
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    def rest_then(at, change):
        def answer(system, prompt, *_):
            if "Your choices now: " not in prompt:
                return model.fake(system, "x " + prompt, "none")
            c = do("rest", hours=2)
            now = clock()
            if now < 8:
                c["goal"] = {"change": "new", "number": None, "what": f"{'abcdefgh'[int(now)] * 5} {'ijklmnop'[int(now)] * 5}", "for": None}
            elif now >= at:
                c["goal"] = {"change": change, "number": 1, "what": "it is done", "for": None}
            return json.dumps(c), 0
        return answer
    keep = model.qwen
    real = Cast.answer
    for at, change, limit, least, most in ((30, "done", 60, 30, 33), (30, "drop", 60, 33, 36), (99, "done", 26, 26, 26)):
        s, box = Scene("mission", "", "", "", {"Osric": (1, 3)}, 5, lambda q: [], mission=("Osric", "build a tower"), limit=limit), []
        clock = lambda: next(q for q in box[0].v.people if q.name == "Osric").t
        def spy(self, system, prompt, effort, *_):
            box[:] = [self]
            return real(self, system, prompt, effort)
        Cast.answer, model.qwen = spy, rest_then(at, change)
        try:
            got = play(s, True, "test-unasked")
        finally:
            Cast.answer, model.qwen = real, keep
        must(least <= got["hours"] <= most, f"with '{change}' at hour {at} and a limit of {limit} it ran for {got['hours']} hours")
        must((got["checks"][-1]["t"] is not None) == (at < limit), f"the page doesn't say what became of the mission: {got['checks'][-1]}")
    v = Village(5, talks=0, choices=0, strangers=False)
    p, L = v.people[0], Life(False)
    v.lives, left = {p.id: L}, ["The tower is only 40% done."]
    v.unfinished = lambda t: left[0]
    p.goals, p.goal_n = [{"id": 1, "what": "build a tower", "for": None, "t": 0, "seen": 0, "mission": True}], 1
    v.set_goal(p, goals.read({"change": "update", "number": 1, "what": "put up block 35", "for": None}), 1.0)
    must([g["what"] for g in p.goals] == ["build a tower", "put up block 35"], f"the next step took the place of the mission: {p.goals}")
    v.set_goal(p, goals.read({"change": "done", "number": 1, "what": None, "for": None}), 2.0)
    must(len(p.goals) == 2 and "only 40%" in L.diary[-1][1], "somebody who thinks a job is done too early isn't told what is missing")
    left[0] = ""
    v.set_goal(p, goals.read({"change": "done", "number": 1, "what": None, "for": None}), 3.0)
    must([g["what"] for g in p.goals] == ["put up block 35"], "a mission that is done can't be ticked off")
    return bad


def done_rules():
    """Whoever calls something done hears what speaks against it, once, and only where the world can tell for certain."""
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    v = Village(5, talks=0, choices=0, strangers=False)
    p, q, far = v.people[0], v.people[1], v.people[2]
    L = Life(False)
    v.lives = {p.id: L}
    for o, d in ((p, 0), (q, 2), (far, 60)):
        o.pack, o.arms, o.bag, o.x, o.y, o.t = {}, [], None, v.fire[0] + d, v.fire[1] + 4, 1.0
        o.legs = []
    site = {**v.buildings[0], "id": 900, "kind": "barn", "p": .4, "by": p.id}
    v.buildings.append(site)

    def done(what, whose=None, again=False):
        """What they hear when they tick this off, or None if it is ticked off."""
        if not again:
            p.goals, L.diary[:] = [{"id": 1, "what": what, "for": whose, "t": 0, "seen": 0}], []
        v.set_goal(p, goals.read({"change": "done", "number": 1, "what": None, "for": None}), 1.0)
        return L.diary[-1][1] if p.goals else None

    must("no hoe with you" in (done("get a new hoe") or ""), "somebody without a hoe believes they got one")
    must(done("get a new hoe", again=True) is None, "whoever insists isn't allowed to call it done")
    p.pack = {"hoe": 1}
    must(done("get a new hoe") is None, "somebody with the hoe can't tick it off")
    for what, whose in ((f"make a hoe for {q.name}", None), (f"give {q.name} the new hoe", None), ("make a hoe", q.name)):
        must("still have the hoe" in (done(what, whose) or ""), f"{what}: they still have it and aren't told")
    p.pack, q.pack = {}, {"hoe": 1}
    must(done(f"make a hoe for {q.name}") is None, "the hoe is where it belongs, and it can't be ticked off")
    q.pack = {}
    must("no hoe with you or" in (done(f"make a hoe for {q.name}") or ""), "there is no hoe at all, and nobody says so")
    must(done(f"make a hoe for {far.name}") is None, "they know what somebody far away has")
    must("still alive" in (done(f"kill {q.name}") or "") and done(f"kill {far.name}") is None, "a killing isn't judged by what they can see")
    must("40% done" in (done("build a barn by the river") or ""), "a barn that is 40% done counts as built")
    for what in ("build the barn floor", "help build the barn", "build barn floor 15 to 16", "talk to Cob about a hoe", "find someone to make a hoe", "make hoe handles", "stop the goblin", "get the hoe fixed", "gather food"):
        must(done(what) is None, f"their word isn't enough for: {what}")
    site["p"] = 1
    must(done("build a barn by the river") is None, "a finished barn can't be ticked off")
    return bad


def timber_rules():
    """A tree somebody left standing can be cut by others, whoever can't cut one is told why, and nobody is sent for wood that is there already."""
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.lives, v.taken, v.claimed = True, "test", {}, set(), set()
    v.drop_plots()
    a, b = v.people[0], v.people[1]
    for p in (a, b):
        p.x, p.y, p.t = v.fire[0] - 18, v.fire[1] + 6, 1.0
        v.look(p, p.x, p.y, 1.0)
    i = next(i for i in v.near_objects(a, ("oak", "birch", "pine"), 9) if v.route((int(a.x), int(a.y)), tuple(int(q) for q in v.beside(v.objects[i]))) is not None)
    name = f"{v.objects[i]['k']} {i + 1}"
    def run(g):
        while True:
            try:
                next(g)
            except StopIteration as e:
                return e.value
    first = v.labour(a, Life(False), "wood", 6.0, name)
    next(first)
    said = run(v.labour(b, Life(False), "wood", 6.0, name))
    must(f"already cutting {name}" in said, f"told nothing useful about a tree somebody else is cutting: {said}")
    first.close()
    said = run(v.labour(b, Life(False), "wood", b.t + 5, name))
    must("cut down" in said, f"a tree somebody left standing can't be cut: {said}")
    said = run(v.labour(a, Life(False), "wood", a.t + 5, name))
    must("nothing left of" in said, f"told nothing useful about a tree that is gone: {said}")
    site = v.lay_out("hall", 0, beside=(v.fire[0] + 8, v.fire[1] + 8))
    v.wood = 900
    must("enough timber" in v.timber_for(site), "a full woodpile doesn't count")
    v.wood = 0
    must("no timber" in v.timber_for(site), "an empty woodpile isn't mentioned")
    w = LiveVillage(5, strangers=False)  # whoever stands in front of a building site knows how it is coming along, however large it is
    quarry(w)
    w.drive, w.run, w.lives, w.host = True, "test", {}, None
    p, big = w.people[0], w.put_down("castle", design.read("castle")({"wide": 23, "deep": 15, "gate": "south"}), 0, (w.fire[0], w.fire[1] - 19))
    big["by"] = p.id
    L = w.lives[p.id] = Life(False)
    for x, y, near in ((big["x"] + 11, big["y"] - 4, True), (big["x"] - 5, big["y"] + 7, True), (big["x"] + 11, big["y"] - 30, False)):
        p.x, p.y, p.t, p.site = x, y, 1.0, None
        said = w.act_job(p, L)[1]
        must(("Being built: castle" in said) == near, f"{'nothing about the castle right in front of them' if near else 'told about work on a castle far away'}")
        must(not near or "enough timber and stone already for all of it" in said, "nobody can tell that the timber and stone for it are ready")
    p.goals = []
    must("Decide on" not in w.aims_of(p, 1.0), "whoever has no goal is ordered to make one up")
    bare(v, story=False)
    for n in ("the field", "plot 3", "the crops", "the well", "the bridge", "the river", "the ruins", "the granary", "the workshop", "home", "the forest", "the castle", "the hall", "north", "the fire"):
        for q in v.alive():
            try:
                v.find_place(q, n)
            except Exception as e:
                must(False, f"'go to {n}' breaks everything where there is no such place: {type(e).__name__}")
                break
    return bad


def attack_rules():
    """Whoever is attacked is told by whom, how bad it is and what comes next, and hears nothing about trees and fields until it is over."""
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.lives = True, "test", {}
    a, b, c = [q for q in v.people if q.age > 20][:3]
    for n, p in enumerate((a, b, c)):
        p.x, p.y, p.t = v.fire[0] + n * 1.5, v.fire[1] + 4, 1.0
        v.legs[p.id] = [[0, 3, "stand", [p.x, p.y], "Standing about"]]
        v.look(p, p.x, p.y, 1.0)
    for p in v.people:
        v.lives[p.id] = Life(False)
        if p not in (a, b, c):
            p.x, p.y = 2.5, 2.5
            v.legs[p.id] = [[0, 3, "stand", [p.x, p.y], "Standing about"]]
    card = lambda p, t=1.0: v.act_job(p, v.lives[p.id])
    def ask(p, t):
        p.t = t
        return card(p)[:2]
    system, text = ask(b, 1.0)
    must("The ground in each direction" in text and "being attacked" not in system and "somebody is attacking you" not in system, "the danger card shows up on a quiet day")
    v.blow(a, b, 1.05)
    b.health = 60
    system, text = ask(b, 1.1)
    must("somebody is attacking you" in system and f"Attacking you: {a.name}" in text, "somebody who is attacked isn't told so")
    must("more blow" in text and "can kill you" in text, "somebody who is attacked isn't told how bad it is")
    must("closest trees" not in text and "The ground in each direction" not in text, "somebody who is being beaten hears about trees")
    must("The ground in each direction" in ask(c, 1.1)[1], "somebody who only stands by gets the card of the one attacked")
    v.blow(b, a, 1.12)
    must("hit back at you" in ask(a, 1.15)[1], "whoever started it is told that the other one did")
    v.log.clear()
    v.show_bodies(1.2)
    v.show_bodies(1.21)
    seen = [r for r in v.log if r["k"] == "body" and r["who"] == b.id]
    must(len(seen) == 1 and seen[0]["hp"] == round(b.health), f"whoever is watching can't see how hurt somebody is: {seen}")
    must("somebody is attacking you" not in ask(b, 2.6)[0], "the danger never ends")
    return bad


def dead_rules():
    """A body stays where it is with what was on it, until somebody takes the things, carries it off or buries it. And two people who go along with each other are told so at once."""
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.lives, v.animals = True, "test", {}, []
    def run(g):
        while True:
            try:
                next(g)
            except StopIteration as e:
                return e.value
    p, q, o = [w for w in v.people if w.age >= 20][:3]
    for w, x in ((p, 0), (q, 5), (o, 2)):
        w.x, w.y, w.t = *v.free_spot(w, v.fire[0] + x, v.fire[1] + 5), 5.0
        v.legs[w.id] = []
    v.sunrise = 0
    act = lambda w, job, who=None, what=None, hours=1.0: run(v.carry_out(w, v.lives.get(w.id), {"do": job, "who": who, "what": what, "hours": hours, "loud": "normal"}))
    must(not v.dead_choices(p) and not v.dead_news(p, 5, []), "there is a body before anybody died")
    v.arm(q, 5, "axe", "armour")
    v.pack(q).clear()
    v.pack(q)["grain"] = 2.0
    v.dies(q, 5.0, "bleeds to death")
    must(any(k == "axe" for k, *_ in v.lying) and q.arms == ("armour",), "the axe should fall to the ground and the armour stay on")
    must(v.dead_choices(p) == ["search", "carry", "bury"], "a body close by can't be searched, carried or buried")
    news = v.dead_news(p, 5.5, v.dead_choices(p))[0]
    must(q.name in news and "armour" in news and "food" not in news, f"what they see of it: {news}")
    must("smells" in " ".join(v.dead_news(p, 40, [])) and "bones" in " ".join(v.dead_news(p, 400, [])), "a body doesn't change with time")
    look = act(p, "search", q.name)
    must("armour" in look and "food for 2 days" in look and "armour" in q.arms, f"only looking at it: {look}")
    must("food" in act(p, "search", q.name, "the food") and p.pack.get("grain", 0) > 1 and "armour" in q.arms, "they can't take only the food")
    must("armour" in act(o, "search", q.name, "everything") and "armour" in o.arms and not q.arms, "they can't take everything")
    must("nothing on it" in act(p, "search", q.name, "everything"), "things can be taken twice")
    b, at = v.remains[0], (v.remains[0]["x"], v.remains[0]["y"])
    must("laid it down" in act(p, "carry", q.name, "12 steps west") and math.dist(at, (b["x"], b["y"])) > 5 and not b["by"], "a body can't be carried")
    first = act(p, "bury", q.name, None, 1.0)
    must("dug" in first and not b["grave"], f"half a grave: {first}")
    must("You buried" in act(p, "bury", q.name, None, 3.0) and b["grave"] and b["x"] == b["at"][0], "nobody gets buried")
    must(not v.dead_choices(p), "a body that is buried can still be seen")
    must(any(m["text"].startswith(f"{q.name} was buried by") for m in p.mem), "nobody remembers the burial")
    v.dies(o, p.t, "falls over")
    act(p, "bury", o.name, None, 4.0)
    c = v.remains[1]
    must(c["grave"] and 1.4 < math.dist(b["at"], c["at"]) < 12, "the second grave isn't beside the first")
    w = LiveVillage(5, strangers=False)  # the player has the same rules, with buttons
    w.drive, w.run, w.lives, w.animals = True, "test", {}, []
    w.host = type("Clock", (), {"now": 5.0, "jump": 0, "state": "open"})()
    me, x = [k for k in w.people if k.age >= 20][:2]
    w.me = me.id
    for k, dx in ((me, 0), (x, 1.2)):
        k.x, k.y, k.t = *w.free_spot(k, w.fire[0] + dx, w.fire[1] + 5), 5.0
        w.legs[k.id] = []
    w.pack(x)["grain"] = 1.0
    w.dies(x, 5.0, "falls over")
    w.lives = {me.id: Life(False)}
    can = lambda: [k for k, *_ in w.force_hands(5.0)]
    must(can() == ["look", "lift", "bury"], f"the player's buttons beside a body: {can()}")
    must(w.by_force("look", x.id, 5.0) is None and "rob" in can(), "the player can't look through a body and then take the things")
    w.by_force("rob", x.id, 5.0)
    must(me.pack.get("grain", 0) >= 1 and "rob" not in can(), "the player doesn't get the things")
    w.by_force("lift", x.id, 5.0)
    me.x += 6
    must(can() == ["lay", "bury"], f"the player's buttons with a body on the shoulder: {can()}")
    w.by_force("lay", x.id, 5.0)
    must(abs(w.remains[0]["x"] - me.x) < .1 and not w.remains[0]["by"], "the body isn't where the player laid it down")
    w.by_force("lift", x.id, 5.0)
    L, me.t, w.sunrise = w.lives[me.id], 5.0, 0
    said = run(w.act_bury(me, L, {"who": x.name, "what": "", "hours": 4}, None, 9.0))
    must(w.remains[0]["grave"] and not w.remains[0]["by"], f"a body that is on the shoulder already is never buried: {said}")
    r = next(k for k in w.people if k.alive and k.age >= 20 and k not in (me, x))
    h = next(k for k in w.people if k.alive and k.age >= 20 and k not in (me, x, r))
    for k, dx in ((r, 1), (h, 2)):
        k.x, k.y, k.t = *w.free_spot(k, me.x + dx, me.y), me.t
        w.legs[k.id] = []
    M = w.lives[h.id] = Life(False)
    M.doing, M.choice, was = "hit", {"do": "hit", "who": r.name}, r.health
    said = run(w.act_join(me, L, {"who": h.name, "what": "", "hours": 1}, h, me.t + 1))
    must(r.health == was and "choose stop" in said, f"whoever joins somebody in the middle of a beating starts to hit as well: {said}")
    old = {"what": "get a second bridge built"}
    must(not goals.reason({"what": "get a second bridge built", "for": "no one"}, old) and goals.reason({"what": "Edric won't do it", "for": None}, old), "what counts as a reason to give up")
    far = "You put up a wall block. The hall is 40% done, still missing: north wall 3 to 9, about 5 hours of work for one person."
    lines = v.once_each([(1, far), (3.9, far)], 4)
    must(lines[0].endswith("You put up a wall block.") and lines[1].endswith("one person."), f"how far a building was hours ago is still told: {lines}")
    lines = v.once_each([(1, "It is done."), (2, "It rains."), (3, "It is done.")], 4)
    must(len(lines) == 2 and "2 times" in lines[1] and "done" in lines[1], f"the same thing is told twice: {lines}")
    return bad


def floor_rules():
    """The first floor: what there is on the first morning, what fires do to monsters, who arrives later, and what happens when the boss dies."""
    from drive import Life
    from floors import FULL, SAFE, first_floor
    from village import Village
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    for seed in (27, 5):
        v = Village(seed, talks=0, choices=0, strangers=False, floor=True)
        v.drive, v.run, v.nightless, v.sunrise = True, "test", 0, 0
        first_floor(v)
        far = lambda q: math.dist((q.x, q.y), v.fire)
        must(len(v.alive()) == 12 and all(far(p) < 9 for p in v.alive()), f"{len(v.alive())} people at the landing")
        must(9 < v.total_food() / v.need() < 11.5, f"food for {v.total_food() / v.need():.1f} days")
        must(not v.fields and [b["kind"] for b in v.buildings if b["w"]] == ["granary", "great hall"], "something is built already")
        must(len(v.beasts()) == 12 and all(far(b) > SAFE + 6 for b in v.beasts()) and len(v.goblins()) == 3, f"{len(v.beasts())} animals, the closest {min(map(far, v.beasts())):.0f} steps from the landing")
        g = v.by_id(v.boss)
        must((int(g.x), int(g.y)) in v.reachable() and far(g) > 75, "nobody can walk to the boss, or it is too close")
        must(all(not p.mem and "gate in the far north" in p.story and "giant" not in p.story for p in v.alive()), "people know too much or too little")
    ways = []
    for q in v.alive():
        L = Life(False)
        gen = v.go_on(q, L, 0)
        next(gen)
        ways.append(v.legs[q.id][-1])
    must(all(k[2] == "stand" and k[1] > k[0] for k in ways), "somebody is asleep or nowhere to be seen on the first morning")
    say = 'You are in the village, 9 steps from the granary. Cob says to you: "The granary in the village burns!"'
    must(v.local_words(say) == 'You are at the landing, 9 steps from the supply pile. Cob says to you: "The granary in the village burns!"', "the words of a floor are wrong, or they change what somebody said")
    q = v.alive()[0]
    must(math.dist(v.find_place(q, "the supply pile"), v.door_of(v.buildings[6])) < 2 and math.dist(v.find_place(q, "the fire at the landing"), v.fire) < 4, "people can't walk to the places they are told about")
    # what a fire does
    p, w = v.alive()[0], next(b for b in v.beasts() if b.beast == "wolf")
    v.lives = {q.id: Life(q.wild) for q in v.people}
    for q in v.alive():
        q.x, q.y = v.fire
        v.legs[q.id] = [[0, 99, "stand", [q.x, q.y], ""]]
    def put(q, x, y):
        q.x, q.y, q.t = x, y, 5.0
        v.legs[q.id] = [[0, 99, "stand", [x, y], ""]]
    put(p, v.fire[0], v.fire[1] - SAFE + 2)
    put(w, v.fire[0], v.fire[1] - SAFE - 3)
    must(v.quarry(w, 5.0) is None and any("edge of the firelight" in n for n in v.lives[p.id].news), "a wolf goes for somebody beside a fire, or they don't see it stop")
    put(p, v.fire[0], v.fire[1] - SAFE - 1)
    must(v.quarry(w, 5.0) is p, "a wolf leaves people alone away from the fire")
    x, y = w.lair
    must(any(math.dist(q, (x, y)) < 30 for n in range(9) for q in v.wild_spots(y, n)), "nothing could live where the wolf lives")
    v.place("campfire", int(x), int(y))
    must(v.haven(x, y) and not any(math.dist(q, (x, y)) < SAFE + 10 for n in range(9) for q in v.wild_spots(y, n)), "monsters still turn up beside a new fire")
    gen = v.stalk(w, v.lives[w.id])
    put(w, x, y + 2)
    for _ in range(40):
        next(gen)
    gen.close()
    must(not v.haven(w.x, w.y), "a wolf stays beside a fire that was lit in its den")
    must(not any(v.haven(b.x, b.y) for b in v.goblins()), "the goblins' own fire counts as people's")
    # people who arrive
    v.day = 3
    v.floor_day(72.0)
    must(len(v.alive()) == 12, "somebody arrives too early")
    v.day = 4
    v.floor_day(96.0)
    new = [q for q in v.alive() if q.came == 96.0]
    must(len(new) == 2 and all(math.dist((q.x, q.y), v.fire) < 9 and "arrived in this land today" in q.story and q.skills for q in new), f"{len(new)} newcomers on the fourth day")
    v.day = 8
    v.floor_day(192.0)
    v.day = 9
    v.floor_day(216.0)
    must(len(v.alive()) == 16 <= FULL, "newcomers don't keep their distance in time")
    # the end of the floor
    hall = next(b for b in v.buildings if b["kind"] == "great hall")
    gate = (hall["x"] + hall["w"] // 2, hall["y"])
    must(v.wall.get(gate) == "stone", "there is no wall where the gate should be")
    g.t = 217.0
    v.dies(g, 217.0, "falls")
    must(v.wall[gate] == "stone:door" and v.cost[gate[1]][gate[0]] and v.cleared == 217.0, "the gate doesn't open when the boss dies")
    must(all(any("horn sounds from the far north" in n for n in v.lives[q.id].news) for q in v.alive() if q.id in v.lives), "not everybody hears the horn")
    v = Village(5, talks=0, choices=0, strangers=False)
    v.floor_day(0)
    must(not v.beasts() and v.town == "Alderford", "Alderford has turned into a floor")
    return bad


def friend_or_foe():
    """A goblin that has been knocked down stays in sight, and whoever goes for a friend in the middle of a fight is asked once whether they mean it."""
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.host, v.taken, v.claimed, v.sunrise, v.weather, v.animals = True, "test", None, set(), set(), 0, {"sky": "clear", "temp": 15, "text": "Clear, 15 degrees"}, []
    p, q = (next(x for x in v.people if x.name == n) for n in ("Cob", "Edric"))
    v.set_up_camp(0)
    limp = v.goblins()[0]
    v.lives, v.convs = {x.id: Life(False) for x in v.people}, []
    for n, w in enumerate(v.people):
        w.x, w.y, w.t = (v.fire[0] - 60, v.fire[1] + 20, 1.0) if w not in (p, q, limp) else (v.fire[0] + 3 + (w is q) - (w is limp), v.fire[1] + 4, 1.0)
    limp.down, limp.health = 9.0, 30
    v.legs = {w.id: [[0, 1, "stand", [w.x, w.y], "Standing about"]] for w in v.people}
    lie = re.search(r'self\.pause\(p, max\(\.05, p\.down - t\), "(\w+)"', open(os.path.join(os.path.dirname(__file__), "goblins.py")).read())[1]
    v.legs[limp.id].append([1, 9, lie, [limp.x, limp.y], "Lying on the ground"])
    v.lives[p.id].diary = [(.9, f"You hit {limp.name}, who went down.")]
    _, prompt, _, check = v.act_job(p, v.lives[p.id])
    try_, name = lambda who: check({"do": "hit", "target": who, "what": None, "hours": .25, "goal": None}), limp.name
    once, twice, foe = try_("Edric"), try_("Edric"), try_(name)
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    must("out of your sight" not in prompt and "no goblins in sight" not in prompt and re.search(rf"Goblins[^\n]*: [^\n]*{re.escape(name)}[^\n]*lying beaten", prompt), f"a goblin lying in front of them is out of sight: {re.findall(r'Goblins[^\n]*:[^\n]*', prompt)}")
    must(isinstance(once, model.No) and "Edric is not attacking you" in once and name in once, f"nobody is asked whether they mean to hit a friend: {once}")
    must(twice and not isinstance(twice, model.No) and twice["who"] == "Edric", f"nobody can turn on a friend, even if they mean it: {twice}")
    must(foe and not isinstance(foe, model.No), f"hitting the goblin is questioned: {foe}")
    return bad


def cry_for_help():
    """Whoever is heard but not seen can be chosen by name, so that "go" doesn't end at their cottage."""
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.host, v.taken, v.claimed, v.sunrise, v.weather, v.animals = True, "test", None, set(), set(), 0, {"sky": "clear", "temp": 15, "text": "Clear, 15 degrees"}, []
    p, q = (next(x for x in v.people if x.name == n) for n in ("Garrick", "Kestrel"))
    v.lives, v.convs = {x.id: Life(False) for x in v.people}, []
    for w in v.people:
        w.x, w.y, w.t = (v.fire[0] - 60, v.fire[1] + 20, 1.0) if w not in (p, q) else (v.fire[0] + 2, v.fire[1] + (4 if w is p else -27), 1.0)
    v.legs = {w.id: [[0, 24, "stand", [w.x, w.y], "Standing about"]] for w in v.people}
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    go = lambda text: next(l for l in text.split("\n") if l.startswith("- go")).split(": ", 1)[1].split(", ")
    before = go(v.act_job(p, v.lives[p.id])[1])
    must("Kestrel" not in before, "Kestrel is on the list though nobody has heard from her")
    q.t = 1.0
    v.deliver(q, None, "Goblins! Help me!", "shout")
    _, prompt, _, check = v.act_job(p, v.lives[p.id])
    must("Not in sight: Kestrel (you last heard them" in prompt, "nobody is told where the shout came from")
    must(go(prompt)[0] == "Kestrel", f"Kestrel isn't a place to go to: {go(prompt)[:6]}")
    got = check({"do": "go", "target": "Kestrel", "what": None, "hours": None, "goal": None})
    must(got and not isinstance(got, model.No) and got["who"] == "Kestrel", f"going to Kestrel is turned down: {got}")
    return bad


def goal_words():
    """Every goal on the list gets a word of its own, several can change in one answer, and what can't be read is asked about instead of being lost."""
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.host, v.taken, v.claimed, v.sunrise, v.weather, v.animals = True, "test", None, set(), set(), 0, {"sky": "clear", "temp": 15, "text": "Clear, 15 degrees"}, []
    p = next(x for x in v.people if x.name == "Alder")
    v.lives, v.convs = {x.id: Life(False) for x in v.people}, []
    p.x, p.y, p.t = v.fire[0] + 2, v.fire[1] + 4, 1.0
    v.legs = {w.id: [[0, 24, "stand", [w.x, w.y], "Standing about"]] for w in v.people}
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)

    def answer(had, *answers):
        """What is on the list after these answers, given one after the other to the same question, and what they were told on the way."""
        p.goals = [{"id": 10 + n, "what": w, "for": None, "t": .5, "seen": .5} for n, w in enumerate(had)]
        check, told = v.act_job(p, v.lives[p.id])[3], []
        for goals_, fresh in answers:
            got = check({"do": "rest", "target": None, "what": None, "hours": 1, "goals": goals_, "new goal": fresh})
            if isinstance(got, model.No):
                told.append(str(got))
                continue
            v.set_goal(p, got["goal"], 1.0)
            break
        return [g["what"] for g in p.goals], told
    three = ["pick berries", "mend the fence", "visit Hanne"]
    for had, answers, left, asked in (
            (three, [({"1": "keep", "2": "keep", "3": "keep"}, None)], three, ""),
            (three, [({"1": "drop: Rowan has enough", "2": "keep", "3": "drop: she has left"}, None)], ["mend the fence"], ""),
            (three, [({"1": "done", "2": "done", "3": "keep"}, {"what": "sow the wheat", "for": None})], ["visit Hanne", "sow the wheat"], ""),
            (three, [({"2": "drop"}, None), ({"2": "drop"}, None)], ["pick berries", "visit Hanne"], "without a reason"),
            (three, [({"2": "maybe"}, None), ({"2": "done"}, None)], ["pick berries", "visit Hanne"], "says nothing about goal 2"),
            (three, [({"7": "done"}, None), ({}, None)], three, "no goal 7"),
            (three, [(["drop"], None), (None, None)], three, "needs the number of each goal"),
            ([], [({}, "bake bread")], ["bake bread"], ""), ([], [(None, {"for": "Edda"}), (None, None)], [], '"new goal" needs')):
        now, told = answer(had, *answers)
        must(now == left, f"after {answers} the list is {now}, not {left}")
        must(asked in " ".join(told) and bool(told) == bool(asked), f"after {answers} they were told {told}")
    p.goals = [{"id": 1, "what": "pick berries", "for": None, "t": -20, "seen": -20}]
    must("Do you still want this?" in v.aims_of(p, 1.0), "nobody is asked about an old goal")
    v.set_goal(p, goals.changes({"goals": {"1": "keep"}}, p.goals)[0], 1.0)
    must("Do you still want this?" not in v.aims_of(p, 1.5), "whoever says that they keep an old goal is asked again at once")
    return bad


def roof_last():
    """Everybody can read that a roof has to wait for the walls, and whoever wants to put it up too early hears so before they walk there."""
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.host, v.taken, v.claimed, v.sunrise, v.weather, v.animals = True, "test", None, set(), set(), 0, {"sky": "clear", "temp": 15, "text": "Clear, 15 degrees"}, []
    p = next(x for x in v.people if x.name == "Cob")
    v.lives, v.convs = {x.id: Life(False) for x in v.people}, []
    half_a_house(v)
    b = v.buildings[-1]
    p.x, p.y, p.t = b["x"] - 3.0, b["y"] + 2.0, 1.0
    v.legs = {w.id: [[0, 24, "stand", [w.x, w.y], "Standing about"]] for w in v.people}
    bad, name = [], v.building_id(b)
    must = lambda ok, what: None if ok else bad.append(what)
    nums = {k: [n for j, n in v.block_numbers(b).items() if j[0] == k and list(j) in [list(q) for q in b["todo"]]] for k in ("wall", "roof")}

    def tries(what):
        got = v.act_job(p, v.lives[p.id])[3]({"do": "build", "target": name, "what": what, "hours": 1, "goals": {}, "new goal": None})
        return str(got) if isinstance(got, model.No) else ""
    line = next((l for l in v.act_job(p, v.lives[p.id])[1].split("\n") if "still missing" in l), "")
    must(re.search(r"roof \d+ to \d+ \(only once all the walls stand\)", line), f"nobody can read that the roof has to wait: {line[-300:]}")
    for what in ("roof blocks", "put up the roof", f"roof {nums['roof'][0]} to {nums['roof'][3]}"):
        must("The roof can only go on once the walls stand" in tries(what), f"nobody hears that it's too early for: {what}")
    for what in (None, "walls and roof", f"north wall {nums['wall'][0]}", f"block {nums['wall'][0]}, roof {nums['roof'][0]}"):
        must(not tries(what), f"this is turned down: {what}: {tries(what)}")
    b["todo"] = [j for j in b["todo"] if j[0] != "wall"]
    must(not tries("roof blocks") and "only once" not in v.missing(b), "the roof is turned down although the walls stand")
    return bad


def held_out():
    """Whoever is told "here it is" can take it from that person's hands. It stays the owner's until they give it."""
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.host, v.convs, v.sunrise, v.weather, v.animals = True, "test", None, [], 0, {"sky": "clear", "temp": 15, "text": "Clear, 15 degrees"}, []
    v.lives = {w.id: Life(False) for w in v.people}
    p, q = [w for w in v.people if w.age >= 20][:2]
    for n, w in enumerate((p, q)):
        w.x, w.y, w.t, w.pack, w.bag, w.arms, w.arrows = v.fire[0] + n * 2, v.fire[1] + 5, 5.0, {}, None, [], 0
    v.legs = {w.id: [[0, 99, "stand", [w.x, w.y] if w in (p, q) else [2.5, 2.5], ""]] for w in v.people}
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)

    def choose(what):
        _, prompt, _, check = v.act_job(p, v.lives[p.id])
        return next((l for l in prompt.split("\n") if re.match(r"- take\b", l)), ""), check({"do": "take", "target": q.name, "what": what, "hours": 1, "goals": {}, "new goal": None})

    def run(g):
        while True:
            try:
                next(g)
            except StopIteration as e:
                return e.value
    must(q.name not in choose("the hoe")[0], "something can be taken from somebody who has nothing")
    q.pack = {"hoe": 1}
    line, got = choose("the hoe")
    must(q.name in line, f"what somebody holds can't be taken from them: {line}")
    must(isinstance(got, dict) and got["who"] == q.name, f"it is turned down: {got}")
    must(isinstance(choose(None)[1], model.No), "nobody has to say what they want")
    if bad:
        return bad
    told = run(v.act_take(p, v.lives[p.id], got, q, 9.0))
    must(q.pack.get("hoe") == 1 and not p.pack.get("hoe") and "only becomes yours if" in told, f"it changes hands before its owner gives it: {told}")
    must(any("holds out a hand to you for a hoe" in str(n) for n in v.lives[q.id].news), "the owner doesn't notice")
    must("doesn't have" in run(v.act_take(p, v.lives[p.id], {**got, "what": "the axe"}, q, 9.0)), "somebody is asked for what they haven't got")
    p.bag = "basket"  # whoever asks others for what they carry themselves hears so, or they come to blows over it
    for words, told in (("take", run(v.act_take(p, v.lives[p.id], {**got, "what": "the basket"}, q, 9.0))), ("trade", run(v.act_trade(p, v.lives[p.id], {**got, "do": "trade", "what": "my basket for your basket"}, q, 9.0))), ("rob", v.take_away(p, q, "the basket", 6.0))):
        must("You have a basket with you yourself." in told, f"{words}: nobody tells them that they have it already: {told}")
    must("with you yourself" not in run(v.act_take(p, v.lives[p.id], {**got, "what": "the axe"}, q, 9.0)), "they are told that they have what they haven't got")
    p.bag = None
    v.lives[q.id].news.clear()
    v.lives[q.id].doing, v.lives[q.id].choice = "give", {**BLANK, "do": "give", "who": p.name, "what": "the hoe"}
    run(v.act_take(p, v.lives[p.id], got, q, 9.0))
    must(not v.lives[q.id].news, "somebody who is handing it over already is interrupted")
    run(v.act_give(q, v.lives[q.id], v.lives[q.id].choice, p, 9.0))
    must(p.pack.get("hoe") == 1 and not q.pack.get("hoe"), "it can't be handed over any more")
    return bad


def bare_eyes():
    """Whoever is told that the roof is done, right beside a house without one, can read what they see for themselves."""
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.host, v.convs, v.sunrise, v.weather, v.animals = True, "test", None, [], 0, {"sky": "clear", "temp": 15, "text": "Clear, 15 degrees"}, []
    v.lives = {w.id: Life(False) for w in v.people}
    half_a_house(v)
    b, bad = v.buildings[-1], []
    must = lambda ok, what: None if ok else bad.append(what)
    p, q = [w for w in v.people if w.age >= 20][:2]
    p.x, p.y, p.t = b["x"] - 3.0, b["y"] + 2.0, 1.0
    v.legs = {w.id: [[0, 24, "stand", [w.x, w.y], ""]] for w in v.people}

    def reads(*news):
        L = v.lives[p.id]
        L.news, L.again, L.diary = list(news), (), []
        prompt = v.act_job(p, L)[1]
        return prompt[prompt.index("JUST NOW"):].split("\n")[1:1 + len(news)]
    name, see = f"{b['kind']} {b['id']}", "You can see"
    walls, roof = (sum(j[0] == k for j in b["todo"]) for k in ("wall", "roof"))
    got = reads(f'{q.name} shouts to everyone: "The walls are up."', f'{q.name} says to you: "The roof is done!"')
    must(f"You can see {name} from here: none of its walls stand yet, and there is no roof on it yet." in got[1], f"nobody can read what they see: {got[1]}")
    must(see not in got[0], "every line says the same thing")
    must(see not in reads(f'{q.name} says to you: "Nice weather today."')[0], "it comes up when nobody speaks of it")
    must(see not in reads('You said to everyone in earshot: "The roof is done!"')[0], "they are told off for their own words")
    one = next(j for j in b["todo"] if j[0] == "wall")
    v.block_numbers(b)
    b["todo"].remove(one)
    must(f"{walls - 1} of its {walls} wall blocks are still missing" in (got := reads(f'{q.name} says to you: "The walls are done."')[0]), f"the count is wrong: {got}")
    b["todo"] = [j for j in b["todo"] if j[0] != "wall"]
    must("its walls stand, and there is no roof" in (got := reads(f'{q.name} says to you: "Climb on the roof!"')[0]), f"finished walls aren't seen: {got}")
    p.x, p.y = b["x"] + b["w"] + 40.0, b["y"] + 2.0
    v.legs[p.id] = [[0, 24, "stand", [p.x, p.y], ""]]
    must(see not in reads(f'{q.name} shouts to everyone: "The roof is done!"')[0], "they see a house that is far away")
    return bad


def still_helped():
    """A case with Qwen isn't over while somebody is still working on it for the one who gave up."""
    from types import SimpleNamespace as N
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    who = lambda name, *goals: N(name=name, goals=[{"what": w, "for": f} for w, f in goals])
    s = lambda change: N(mission=("Edda", "get a new hoe"), told={"change": change, "t": 10.0}, limit=24, cast={"Edda": 0, "Dunstan": 0})
    v = lambda *folk: N(alive=lambda: folk)
    must(winding_up(s("drop"), v(who("Edda", ("find Edda's basket", None)), who("Dunstan")), 10.0) == 13.0, "it goes on although nobody works on it any more")
    must(winding_up(s("drop"), v(who("Edda"), who("Dunstan", ("make a hoe", "Edda"))), 10.0) == 24, "it ends while somebody makes it for them")
    must(winding_up(s("drop"), v(who("Edda"), who("Dunstan", ("go to Edda with the hoe", None))), 10.0) == 24, "it ends while somebody is bringing it")
    must(winding_up(s("drop"), v(who("Edda"), who("Osric", ("help Edda", "Edda"))), 10.0) == 13.0, "somebody who isn't there keeps it going")
    must(winding_up(s("drop"), v(who("Edda"), who("Dunstan")), 17.0) == 20.0, "it ends in the past once the others are finished")
    must(winding_up(s("done"), v(who("Edda"), who("Dunstan", ("make a hoe", "Edda"))), 10.0) == 10.4, "it goes on after the job is done")
    return bad


def while_at_it():
    """Whoever sets to work can say so at the same moment, and whoever is waiting for an answer gets it."""
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.host, v.convs, v.sunrise, v.weather, v.animals = True, "test", None, [], 0, {"sky": "clear", "temp": 15, "text": "Clear, 15 degrees"}, []
    v.lives = {w.id: Life(False) for w in v.people}
    p, q, r = [w for w in v.people if w.age >= 20][:3]
    for n, w in enumerate((p, q, r)):
        w.x, w.y, w.t, w.pack, w.bag, w.arms, w.arrows = v.fire[0] + n * 2, v.fire[1] + 5, 5.0, {}, None, [], 0
    v.legs = {w.id: [[0, 99, "stand", [w.x, w.y] if w in (p, q, r) else [2.5, 2.5], ""]] for w in v.people}
    bad, P, Q, R = [], *(v.lives[w.id] for w in (p, q, r))
    must = lambda ok, what: None if ok else bad.append(what)
    _, prompt, _, check = v.act_job(p, P)
    answer = {"thought": "I'll go.", "do": "go", "target": "the village fire", "what": None, "words": "Sure, I'll do it.", "hours": 1, "goals": {}, "new goal": None}
    got = check(answer)
    must(isinstance(got, dict) and got.get("words") == "Sure, I'll do it.", f"the words get lost: {got}")
    must("words" not in check({**answer, "do": "say", "target": q.name, "what": "Sure."}), "whoever only speaks says it twice")
    must("words" not in check({**answer, "words": None}), "somebody who says nothing is heard")
    if bad:
        return bad
    woken = []
    v.wake, v.hold, v.mull = lambda w, L, t: (woken.append(w.name), setattr(L, "listen", None)), lambda w, L, t: woken.append(w.name), lambda w, L: None
    Q.listen, line = {p.id}, f'{p.name} says to you: "Sure, I\'ll do it."'
    v.aloud(p, P, got, 5.0)
    must(line in Q.news and woken == [q.name], f"whoever waits for an answer doesn't get it: {Q.news} {woken}")
    must(any("Sure, I'll do it." in n and "to you" not in n for n in R.news), "somebody close by doesn't hear it")
    must(any(w.startswith(f"You said to {q.name}: ") for _, w in P.diary), "they don't know any more that they said it")
    woken.clear(), Q.news.clear(), R.news.clear()
    P.heard = (r.id, 4.9)
    v.aloud(p, P, got, 5.0)
    must(any("says to you" in n for n in R.news) and not woken, f"somebody leaves their work over a remark: {woken}, or it goes to the wrong one: {R.news}")
    v.aloud(p, P, {**got, "do": "tend", "who": q.name}, 5.0)
    must(any("says to you" in n for n in Q.news), "words to the one they are tending go to somebody else")
    v.aloud(p, P, {**got, "loud": "shout"}, 5.0)
    must(woken, "nobody looks up when somebody shouts")
    return bad


def told_why():
    """Whoever finds nothing to build, or nobody at home, is told so."""
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.host, v.convs, v.sunrise = True, "test", None, [], 0
    v.lives = {w.id: Life(False) for w in v.people}
    p, q, r = [w for w in v.people if w.age >= 20][:3]
    bad, end = [], lambda g: _run(g)
    must = lambda ok, what: None if ok else bad.append(what)

    def _run(g):
        while True:
            try:
                next(g)
            except StopIteration as x:
                return x.value
    b = v.buildings[0]
    for w in (p, q, r):
        w.x, w.y, w.t = *v.door_of(b), 9.0
    v.legs = {w.id: [[0, 99, "stand", [w.x, w.y] if w is not r else [2.5, 2.5], ""]] for w in v.people}
    must(v.owner_in(p, f"{q.name}'s cottage") == f" {q.name} is here.", "they aren't told that somebody is at home")
    must(v.owner_in(p, f"{r.name}'s cottage") == f" You don't see {r.name} here.", "they aren't told that nobody is at home")
    must(not v.owner_in(p, f"{p.name}'s cottage") and not v.owner_in(p, "well"), "they are told something about nobody")
    f = v.fields[len(v.fields) // 3]
    p.x, p.y = f["x"] + 1.4, f["y"] + .5
    must(v.right_at(p, v.go_places(p)[f"field {f.get('of', 1)}"]), "somebody who stands among the plots is sent to the field again")
    p.x, p.y = v.door_of(b)
    p.site, b["p"] = 0, 1
    must("finished" in v.why_no_block(p), "they aren't told that it is finished")
    job = ("wall", b["x"], b["y"], "timber")
    b["p"], b["todo"], b["seen"], b["total"] = .9, [job], True, 10
    v.block_numbers(b)
    b["todo"], q.laying = [], (b["id"], job)
    must(f"{q.name} is putting up the last of it" in v.why_no_block(p), "they aren't told who has the last block")
    q.site, v.lives[q.id].job = 0, "build"
    said = end(v.act_join(p, v.lives[p.id], {"do": "join", "what": "", "who": q.name}, q, 11.0))
    must(said.startswith("The ") and "You helped" not in said, f"they are told they helped although they did nothing: {said}")
    return bad


def what_stays():
    """People keep what they did and what was said to them. What others said to each other fades first, and everybody sees that something has just been finished."""
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.host, v.convs, v.sunrise, v.weather, v.animals = True, "test", None, [], 0, {"sky": "clear", "temp": 15, "text": "Clear, 15 degrees"}, []
    v.lives = {w.id: Life(False) for w in v.people}
    p, q, r = [w for w in v.people if w.age >= 20][:3]
    p.x, p.y, p.t = v.fire[0], v.fire[1] + 5, 9.0
    v.legs = {w.id: [[0, 99, "stand", [w.x, w.y] if w is p else [2.5, 2.5], ""]] for w in v.people}
    bad, L = [], v.lives[p.id]
    must = lambda ok, what: None if ok else bad.append(what)
    v.jot(L, 5.0, "You put up a fence.")
    v.jot(L, 5.0, f'{q.name} says to you: "Bring me some rope."')
    v.jot(L, 5.0, f'{q.name} says to {r.name}: "I think {p.name} is a thief."')
    for n in range(20):
        L.news.append(f'{q.name} says to {r.name}: "This is remark {n}."')
        v.act_job(p, L)
    told = v.act_job(p, L)[1]
    told = told[told.find("TODAY SO FAR"):]
    must("put up a fence" in told and "some rope" in told, "chatter between others pushes out what they did or were asked for")
    must("is a thief" in told, "they forget what others said about them")
    must("remark 19" in told and "remark 16" in told, "they forget what they have just heard")
    must("remark 10." not in told, "they remember every word others say to each other")
    b = next(b for b in v.buildings if b["p"] >= 1 and v.building_id(b) in v.act_job(p, L)[1])
    b["ready"] = 8.0
    must(f"{v.building_id(b)} (finished an hour ago)" in v.act_job(p, L)[1], "nobody can see that something has just been finished")
    b["ready"] = -30
    must("(finished" not in v.act_job(p, L)[1], "old houses are still news")
    return bad


def in_the_open():
    """A recording can say at any moment whom its clock is waiting for, how far that request has got, and how long it has taken."""
    bad, out, go, got = [], tempfile.mkdtemp(), threading.Event(), []
    must = lambda ok, what: None if ok else bad.append(what)
    m = model.Model("qwen", out)

    def answer(system, prompt, effort):
        model.stage("thinking")
        if "Cob" in prompt:
            if not got:
                got.append(1)
                raise model.Offline("gone")
            go.wait(5)
        return json.dumps({"do": "rest"}), 1
    m.call, m.retry = answer, .4
    job = lambda who, kind="act", effort="none": ("", f"YOU ARE {who}, 30.\nKIND:{kind}", effort, lambda d: d)
    try:
        one, two, three = m.start(job("Edda")), m.start(job("Cob")), m.start(job("Maren", "digest"))
        m.collect(one)
        until = lambda ok: next((r for _ in range(60) if ok(r := m.waits()) or time.sleep(.05)), m.waits())
        rows = until(lambda r: r and r[0]["at"] == "offline")
        must([r["who"] for r in rows] == ["Cob"] and rows[0]["at"] == "offline", f"nobody can see that the desktop is out of reach: {rows}")
        m.follow(12.5)
        t = threading.Thread(target=m.collect, args=(two,))
        t.start()
        rows = until(lambda r: r and r[0]["holds"] and r[0]["at"] == "thinking")
        must(rows and rows[0]["holds"] and rows[0]["at"] == "thinking" and rows[0]["what"] == "what to do next", f"it doesn't say whom the clock waits for: {rows}")
        time.sleep(1.2)
        with open(os.path.join(out, "waits.json")) as f:
            d = json.load(f)
        must(d["hour"] == 12.5 and d["open"][0]["who"] == "Cob", f"it isn't written down for the page: {d}")
        go.set()
        t.join(5)
        must(not m.waits(), f"answered questions stay on the list: {m.waits()}")
        m.unfollow()
        must(not os.path.exists(os.path.join(out, "waits.json")), "a finished recording still says that it is waiting")
    finally:
        go.set()
        m.unfollow()
        shutil.rmtree(out, ignore_errors=True)
    return bad


def stuck_qwen():
    """A model that hangs with every slot busy is told from one that is only slow."""
    bad, p = [], jobs.Pulse()
    must = lambda ok, what: None if ok else bad.append(what)
    at = lambda *n: [{"id": i, "id_task": 7 + i, "is_processing": True, "next_token": [{"n_decoded": k}]} for i, k in enumerate(n)]
    must(p.see(at(0, 0), 100) == 0 and p.see(at(0, 0), 120) == 0, "a few seconds count as stuck")
    must(p.see(at(0, 0), 160) == 60, "nobody notices that nothing moves")
    must(p.see(at(0, 3), 170) == 0 and p.see(at(0, 9), 210) == 0, "a slow answer counts as stuck")
    must(p.see([{**s, "is_processing": False} for s in at(0, 9)], 300) == 0 and p.see([], 400) == 0, "a model with nothing to do counts as stuck")
    must(p.see([{"id": 0, "is_processing": True}], 500) == 0 and p.see([{"id": 0, "is_processing": True}], 600) == 0, "a desktop that doesn't count words counts as stuck")
    return bad


def sharing_qwen():
    """What the start page says is what the programs do: whoever is paused waits, and whoever goes first gets the next free slot."""
    import tempfile
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    with tempfile.TemporaryDirectory() as d:
        me, other, world = (jobs.Desk(d, os.getpid()) for _ in range(3))
        me.kind, me.name, other.kind, other.name, world.kind, world.name = "recording", "record9", "tests", "duel", "world", "floor9"
        fresh = lambda: [setattr(q, "read", 0.0) for q in (me, other, world)]
        must(not me.paused() and not me.give_way() and jobs.running(d) == [], "somebody waits although nobody asked for it")
        jobs.order("pause", "record9", d), jobs.order("pause", "world", d), fresh()
        must(me.paused() and not other.paused(), "the wrong one is paused")
        must(not world.paused(), "a world somebody walks around in stands still without saying so")
        done = []
        t = threading.Thread(target=lambda: (me.hold(), done.append(1)), daemon=True)
        t.start(), time.sleep(.4)
        must(not done and me.held() > .3, "whoever is paused carries on")
        jobs.order("resume", "record9", d), t.join(3)
        must(done and not me.paused(), "nobody carries on after a pause")
        was = me.held()
        time.sleep(.1)
        must(me.held() == was, "time goes on being counted as a pause")
        jobs.order("first", "tests", d), fresh()
        must(not me.give_way(), "a slot stays empty for somebody who needs none")
        with other.asking("quick") as seated:
            must(me.give_way() and not other.give_way() and not me.give_way("large"), "whoever goes first has to wait like the others")
            row = jobs.board({"quick": [8, 3], "large": [2, 0]}, ["record8"], 4, d)
            must([(j["key"], j.get("waiting"), j["controls"], j["first"], j["inline"]) for j in row["jobs"]] == [("tests", 1, True, True, 4), ("record8", None, False, False, 0), ("world", 0, True, False, 0)] and row["others"]["quick"] == 3, f"the list is wrong: {row}")
            seated()
            must(not me.give_way() and other.n["quick"] == [1, 0], "somebody who has a slot still holds others up")
        must(other.n["quick"] == [0, 0] and len(other.done) == 1, "a request that is over still counts")
        try:
            with other.asking("quick"):
                raise OSError
        except OSError:
            pass
        must(other.n["quick"] == [0, 0] and len(other.done) == 1, "a request that failed still counts")
        jobs.write(os.path.join(d, "999999999.json"), {"pid": 999999999, "key": "tests", "n": {"quick": [0, 5]}, "at": time.time()})
        must(not me.give_way() and not os.path.exists(os.path.join(d, "999999999.json")), "a program that is gone still holds others up")
        jobs.order("pause", "tests", d)
        must(jobs.orders(d) == {"paused": ["world", "tests"], "first": None}, "somebody is first and paused at once")
        many = [threading.Thread(target=jobs.order, args=("pause", f"record{n}", d)) for n in range(12)]
        [t.start() for t in many], [t.join() for t in many]
        must(len(jobs.orders(d)["paused"]) == 14, "a click gets lost when another one comes at the same moment")
    return bad


def catching_up():
    """Whoever goes after somebody on the move heads for where their paths meet, looks up every few steps, and never walks right past them."""
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.lives, v.animals = True, "test", {}, []
    p, q = v.people[0], v.people[1]
    x, y = int(v.fire[0]), int(v.fire[1]) + 4
    can = v.reachable()
    row = next(j for j in range(y, y + 30) if all((i, j) in can and v.clear(x + .5, j + .5, i + .5, j + .5) for i in range(x - 14, x + 15))) + .5
    def after(way, pace, haste=1.7, sees=None):
        """How long p, in the middle, needs to reach q, who walks along the row."""
        a, b = way
        v.legs[q.id] = [[1.0, 1.0 + abs(b - a) / pace, "walk", [x + a, row, x + b, row], "Walking"], [1.0 + abs(b - a) / pace, 9.0, "stand", [x + b, row], "Standing"]]
        q.x, q.y, q.t = x + b, row, 1.0 + abs(b - a) / pace
        p.x, p.y, p.t, p.haste = x + .5, row, 1.0, haste
        v.legs[p.id] = [[0, 1.0, "stand", [p.x, p.y], "Standing"]]
        g = v.walk_up(p, q, 2.7, "Going there")
        while True:
            try:
                next(g)
            except StopIteration as e:
                must(p.haste == haste, "somebody who is running drops back to a walk")
                p.haste = 1
                return p.t - 1 if e.value else None
    took = after((13, -13), 30)
    must(took and took < .22, f"two people walking straight at each other take {took} hours to meet")
    took = after((3.5, 13), 30)
    must(took and took < .4, f"a runner takes {took} hours to catch up with somebody walking away close by")
    took = after((13, 9), 30, 1)
    must(took and took < .5, f"somebody who has stopped is reached after {took} hours")
    q.wild, q.x, q.y, q.t = True, x + .5, row, 1.0  # the last they know of it is far off, and it comes back along the same way
    v.legs[q.id] = [[0, 9.0, "stand", [x + 1.5, row], "Standing"]]
    p.x, p.y, p.t, p.last_seen = x - 12, row, 1.0, {q.id: (x + 13, row, .9)}
    g = v.look_there(p, q, (x + 13, row), "Looking")
    try:
        while True:
            next(g)
    except StopIteration:
        must(p.x < x + 3, "somebody walks right past the one they are looking for")
    p.goals = []
    must("drop" not in v.aims_of(p, 1.0, ["Maren"]), "somebody without goals is told to drop one")
    p.goals = [{"id": 1, "what": "fetch water", "for": "Maren", "t": .5, "seen": .5}]
    said = v.aims_of(p, 1.0, ["Maren"])
    must("add it as a new goal" in said and "no longer needed" in said, "when somebody speaks to them, they are only told about taking goals on, not about dropping them")
    return bad


def eye_rules():
    """People find each other where they expect them, watch what they mean to watch, see where a finger points, and can check a block by looking."""
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.lives, v.animals = True, "test", {}, []
    def run(g):
        while True:
            try:
                next(g)
            except StopIteration as e:
                return e.value
    p, q = v.people[0], v.people[1]
    for w in v.people:
        w.x, w.y, w.t = v.fire[0], v.fire[1] + 3, 1.0
    want = lambda who, what=None: {"who": who, "what": what, "aim": "", "thought": "", "hours": .5}
    q.x, q.y = v.fire[0] + 34, v.fire[1] + 1
    can = v.reachable()
    q.x, q.y = min(((x + .5, y + .5) for x, y in can), key=lambda c: math.dist(c, (q.x, q.y)))
    t = p.t
    how = run(v.act_go(p, Life(False), want(q.name, "34 steps east"), q, 9))
    must(how.startswith("You went to"), f"{q.name} isn't found in the direction they were told: {how}")
    must(p.t - t < 2.5, f"it took {p.t - t:.1f} hours to walk 34 steps to somebody")
    p.x, p.y = v.fire[0], v.fire[1] + 3
    p.last_seen = {q.id: (q.x, q.y, p.t, "saw")}
    must(v.where_to_look(p, q)[0][0] == (q.x, q.y), "nobody looks where they last saw somebody")
    p.goals = [{"id": 1, "what": f"talk to {q.name}", "for": None, "t": p.t, "seen": p.t}]
    line = " ".join(v.unseen_lines(p, p.t, [], v.out_of_sight(p, p.t, [], [])))
    must(q.name in line and "steps east" in line, f"they don't know where they last saw {q.name}: {line!r}")
    p.goals = []
    v.set_up_camp(p.t, near=(p.x + 40, p.y))
    g = v.goblins()[0]
    g.x, g.y = p.x + 60, p.y
    p.last_seen = {g.id: (p.x + 9, p.y, p.t)}
    must("9 steps east" in " ".join(v.unseen_lines(p, p.t, [], v.out_of_sight(p, p.t, [], []))), "a goblin that has gone behind a house is forgotten")
    must(v.goblin_meant({"do": "go", "who": "the goblin"}, [], p)["who"] == g.name, '"the goblin" means nobody once it is out of sight')
    v.band = None
    v.people = [w for w in v.people if not w.wild]
    far = next((w for w in v.people if w is not p and w.role == "farmer" and not w.wild), None)
    if far and v.fields:
        p.last_seen = {}
        line = " ".join(v.unseen_lines(p, p.t, [], v.out_of_sight(p, p.t, [], [f"Edda says to you: \"Fetch {far.name}.\""])))
        must("often works in the fields" in line and "lives " in line, f"nobody knows where a neighbour lives and works: {line}")
        must(any(w == "in the fields" for _, w in v.where_to_look(p, far)), "a farmer isn't looked for in the fields")
        must(not v.unseen_lines(p, p.t, [], v.out_of_sight(p, p.t, [], [])), "people are told about somebody nobody spoke of")
    # watching lasts as long as they chose
    q.x, q.y, q.t = p.x + 5, p.y, p.t
    t = p.t
    how = run(v.act_watch(p, Life(False), want(q.name), q, p.t + .5))
    must(how.startswith(f"You watched {q.name}") and abs(p.t - t - .5) < .15, f"half an hour of watching somebody took {p.t - t:.2f} hours: {how}")
    # what is said about a block can be checked
    b = v.lay_out("cottage", 0, beside=(v.fire[0] - 30, v.fire[1] + 14))
    b["seen"] = True
    no = v.block_numbers(b)
    first = next(j for j in b["todo"])
    n = no[tuple(first)]
    must("is still missing" in " ".join(v.block_lines(p, [b], [f'Cob says: "Block {n} is in place."'])), "a missing block isn't seen to be missing")
    b["todo"].remove(first)
    q.laying = b["id"], tuple(first)
    must(f"being put in place by {q.name}" in " ".join(v.block_lines(p, [b], [f"Cob says: \"Block {n} is missing!\""])), "a block somebody is laying counts as in place")
    must(f"{q.name} is working on block {n} right now" in v.pick_blocks(p, b, f"block {n}"), "whoever picks a block somebody is laying isn't told so")
    todo, b["todo"] = b["todo"], []
    must(f"{q.name} is putting block {n} in place" in v.how_far(b), "nobody is told who does the last block")
    b["todo"], q.laying = todo, None
    v.build_piece(b, first, 0)
    must("is in place" in " ".join(v.block_lines(p, [b], [f'Cob says: "Block {n} is missing!"'])), "a block that is there isn't seen to be there")
    must(not v.block_lines(p, [b], ['Cob says: "We need 9 more hours."']), "numbers that aren't blocks count as blocks")
    return bad


def field_rules():
    """Where there is no field yet, whoever wants to farm marks one out, and then others can sow it."""
    s = Scene("newfield", "", "", "", {"Torvald": (0, 4)}, 8, lambda s: [("A field is marked out", s.did("Torvald", "You marked out a new field"))], before=bare, script={"Torvald": [(None, do("farm", None, "mark out a field 20 steps east", hours=4)), ("always", do("farm", None, None, hours=4))]})
    got = play(s, name="test-newfield")
    shutil.rmtree(os.path.join(ROOT, "test-newfield"))
    return [c["text"] + ": no" for c in got["checks"] if c["t"] is None]


def naming_rules():
    """The way villagers really put it gets them where they mean to go, and gives them what they mean to build."""
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.lives, v.animals = True, "test", {}, []
    p = v.people[0]
    p.x, p.y, p.t = v.fire[0], v.fire[1] + 3, 1.0
    hall = v.lay_out("hall", 0, beside=(v.fire[0] - 32, v.fire[1] + 14))
    for job in hall["todo"]:
        v.build_piece(hall, job, 0)
    hall["todo"], hall["p"], hall["seen"] = [], 1, True
    for said in ("hall east side kitchen", "a kitchen on the east side of the hall", "kitchen wall block 1 to hall on east side"):
        no, new = v.plan_site(p, said)
        must(new and new["kind"] == "kitchen" and new["host"] is hall and new["named"] == [hall["id"]], f'"{said}" doesn\'t add a kitchen to the hall: {no or new}')
    no, new = v.plan_site(p, "another hall")
    must(new and new["kind"] == "hall", f"nobody can build a second hall any more: {no}")
    if new := v.plan_site(p, "a kitchen on the east side of the hall")[1]:
        v.start_site(p, new, {**design.read("room")({"wide": 5, "deep": 4, "walls": "timber", "floor": "planks", "roof": "thatch", "side": "east"}), "building": 0})
        must(v.buildings[-1].get("of") == hall["id"], "the kitchen goes on another building than the one they named")
    def go(who, what):
        g = v.act_go(p, Life(False), {"who": who, "what": what, "aim": "", "thought": ""}, None, 9)
        while True:
            try:
                next(g)
            except StopIteration as e:
                return e.value
    door = v.door_of(v.buildings[-1])
    for who, what in (("the marked lines", ""), ("the building site", "2 steps south"), (None, "the foundation")):
        said = go(who, what)
        must(math.hypot(p.x - door[0], p.y - door[1]) < 4, f"{who or what} isn't found: {said}")
        go("the fire", "")
    said = go("the timber pile", "20 steps north-west")
    store = v.buildings[6]
    must(math.hypot(p.x - store["x"] - store["w"] / 2, p.y - store["y"] - store["d"]) < 8, f"the timber pile isn't found: {said}")
    b = v.buildings[-1]  # half a kitchen
    for what, ok in (("north wall", lambda: p.y < b["y"] + 1), ("the south wall", lambda: p.y > b["y"] + b["d"] - 1.5), ("the west side of the kitchen", lambda: p.x < b["x"] + 1.5), (f"north wall, block {next(k for j, k in v.block_numbers(b).items() if j[0] == 'wall' and j[2] == b['y'])}", lambda: p.y < b["y"] + 2)):
        go(None, "the fire")
        said = go(None, what)
        must(ok() and b["x"] - 3 < p.x < b["x"] + b["w"] + 3 and b["y"] - 3 < p.y < b["y"] + b["d"] + 3, f"{what} isn't found: {said} {p.x, p.y}")
    must(v.wall_spot(p, "the west side of the village") is None and v.wall_spot(p, "20 steps north") is None, "a side of the village is taken for a wall")
    x, y = v.free_spot(p, v.fire[0] + 26, v.fire[1] + 22)  # a solid tower of nine blocks, which nobody may be walled into
    x, y = next((i, j) for i in range(int(x) - 12, int(x) + 13) for j in range(int(y) - 12, int(y) + 13) if all(v.cost[j + b][i + a] and (i + a, j + b) in v.reachable() for a in range(-2, 5) for b in range(-2, 5)))
    tower = {"id": len(v.buildings), "kind": "tower", "x": x, "y": y, "w": 3, "d": 3, "p": 0, "seen": True, "total": 9, "placed": 0, "stock": 20, "front": (x + 1.5, y + 4.6), "door": (x + 1, y + 3), "by": p.id,
             "todo": [("wall", x + i, y + j, "stone") for i, j in ((0, 0), (1, 0), (2, 0), (2, 1), (2, 2), (1, 2), (0, 2), (0, 1), (1, 1))]}
    v.buildings.append(tower)
    p.site, p.only, p.part = tower["id"], None, None
    p.x, p.y = x + 1.5, y + 1.6
    for job in v.do_build(p, p.t + 12, 0):
        must((int(p.x), int(p.y)) in v.reachable() or len(tower["todo"]) > 1, "somebody builds a tower around themselves")
    must(tower["p"] == 1 and (int(p.x), int(p.y)) in v.reachable(), f"a builder ends up shut in: {p.x - x, p.y - y}, {tower['p']}")
    v.buildings.remove(tower)
    for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1), (0, -1), (0, 1), (-1, 0), (1, 0)):  # the way it was with the castle: eight blocks round somebody
        v.cost[y + 1 + b][x + 1 + a] = 0
    v.cost[y + 1][x + 1], v.reach = 1, None
    v.paths.clear()
    p.x, p.y = x + 1.5, y + 1.6
    said = go(None, "the fire")
    must(math.dist((p.x, p.y), v.fire) < 8, f"somebody who is walled in stays there for ever: {said}")
    must("finished: north wall" in v.how_far({**hall, "todo": [j for j in hall["no"] if j[0] == "wall" and v.side_of(hall, j) != "north"]}) if hall.get("no") else True, "nobody is told which walls are finished")
    must("You can only walk to" in go(None, "xyzzy"), "whoever names a place that doesn't exist isn't told what there is")
    return bad


def hand_rules():
    """The player can work with their own hands: what is within reach has a button, and it is done by the same rules as for everybody else."""
    from village import Village
    bad, must = [], lambda ok, what: None if ok else bad.append(what)
    v = LiveVillage(5, strangers=False)
    v.drive, v.legs, v.sunrise = True, {p.id: [] for p in v.people}, 0.0
    me = next(p for p in v.people if p.name == "Garrick")
    v.lives, v.line, v.order, v.me = {p.id: Life(False) for p in v.people}, [], 0, me.id
    me.t, me.pack, me.bag, v.taken = 1.0, {}, "backpack", set()
    must(v.player is me, "nobody is at the keyboard")
    v.weather = {**v.weather, "sky": "clear"}
    def stand(x, y):
        me.x, me.y = x, y
        v.look(me, x, y, 1.0)
        return {j[0]: j for j in v.jobs(1.0)}
    def work(job, most=9):
        """Carry it out without the clock."""
        L = v.lives[me.id]
        g = v.carry_out(me, L, {"do": job[0], "who": None, "what": job[1], "hours": job[2], "loud": "normal", "thought": ""})
        while True:
            try:
                next(g)
            except StopIteration as e:
                return e.value
    v.host = None
    for kind, do in (("oak", "wood"), ("iron ore", "mine")):
        i = min((i for i, o in enumerate(v.objects) if o["k"] == kind), key=lambda i: math.hypot(v.objects[i]["x"] - v.fire[0], v.objects[i]["y"] - v.fire[1]))
        got = stand(*v.beside(v.objects[i]))
        must(do in got, f"no button for {kind}: {list(got)}")
        if do in got:
            how = work(got[do])
            must(v.changed.get(int(got[do][1].split()[-1]) - 1) == "tree stump" if do == "wood" else me.pack.get("iron"), f"{do} by hand came to nothing: {how}")
    y = int(v.fire[1])
    x = next(x for x in range(int(v.world["river"][y]) - 8, 400) if v.terrain[y][x + 1] == 1 or v.terrain[y][x + 1] == __import__("world").SHALLOW)
    got, t = stand(x + .5, y + .5), me.t
    must("fish" in got, f"no button for fishing at the river: {list(got)}")
    if "fish" in got:
        how = work(got["fish"])
        must(.9 < me.t - t < 1.6 and me.pack.get("fish"), f"an hour of fishing took {me.t - t:.1f} hours and brought {me.pack}: {how}")
    must("fish" not in stand(*v.fire) and "mine" not in stand(*v.fire), "you can fish or mine at the village fire")
    v.buildings[6]["goods"] = {"iron": 3.0}
    got = stand(*v.door_of(v.buildings[7]))
    must("craft" in got, f"no button for making things in the workshop: {list(got)}")
    must(not v.jobs(1.0) or v.do_job("mine", "iron ore 99999", 1.0), "a button that isn't there still works")
    v.weather = {**v.weather, "sky": "storm"}
    must(not {"wood", "fish", "mine", "farm"} & set(stand(x + .5, y + .5)), "you can work outside in a storm")
    return bad


def loss_rules():
    """The dead stay part of the lives of those who knew them, a rotting body makes people ill, and trips last as long as somebody chose."""
    from village import Village
    bad, must = [], lambda ok, what: None if ok else bad.append(what)
    def fresh(seed=5):
        v = Village(seed, talks=0, choices=0, strangers=False)
        v.drive, v.run, v.sunrise, v.lives = True, "test", 0.0, {p.id: Life(False) for p in v.people}
        v.legs = {**v.legs, **{p.id: [] for p in v.people}}
        for p in v.people:
            p.t = 5.0
        for a in v.animals:
            v.legs[a["id"]] = [[0, 999, "stand", list(a["home"])[:2]]]
        return v
    v = fresh()
    q = next(p for p in v.people if p.partner and p.sex == "m")
    w = v.by_id(q.partner)
    friend, other = [p for p in v.people if p.age > 18 and p.home != q.home and not set(p.parents) & {q.id} and p.id not in q.parents][:2]
    friend.bonds[q.id], other.bonds[q.id] = [5, "he pulled you out of the river"], [1, ""]
    for p, x in ((friend, 60), (other, 63), (q, 0)):
        p.x, p.y = v.free_spot(p, v.fire[0] - x, v.fire[1] + 5)
    for p in v.people:
        if p not in (friend, other, q) and p.home != q.home:
            p.x, p.y = v.free_spot(p, v.fire[0] - 62, v.fire[1] + 4)
    must(not v.loss_line(w, 5), "they have lost somebody before anybody died")
    v.dies(q, 5.0, "bleeds to death")
    must(q.name in " ".join(v.loss_line(w, 6)) and "your husband" in v.brief(w, 6, []), f"a widow isn't told whom she lost: {v.loss_line(w, 6)}")
    must(not v.loss_line(friend, 6), "somebody far away knows of the death at once")
    v.word_of_death(24)
    line = " ".join(v.loss_line(friend, 24))
    must(q.name in line and "river" in line and "19 hours ago" in line, f"a close friend isn't told what they lost: {line!r}")
    must(not v.loss_line(other, 24), "somebody who barely knew them has lost them too")
    must("years ago" in " ".join(v.loss_line(w, 5 + 24 * 300)) and not v.loss_line(friend, 5 + 24 * 40), "losses don't grow old")
    b = v.remains[0]
    friend.bed = None
    friend.x, friend.y = b["x"] + 3, b["y"]
    must([v.foul_air(friend, t) for t in (10, 40, 300)] == [0, 1, 0], f"when a body is dangerous: {[v.foul_air(friend, t) for t in (10, 40, 300)]}")
    must("ill" in v.dead_news(friend, 40, [])[0] and "ill" not in v.dead_news(friend, 10, [])[0], "nobody is told that a rotting body makes people ill")
    b["grave"] = True
    must(not v.foul_air(friend, 40), "a buried body still makes people ill")
    b["grave"], sick = False, 0
    for p in v.people:
        p.bed = (b["x"], b["y"])
    for n in range(12):
        v.night(24.0 + 0 * n)
        sick = max(sick, sum("rotting" in e["text"] for e in v.events))
    must(sick >= 3, f"only {sick} fell ill in twelve nights next to a rotting body")

    def trip(job, what, hours, seed=5):
        """How long it really took, and what came of it."""
        v = fresh(seed)
        p = next(p for p in v.people if p.name == "Garrick")
        g = v.carry_out(p, v.lives[p.id], {"do": job, "who": None, "what": what, "hours": hours, "loud": "normal"})
        while True:
            try:
                next(g)
            except StopIteration as e:
                return p.t - 5, e.value or ""
    for hours in (1, 3):
        took, how = trip("explore", "", hours)
        must(hours * .4 < took < hours + 1 and "nothing you could do" not in how, f"exploring for {hours} hours took {took:.1f}: {how}")
    took, how = trip("hunt", "deer", 3)
    must(1.2 < took < 9 and "nothing you could do" not in how, f"hunting for 3 hours took {took:.1f}: {how}")
    return bad


def spirit_rules():
    """What is around people and what they have done makes them a little stronger or weaker, and they are told why. Nobody can pile it up."""
    from village import Village
    bad, must = [], lambda ok, what: None if ok else bad.append(what)
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.sunrise, v.lives = True, "test", 0.0, {}
    v.legs = {**v.legs, **{p.id: [] for p in v.people}}
    p, q, o = [w for w in v.people if w.age >= 20 and w.role != "fighter"][:3]
    for w, x in ((p, 0), (q, 5), (o, 2)):
        w.x, w.y = v.free_spot(w, v.fire[0] + x, v.fire[1] + 5)
        w.t = 5.0
    p.partner = q.partner = o.partner = None
    line = lambda w, t: v.spirits_line(w, t)
    must(not line(p, 5) and v.vigour(p) == 1, "somebody is in high or low spirits for no reason")
    v.deed(p, 5.0, "gift", f"gave {q.name} bread", q)
    one = v.spirit(p, 5)
    for i in range(20):
        v.deed(p, 5.0 + i / 100, "gift", f"gave {q.name} bread", q)
    must(one == v.spirit(p, 5.5) == 1 and "good spirits" in line(p, 5.5) and q.name in line(p, 5.5), f"handing out bread all day keeps lifting them: {v.spirit(p, 5.5)}, {line(p, 5.5)}")
    must(not line(p, 40), "a gift lifts somebody for ever")
    v.deed(o, 5.0, "rob", f"took the bread from {q.name} by force", q)
    must("low spirits" in line(o, 6) and "weaker" in line(o, 6) and v.vigour(o) < 1, f"robbing somebody weighs nothing: {line(o, 6)}")
    p.marks = o.marks = {}
    q.began = {p.id: 5.0}
    v.deed(p, 5.0, "kill", f"killed {q.name} in a fight", q)
    must(not p.marks, "defending yourself weighs on you")
    v.dies(q, 5.0, "falls over")
    must(not line(p, 5.5), "a body weighs on people the moment somebody dies")
    must("middle of the village" in line(p, 9), f"a body in the square bothers nobody: {line(p, 9)}")
    must("rotting" in line(p, 40) and v.spirit(p, 40) == -2, f"a rotting body bothers nobody: {line(p, 40)}")
    p.t = 40.0
    weak = v.brawn(p), v.eff(p, "farm")
    v.remains[0]["grave"] = True
    must(not line(p, 40) and v.brawn(p) > weak[0] and v.eff(p, "farm") > weak[1], "burying the body doesn't take the weight off")
    must(weak[0] / v.brawn(p) > .85, "low spirits make too much of a difference")
    v.deed(p, 40.0, "bury", f"buried {q.name}", q)
    must("good spirits" in line(p, 41) and "buried" in line(p, 41), f"burying somebody lifts nobody: {line(p, 41)}")
    must(not any(c.isdigit() for c in line(p, 40.1)), "they are told a score")
    return bad


def talk_rules():
    """A plan that has been carried out is forgotten, and people are told when somebody says the same thing over and over."""
    from drive import Life, said_before
    from village import Village
    bad, must = [], lambda ok, what: None if ok else bad.append(what)
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.host, v.lives, v.run, v.sunrise = True, None, {}, "test", 0.0
    p, q, o = [w for w in v.people if w.age >= 20][:3]
    L = v.lives[p.id] = Life(False)

    def choose(**c):
        v.settle(p, L, {**BLANK, "goal": None, **c}, 1.0)
        return p.aim
    p.aim = f"ask {q.name} what she found"
    must(choose(do="say", who=o.name, what="Hello.") != "", "a word to somebody else makes them forget their plan")
    must(choose(do="say", who=q.name, what="What did you find?") == "", "they still plan to ask what they have just asked")
    p.aim = "fetch water"
    must(choose(do="rest") == "", "a plan outlives what they did instead")
    must(choose(do="rest", aim="look for Pip.") == "look for Pip", "a new plan isn't kept")
    a, b = 'You said to Isolde: "Do you want the red apples from this basket?"', 'You said to Isolde: "Do you want the red apples and pears from this basket?"'
    got = said_before([a, 'Isolde says to you: "Only the pears, please."', b, 'Isolde says to you: "My brother keeps two goats."'])
    must(got[2].endswith("You have said much the same once before.") and got[0] == a and got[3].endswith('two goats."'), f"repeating yourself isn't pointed out: {got}")
    must(said_before([a, a])[1] == a, "an exact repeat is counted twice")
    must("Isolde has said much the same" in said_before(['Isolde says to everyone: "The granary is empty, we need food."', 'Isolde shouts to everyone: "The granary is empty and we need food now."'])[1], "somebody else repeating themselves isn't noticed")
    must(said_before(['Pip says to you: "Come to the fire, please."', 'Bram says to you: "Come to the fire, please now."'])[1].endswith('now."'), "two people saying the same count as one")
    return bad


def skill_rules():
    """People get better at fighting by fighting, a little at a time, and never by beating somebody who can't fight back."""
    from drive import Life
    from village import Village
    bad, must = [], lambda ok, what: None if ok else bad.append(what)
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.sunrise = True, "test", 0.0
    v.lives = {p.id: Life(False) for p in v.people}
    p, q = [w for w in v.people if w.role == "farmer" and w.age >= 20][:2]
    pro = next(w for w in v.people if w.role == "fighter")
    for n, w in enumerate((p, q, pro)):
        w.x, w.y, w.t = v.fire[0] + n, v.fire[1] + 5, 5.0
    v.legs = {**v.legs, **{w.id: [[0, 99, "stand", [w.x, w.y], ""]] for w in v.people}}
    must(v.fights(p) == 0 and v.gained(pro) == 0 and "good at fighting" in v.brief(pro, 5.0, [], "") and "fighting" not in v.brief(p, 5.0, [], "").split("You remember")[0], "people start out with the wrong idea of how well they fight")
    for n in range(12):
        q.health = p.health = 100
        v.blow(p, q, 5.0)
        p.down = q.down = 0
    few = v.fights(p)
    must(.15 < few < .45 and "some practice in fighting" in v.brief(p, 5.0, [], ""), f"a dozen blows teach the wrong amount: {few}")
    q.down = 9.0
    v.toughen(p, q)
    must(v.fights(p) == few, "beating somebody who lies on the ground teaches fighting")
    q.down = 0
    for n in range(500):
        v.toughen(p, q)
    must(.9 < v.fights(p) <= 1, f"practice has no end: {v.fights(p)}")

    def damage(level):
        p.trained, lost = {"fighting": level}, 0
        for n in range(1500):
            p.health = q.health = 100
            p.arms, q.arms, q.trained, q.down = [], [], {}, 0
            v.blow(p, q, 5.0)
            lost += 100 - q.health
            p.trained = {"fighting": level}
        return lost
    weak, strong = damage(0), damage(.9)
    must(1.15 < strong / weak < 1.6, f"practice makes too little or too much of a difference: {strong / weak:.2f}")
    return bad


def holding_rules():
    """When two people talk about a thing one of them has, both are told who has it. Handing it over is still something they have to do."""
    from drive import Life
    from village import Village
    bad, must = [], lambda ok, what: None if ok else bad.append(what)
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.sunrise, v.host, v.convs, v.piece = True, "test", 0.0, None, [], None
    v.lives = {p.id: Life(False) for p in v.people}
    p, q = [w for w in v.people if w.age >= 20][:2]
    for n, w in enumerate((p, q)):
        w.x, w.y, w.t, w.pack, w.bag, w.arms = v.fire[0] + n * 2, v.fire[1] + 5, 5.0, {}, None, []
    v.legs = {w.id: [[0, 99, "stand", [w.x, w.y] if w in (p, q) else [2.5, 2.5], ""]] for w in v.people}
    must(v.who_holds(p, q, "Here is your hoe.") == [], "somebody has a hoe that isn't there")
    p.pack = {"hoe": 1}
    must(v.who_holds(p, q, "Here is your hoe. Take it.") == [("hoe", p)], "nobody is told who has the hoe")
    must(v.who_holds(q, p, "Where is my hoe?") == [("hoe", p)], "asking for the hoe doesn't say who has it")
    must(v.who_holds(p, q, "Nice weather today.") == [], "the hoe comes up when nobody speaks of it")
    q.bag = "basket"
    must(v.who_holds(p, q, "Give me the basket for the hoe.") == [("hoe", p), ("basket", q)], f"a swap in words is told wrongly: {v.who_holds(p, q, 'Give me the basket for the hoe.')}")
    L, said = v.lives[p.id], ""
    g = v.act_say(p, L, {**BLANK, "do": "say", "what": "Here is your hoe. Take it."}, q, 9.0)
    try:
        while True:
            next(g)
    except StopIteration as e:
        said = e.value
    news = " ".join(str(n) for n in v.lives[q.id].news)
    must(said.endswith("The hoe is with you."), f"whoever says it isn't told that they still have it: {said}")
    must(f"The hoe is with {p.name}." in news, f"whoever hears it isn't told who has it: {news}")
    must(p.pack.get("hoe") == 1, "words alone moved the hoe")

    def take(who, what):
        p.pack, p.x, p.y, p.t = {}, v.fire[0], v.fire[1] + 5, 6.0
        g = v.act_take(p, L, {**BLANK, "do": "take", "what": what}, who, 12.0)
        try:
            while True:
                next(g)
        except StopIteration as e:
            return e.value
    for who, what in ((q, "my basket"), (q, "food"), (None, "granary door handle"), (None, "wooden chest 25")):
        got = take(who, what)
        must(not p.pack and "You took" not in got, f"whoever wants to take {what} from {who.name if who else 'nobody'} comes back with something else: {got}")
    must("only becomes yours if" in take(q, "my basket") and q.bag == "basket", "a basket changes hands without its owner")
    for what in ("", "food", "two days of food", "bread", "firewood", "three days of supplies"):
        must("You took" in (got := take(None, what)), f"nobody can fetch {what or 'food without a word'} any more: {got}")
    return bad


def goods_rules():
    """Tools make their owner quicker, metal takes iron, anything small can be made, and a swap happens as a whole or not at all."""
    from goods import thing_called
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.lives, v.animals, v.sunrise = True, "test", {}, [], 0
    def run(g):
        while True:
            try:
                next(g)
            except StopIteration as e:
                return e.value
    p, q, o = [w for w in v.people if w.age >= 20][:3]
    def stand(x=0, y=5):
        now = max(5.0, *(w.t for w in (p, q, o)))
        for w, i in ((p, 0), (q, 1.5), (o, 6)):
            w.x, w.y, w.t = *v.free_spot(w, v.fire[0] + x + i, v.fire[1] + y), now
            v.legs[w.id] = [[w.t - 1, w.t, "stand", [w.x, w.y], ""]]
    stand()
    act = lambda w, job, who=None, what=None, hours=1.0: run(v.carry_out(w, v.lives.get(w.id), {"do": job, "who": who, "what": what, "hours": hours, "loud": "normal"}))
    for w in (p, q, o):
        w.arms, w.arrows, w.bag, w.skill = (), 0, None, 1
        v.pack(w).clear()
    v.lives = {w.id: Life(False) for w in (p, q, o)}
    store = v.buildings[6]
    store["goods"] = {"iron": 2.0}
    # making things, bit by bit
    got = act(p, "craft", None, "a hoe", 1.0)
    must("began a hoe" in got and "hoe" not in p.pack and store["goods"]["iron"] == 1, f"a hoe is finished too soon, or takes no iron: {got}")
    got = act(p, "craft", None, "the hoe", 1.0)
    must(p.pack.get("hoe") == 1 and store["goods"]["iron"] == 1, f"what was begun can't be finished: {got}")
    must(v.handy(p, "farm") < 1 and v.handy(q, "farm") == 1, "a hoe is of no use")
    act(p, "craft", None, "an axe", 2.0)
    must("axe" in p.arms and v.handy(p, "wood") < 1 and store["goods"]["iron"] < 1, "an axe takes no iron, or is of no use")
    t, got = p.t, act(p, "craft", None, "a hammer", 2.0)
    must("iron ore" in got and "hammer" not in p.pack and p.t - t < .3, f"somebody spends hours on metal without any iron: {got}")
    got = act(p, "craft", None, "a small wooden horse for Tansy", 1.0)
    must(p.pack.get("small wooden horse") == 1, f"nobody can make what isn't in a list: {got}")
    must("something to build" in act(p, "craft", None, "a table", 1.0), "furniture ends up in a pocket")
    for w, k in (("mend tools", ""), ("a flute out of willow", "flute"), ("three clay bowls", "clay bowl"), ("some bread", ""), ("carve a toy sword", "toy sword")):
        must(thing_called(w)[0] == k, f"'{w}' is called {thing_called(w)}")
    # leaving, taking, giving
    must("hoe" in act(p, "put", None, "the hoe") and store["goods"].get("hoe") == 1 and "hoe" not in p.pack, "a hoe can't be left in the granary")
    must("hoe" in act(q, "count"), "nobody sees what lies in the granary")
    must("hoe" in act(q, "take", None, "the hoe") and q.pack.get("hoe") == 1, "a hoe can't be taken from the granary")
    must("none here" in act(q, "take", None, "a pickaxe"), "somebody who wants a pickaxe is given something else")
    stand()
    act(q, "give", p.name, "my hoe")
    must(p.pack.get("hoe") == 1 and "hoe" not in q.pack, "a hoe can't be given away")
    must("a hoe" in v.in_arms(p) and "small wooden horse" in v.in_arms(p), "nobody can see what somebody has in their hands")
    v.legs[p.id][-1][1] = max(v.legs[p.id][-1][1], q.t)
    got = act(q, "use", None, "the hoe")
    must("You have no hoe" in got, f"somebody can use a hoe that somebody else has: {got}")
    must("hoe" in v.belongings(p) and "horse" in v.belongings(p), f"not everything shows: {v.belongings(p)}")
    # swapping
    q.pack["grain"] = 3.0
    stand()
    got = act(q, "trade", p.name, "two days of food for your hoe")
    must("agree" in v.goods_choices(p, p.t, []) and "offered you a swap" in " ".join(v.goods_news(p, p.t, ["agree"])), f"the offer doesn't arrive: {got}")
    must(p.pack.get("hoe") and q.pack["grain"] == 3, "something changes hands before anybody agrees")
    got = act(p, "agree")
    must(q.pack.get("hoe") == 1 and "hoe" not in p.pack and abs(p.pack.get("grain", 0) - 2) < .1 and abs(q.pack["grain"] - 1) < .1, f"the swap goes wrong: {got} {p.pack} {q.pack}")
    must("doesn't have" in act(q, "trade", p.name, "my hoe for your sword") and not v.offered(p, p.t), "somebody can be asked for what they haven't got")
    must("don't have" in act(q, "trade", p.name, "my sword for your axe"), "somebody can offer what they haven't got")
    must("both what you give" in act(q, "trade", p.name, "my hoe"), "half an offer counts as one")
    act(q, "trade", p.name, "my hoe for your axe")
    q.pack.pop("hoe")
    must("came to nothing" in act(p, "agree") and "axe" in p.arms, "a swap takes from one side only")
    p.pack["flute"], q.pack["bowl"] = 1, 1
    act(q, "trade", p.name, "my bowl for your flute")
    got = act(p, "trade", q.name, "the flute for the bowl")
    must(p.pack.get("bowl") == 1 and q.pack.get("flute") == 1, f"two people who offer each other the same swap don't get it: {got}")
    p.pack.pop("bowl")
    q.bag = "basket"
    act(p, "trade", q.name, "my axe for your basket")
    act(q, "agree")
    must("axe" in q.arms and p.bag == "basket" and not q.bag and not p.arms, "a basket and an axe can't be swapped")
    # taking by force
    p.tied = {"t": p.t, "by": q.id}
    act(q, "rob", p.name, "the wooden horse")
    must(q.pack.get("small wooden horse") == 1 and p.pack.get("grain"), f"a wooden horse can't be stolen on its own: {q.pack} {p.pack}")
    p.tied = None
    # iron
    v.taken = set()
    i = next(i for i, w in enumerate(v.objects) if w["k"] == "iron ore")
    p.pack.clear()
    p.x, p.y = v.free_spot(p, v.objects[i]["x"], v.objects[i]["y"] + 2)
    v.legs[p.id] = [[p.t - 1, p.t, "stand", [p.x, p.y], ""]]
    p.seen |= 1 << (int(v.objects[i]["y"]) * len(v.cost[0]) + int(v.objects[i]["x"]))
    must("mine" in v.goods_choices(p, p.t, []) and f"iron ore {i + 1}" in " ".join(v.goods_news(p, p.t, ["mine"])), "nobody knows where the iron is")
    t, got = p.t, act(p, "mine", None, f"iron ore {i + 1}", 3.0)
    slow = (p.t - t) / max(1, p.pack.get("iron", 0))
    must(p.pack.get("iron", 0) >= 2 and "lump" in got, f"no iron comes out of the ore: {got}")
    p.pack.clear()
    p.pack["pickaxe"] = 1
    t, got = p.t, act(p, "mine", None, None, 2.0)
    must(p.pack.get("iron") and (p.t - t) / p.pack["iron"] < slow * .7, f"a pickaxe is no quicker: {got}")
    must(v.right_job("forage", f"iron ore {i + 1}") == "mine", "the number of the ore doesn't say which job it is")
    p.pack.pop("iron")
    n = 0
    while v.changed.get(i) != "gone" and n < 20:
        act(p, "mine", None, f"iron ore {i + 1}", 4.0)
        p.pack.pop("iron", None)
        n += 1
    must(n < 20 and "nothing left" in act(p, "mine", None, f"iron ore {i + 1}"), "a piece of ore never runs out")
    return bad


def rob_rules():
    """Things can be taken from the living by force, arrows run out, a heavy load slows people down, and a number says which tree is meant."""
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)
    v = Village(5, talks=0, choices=0, strangers=False)
    v.drive, v.run, v.lives, v.animals = True, "test", {}, []
    def run(g):
        while True:
            try:
                next(g)
            except StopIteration as e:
                return e.value
    p, q, o = [w for w in v.people if w.age >= 20][:3]
    def stand():
        for w, x in ((p, 0), (q, 1.5), (o, 6)):
            w.x, w.y, w.t = *v.free_spot(w, v.fire[0] + x, v.fire[1] + 5), max(w.t for w in (p, q, o))
            v.legs[w.id] = [[w.t - 1, w.t, "stand", [w.x, w.y], ""]]
    p.t = 5.0
    stand()
    v.sunrise = 0
    act = lambda w, job, who=None, what=None, hours=1.0: run(v.carry_out(w, v.lives.get(w.id), {"do": job, "who": who, "what": what, "hours": hours, "loud": "normal"}))
    sees = lambda w: sorted(v.near(w.x, w.y, w.t, 24, (w.id,)), key=lambda k: k[1])
    for w in (p, q, o):
        w.arms, w.arrows = (), 0
        v.pack(w).clear()
    v.lives = {w.id: Life(False) for w in (p, q, o)}
    must("rob" not in v.force_choices(p, 5.0, sees(p)), "people can be robbed who have nothing")
    q.pack["grain"] = 2.0
    v.arm(q, 5.0, "axe", "armour")
    must("rob" in v.force_choices(p, 5.0, sees(p)), "somebody with an axe can't be robbed")
    q.tied = {"t": 5.0, "by": p.id}
    got = act(p, "rob", q.name, "everything")
    must("axe" in p.arms and "armour" in p.arms and p.pack.get("grain", 0) > 1.5 and not q.arms, f"somebody tied up keeps their things: {got}")
    must(any(e["key"].startswith("rob") for e in o.known.get(p.id, ())) and any("robbed" in m["text"] for m in q.mem), "nobody knows about the robbery")
    q.tied = None
    p.tied, p.arms = {"t": 5.0, "by": o.id}, ()
    told = lambda w, about: " ".join(v.known_lines(w, w.t, sees(w), []))
    must("still has it" in told(o, p), f"nobody can tell that the thief still has it: {told(o, p)}")
    v.hit_seen(o, p, o.t, True)
    must("who had robbed" in str(q.known.get(o.id)) and "hitting" not in str(q.known.get(o.id)), f"somebody who robs is said to have been hitting: {q.known.get(o.id)}")
    got = act(o, "rob", p.name, "the food")
    must(o.pack.get("grain", 0) > 1.5 and not any(e["key"].startswith("rob") for e in q.known.get(o.id, ())) and "took back" in str(q.known.get(o.id)), f"taking back what was stolen counts as robbing: {got} {q.known.get(o.id)}")
    must("still has it" not in told(o, p), "the thief is said to have what was taken back")
    must("You gave" in act(o, "give", q.name, "all the food") and q.pack.get("grain"), "it can't be given back to its owner")
    p.tied, p.loot = None, {}
    v.pack(o).clear()
    b = v.buildings[q.home]
    x, y = v.door_of(b)
    must(v.place_name(x, y) == f"next to {v.name_of(b)}", f"at somebody's door: {v.place_name(x, y)}")
    tries = []
    for _ in range(14):
        stand()
        q.arms, p.arms = ("sword", "armour"), ()
        tries.append(act(p, "rob", q.name, "everything"))
    must({True, False} == {"held on to it" in w for w in tries}, "a robbery on somebody who can defend themselves always ends the same way")
    must(all("armour" in w and "sword" not in w.split("Still")[0].replace("took a sword", "") for w in tries if w.startswith("You took")), f"more than one thing at a time: {tries}")
    stand()
    q.arms = ("armour",)
    q.pack.clear()
    must("wearing" in act(p, "rob", q.name, "the armour"), "armour can be pulled off somebody who is on their feet")
    must("doesn't have that" in act(p, "rob", q.name, "the bow"), "something can be taken that isn't there")
    # arrows
    p.arms, p.arrows = ("bow",), 9
    must("shoot" in v.war_choices(p, p.t, sees(p)) and (bool(v.enemies(p, p.t)) or "shoot an arrow" not in " ".join(v.war_news(p, p.t, ["shoot"]))), "with nobody to fight, people are talked into shooting")
    p.arms, p.arrows = ("bow",), None
    must(v.quiver(p) == 24, "a hunter has no arrows to begin with")
    v.count_arrows(p, p.t, -22)
    q.arms, q.side, p.side = (), "defenders", "raiders"
    q.health = 100
    q.x, q.y = v.free_spot(q, p.x + 6, p.y)
    said = act(p, "shoot", q.name, hours=4)
    must(p.arrows == 0 and sum(r["k"] == "shot" for r in v.log) == 2 and "no arrows left" in said, f"arrows don't run out: {said}")
    must("shoot" not in v.war_choices(p, p.t, sees(p)) and "no arrows left" in v.war_news(p, p.t, [])[0], "nobody notices that the arrows are gone")
    must("no arrows" in act(p, "shoot", q.name), "somebody shoots without arrows")
    v.lay_arms(p.t, [("arrow", p.x + 2, p.y), ("arrow", p.x + 4, p.y), ("spear", p.x + 1, p.y)])
    must("3 arrows" not in " ".join(v.war_news(p, p.t, [])) and "2 arrows (the closest" in " ".join(v.war_news(p, p.t, [])), "arrows on the ground aren't mentioned")
    must("2 arrows" in act(p, "take", None, "the arrows") and p.arrows == 2 and len(v.lying) == 1, "arrows can't be gathered")
    must("made 20 arrows" in v.forge_arm(p, "arrows", 1.0) and p.arrows == 22, "arrows can't be made")
    q.side = p.side = None
    must("10 arrows" in act(p, "give", q.name, "10 arrows") and (p.arrows, q.arrows) == (12, 10), "arrows can't be handed over")
    must("gave" not in act(q, "give", o.name, "the bow"), "somebody gives a bow they don't have")
    # a heavy load
    p.arms = ()
    v.pack(p).clear()
    light = v.slowed(p)
    p.pack["wood"] = v.hold_most(p)
    must(light == 1 and v.slowed(p) < .7 and "walk slowly" in v.carrying(p, True), "a full load makes no difference")
    # the player has the same rules, with a button
    w = LiveVillage(5, strangers=False)
    w.drive, w.run, w.lives, w.animals = True, "test", {}, []
    w.host = type("Clock", (), {"now": 5.0, "jump": 0, "state": "open"})()
    me, x = [k for k in w.people if k.age >= 20][:2]
    w.me = me.id
    for k, dx in ((me, 0), (x, 1.2)):
        k.x, k.y, k.t, k.arms, k.arrows = *w.free_spot(k, w.fire[0] + dx, w.fire[1] + 5), 5.0, (), 0
        w.legs[k.id] = [[4.0, 5.0, "stand", [k.x, k.y], ""]]
        w.pack(k).clear()
    w.lives = {me.id: Life(False)}
    button = lambda: next((b[3] for b in w.force_hands(5.0) if b[0] == "rob"), None)
    must(button() is None, "there is a button for robbing somebody who has nothing")
    x.pack["grain"] = 2.0
    must(button() and button().startswith("Try to take"), f"the player can't try to rob somebody: {button()}")
    x.tied = {"t": 5.0, "by": me.id}
    must(button().startswith("Take everything"), "the button doesn't change for somebody who is tied up")
    w.by_force("rob", x.id, 5.0)
    must(me.pack.get("grain", 0) > 1.5 and button() is None, "the player doesn't get what they take")
    # what the dead had on them
    v.lives = {}
    o.pack["grain"] = 2.0
    v.dies(o, p.t, "falls over")
    v.packs_overnight({})
    must(o.pack.get("grain"), "what a dead body has on it is gone overnight")
    # trees
    tree = min((i for i, k in enumerate(v.objects) if k["k"] == "pine" and int(v.beside(k)[0]) and (int(v.beside(k)[0]), int(v.beside(k)[1])) in v.reachable()), key=lambda i: math.dist((v.objects[i]["x"], v.objects[i]["y"]), v.fire))
    must(v.right_job("farm", f"cut down pine {tree + 1}") == "wood" and v.right_job("farm", "plot 3") == "farm" and v.right_job("wood", "plot 3") == "farm" and v.right_job("farm", None) == "farm" and v.right_job("farm", "sow the roots") == "farm", "the number doesn't say which job it is")
    k = v.objects[tree]
    p.x, p.y = v.free_spot(p, k["x"] + 5, k["y"])
    q.x, q.y, q.t = *v.free_spot(q, p.x + 1, p.y + 1), p.t
    v.legs[p.id], v.legs[q.id] = [], []
    v.taken = set()
    thing = v.points_out(p, f"Could you cut down that pine {tree + 1}?")
    must(thing and thing[0] == f"pine {tree + 1}", f"nobody sees which tree is meant: {thing}")
    side = v.points_out(p, "Cut down that old pine to the west, please.")
    must(side and side[0].startswith("pine") and side[1] < p.x, f"a direction doesn't say which tree is meant: {side}")
    must(v.points_out(p, "I like pine wood.") is None and v.points_out(p, "Look at the oak.") is None, "people point at trees they didn't mean")
    return bad


def beast_rules():
    """Monsters: what they do can be seen coming and dodged, and after it they are open to attack."""
    from beasts import BEASTS, MOVES
    from live import HOUR
    from drive import Life
    from village import Village
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)

    def field(kind="boar", far=8, seed=5):
        """Two people in the open and a monster to the east of them."""
        v = Village(seed, talks=0, choices=0, strangers=False)
        v.drive, v.run, v.animals, v.sunrise = True, "test", [], 0
        v.lives = {p.id: Life(False) for p in v.people}
        p, q = [w for w in v.people if w.age >= 20][:2]
        for w in v.people:
            w.t = 5.0
            v.legs[w.id] = [[0, 99, "stand", [w.x, w.y], ""]]
        x, y = next((x, y) for y in range(20, len(v.cost) - 20) for x in range(20, len(v.cost[0]) - 30) if all(v.cost[b][a] for a in range(x - 8, x + 18) for b in range(y - 6, y + 7)) and not v.near(x, y, 5.0, 26, ()))
        for w, dy in ((p, 0), (q, 5)):
            w.x, w.y, w.arms, w.health = x + .5, y + dy + .5, (), 100
            v.legs[w.id] = [[0, 99, "stand", [w.x, w.y], ""]]
        b = v.beast_born(kind, x + far + .5, y + .5, 5.0)
        b.x, b.y = x + far + .5, y + .5
        v.legs[b.id] = [[0, 5.0, "stand", [b.x, b.y], ""]]
        v.footwork = lambda w: 0  # nobody steps aside unless the check says so
        heard, strike = [], v.strike
        v.strike = lambda w, t, what, *a, **k: heard.append((t, w, what))
        return v, p, q, b, heard

    def run(g, each=None):
        for _ in g:
            if each:
                each()
        return True

    for name in BEASTS["boar"]["moves"]:
        m, far = MOVES[name], 8 if name == "charge" else 2
        v, p, q, b, heard = field(far=far)
        must(v.open_line(b.x, b.y, p.x, p.y), "the field isn't open")
        run(v.strike_out(b, p, name))
        r = next(r for r in v.log if r["k"] == "move")
        hit = [t for t, w, s in heard if w is p and m["you"] in s]
        must(heard[0][1] is p or any(w is p and t == 5.0 for t, w, s in heard), f"{name}: nobody is warned")
        must(.7 / HOUR < r["until"] - 5.0 < 2 / HOUR, f"{name}: it takes {(r['until'] - 5.0) * HOUR:.1f} seconds to come")
        must((b.t - 5.0) * HOUR < 6.5, f"{name}: it takes {(b.t - 5.0) * HOUR:.1f} seconds until the next one")
        must(len(hit) == 1 and hit[0] >= r["until"] - .001 and p.health < 100, f"{name}: whoever stays where they are isn't hit once: {hit} {p.health}")
        must(q.health == 100, f"{name}: somebody out of its way is hit")
        must(b.spent > r["until"] and b.move is None, f"{name}: it isn't out of breath afterwards")
        # the same again, but they have stepped aside in time
        v, p, q, b, heard = field(far=far)
        def aside():
            p.y -= 3.4
            v.legs[p.id] = [[0, 99, "stand", [p.x, p.y], ""]]
        steps = iter([aside])
        run(v.strike_out(b, p, name), lambda: next(steps, lambda: None)())
        must(p.health == 100, f"{name}: stepping aside doesn't help")
        # their body gets them out of the way by itself, whatever they are thinking about, and never into the way
        for what in ("nothing", "fighting", "working"):
            v, p, q, b, heard = field(far=far)
            L, v.line, v.order, at = v.lives[p.id], [], 0, (p.x, p.y)
            p.t, v.footwork = 5.0, lambda w: 1
            v.legs[p.id] = [[0, 5.0, "stand", [p.x, p.y], ""]]
            if what != "nothing":
                L.gen, L.quick, L.manner = v.pause(p, 3, "chop" if what == "working" else "fight", "Busy"), what == "fighting", "steady" if what == "fighting" else None
                next(L.gen)
            run(v.strike_out(b, p, name))
            must(p.health == 100, f"{name}: stepping aside while {what} doesn't help")
            must(math.dist(v.at(q, 5.05)[:2], (q.x, q.y)) < .1, f"{name}: somebody who isn't in its way jumps about")
            if what == "working":
                must(math.dist(v.at(p, p.t)[:2], at) < .1 and p.t >= 8 and L.gen is not None, "they don't go back to their work afterwards")
        v, p, q, b, heard = field(far=far)
        v.footwork, p.down, p.t = (lambda w: 1), 9.0, 5.0
        run(v.strike_out(b, p, name))
        must(math.dist(v.at(p, 5.05)[:2], (p.x, p.y)) < .1 and p.health < 100, f"{name}: somebody who lies on the ground jumps aside")
    # how they fight makes a difference to that
    del v.footwork
    L = v.lives[p.id]
    odds = {}
    for how in ("careful", "steady", "all out", None):
        L.manner = how
        odds[how] = v.footwork(p)
    must(1 > odds["careful"] > odds["steady"] > odds[None] > odds["all out"] > 0, f"the way they fight makes no difference: {odds}")
    v, p, q, b, heard = field()
    g = v.strike_out(b, p, "charge")
    next(g)
    must("faster than a person" in " ".join(v.beast_news(p, p.t, [(b, b.x, b.y, "stand")])), "nobody knows it outruns them")
    # a wall in its way stops it and leaves it dazed for longer
    v, p, q, b, heard = field()
    g = v.strike_out(b, p, "charge")
    next(g)
    x, y = int(b.x) - 4, int(b.y)
    v.cost = v.cost.copy() if hasattr(v.cost, "copy") and not isinstance(v.cost, list) else [list(r) for r in v.cost]
    for dy in (-2, -1, 0, 1, 2):
        v.cost[y + dy][x] = 0
    run(g)
    must(p.health == 100 and b.x > x and any("something solid" in s for _, w, s in heard), "a wall doesn't stop it")
    # a blow goes deeper and always lands while it is out of breath
    def blows(spent):
        v, p, q, b, heard = field(far=1.5)
        lost = []
        for _ in range(60):
            b.health, b.down, b.spent, b.alive = 100, 0, 9.0 if spent else 0, True
            v.blow(p, b, 5.0)
            lost.append(100 - b.health)
        return lost
    quick, tired = blows(False), blows(True)
    must(0 in quick and 0 not in tired and sum(tired) / 60 > 1.3 * sum(k for k in quick if k) / sum(k > 0 for k in quick), "being out of breath makes no difference")
    # people can't wrestle it, and it leaves children and the fallen alone
    v, p, q, b, heard = field(far=2)
    must(not v.can_tie(b, 5.0), "a boar can be tied up")
    must(v.quarry(b, 5.0) is p, "it doesn't go for whoever is close")
    p.age_was = p.dob
    p.dob = 5.0 - 7 * 2304
    if p.age < 13:
        must(v.quarry(b, 5.0) is not p, "it goes for children")
    p.dob = p.age_was
    p.down = 9.0
    must(v.quarry(b, 5.0) is not p, "it goes on hurting somebody who lies on the ground")
    # it is an animal and not one of the village or of the goblins
    must(b not in v.alive() and b not in v.goblins() and b in v.bodies(), "it counts as a villager or a goblin")
    must(v.beast_called("the boar") is b and v.named("boar") is b and v.beast_meant({"do": "hunt", "who": None, "what": "the boar"}, [(b, b.x, b.y, "stand")])["do"] == "hit", '"the boar" means nobody')
    # it never lies there helpless: it fights on, runs away or dies
    v, p, q, b, heard = field(far=1.5)
    n = 0
    while b.alive and n < 200:
        v.blow(p, b, 5.0)
        n += 1
        must(not v.captive(b, 5.0), "it lies there helpless")
    must(3 <= n < 80, f"it takes the wrong number of blows with bare hands: {n}")
    v, p, q, b, heard = field(far=2)
    # dead, it leaves meat
    v.dies(b, 5.0, "", p)
    must(not b.alive and b.pack.get("meat") == BEASTS["boar"]["leaves"]["meat"], "a dead boar has no meat on it")
    return bad


def giant_rules():
    """The giant: what each of its moves can and can't reach, and how many people it takes to kill it."""
    from beasts import BEASTS
    from drive import Life
    from floors import raise_hall
    from village import Village
    bad = []
    must = lambda ok, what: None if ok else bad.append(what)

    def hall(dx, dy, ex=0, ey=9):
        """Two people in the hall, that many steps east and south of the giant."""
        v = Village(5, talks=0, choices=0, strangers=False)
        v.drive, v.run, v.animals, v.sunrise = True, "test", [], 0
        v.footwork = lambda w: 0  # nobody steps aside unless the check says so
        bare(v, (0, 0), False)
        x, y = v.clear_ground(27, 23, 14, 44, None, (v.fire[0], v.fire[1] - 22))
        v.sweep(x, y, 27, 23, 0)
        raise_hall(v, x, y)
        v.lives = {p.id: Life(False) for p in v.people}
        p, q = [w for w in v.people if w.age >= 20][:2]
        for w, i, j in ((p, dx, dy), (q, ex, ey)):
            w.x, w.y, w.arms, w.health = x + 13.5 + i, y + 9.5 + j, (), 100
        for w in v.people:
            if w is not p and w is not q:  # nobody else is around
                w.x, w.y = 3.5, 3.5
            v.legs[w.id] = [[0, 99, "stand", [w.x, w.y], ""]]
        g = v.beast_born("giant", x + 13.5, y + 9.5, 5.0)
        g.x, g.y = g.lair = (x + 13.5, y + 9.5)
        g.t = 5.0
        v.legs[g.id], v.lives[g.id], v.line, v.order = [[0, 5.0, "stand", [g.x, g.y], ""]], Life(True), [], 0
        return v, p, q, g

    def does(v, g, p, name):
        for _ in v.strike_out(g, p, name):
            pass

    v, p, q, g = hall(2, 0, -3, 0)
    does(v, g, p, "slam")
    must(p.health < 100 and q.health < 100, "smashing the ground doesn't hit all around it")
    v, p, q, g = hall(2, 0, 0, 5)
    does(v, g, p, "slam")
    must(q.health == 100, "smashing the ground reaches too far")
    v, p, q, g = hall(3, 0, -2, 0)
    does(v, g, p, "sweep")
    must(p.health < 100 and q.health == 100, f"the sweep doesn't hit what is in front of it and spare what is behind it: {p.health:.0f} {q.health:.0f}")
    v, p, q, g = hall(0, 3)
    gen = v.strike_out(g, p, "slam")
    next(gen)
    v.legs[p.id] = [[0, 5.0, "stand", [p.x, p.y], ""]]
    must("on every side" in " ".join(v.beast_news(p, 5.0, [(g, g.x, g.y, "stand")])), "nobody is told that it hits on every side")
    p.t, v.footwork = 5.0, lambda w: 1
    must(v.step_aside(p, g, 5.0), "there is no way out")
    for _ in gen:
        pass
    must(p.health == 100, "stepping back doesn't get anybody away from the smashed ground")
    # behind a pillar, it runs into the stone and is dazed for longer
    v, p, q, g = hall(0, 6)
    gen = v.strike_out(g, p, "stampede")
    next(gen)
    v.cost = [list(r) for r in v.cost]
    for i in (-1, 0, 1):
        v.cost[int(g.y) + 3][int(g.x) + i] = 0
    for _ in gen:
        pass
    must(p.health == 100 and v.legs[g.id][-1][4] == "Dazed", "a pillar doesn't stop it")
    # it calls once, only when it is hurt, and those who come are fought like any other animal
    v, p, q, g = hall(3, 0)
    k, r = BEASTS["giant"], random.Random(1)
    def next_move():
        gen = v.go_for(g, p, k, r)
        next(gen)
        did = g.move and g.move["do"]
        for _ in gen:
            pass
        return did
    must(next_move() != "howl", "it calls for help before it is hurt")
    g.health, p.health = 60, 100
    p.x, p.y = g.x + 3, g.y
    v.legs[p.id] = [[0, 99, "stand", [p.x, p.y], ""]]
    must(next_move() == "howl", "it doesn't call for help")
    wolves = [b for b in v.beasts() if b.beast == "wolf"]
    must(len(wolves) == 2 and all(v.lives[b.id].gen and v.cost[int(b.y)][int(b.x)] for b in wolves), f"{len(wolves)} wolves come")
    p.health = 100
    must(next_move() != "howl", "it calls over and over")
    # it stays in its hall
    p.x, p.y = g.lair[0], g.lair[1] + 19
    q.x, q.y = p.x, p.y
    for w in (p, q):
        v.legs[w.id] = [[0, 99, "stand", [w.x, w.y], ""]]
    must(v.quarry(g, g.t) is None, "it runs after people who have left")
    # two people lose, six win
    scene = next(s for s in SCENES if s.id == "giant")
    for names, wins in ((("Garrick", "Kestrel"), False), (tuple(SLAYERS), True)):
        few, end = copy.copy(scene), {}
        few.cast, few.script = {n: scene.cast[n] for n in names}, {n: scene.script[n] for n in names}
        few.checks = lambda s: end.update(dead=any(b.beast == "giant" and not b.alive for b in s.v.people)) or []
        with contextlib.redirect_stdout(None):
            play(few, name=f"test-odds-{len(names)}")
        shutil.rmtree(os.path.join(ROOT, f"test-odds-{len(names)}"), ignore_errors=True)
        must(end["dead"] == wins, f"{len(names)} people {'lose' if wins else 'win'}")
    return bad


def late_dead():
    """Somebody who died on an earlier day can still be looked for and spoken to by whoever doesn't know it yet."""
    v = Village(5, talks=0, choices=0, strangers=False)
    p, q = v.people[:2]
    q.died, q.alive, (q.x, q.y) = 1.0, False, (70.0, 60.0)
    v.legs, v.lives, p.t = {p.id: [[0, 30, "stand", [p.x, p.y], "Standing"]]}, {p.id: Life(False)}, 25.0
    where = v.at(q, 25.0)[:2]
    v.at_once(p, {"do": "say", "who": q.name})
    return [] if where == (70.0, 60.0) else [f"the dead are looked for at {where}"]


PLAIN = {"why": ("People are told why nothing came of it", told_why), "stuck": ("Qwen hangs", stuck_qwen), "open": ("Whom a recording is waiting for", in_the_open), "stays": ("What stays in people's minds", what_stays), "atit": ("People can speak while they act", while_at_it), "sharing": ("Pausing a job, or putting one first", sharing_qwen), "helped": ("A case goes on while somebody still helps", still_helped), "bareeyes": ("The roof is not done", bare_eyes), "heldout": ("Taking what somebody holds out", held_out), "rooflast": ("The roof goes on last", roof_last), "goalwords": ("A word for every goal", goal_words), "cry": ("Run to whoever is calling", cry_for_help), "friends": ("Friend or foe in a fight", friend_or_foe), "byhand": ("Making things without a workshop", without_workshop), "before": ("What can't work is turned down at once", known_beforehand), "catchup": ("Catching up with somebody on the move", catching_up), "goeson": ("Recordings and tests go on while somebody is playing", work_goes_on), "shown": ("The pages use the words of the place", words_of_the_place), "lines": ("A broken connection only makes people wait, and the reason is in plain words", lines_down), "life": ("Whoever looks back on their life is told what really stands around them", looking_at_life), "apart": ("A fight holds up nobody far away, and every blow is followed by a breather", far_from_the_fight), "targets": ("Every action needs a target that fits, and a refusal says why", target_rules), "late": ("The dead of an earlier day can still be looked for", late_dead), "program": ("Every name the program uses exists", names_known), "back": ("In a recording, looking back happens alongside, and goals are gone over", looking_back), "floor": ("The first floor: monsters keep away from fires, newcomers arrive, and the gate opens when the boss dies", floor_rules), "boss": ("The giant can be read and dodged, and it takes a group to kill it", giant_rules), "beasts": ("What a monster does can be seen coming, comes fast, and people get out of its way by themselves", beast_rules), "done": ("A goal that plainly isn't done yet is questioned once, for everybody", done_rules), "holding": ("Words alone hand nothing over, and both sides know who has it", holding_rules), "skill": ("People get better at fighting by fighting", skill_rules), "talk": ("Finished plans are forgotten, and repeating yourself is noticed", talk_rules), "spirits": ("Good and bad surroundings and deeds lift people or wear them down a little", spirit_rules), "missed": ("The dead are missed, a rotting body makes people ill, and trips keep to their hours", loss_rules), "hands": ("Your own hands can do the work that is within reach", hand_rules), "goods": ("Tools help, metal takes iron, anything small can be made, and swaps are fair", goods_rules), "robbing": ("Things can be taken by force, arrows run out, and a heavy load is slow to carry", rob_rules), "bodies": ("The dead stay where they fell, and can be searched, carried and buried", dead_rules), "eyes": ("People find, watch and check things the way eyes and ears would", eye_rules), "newfield": ("Somebody who wants to farm where there is no field marks one out", field_rules), "naming": ("Places and buildings are found the way villagers name them", naming_rules), "attack": ("Whoever is attacked knows how bad it is", attack_rules), "timber": ("Trees are free again when somebody leaves them, and a full woodpile counts", timber_rules), "mission": ("A case with a mission runs until the leader calls it done", mission_rules), "war": ("Weapons, wounds and gates do what they should", war_rules), "goblins": ("Goblins come now and then, and never when it would ruin the village", goblin_rules), "errand": ("Whoever is stopped on an errand still knows why they set out", errand), "roofs": ("People know when their home is too small", roofs), "silence": ("Your character stays silent when you want to do the talking", in_silence), "unasked": ("Nothing is half built that nobody asked for", unasked), "tied": ("Whoever is tied up strikes nobody", tied_in_time), "rooms": ("A new room goes on the building and the side they choose", rooms), "midnight": ("Somebody who dies shortly before midnight doesn't stop the world", midnight), "names": ("No two parts of the village get in each other's way, and teaching works", names), "picks": ("Whoever picks something by its number gets exactly that", picks), "heard": ("Whatever is said to somebody who is busy or thinking gets through", heard_out), "wordings": ("People build what they say they want to build", wordings), "designs": ("Whatever somebody designs can be entered and crossed", designs), "deeds": ("Deeds are known to those who saw them or heard of them", deeds), "follow": ("Whoever joins somebody goes where they go", followed), "told": ("People are told what really came of joining somebody or walking off", results_told), "force": ("Holding, tying up, jail and killing follow the rules", force_rules), "ways": ("Places, people and directions can be found by name", ways), "goals": ("Goals can be set, changed, finished and dropped", goal_rules), "fed": ("The village gets by when nobody thinks about food", fed), "catalogue": ("Every structure can be built and reached", catalogue), "same": ("The same seed gives the same story", same_twice)}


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
    same = hashlib.md5(repr((s.cast, s.hours, s.setup, s.built, s.now) + ((s.mission[:2], s.limit) if s.mission else ())).encode()).hexdigest()[:8] if s else ""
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
