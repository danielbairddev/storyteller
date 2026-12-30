"""Weapons, wounds and gates, on top of the rules in force.py. The same for villagers, goblins and the player.

Weapons:  whoever has one hits with the best they carry. Blades and arrows make wounds that bleed and can kill. A shield stops some blows and arrows, armour takes half the harm.
Arrows:   need a clear line. An arrow slit lets an archer shoot out and covers them from most of what comes back.
          Everybody has so many and no more. Those that miss often stay whole, and lie where they fell until somebody gathers them. New ones are made in the workshop.
Wounds:   bleed for some hours, less and less, unless somebody binds them.
Gates:    a castle gate can be barred from inside. From outside it has to be hacked to pieces, for which an axe is best.
What somebody drops when they fall lies on the ground until it is picked up."""
import math
import re
from beasts import BEASTS

ARMS = {  # hurt: compared with a bare fist. gate: how fast it gets through one. work: hours to make it. forge: whether that takes a workshop
    "sword": dict(words=r"\bswords?\b|\bblades?\b|dagger|\bknife|\bknives", hurt=2.5, gate=4, work=3, forge=True),
    "axe": dict(words=r"\baxes?\b|hatchet", hurt=2.3, gate=12, work=2, forge=True),
    "spear": dict(words=r"\bspears?\b|\bpikes?\b", hurt=2.1, gate=2, work=1.5, forge=False),
    "club": dict(words=r"\bclubs?\b|cudgel", hurt=1.6, gate=4, work=1, forge=False),
    "bow": dict(words=r"\bbows?\b", hurt=0, gate=0, work=2, forge=False),
    "shield": dict(words=r"\bshields?\b", hurt=0, gate=0, work=1.5, forge=False),
    "armour": dict(words=r"\barmou?r\b|\bhelmets?\b|chain ?mail", hurt=0, gate=0, work=4, forge=True)}
FIRST = {"hunter": ("bow",), "fighter": ("spear", "shield")}  # what people have from their trade
RANGE = 23    # steps an arrow flies
ARROW = 24    # what an arrow does, before luck and armour
QUIVER = 24   # arrows somebody has with a bow of their own
FLETCH = 20   # arrows somebody makes in an hour
ARROWS = re.compile(r"\barrows?\b(?! slit)")
OPEN = 1.5    # how much deeper blows and arrows go into an animal that is out of breath
GATE = 400    # what a gate stands
TRADE = {"fighter": {"fighting": .6, "shooting with a bow": .5}, "hunter": {"fighting": .2, "shooting with a bow": .6}}  # how well people fight from their trade
LESSON = .02  # what one blow teaches
CLOT = 1.5    # hours in which a wound bleeds half as fast
WAR = ("shoot", "guard", "break", "bar", "open", "tend")

ABOUT = {
    "shoot": 'shoot: shoot an arrow at the target. You go on until they are down or gone, or for as long as "hours" says. The closer they are the better you hit. If you can\'t see them from where you are, you go to the closest place with a clear view, such as an arrow slit. Arrows wound and can kill',
    "guard": 'guard: stand ready with your weapon at the target, or where you are now if you name none, for as long as "hours" says. You strike every enemy who comes within reach, and if you have a bow you shoot at those you can see',
    "break": "break: hack at the barred gate from outside until it gives way. An axe is quickest, and more people are faster",
    "bar": "bar: close the gate and bar it from inside, so that nobody can come in or go out",
    "open": "open: take the bar off the gate and open it, so that anybody can walk in or out, your enemies too",
    "tend": 'tend: bind the wounds of the target, or your own, so that they stop bleeding'}


def arm_in(words):
    """The weapon somebody means, going by the first one they name."""
    found = [(m.start(), k) for k, q in ARMS.items() if (m := re.search(q["words"], (words or "").lower()))]
    return min(found)[1] if found else None


def one(k):
    return k if k == "armour" else f"{'an' if k[0] in 'aeio' else 'a'} {k}"


def arrows(n):
    return "one arrow" if n == 1 else f"{n} arrows"


def listed(ks):
    w = [one(k) for k in ks]
    return " and ".join(([", ".join(w[:-1])] if w[:-1] else []) + w[-1:])


class Arms:
    lying = ()  # weapons on the ground, as (what, x, y)
    equipped = False  # whether hunters and fighters have been given what belongs to their trade

    def first_arms(self, t):
        self.equipped = True
        for p in self.alive():
            if p.role in FIRST and not p.arms and p.age >= 13:
                p.arrows = None
                self.arm(p, t, *FIRST[p.role])

    def lay_arms(self, t, lying):
        """Weapons come to lie on the ground, or are picked up."""
        self.lying = tuple(lying)
        self.log.append({"k": "lying", "t": round(t, 2), "list": [[k, round(x, 1), round(y, 1)] for k, x, y in self.lying]})

    # ---- arrows, by number ----------------------------------------------------------------------------------
    def quiver(self, p):
        """How many arrows they have. Whoever has had a bow all along has a full quiver."""
        if p.arrows is None:
            p.arrows = QUIVER if "bow" in p.arms else 0
        return p.arrows

    def count_arrows(self, p, t, n):
        p.arrows = max(0, self.quiver(p) + n)
        self.pack(p)
        self.packed(p, t)

    def kit(self, p):
        """Their weapons, as they know them themselves."""
        n = self.quiver(p)
        return listed(p.arms) + (f", with {arrows(n) if n else 'no arrows left'}" if "bow" in p.arms else f"{' and ' if p.arms else ''}{arrows(n)}" if n else "")

    def pick_arrows(self, p):
        """Gather the arrows that lie around, one after the other."""
        n = 0
        while not self.captive(p, p.t) and n < 60:
            near = min((q for q in self.lying if q[0] == "arrow" and math.hypot(q[1] - p.x, q[2] - p.y) < (16 if n else 40)), key=lambda q: math.hypot(q[1] - p.x, q[2] - p.y), default=None)
            if not near or not (yield from self.go(p, *(self.beside_person(near[1], near[2]) if math.hypot(near[1] - p.x, near[2] - p.y) > 1.6 else (p.x, p.y)), "Gathering arrows")):
                break
            yield from self.pause(p, .01, "fetch", "Gathering arrows")
            got = [q for q in self.lying if q[0] == "arrow" and math.hypot(q[1] - p.x, q[2] - p.y) < 1.8]
            if not got:
                break
            self.lay_arms(p.t, [q for q in self.lying if q not in got])
            self.count_arrows(p, p.t, len(got))
            n += len(got)
        if not n:
            yield from self.pause(p, .05, "stand", "Looking around")
            return "There are no arrows lying around here that you can get to."
        return f"You picked up {arrows(n)}, and have {p.arrows} now."

    # ---- carrying them --------------------------------------------------------------------------------------
    def arm(self, p, t, *what):
        p.arms = tuple(k for k in ARMS if k in {*p.arms, *what})
        self.pack(p)
        self.packed(p, t)

    def disarm(self, p, t, *what):
        p.arms = tuple(k for k in p.arms if k not in what)
        self.pack(p)
        self.packed(p, t)

    def weapon(self, p):
        """What they hit with, or None for bare fists."""
        return max((k for k in p.arms if ARMS[k]["hurt"]), key=lambda k: ARMS[k]["hurt"], default=None)

    def drop_arms(self, q, t):
        """What they hold falls to the ground beside them. Armour stays on."""
        worn = tuple(k for k in q.arms if k == "armour")
        if q.arms != worn:
            self.lay_arms(t, (*self.lying, *((k, q.x + (i % 3 - 1) * .7, q.y + .4 + i // 3 * .5) for i, k in enumerate(k for k in q.arms if k != "armour"))))
            q.arms = worn
            self.pack(q)
            self.packed(q, t)

    def pick_arm(self, p, k, it=None):
        """Fetch a weapon that lies on the ground or in a rack."""
        self.quiver(p)
        near = sorted((math.hypot(x - p.x, y - p.y), n) for n, (w, x, y) in enumerate(self.lying) if w == k)
        if it and it not in self.lying:
            yield from self.pause(p, .02, "stand", "Looking for it")
            return f"The {k} you meant is gone: somebody else took it."
        if not it and (not near or near[0][0] > 40):
            yield from self.pause(p, .05, "stand", "Looking around")
            return f"There is no {k} lying around here."
        it = it or self.lying[near[0][1]]
        if not (yield from self.go(p, *self.beside_person(it[1], it[2]), f"Going to pick up {one(k)}")):
            return f"You couldn't get to the {k}."
        yield from self.pause(p, .02, "fetch", f"Picking up {one(k)}")
        if it not in self.lying:
            return f"Somebody else took the {k}."
        if k in p.arms:
            return f"You have {one(k)} already."
        n = self.lying.index(it)
        self.lay_arms(p.t, self.lying[:n] + self.lying[n + 1:])
        self.arm(p, p.t, k)
        return f"You picked up {one(k)}, and have it in your hands."

    def forge_arm(self, p, words, hours):
        """Making a weapon, as part of working in the workshop."""
        self.quiver(p)
        if ARROWS.search((words or "").lower()) and not arm_in(words):
            n = min(60, int(hours * FLETCH))
            self.count_arrows(p, p.t, n)
            return f" You made {arrows(n)}, and have {p.arrows} now." if n else ""
        k = arm_in(words)
        if not k:
            return ""
        q = ARMS[k]
        if not (p.half or {}).get(k):
            if no := self.no_metal(p, words):
                return " " + no
            self.use_metal(p, k)
        if left := self.so_far(p, k, hours, q["work"]):
            return f" You began {one(k)}. It takes about {max(.5, round(left * 2) / 2):g} more hours."
        if k in p.arms:
            self.lay_arms(p.t, (*self.lying, (k, p.x, p.y)))
            return f" You made {one(k)}. You have one already, so you left it lying in the workshop for somebody else."
        self.arm(p, p.t, k)
        if k == "bow":
            self.count_arrows(p, p.t, FLETCH // 2)
        self.log.append({"k": "deed", "t": round(p.t, 2), "who": p.id, "do": "craft", "text": f"{p.name} makes {one(k)}", "seen": []})
        return f" You made {one(k)}{f' and {FLETCH // 2} arrows' if k == 'bow' else ''}, and have {'them' if k == 'bow' else 'it'} with you."

    # ---- wounds ------------------------------------------------------------------------------------------------
    def bleed(self, q, t, hurt):
        self.bleeding(t)
        q.bleed, q.bled = q.bleed + hurt * .2, t

    def bleeding(self, t):
        """What the wounds have cost everybody up to now."""
        for q in self.people:
            if q.bleed and q.alive and t > q.bled:
                left = q.bleed * .5 ** ((t - q.bled) / CLOT)
                q.health, q.bleed, q.bled, was = q.health - (q.bleed - left) * CLOT / math.log(2), left if left > .4 else 0, t, q.health
                if q.health <= 0:
                    self.dies(q, t, "bleeds to death")
                elif q.health < 18 <= was:
                    q.down = max(q.down, t + 3)
                    self.placed(q)
                    self.strike(q, t, "You have lost so much blood that you collapse.")
                    for w, *_ in self.near(q.x, q.y, t, 20, (q.id,)):
                        if not w.wild:
                            self.strike(w, t, f"You see {q.name} collapse, bleeding.")

    def dies(self, q, t, how, by=None):
        self.still(q, t)
        q.alive, q.died, q.health, q.bleed = False, round(t, 2), 0, 0
        q.grip, q.tied, q.cell, q.led = {}, None, None, None
        self.loosen_grip(q, t)
        self.drop_arms(q, t)
        if q.beast:
            q.move, q.pack = None, dict(BEASTS[q.beast]["leaves"])
        self.event(t, f"{q.name} {how}." if not by else f"{by.name} kills {q.name}.", 5, (q.x, q.y), (q.id,) if not by else (by.id, q.id))
        self.after_death(q, t)
        self.boss_dead(q, t)
        self.fell_dead(q, t)
        self.let_dead_go()
        if by:
            self.learn_death(by, q, t)
        for w, *_ in self.near(q.x, q.y, t, 26, (q.id, by.id if by else "")):
            self.learn_death(w, q, t)
            self.remember(w, t, f"{by.name} killed {q.name} in a fight." if by else f"{q.name} {how.replace('bleeds', 'bled')}.", 5)
            if not by:
                self.strike(w, t, f"You see {q.name} die of the wounds.")

    def bloody(self, q):
        return "" if not q.bleed else "bleeding badly" if q.bleed > 5 else "bleeding"

    # ---- arrows --------------------------------------------------------------------------------------------------
    def covered(self, q, x, y):
        """Whether somebody stands behind an arrow slit or a window, seen from there."""
        qx, qy, _ = q if isinstance(q, tuple) else (q.x, q.y, 0)
        d = math.hypot(x - qx, y - qy)
        return d > 2 and any(self.wall.get((int(qx + (x - qx) * k / d), int(qy + (y - qy) * k / d)), "").endswith(":window") for k in (.6, 1.1, 1.6, 2.1))

    def shot_spot(self, p, q):
        """The closest place to shoot at somebody from. Behind an arrow slit counts as closer."""
        (x, y, _), here = self.at(q, p.t), (int(p.x), int(p.y))
        busy = {(int(o.x), int(o.y)) for o in self.bodies() if o is not p}
        can = [(math.dist((i, j), here), i, j) for i in range(here[0] - 14, here[0] + 15) for j in range(here[1] - 14, here[1] + 15) if 0 < i < 175 and 0 < j < 129 and self.cost[j][i] and (i, j) not in busy and math.dist((i, j), (x, y)) <= RANGE - 1]
        for far, i, j in sorted((d - 4 * self.covered((i + .5, j + .6, 0), x, y), i, j) for d, i, j in can):
            if self.clear(i + .5, j + .6, x, y) and self.route(here, (i, j)) is not None:
                return i + .5, j + .6
        return None

    # ---- getting better at it ------------------------------------------------------------------------------------
    def fights(self, p, how="fighting"):
        """How well somebody fights, from 0 to 1: from their trade, and from the fights they have been in."""
        return max(p.trained.get(how, 0), TRADE.get(p.role, {}).get(how, 0))

    def gained(self, p, how="fighting"):
        """What practice has added to their trade. Their trade itself already counts in brawn() and in the odds of an arrow."""
        return max(0, self.fights(p, how) - TRADE.get(p.role, {}).get(how, 0))

    def toughen(self, p, q, how="fighting"):
        """A blow or a shot against somebody who can fight back teaches a little, and more if the other one is better. Goblins never learn."""
        if p.wild or p.age < 9 or self.captive(q, p.t):
            return
        old = self.fights(p, how)
        p.trained = {**p.trained, how: round(old + LESSON * (1 - old) * (1.6 if self.fights(q) > old else 1), 4)}

    def loose(self, p, q, t):
        """One arrow."""
        r, (x, y, act), p.struck = self.r, self.at(q, t), t
        d, began = math.hypot(x - p.x, y - p.y), self.goes_for(p, q, t)
        odds = (.95 - .02 * d) * (.75 if act == "walk" else 1) * (.35 if self.covered((x, y, 0), p.x, p.y) else 1) * (.7 if "shield" in q.arms else 1) * (1.1 if p.role in ("hunter", "fighter") else .9) * (1 + .3 * self.gained(p, "shooting with a bow"))
        self.toughen(p, q, "shooting with a bow")
        hit = r.random() < odds
        self.count_arrows(p, t, -1)
        ax, ay = round(x + (0 if hit else r.uniform(-1.5, 1.5)), 2), round(y + (0 if hit else r.uniform(-1.5, 1.5)), 2)
        self.log.append({"k": "shot", "t": round(t, 3), "who": p.id, "at": q.id, "from": [round(p.x, 2), round(p.y, 2)], "to": [ax, ay], "hit": hit})
        if not hit and r.random() < .65 and self.cost[int(ay)][int(ax)]:  # the rest break
            old = [q for q in self.lying if q[0] == "arrow"]
            self.lay_arms(t, [*(q for q in self.lying if len(old) < 60 or q is not old[0]), ("arrow", ax, ay)])
        if q.wild:
            q.foes = {**q.foes, p.id: t}
        self.under_attack(p, q, t)
        if not hit:
            self.strike(q, t, f"An arrow from {p.name} just misses you.", t - q.shot_at > .5)  # the first one makes them stop and think, the next ones not again
            q.shot_at = t
            self.seen_fight(p, q, t, f"{p.name} shoot at {q.name} and miss")
            return f"You shot at {q.name} from {round(d)} steps and missed."
        return self.wound(p, q, t, ARROW * r.uniform(.6, 1.4) * (BEASTS[q.beast]["hide"] * (BEASTS[q.beast].get("open", OPEN) if q.spent > t else 1) if q.beast else 1), "arrow", began)

    def wound(self, p, q, t, hurt, by, began):
        """What a blade or an arrow does."""
        hurt = hurt * (.5 if "armour" in q.arms else 1)
        self.break_off(q, t)
        self.loosen_grip(q, t)
        q.health -= hurt
        what = "shot" if by == "arrow" else "wounded"
        self.once(f"fight{min(p.id, q.id)}{max(p.id, q.id)}{int(t // 3)}", t, f"{p.name} {'shoots' if by == 'arrow' else 'wounds'} {q.name} with {one(by)}.", 3, (q.x, q.y), (p.id, q.id))
        self.hit_seen(p, q, t, began)
        if q.health <= 0:
            loot = self.spill(p, q, t)
            self.seen_fight(p, q, t, f"{p.name} kill {q.name} with {one(by)}", first=True)
            self.dies(q, t, "", p)
            self.deed(p, t, "kill", f"killed {q.name} in a fight", q)
            return f"You killed {q.name} with your {by}.{loot}"
        if not any(m["t"] > t - 3 and m["text"].startswith(f"{p.name} {what}") for m in q.mem[-12:]):
            self.remember(q, t, f"{p.name} {what} {q.name} with {one(by)}.", 5)
        self.bleed(q, t, hurt)
        down = q.health <= 18 and not q.beast
        if down:
            q.down = t + 4
            self.placed(q)
        loot = self.spill(p, q, t) if down else ""
        self.strike(q, t, f"{p.name} {'hits you with an arrow' if by == 'arrow' else f'wounds you with {one(by)}'}. You are {self.look_of(q)} and {self.bloody(q) or 'hurt'}.{' You go down and cannot get up or fight back for now.' if down else ''}")
        self.seen_fight(p, q, t, f"{p.name} {'hit' if by == 'arrow' else 'wound'} {q.name} with {one(by)}{', who goes down' if down else ''}")
        return f"You {'hit' if by == 'arrow' else 'wounded'} {q.name} with your {by}{', who went down and is helpless' if down else ''}. {q.name} is {self.look_of(q)} and {self.bloody(q) or 'hurt'}.{loot}"

    # ---- gates ---------------------------------------------------------------------------------------------------
    def gates(self):
        return [b for b in self.buildings if b.get("gate") and all(tuple(q) in self.wall for q in b["gate"])]

    def in_walls(self, b, x, y):
        return b["x"] + 1 <= x < b["x"] + b["w"] - 1 and b["y"] + 1 <= y < b["y"] + b["d"] - 1  # the towers stick out one step

    def gate_at(self, b):
        return sum(q[0] for q in b["gate"]) / len(b["gate"]) + .5, sum(q[1] for q in b["gate"]) / len(b["gate"]) + .5

    def gate_near(self, p, far=30):
        off = lambda b: math.dist(self.gate_at(b), (p.x, p.y))
        b = min(self.gates(), key=off, default=None)
        return b if b and (off(b) < far or self.in_walls(b, p.x, p.y)) else None

    def set_gate(self, b, shut, t):
        b["barred"] = shut
        for x, y in b["gate"]:
            self.wall[(x, y)] = v = "timber" if shut else "timber:door"
            self.changes.append([round(t, 2), "wall", f"{x},{y}", v])
            if shut:
                self.block(x, y)
            else:
                self.cost[y][x] = 1.2
        self.reach = self.flat = self.murk = None
        self.views = {}
        self.paths.clear()
        self.tiles_of.clear()

    def gate_spot(self, p, b, inner):
        """Where to stand at the gate, on one side of it, spread out a little."""
        can = [(x + i + di * k, y + j + dj * k) for x, y in b["gate"] for i, j, di, dj in ((0, 1, 1, 0), (0, -1, 1, 0), (1, 0, 0, 1), (-1, 0, 0, 1)) for k in (0, 1, -1)]
        can = [q for q in dict.fromkeys(can) if self.cost[q[1]][q[0]] and list(q) not in [list(g) for g in b["gate"]] and self.in_walls(b, *q) == inner]
        busy = {(int(q.x), int(q.y)) for q in self.bodies() if q is not p}
        gx, gy = self.gate_at(b)
        for x, y in sorted(can, key=lambda q: (q in busy, math.dist((q[0] + .5, q[1] + .5), (gx, gy)), q)):
            if (int(p.x), int(p.y)) == (x, y) or self.route((int(p.x), int(p.y)), (x, y)) is not None:
                return x + .5, y + .6
        return None

    def gate_state(self, b):
        k = b.get("stands", GATE) / GATE
        if k <= 0:
            return "broken, so anybody can walk through"
        return "open" if not b.get("barred") else "barred" + ("" if k > .95 else " and holds, with a few cuts in it" if k > .7 else " and still holds, but it is badly damaged" if k > .3 else " and still holds, but it is about to give way")

    def tell_gate(self, b, t, what, but=(), urgent=True, inner=None):
        gx, gy = self.gate_at(b)
        for q in self.alive():
            x, y, _ = self.at(q, t)
            if q.id not in but and math.hypot(x - gx, y - gy) < 34 and (inner is None or self.in_walls(b, x, y) == inner):
                self.strike(q, t, what, urgent)

    def act_break(self, p, L, c, who, end):
        b = self.gate_near(p, 60)
        spot = b and b.get("barred") and self.gate_spot(p, b, False)
        if not spot:
            yield from self.pause(p, .05, "stand", "Looking around")
            return "There is no barred gate that you can get at from here." if not b or b.get("barred") else "The gate is open. You can walk through."
        if not (yield from self.go(p, *spot, "Going for the gate")):
            return "You couldn't get to the gate."
        w, t = self.weapon(p), p.t
        end = min(max(end, t + .3), t + .8)
        while p.t < end and b.get("barred"):
            yield from self.pause(p, .05, "chop", f"Hacking at the gate with {one(w)}" if w else "Kicking at the gate")
            if self.captive(p, p.t) or not b.get("barred"):
                break
            was = b.get("stands", GATE)
            b["stands"] = was - (ARMS[w]["gate"] if w else 1) * self.brawn(p) * self.r.uniform(.7, 1.3)
            if b["stands"] <= 0:
                self.set_gate(b, False, p.t)
                b["stands"] = 0
                self.event(p.t, f"{p.name} breaks down the gate of the {b['kind']}.", 5, self.gate_at(b), (p.id,))
                self.tell_gate(b, p.t, f"The gate of the {b['kind']} breaks open. Anybody can walk through it now.", (p.id,))
                return "The gate broke open. You can walk through it now."
            for k in (.999, .75, .5, .25):
                if b["stands"] <= GATE * k < was or k == .999 and was == GATE:
                    self.tell_gate(b, p.t, f"{p.name} is hacking at the gate from outside. It is {self.gate_state(b)}.", (p.id,), inner=True)
                    break
        return "The gate is open." if not b.get("barred") else f"You hacked at the gate. It is {self.gate_state(b)}."

    def act_bar(self, p, L, c, who, end):
        return (yield from self.gate_job(p, True))

    def act_open(self, p, L, c, who, end):
        return (yield from self.gate_job(p, False))

    def gate_job(self, p, shut):
        b = self.gate_near(p, 60)
        if not b or b.get("stands", GATE) <= 0 or bool(b.get("barred")) == shut:
            yield from self.pause(p, .05, "stand", "Looking around")
            return "There is no gate here." if not b else "The gate is broken." if b.get("stands", GATE) <= 0 else f"The gate is {self.gate_state(b)} already."
        spot = self.gate_spot(p, b, True)
        if not spot or not (yield from self.go(p, *spot, "Going to the gate")):
            return "You can't get to the inside of the gate."
        yield from self.pause(p, .04, "build", "Barring the gate" if shut else "Opening the gate")
        if self.captive(p, p.t) or b.get("stands", GATE) <= 0 or bool(b.get("barred")) == shut:
            return f"The gate is {self.gate_state(b)}."
        self.set_gate(b, shut, p.t)
        self.event(p.t, f"{p.name} {'bars' if shut else 'opens'} the gate of the {b['kind']}.", 3, self.gate_at(b), (p.id,))
        self.tell_gate(b, p.t, f"{p.name} {'closes and bars' if shut else 'opens'} the gate of the {b['kind']}.", (p.id,))
        return f"You {'barred' if shut else 'opened'} the gate."

    # ---- what they choose --------------------------------------------------------------------------------------------
    def act_shoot(self, p, L, c, who, end):
        if "bow" not in p.arms:
            yield from self.pause(p, .05, "stand", "Looking around")
            return "You have no bow."
        if not self.quiver(p):
            yield from self.pause(p, .05, "stand", "Reaching for an arrow")
            return "You have no arrows left."
        L.quick, L.manner, L.fights = True, "careful", None
        x, y, _ = self.at(who, p.t)
        if not (math.hypot(x - p.x, y - p.y) <= RANGE and self.clear(p.x, p.y, x, y)):
            spot = self.shot_spot(p, who)
            if not (yield from self.go(p, *spot, f"Looking for a clear shot at {who.name}") if spot else self.walk_up(p, who, RANGE - 3, f"Looking for a clear shot at {who.name}")):
                return f"You couldn't get a clear shot at {who.name}."
        yield from self.pause(p, .05, "hunt", f"Aiming at {who.name}")
        n, hit, said = 0, 0, ""
        while True:
            x, y, _ = self.at(who, p.t)
            if self.captive(p, p.t) or not who.alive or math.hypot(x - p.x, y - p.y) > RANGE + 2 or not self.clear(p.x, p.y, x, y):
                break
            said, n = self.loose(p, who, p.t), n + 1
            hit += "missed" not in said
            if not p.arrows or p.t >= end or n >= 6 or who not in self.enemies(p, p.t) or who.down > p.t:
                break
            yield from self.pause(p, .1, "hunt", f"Aiming at {who.name}")
        return f"{who.name} was out of sight before you could shoot." if not n else said if n == 1 else f"You shot {n} arrows at {who.name} and hit {'none' if not hit else hit}. The last one: {said}" + ("" if p.arrows > 3 else f" You have {arrows(p.arrows) if p.arrows else 'no arrows'} left.")

    def post(self, p, words):
        """Where a gate or an arrow slit somebody names can be stood at."""
        b = self.gate_near(p, 60)
        if not b:
            return None
        here = (int(p.x), int(p.y))
        if re.search(r"slit|window|loophole", words):
            foe = next(iter(self.enemies(p, p.t)), None)
            spot = foe and self.shot_spot(p, foe)
            if spot:
                return spot
            for _, x, y in sorted((math.dist((x, y), here), x, y) for (x, y), v in self.wall.items() if v.endswith(":window") and self.in_walls(b, x, y)):
                for i, j in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                    if self.cost[y + j][x + i] and self.in_walls(b, x + i, y + j) and self.route(here, (x + i, y + j)) is not None:
                        return x + i + .5, y + j + .6
        if re.search(r"\b(into|inside|through|enter|courtyard|yard)\b", words) or re.search(r"\bcastle\b", words) and "gate" not in words:
            return self.gate_spot(p, b, True)
        if "gate" in words:
            return self.gate_spot(p, b, self.in_walls(b, p.x, p.y))
        return None

    def act_guard(self, p, L, c, who, end):
        words = (c["what"] or "").lower()
        spot = self.post(p, words) or (self.find_place(p, words) if words and not re.search("here|where", words) else None)
        if who and who is not p and who.alive and not spot:
            x, y, _ = self.at(who, p.t)
            spot = self.beside_person(x, y)
        where = words if spot and words else "the spot"
        if spot and not (yield from self.go(p, *spot, f"Going to stand guard at {where}" if words else "Going to stand guard")):
            return "You couldn't get there."
        post, did, L.thought, L.shape = (p.x, p.y), [], p.t, self.look_of(p)
        try:
            yield from self.keep_watch(p, L, end, post, did)
        finally:
            L.manner = None
        return "You stood guard" + (f", and struck or shot {len(did)} time{'s' if len(did) > 1 else ''}. The last one: {did[-1]}" if did else ". No enemy came within reach.")

    def keep_watch(self, p, L, end, post, did):
        while p.t < end and not self.captive(p, p.t) and not p.down > p.t:
            foes = [(math.hypot(x - p.x, y - p.y), q) for q in self.enemies(p, p.t) if not q.down > p.t for x, y, _ in [self.at(q, p.t)] if self.clear(p.x, p.y, x, y)]
            L.quick, L.manner = bool(foes) or not self.host, "steady" if foes else None  # with nobody around they can be talked to
            if foes:
                self.think_on(p, L, foes[0][1], len(did), did[-1] if did else "")
            near = next((q for d, q in foes if d < 4 and not self.walled_off(p, q, p.t)), None)
            if near and (yield from self.wait_for_it(p, L, near)):
                continue
            if near and (yield from self.close_in(p, L, near, f"Going for {near.name}", 2.6 if self.weapon(p) == "spear" else 1.9)):
                yield from self.pause(p, .02, "fight", f"Fighting with {near.name}")
                did.append(self.blow(p, near, p.t))
                yield from self.pause(p, .1, "fight", f"Fighting with {near.name}")
            elif "bow" in p.arms and self.quiver(p) and foes and foes[0][0] <= RANGE:
                yield from self.pause(p, .1, "hunt", f"Aiming at {foes[0][1].name}")
                x, y, _ = self.at(foes[0][1], p.t)
                if foes[0][1].alive and self.clear(p.x, p.y, x, y):
                    did.append(self.loose(p, foes[0][1], p.t))
            else:
                if math.dist((p.x, p.y), post) > 1:
                    yield from self.go(p, *post, "Going back to stand guard")
                yield from self.pause(p, .1, "stand", "Standing guard")

    def act_tend(self, p, L, c, who, end):
        who = who if who and who.alive else p
        if who is not p and not (yield from self.close_in(p, L, who, f"Going to help {who.name}")):
            return f"You couldn't get to {who.name}."
        L.quick = False
        if not who.bleed:
            yield from self.pause(p, .05, "talk", "Looking at the wounds")
            return f"{'You are' if who is p else who.name + ' is'} not bleeding."
        yield from self.pause(p, .2, "talk", "Binding their own wounds" if who is p else f"Binding {who.name}'s wounds")
        if not who.alive or self.captive(p, p.t):
            return f"You were too late to help {who.name}."
        who.bleed, who.health = 0, min(100, who.health + 6)
        if who is not p:
            self.strike(who, p.t, f"{p.name} binds your wounds. They have stopped bleeding.")
            self.remember(who, p.t, f"{p.name} bound {who.name}'s wounds.", 4)
            self.deed(p, p.t, "gift", f"bound {who.name}'s wounds", who)
        return f"You bound {'your own' if who is p else who.name + chr(39) + 's'} wounds. They have stopped bleeding."

    def enemies(self, p, t):
        """Who is out to fight them, close enough to matter: the other side in a battle, goblins they can see, and anybody who has just attacked them."""
        x, y, _ = self.at(p, t)
        out = []
        for q in self.people:
            if q.alive and q is not p and (q.side != p.side if q.side and p.side else q.wild and not (q.beast and not self.bothers(p, q, t)) or q.id in p.hurt_by and q in self.attackers(p, t)) and not (q.tied or q.cell):
                a, b, _ = self.at(q, t)
                if (d := math.hypot(a - x, b - y)) < (45 if p.side else 24) and (p.side or self.clear(x, y, a, b)):
                    out.append((d, q))
        return [q for _, q in sorted(out, key=lambda o: o[0])]

    def walled_off(self, p, q, t):
        """Whether a barred gate lies between two people."""
        b = self.gate_near(p, 60)
        x, y, _ = self.at(q, t)
        return bool(b and b.get("barred") and self.in_walls(b, p.x, p.y) != self.in_walls(b, x, y))

    # ---- what they are told --------------------------------------------------------------------------------------------
    def war_choices(self, p, t, sees):
        out, b = [], self.gate_near(p) if p.age >= 13 else None
        if "bow" in p.arms and self.quiver(p) and p.age >= 13 and (sees or self.enemies(p, t)):
            out.append("shoot")
        if b and b.get("stands", GATE) > 0:
            inner = self.in_walls(b, p.x, p.y)
            out += ["open"] if b.get("barred") and inner else ["bar"] if not b.get("barred") and inner else ["break"] if b.get("barred") else []
        if p.arms and p.age >= 13 and self.enemies(p, t):
            out.append("guard")
        if p.bleed or any(q.bleed and math.hypot(x - p.x, y - p.y) < 24 for q, x, y, _ in sees):
            out.append("tend")
        return out

    def war_news(self, p, t, do):
        """Only what matters where they are, so that nobody is told about weapons on a quiet day without any."""
        out = []
        if p.arms or self.quiver(p):
            w = self.weapon(p)
            out.append(f"In your hands or on you: {self.kit(p)}." + (f" You hit with your {w}{', which wounds and can kill' if w != 'club' else ''}." if w else ""))
        if "shoot" in do:
            now, soon = [], []
            for q in self.enemies(p, t)[:5]:
                x, y, _ = self.at(q, t)
                d = math.hypot(x - p.x, y - p.y)
                if d <= RANGE and self.clear(p.x, p.y, x, y):
                    now.append(f"{q.name} ({round(d)} steps)")
                elif len(now) + len(soon) < 3 and (spot := self.shot_spot(p, q)):
                    soon.append(f"{q.name} (from {'an arrow slit' if self.covered((*spot, 0), x, y) else 'a spot'} {max(1, round(math.dist(spot, (p.x, p.y))))} steps away)")
            if now or soon:
                out.append("You can shoot now at: " + ", ".join(now + soon) + ".")
        if p.bleed:
            out.append(f"You are {self.bloody(p)}. It goes on for hours unless the wound is bound.")
        b = self.gate_near(p)
        if b:
            gx, gy = self.gate_at(b)
            from lay import way
            out.append(f"You are {p.side + ', ' if p.side else ''}{'inside' if self.in_walls(b, p.x, p.y) else 'outside'} the {b['kind']}. Its gate is {self.gate_state(b)}, {max(1, round(math.dist((gx, gy), (p.x, p.y))))} steps {way(gx - p.x, gy - p.y)}.")
        near = self.lying_near(p)
        shot, near = [d for d, it in near if it[0] == "arrow"], [(d, self.tag(it)) for d, it in near if it[0] != "arrow"][:6]
        if near or shot:
            out.append("Weapons lying around, for anybody to take: " + ", ".join([f"{k} ({max(1, round(d))} steps)" for d, k in near] + ([f"{arrows(len(shot))} (the closest {max(1, round(shot[0]))} steps)"] if shot else [])) + ".")
        also = [ABOUT[k] for k in WAR if k in do and (k != "shoot" or self.enemies(p, t))]  # with nobody to fight it stays among the choices, but isn't talked up
        if also:
            out.append("You can also choose:\n" + "\n".join("- " + w for w in also))
        return out

    def in_arms(self, q):
        """What others see of it."""
        return (f", {q.side}" if q.side else "") + (f", with {' and '.join(w)}" if (w := [*([listed(q.arms)] if q.arms else []), *self.in_sight(q)]) else "") + (f", {self.bloody(q)}" if q.bleed else "")
