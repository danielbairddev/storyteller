"""The dead. A body stays where somebody died, with everything they had on them, until somebody carries it away or buries it.

Nobody is told to do anything about it. Whoever is close sees the body, for how long it has been there, and that it can be searched, carried and buried."""
import math
import re

from lay import way
from mind import FEEL
from pack import FOOD, days

NEAR = 16            # steps from which a body is noticed
DIG = 2.0            # hours it takes one person to dig a grave
SMELLS, BONES = 24, 240
ROT = 12             # steps within which a rotting body can make people ill
CLOSE = 4            # a bond this strong counts as somebody close
ABOUT = {
    "search": 'search: go through the things of the dead body you name as the target. You take what you name in "what", such as "the axe", "food" or "everything". With null you only look',
    "carry": 'carry: pick up the dead body you name as the target and lay it down at the place in "what"',
    "bury": f'bury: dig a grave for the dead body you name as the target and lay it in. "what" is the place, or null for {{where}}. It takes one person about {DIG:.0f} hours, and less with others who join',
}


def state(hours):
    return "only bones are left" if hours > BONES else "it smells of rot, which can make people who live or stay close to it ill" if hours > SMELLS else ""


class Remains:
    remains = ()  # {"id", "name", "wild", "x", "y", "t": when they died, "by": who carries it now, "dug": hours of digging so far, "at": where the grave is being dug, "grave": buried}

    def lay_out_dead(self):
        self.log.append({"k": "remains", "t": round(self.now_dead, 3), "list": [[b["id"], round(b["x"], 2), round(b["y"], 2), "grave" if b["grave"] else "carried" if b["by"] else "lies", b["by"], [round(k, 2) for k in b["at"]] if b["dug"] and not b["grave"] else None] for b in self.remains]})

    def fell_dead(self, q, t):
        """Somebody has just died here."""
        for b in self.remains:  # whoever they were carrying ends up beside them
            if b["by"] == q.id:
                b.update(by=None, x=q.x, y=q.y)
        if not self.drive:
            return
        x, y, _ = self.at(q, t) if self.legs.get(q.id) else (q.x, q.y, "")
        for w in self.alive():  # those at home with them hear of it straight away, the others when they see the body or word gets round
            if w.home == q.home:
                self.learn_death(w, q, t)
        self.remains = (*self.remains, {"id": q.id, "name": q.name, "wild": bool(q.wild), "x": x, "y": y, "t": t, "by": None, "dug": 0.0, "at": None, "grave": False})
        self.shift_dead(t)

    def shift_dead(self, t):
        self.now_dead = t
        self.lay_out_dead()

    # ---- what people see -------------------------------------------------------------------------------------
    def dead_here(self, p, far=NEAR):
        """The bodies in sight that nobody has buried, closest first."""
        l = [(0 if b["by"] == p.id else math.hypot(b["x"] - p.x, b["y"] - p.y), i, b) for i, b in enumerate(self.remains) if not b["grave"] and b["by"] in (None, p.id)]
        return [(d, b) for d, _, b in sorted(l, key=lambda q: q[:2]) if d < 3 or d < far and self.clear(p.x, p.y, b["x"], b["y"])]

    def graves(self):
        return [b for b in self.remains if b["grave"]]

    def dead_choices(self, p):
        return ["search", "carry", "bury"] if p.age >= 13 and self.dead_here(p) else []

    def dead_news(self, p, t, do):
        """The bodies close by."""
        here, out = self.dead_here(p), []
        for d, b in here:
            q = self.by_id(b["id"])
            self.learn_death(p, q, t)
            self.remember(p, t, f"{p.name} saw the dead body of {b['name']}.", 1 if b["wild"] else 4, key="body " + b["id"])
            had = f"you have looked through what is on it: {self.belongings(q)}" if p.id in b.get("looked", ()) else ""
            bits = [f"died {self.back(t - b['t'])}", state(t - b["t"]), f"with {self.on_show(q)}" if self.on_show(q) and not had else "", had, f"a grave for it is {round(b['dug'] / DIG * 100)}% dug" if b["dug"] else ""]
            out.append(f"{b['name']} ({', '.join(w for w in bits if w)}), {'right here' if d < 1.5 else f'''{round(d)} steps {way(b['x'] - p.x, b['y'] - p.y)}'''}")
        if not out:
            return []
        lines = ["Dead bodies lying here: " + "; ".join(out[:5]) + (f"; and {len(out) - 5} more" if len(out) > 5 else "") + "."]
        also = [k for k in ABOUT if k in do]
        if also:
            where = "a spot beside the other graves" if self.graves() else "open ground close to where it lies"
            lines.append("You can also choose:\n" + "\n".join("- " + ABOUT[k].replace("{where}", where) for k in also))
        return lines

    # ---- losing somebody ------------------------------------------------------------------------------------------
    def learn_death(self, p, q, t):
        """From now on they know that somebody they knew is dead."""
        if not q.wild and q is not p and q.id not in p.lost:
            p.lost = {**p.lost, q.id: round(t, 2)}

    def word_of_death(self, t):
        """After half a day everybody in the village has heard who died."""
        for b in self.remains:
            if not b["wild"] and 12 < t - b["t"] < 60:
                for p in self.alive():
                    if not p.wild and not p.player:
                        self.learn_death(p, self.by_id(b["id"]), t)

    def losses(self, p, t):
        """Those close to them who have died, as (who, what they were to them, when, how they felt)."""
        out = []
        for i in p.lost:
            q = self.by_id(i)
            if q is None or q.alive or q.died is None:
                continue
            f, why = (*p.bonds.get(i, [0, ""]), "")[:2]
            him, days = "him" if q.sex == "m" else "her", (t - q.died) / 24
            kin = ("your husband" if q.sex == "m" else "your wife") if i == p.widow_of else ("your father" if q.sex == "m" else "your mother") if i in p.parents else ("your son" if q.sex == "m" else "your daughter") if p.id in q.parents else ""
            if not kin and (abs(f) < CLOSE - 1 or days > 24):
                continue
            when = self.back(t - q.died) if days < 24 else "more than a season ago" if days < 96 else "years ago" if days >= 192 else "a year ago"
            felt = f"you {self.you(FEEL[f]).replace('would do', 'would have done')} {him}" if f else ""
            out.append((q, kin, when, felt, why, days))
        return sorted(out, key=lambda l: (not l[1], l[5]))[:4]

    def loss_line(self, p, t):
        some = [f"{q.name}{', ' + kin + ',' if kin else ''} died {when}{' (' + felt + (': ' + why if why and why not in ('married', 'a parent', 'their child') else '') + ')' if felt else ''}" for q, kin, when, felt, why, _ in self.losses(p, t)]
        return ["People you have lost: " + "; ".join(some) + "."] if some else []

    def foul_air(self, p, t):
        """How many rotting bodies lie close to where they live or are."""
        spots = [(p.x, p.y)] + ([p.bed] if p.bed else [])
        return sum(b["by"] is None and not b["grave"] and SMELLS < t - b["t"] < BONES and any(math.hypot(b["x"] - x, b["y"] - y) < ROT for x, y in spots) for b in self.remains)

    def on_show(self, q):
        """What can be seen on somebody without going through their things."""
        from arms import listed
        return " and ".join(w for w in (listed(q.arms) if q.arms else "", f"a {q.bag}" if q.bag and self.pack(q) else "") if w)

    def belongings(self, q):
        from arms import arrows, listed
        food, rest = sum(v for k, v in self.pack(q).items() if k in FOOD), {k: v for k, v in self.pack(q).items() if k not in FOOD and k != "wood"}
        return " and ".join(w for w in (listed(q.arms) if q.arms else "", f"food for {days(food)}" if food > .04 else "", "firewood" if q.pack.get("wood") else "", self.in_words(rest) if rest else "", arrows(self.quiver(q)) if self.quiver(q) else "") if w) or "nothing"

    def corpse(self, p, who, what=""):
        """The body somebody means. None if it isn't clear."""
        here = [b for _, b in self.dead_here(p, 40)]
        text = f"{who or ''} {what or ''}".lower()
        named = [b for b in here if re.search(rf"\b{re.escape(b['name'].lower())}\b", text)] or [b for b in here if b["wild"] and b["name"].split()[-1].lower() in text]
        if named or not here:
            return named[0] if named else None
        if who and self.named(who):  # somebody else, who is alive or lies somewhere out of sight
            return None
        if "goblin" in text:
            return next((b for b in here if b["wild"]), None)
        return here[0] if len(here) == 1 or re.search(r"\bbody|\bcorpse|\bdead\b", text) else None

    def reach_dead(self, p, b, why):
        if b["by"] == p.id:
            return True
        yield from self.go(p, *self.beside_person(b["x"], b["y"]), why)
        return math.hypot(b["x"] - p.x, b["y"] - p.y) < 3 and b["by"] in (None, p.id) and not b["grave"]

    def lost_body(self, b):
        q = self.by_id(b["by"]) if b["by"] else None
        return f"{b['name']} has been buried already." if b["grave"] else f"{q.name} is carrying the body of {b['name']} away." if q else f"You couldn't get to the body of {b['name']}."

    # ---- searching -------------------------------------------------------------------------------------------
    def act_search(self, p, L, c, who, end):
        b = self.corpse(p, c["who"], c["what"] if not c["who"] else "")
        if not b or not c["who"] and any(k in (c["what"] or "").lower() for _, k in self.ruins_here(p, 40)):
            return (yield from self.search_ruin(p, L, c, who, end))
        if not (yield from self.reach_dead(p, b, f"Going to the body of {b['name']}")):
            return self.lost_body(b)
        yield from self.stay(p, p.t + .1, "craft", f"Searching the body of {b['name']}")
        if b["grave"] or b["by"] not in (None, p.id):
            return self.lost_body(b)
        return self.rob(p, b, (c["what"] or "").lower(), p.t)

    def rob(self, p, b, words, t):
        """Take what they named from a body, as far as it is there and they can carry it."""
        from arms import listed
        q, had = self.by_id(b["id"]), self.belongings(self.by_id(b["id"]))
        b["looked"] = [*b.get("looked", ()), p.id]
        if had == "nothing":
            return f"You searched the body of {b['name']}. There is nothing on it."
        taken, twice, asked = self.strip(p, q, words, t)
        if not taken:
            why = f" You have {listed(twice)} already." if twice else " You have no room for more." if asked else " You took nothing." if not words else " What you were looking for isn't there."
            return f"You searched the body of {b['name']}. On it: {had}.{why}"
        self.deed(p, t, "took", f"took {' and '.join(taken)} from the dead body of {b['name']}", q)
        self.log.append({"k": "deed", "t": round(t, 2), "who": p.id, "do": "search", "text": f"{p.name} takes {' and '.join(taken)} from the body of {b['name']}", "seen": []})
        left = self.belongings(q)
        return f"You searched the body of {b['name']} and took {' and '.join(taken)}. {'Nothing is left on it' if left == 'nothing' else f'Still on it: {left}'}."

    def asked_for(self, q, words):
        """Which of somebody's things are meant: (weapons, food and wood, whether the arrows too)."""
        from arms import ARROWS
        every = re.search(r"\b(everything|all|anything|whatever|things|belongings|stuff)\b", words)
        named = self.things_named(words, self.pack(q))
        arms = [k for k in q.arms if every or re.search(rf"\b{k}s?\b", words) or re.search(r"\bweapons?\b", words)]
        rest = {k: v for k, v in self.pack(q).items() if every or (re.search(r"\b(food|bread|grain|meat|fish|berr\w+|roots|cabbages?)\b", words) if k in FOOD else k in named or k in words)}
        return arms, rest, bool(self.quiver(q) and (every or ARROWS.search(words) or "bow" in arms))

    def strip(self, p, q, words, t):
        """Take what they named from somebody, as far as it is there and they can carry it: (what they got, weapons they have already, whether anything they named was there)."""
        from arms import arrows, listed
        self.quiver(p)
        arms, rest, quiver = self.asked_for(q, words)
        got, twice, taken = [k for k in arms if k not in p.arms], [k for k in arms if k in p.arms], []
        if got:
            self.disarm(q, t, *got)
            self.arm(p, t, *got)
            taken.append(listed(got))
        if quiver:
            n = q.arrows
            self.count_arrows(q, t, -n)
            self.count_arrows(p, t, n)
            taken.append(arrows(n))
        if rest:
            put = self.put_in(p, t, rest)
            q.pack = {k: v - put.get(k, 0) for k, v in q.pack.items()}
            self.packed(q, t)
            if (n := sum(v for k, v in put.items() if k in FOOD)) > .04:
                taken.append(f"food for {days(n)}")
            if put.get("wood"):
                taken.append("firewood")
            if things := {k: v for k, v in put.items() if k not in FOOD and k != "wood"}:
                taken.append(self.in_words(things))
        return taken, twice, bool(arms or rest or quiver)

    # ---- carrying --------------------------------------------------------------------------------------------
    def lay_down(self, p, t):
        """Whoever carries a body puts it on the ground where they are at that moment."""
        for b in self.remains:
            if b["by"] == p.id:
                x, y, _ = self.at(p, t) if self.legs.get(p.id) else (p.x, p.y, "")
                b.update(by=None, x=x, y=y)
                self.shift_dead(t)
                return b

    def haul(self, p, b, spot, why):
        """Bring a body to a spot. If they are called away for good, it is laid down where they are."""
        if not (yield from self.reach_dead(p, b, f"Going to the body of {b['name']}")):
            return False
        pace, done = p.haste, False
        b["by"] = p.id
        self.shift_dead(p.t)
        p.haste = pace * .6
        try:
            done = yield from self.go(p, *spot, why)
            yield from self.stay(p, p.t + .05, "fetch", f"Laying down the body of {b['name']}")
        finally:
            p.haste = pace
            self.lay_down(p, min(p.t, self.host.now) if self.host else p.t)
        return done

    def act_carry(self, p, L, c, who, end):
        b = self.corpse(p, c["who"])
        if not b:
            return "There is no dead body here that you could carry."
        spot = self.find_place(p, c["what"]) if c["what"] else None
        if hasattr(spot, "name"):
            spot = self.beside_person(*self.at(spot, p.t)[:2])
        if not isinstance(spot, tuple):
            return f"You don't know where to carry the body of {b['name']}. Name a place, or a direction and how far."
        if not (yield from self.haul(p, b, spot, f"Carrying the body of {b['name']}")):
            return self.lost_body(b)
        return f"You carried the body of {b['name']}, and laid it down {self.place_name(p.x, p.y)}."

    # ---- graves ----------------------------------------------------------------------------------------------
    def grave_spot(self, b, near):
        """Open ground for a grave: in a row with the others, or as close as possible to a place."""
        taken = [g["at"] for g in self.remains if g["at"] and g is not b]
        can = self.reachable()
        beds = {(f["x"], f["y"]) for f in self.fields}
        from world import GRASS, EARTH
        def free(x, y):
            i, j = int(x), int(y)
            return (i, j) in can and self.terrain[j][i] in (GRASS, EARTH) and (i, j) not in beds and math.dist((x, y), self.fire) > 9 \
                and all(abs(x - a) >= 1.9 or abs(y - c) >= 1.5 for a, c in taken) and not any(q["x"] - 2 < x < q["x"] + q["w"] + 2 and q["y"] - 2 < y < q["y"] + q["d"] + 2.5 for q in self.buildings)
        cx, cy = int(near[0]), int(near[1])
        spots = sorted((math.hypot(i, j * 1.4), i, j) for i in range(-24, 25) for j in range(-24, 25))
        return next(((cx + i + .5, cy + j + .6) for _, i, j in spots if free(cx + i + .5, cy + j + .6)), None)

    def act_bury(self, p, L, c, who, end):
        b = self.corpse(p, c["who"])
        if not b:
            return "There is no dead body here to bury."
        if b["by"] == p.id:  # they have it on their shoulder already
            self.lay_down(p, p.t)
        if not b["at"]:
            words = c["what"] or ""
            spot = self.find_place(p, words) if words and not re.search(r"\bhere\b|where (he|she|it|they)", words.lower()) else None
            if hasattr(spot, "name"):
                spot = self.at(spot, p.t)[:2]
            others = [g["at"] for g in self.graves() if math.dist(g["at"], (b["x"], b["y"])) < 60]
            near = spot if isinstance(spot, tuple) else others[-1] if others and (not words or "grave" in words.lower()) else (b["x"], b["y"])
            at = self.grave_spot(b, near)
            if not at:
                return "There is no open ground there for a grave."
            b["at"] = at
        if b["by"] and b["by"] != p.id:  # somebody is bringing it already
            if not (yield from self.go(p, *self.beside_person(*b["at"]), f"Going to dig a grave for {b['name']}")):
                return self.lost_body(b)
        elif math.dist((b["x"], b["y"]), b["at"]) > 3.5 and not (yield from self.haul(p, b, self.beside_person(*b["at"]), f"Carrying the body of {b['name']} to its grave")):
            return self.lost_body(b)
        if math.dist((p.x, p.y), b["at"]) > 3 and not (yield from self.go(p, *self.beside_person(*b["at"]), f"Going to dig a grave for {b['name']}")):
            return f"You couldn't get to where the grave for {b['name']} is to be."
        t, until = p.t, max(end, p.t + 1)
        while not b["grave"] and b["dug"] < DIG and p.t < until - .02:
            yield from self.stay(p, p.t + .1, "farm", f"Digging a grave for {b['name']}")
            b["dug"] = min(DIG, b["dug"] + .1)
            if b["dug"] <= .1:  # from now on there is a hole to be seen
                self.shift_dead(p.t)
        if p.id not in b.setdefault("hands", []):
            b["hands"] = [*b["hands"], p.id]
        if b["grave"]:
            return f"You helped to dig the grave for {b['name']}, who is buried now."
        if b["dug"] < DIG - .01:
            return f"You dug at a grave for {b['name']} for {self.spell(p.t - t)}. It is {round(b['dug'] / DIG * 100)}% dug."
        if b["by"] or math.dist((b["x"], b["y"]), b["at"]) > 4:
            return f"The grave for {b['name']} is dug, but the body isn't here yet."
        b.update(grave=True, x=b["at"][0], y=b["at"][1])
        self.shift_dead(p.t)
        who = [self.by_id(i).name for i in b["hands"]]
        self.event(p.t, f"{' and '.join([', '.join(who[:-1]), who[-1]] if len(who) > 1 else who)} {'bury' if len(who) > 1 else 'buries'} {b['name']}.", 1 if b["wild"] else 3, b["at"], (*b["hands"], b["id"]))
        for i in b["hands"]:
            self.deed(self.by_id(i), p.t, "bury", f"buried {b['name']}", self.by_id(b["id"]))
        for w, *_ in [(p,), *self.near(p.x, p.y, p.t, 20, (p.id,))]:
            self.remember(w, p.t, f"{b['name']} was buried by {' and '.join(who)}.", 1 if b["wild"] else 4, key="grave " + b["id"])
        return f"You buried {b['name']}."
