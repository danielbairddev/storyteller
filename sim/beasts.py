"""Monsters. BEASTS is the one list of them, and MOVES the one list of what they can do.

They don't think with the language model. Like the goblins they follow a few rules, in stalk(). What makes a fight with one something to be good at:
- every move is announced. People see what it is getting ready for, at whom, and have longer than they need to make up their mind before it comes
- it is aimed at a spot, not at a person. Whoever has left that spot by then is not hit, however they did it
- after a big move the animal is spent for a while. It can't dodge then, and blows go deeper
Nobody is told how to fight them. They are told what can be seen, and remember what happened."""
import math
import random
import re

SPEED = 30            # steps in an hour at a walk, as in village.py
# brawn: how hard it is to hit. hide: how much of a blow or an arrow gets through. near: it goes for whoever comes this close. flees: below this health it only wants to get away. leaves: what a dead one has on it
BEASTS = {
    "boar": {"brawn": 1.7, "hide": .19, "haste": 1.25, "near": 6, "far": 16, "flees": 22, "roam": 9, "moves": ("charge", "gore"), "leaves": {"meat": 5.0}, "calm": "Rooting in the ground", "looks": "grey black scarred old young lean torn-eared bristly red big".split(),
             "about": "Boars live wild in the forest. They are fast and heavy, and an angry one can kill a person. Their meat is good to eat."},
}
# lo, hi: from how far away. wind: how much longer than one decision takes people see it coming. wide: how far to each side it hits. past: how far it runs on. spent: hours it is out of breath afterwards
MOVES = {
    "charge": {"lo": 2.6, "hi": 15, "wind": 2.0, "wide": 1.25, "past": 4, "speed": 3.4, "hurt": 34, "spent": .45, "tell": "lowers its head and scrapes the ground, facing {who}", "next": "It is about to run straight at the spot where {who} {is} standing now",
               "does": "Charging", "you": "runs you down", "seen": "run down", "missed": "ran past", "after": "stands there out of breath"},
    "gore": {"lo": 0, "hi": 2.6, "wind": 1.5, "wide": 1.5, "past": .4, "speed": 2.5, "hurt": 17, "spent": .32, "tell": "drops its head and turns its tusks towards {who}", "next": "It is about to strike at the spot where {who} {is} standing now",
             "does": "Striking with its tusks", "you": "tears into you with its tusks", "seen": "tear into", "missed": "struck at nothing", "after": "is gathering itself again"},
}
AGAIN = 3             # hours after which people notice an animal afresh
DODGE = 'dodge: jump a few steps out of the way of what is coming. "what" is the direction you jump in. With null you take the quickest way out of its path'


def capital(text):
    """Animals are called "the grey boar", which may begin a sentence."""
    return re.sub(r"(^|[.!?] )the (?=\w)", r"\1The ", text)


def off_line(x, y, a, b):
    """How far a point is from the stretch between a and b."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    k = max(0, min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy or 1)))
    return math.hypot(x - a[0] - k * dx, y - a[1] - k * dy)


class Beasts:
    def beasts(self):
        return [p for p in self.people if p.beast and p.alive]

    def beast_called(self, name):
        """"The boar" and "grey boar" both mean the grey boar, as long as there is only one it could be."""
        n = name.lower()
        got = [q for q in self.beasts() if q.name[4:] in n] or [q for q in self.beasts() if re.search(rf"\b{q.beast}\b", n)]
        return got[0] if len(got) == 1 else None

    def beast_meant(self, d, sees):
        """Somebody who only says "the boar" means the closest one they see, and hunting one means going after it."""
        said = f"{d.get('who') or ''} {d.get('what') or '' if d.get('do') == 'hunt' else ''}".lower()
        q = next((q for q, *_ in sees if q.beast and q.name[4:] in said), None) or next((q for q, *_ in sees if q.beast and q.beast in said), None)
        return {**d, "who": q.name, **({"do": "hit"} if d.get("do") == "hunt" else {})} if q else d

    def beast_born(self, kind, x, y, t):
        from village import Person
        r, n = random.Random(f"{kind} {self.seed} {len(self.people)}"), len(self.people)
        used, looks = {q.name for q in self.people}, BEASTS[kind]["looks"]
        name = next((f"the {k} {kind}" for k in r.sample(looks, len(looks)) if f"the {k} {kind}" not in used), f"the {kind} {n}")
        p = Person(f"p{n}", name, r.choice("fm"), 6, kind, -1, 1.0, "beast")
        self.new_mind(p)
        p.dob, p.came, p.t, p.wild, p.beast, p.pack, p.bag = t - 6 * 2304, round(t, 2), t, True, kind, {}, None
        p.skills, p.knows, p.clues, p.master, p.shares, p.practised, p.tongues = {}, {}, {}, None, {}, {}, {}
        p.seen, p.places, p.notes, p.stores, p.deer = 0, {}, {}, None, None
        p.x, p.y = self.free_spot(p, x, y)
        p.bed, p.fed, p.lair = (p.x, p.y), t, (p.x, p.y)
        self.people.append(p)
        self.legs[p.id] = []
        return p

    def beast_day(self, t0):
        for p in self.beasts():
            if not self.captive(p, t0):
                p.health = min(100, p.health + 25)

    # ---- what it does ---------------------------------------------------------------------------------------------
    def stalk(self, p, L):
        """Everything an animal does. The first rule that fits is followed, and then it looks again."""
        k, r = BEASTS[p.beast], random.Random(f"{p.id} {p.t:.3f}")
        while self.host or p.t < self.sunrise + 23.8:
            t, p.move = p.t, None
            if self.captive(p, t):
                yield from self.pause(p, max(.05, p.down - t), "sleep", "Lying on the ground")
                continue
            self.show_beast(p, t)
            q = self.quarry(p, t)
            if q and p.health < k["flees"]:
                p.mood = "away"
                x, y, _ = self.at(q, t)
                a = math.atan2(p.y - y, p.x - x) + r.uniform(-.6, .6)
                yield from self.steps(p, self.open_spot(p, p.x + math.cos(a) * 12, p.y + math.sin(a) * 12), k["haste"], "Running away")
            elif q:
                p.mood = "angry"
                yield from self.go_for(p, q, k, r)
            else:
                p.mood = None
                if math.dist((p.x, p.y), p.lair) > k["roam"] or r.random() < .35:
                    a, d = r.uniform(0, math.tau), r.uniform(0, k["roam"] * .8)
                    yield from self.steps(p, self.open_spot(p, p.lair[0] + math.cos(a) * d, p.lair[1] + math.sin(a) * d), .6, "Wandering")
                else:
                    yield from self.pause(p, r.uniform(.12, .3), "stand", k["calm"])

    def open_spot(self, p, x, y):
        x, y = max(3, min(len(self.cost[0]) - 4, x)), max(3, min(len(self.cost) - 4, y))
        return (x, y) if self.cost[int(y)][int(x)] else (p.x, p.y)

    def quarry(self, p, t):
        """Whom it goes for: whoever hurt it last and is still around, or else whoever has come too close. It leaves children and those who lie on the ground alone."""
        k = BEASTS[p.beast]
        close = [(math.hypot(x - p.x, y - p.y), q.id, q) for q, x, y, act in self.near(p.x, p.y, t, 24, (p.id,)) if not q.wild and q.age >= 13 and not self.captive(q, t)]
        hurt = [c for c in close if t - p.foes.get(c[1], -9) < 1.5]
        after = [(t - s, i, q) for i, s in p.foes.items() if t - s < .8 and (q := self.by_id(i)).alive and not q.wild and not self.captive(q, t) and math.dist(self.at(q, t)[:2], (p.x, p.y)) < 32]  # it goes to where the arrow came from, seen or not
        return min(hurt or after or [c for c in close if c[0] < (k["far"] if p.mood == "angry" else k["near"])], default=(0, 0, None))[2]

    def go_for(self, p, q, k, r):
        x, y, _ = self.at(q, p.t)
        d = math.hypot(x - p.x, y - p.y)
        can = [m for m in k["moves"] if MOVES[m]["lo"] <= d <= MOVES[m]["hi"] and self.open_line(p.x, p.y, x, y)]
        if can:
            yield from self.strike_out(p, q, can[0])
        else:
            yield from self.steps(p, (x, y), k["haste"], f"Going for {q.name}")

    def open_line(self, ax, ay, bx, by):
        """Whether it could run there in a straight line."""
        n = max(1, int(math.hypot(bx - ax, by - ay) * 2))
        return all(self.cost[int(ay + (by - ay) * i / n)][int(ax + (bx - ax) * i / n)] for i in range(1, n))

    # ---- a move: seen coming, carried out, spent --------------------------------------------------------------------
    def strike_out(self, p, q, name):
        m, t = MOVES[name], p.t
        x, y, _ = self.at(q, t)
        d = math.hypot(x - p.x, y - p.y) or 1
        a, b = (p.x, p.y), (x + (x - p.x) / d * m["past"], y + (y - p.y) / d * m["past"])
        until = t + self.wits() * m["wind"] + .06
        p.move = {"do": name, "at": q.id, "from": a, "to": b, "until": until}
        self.log.append({"k": "move", "t": round(t, 3), "who": p.id, "do": name, "from": [round(c, 2) for c in a], "to": [round(c, 2) for c in b], "wide": m["wide"], "until": round(until, 3)})
        self.announce(p, q, m, t)
        yield from self.pause(p, until - t, "stand", f"Getting ready to charge at {q.name}" if name == "charge" else f"Facing {q.name}")
        hit, wall = yield from self.rush(p, m)
        p.move = None
        if not p.alive or self.captive(p, p.t):
            return
        rest = max(m["spent"], self.wits() * m["spent"] * 5) * (1.6 if wall else 1)  # long enough for people to use it, however fast time runs
        p.spent = p.t + rest
        for w, x, y, _ in self.near(p.x, p.y, p.t, 20, (p.id,)):
            if not w.wild and w.id not in hit:
                self.strike(w, p.t, f"{p.name} {m['missed']}{' ' + ('you' if w is q else q.name) if m['past'] > 1 and q.id not in hit else '' if hit else ''} {'and ran into something solid. It' if wall else 'and'} {'is dazed' if wall else m['after']}, {self.there(w, x, y, p.x, p.y)}." if not hit else f"{p.name} {m['after']}, {self.there(w, x, y, p.x, p.y)}.", w is q or p.id in w.hurt_by or w.id in p.foes)
        yield from self.pause(p, rest, "stand", "Out of breath" if not wall else "Dazed")

    @staticmethod
    def there(w, x, y, a, b):
        from lay import way
        d = max(1, round(math.hypot(a - x, b - y)))
        return f"{d} step{'s' if d > 1 else ''} {way(a - x, b - y)} of you"

    def announce(self, p, q, m, t):
        for w, x, y, _ in self.near(p.x, p.y, t, 24, (p.id,)):
            if w.wild:
                continue
            p.saw[w.id] = t
            you = {"who": "you", "is": "are"} if w is q else {"who": q.name, "is": "is"}
            also = w is not q and self.in_way(p, x, y)
            if (w is q or also) and self.lives and (M := self.lives.get(w.id)) and M.doing in ("hit", "shoot", "guard"):  # they see it in the middle of the fight
                M.quick = False
            self.strike(w, t, f"{p.name}, {self.there(w, x, y, p.x, p.y)}, {m['tell'].format(**you)}. {m['next'].format(**you)}.{' You are standing in its way too.' if also else ''}", w is q or also)

    def in_way(self, p, x, y):
        return bool(p.move) and off_line(x, y, p.move["from"], p.move["to"]) < MOVES[p.move["do"]]["wide"]

    def rush(self, p, m):
        """The move itself, a bit at a time, so that it hits whoever is there when it comes past."""
        (x0, y0), (x1, y1) = p.move["from"], p.move["to"]
        full, gone, hit = math.dist((x0, y0), (x1, y1)), 0, set()
        ux, uy = (x1 - x0) / full, (y1 - y0) / full
        while gone < full:
            far, wall = 0, False
            while far < min(2.4, full - gone) and not wall:
                if self.cost[int(p.y + uy * (far + .4))][int(p.x + ux * (far + .4))]:
                    far += .4
                else:
                    wall = True
            was = (p.x, p.y)
            if far:
                here = (round(p.x + ux * far, 2), round(p.y + uy * far, 2))
                dt = far / (SPEED * m["speed"])
                self.legs[p.id].append([round(p.t, 3), round(p.t + dt, 3), "walk", [round(p.x, 2), round(p.y, 2), *here], m["does"]])
                p.t, p.x, p.y = p.t + dt, *here
                yield
            if not p.alive or self.captive(p, p.t):
                return hit, False
            for q, x, y, _ in self.near(p.x, p.y, p.t, 6, (p.id,)):
                if q.id not in hit and not q.beast and off_line(x, y, was, (p.x, p.y)) < m["wide"]:
                    hit.add(q.id)
                    self.maul(p, q, p.t, m)
            if wall:
                return hit, True
            gone += far
        return hit, False

    def maul(self, p, q, t, m):
        """What it does to somebody who is in its way."""
        r, p.struck = self.r, t
        self.under_attack(p, q, t)
        shield = "shield" in q.arms and not self.captive(q, t) and r.random() < .4
        q.health -= m["hurt"] * r.uniform(.75, 1.25) * (.5 if "armour" in q.arms else 1) * (.4 if shield else 1)
        self.break_off(q, t)
        self.loosen_grip(q, t)
        self.once(f"fight{p.id}{q.id}{int(t // 3)}", t, f"{p.name} wounds {q.name}.", 3, (q.x, q.y), (p.id, q.id))
        if q.health <= 0:
            self.seen_fight(p, q, t, f"{p.name} {m['seen']} {q.name}, who is dead", first=True)
            self.dies(q, t, "", p)
            return
        self.bleed(q, t, m["hurt"] * (.4 if shield else 1))
        down = q.health <= 18
        if down:
            q.down = t + 4
            self.placed(q)
        if not q.wild:
            self.remember(q, t, f"{p.name} hurt {q.name} badly.", 5)
        self.strike(q, t, f"{p.name} {m['you']}{', though your shield takes some of it' if shield else ''}. You are {self.look_of(q)}{' and ' + self.bloody(q) if self.bloody(q) else ''}.{' You go down and cannot get up for now.' if down else ''}")
        self.seen_fight(p, q, t, f"{p.name} {m['seen']} {q.name}{', who goes down' if down else ''}")

    # ---- what people see of it and can do about it ----------------------------------------------------------------------
    def show_beast(self, p, t):
        """People notice an animal when it comes into view."""
        k = BEASTS[p.beast]
        for w, x, y, _ in self.near(p.x, p.y, t, 20, (p.id,)):
            if w.wild:
                continue
            w.last_seen = {**w.last_seen, p.id: (p.x, p.y, t)}
            was, p.saw[w.id] = p.saw.get(w.id, -99), t
            if t - was > AGAIN:
                self.strike(w, t, f"You see {p.name}, {self.there(w, x, y, p.x, p.y)}{', ' + k['calm'][0].lower() + k['calm'][1:] if not p.mood else ''}.")

    def bothers(self, p, q, t):
        """Whether an animal is something to deal with now, and not only something in the woods."""
        x, y, _ = self.at(p, t)
        return bool(q.mood == "angry" or q.move or q.spent > t or math.hypot(q.x - x, q.y - y) < 10)

    def beast_choices(self, p, t):
        return ["dodge"] if p.age >= 9 and any(b.move and math.hypot(b.x - p.x, b.y - p.y) < 24 for b in self.beasts()) else []

    def unread_move(self, p):
        """Whether something is coming at them that they didn't know of when they were asked."""
        t = self.host.now if self.host else p.t
        x, y, _ = self.at(p, t)
        return any(b.move and b.move["until"] > t and self.in_way(b, x, y) and b.move["until"] != self.lives[p.id].warned for b in self.beasts())

    def beast_news(self, p, t, sees):
        """What is about to happen, and which animal can't defend itself now."""
        out = []
        for b, x, y, _ in sees:
            if not b.beast:
                continue
            if b.move and b.move["until"] > t - .02:
                if self.lives and p.id in self.lives and self.in_way(b, p.x, p.y):
                    self.lives[p.id].warned = b.move["until"]
                q, m = self.by_id(b.move["at"]), MOVES[b.move["do"]]
                you = {"who": "you", "is": "are"} if q is p else {"who": q.name, "is": "is"}
                a, c = b.move["from"], b.move["to"]
                spot = f"It is about to run in a straight line {self.compass(a, c)}, {round(math.dist(a, c))} steps far, {round(m['wide'] * 2)} steps wide and faster than a person can, and {'you are in its way where you stand' if self.in_way(b, p.x, p.y) else 'where you stand now it would miss you'}." if m["past"] > 1 else f"It is about to strike, and {'would hit you where you stand' if self.in_way(b, p.x, p.y) else 'where you stand now it would miss you'}."
                out.append("COMING: " + capital(b.name) + f" {m['tell'].format(**you)}. {spot} There is still time for a few steps before it comes. Blows and arrows won't stop it, unless they kill it.")
            elif b.spent > t:
                out.append(capital(b.name) + " is out of breath for a moment. It can't step aside, and blows go deeper than usual.")
        if self.beast_choices(p, t):
            out.append("You can also choose:\n- " + DODGE)
        return out

    @staticmethod
    def compass(a, b):
        from lay import way
        return way(b[0] - a[0], b[1] - a[1])

    def act_dodge(self, p, L, c, who, end):
        """A few quick steps. Which way is up to them. Without a word about it, the shortest way out."""
        from lay import heading
        L.quick, p.haste, words = True, 2.4, (c["what"] or "").lower()
        moving = [b for b in self.beasts() if b.move and math.hypot(b.x - p.x, b.y - p.y) < 26]
        b = who if who in moving else min(moving, key=lambda b: (not self.in_way(b, p.x, p.y), math.hypot(b.x - p.x, b.y - p.y)), default=None)
        want = heading(words)
        try:
            if b:
                (ax, ay), (bx, by) = b.move["from"], b.move["to"]
                line = math.atan2(by - ay, bx - ax)
                side = (bx - ax) * (p.y - ay) - (by - ay) * (p.x - ax)  # which side of the line they are on already
                ways = [line + math.pi / 2, line - math.pi / 2] if side >= 0 else [line - math.pi / 2, line + math.pi / 2]
                if want is None and (m := "left" in words or -("right" in words)):  # as they see it, facing the animal
                    ways = [math.atan2(b.y - p.y, b.x - p.x) - m * math.pi / 2]
            else:
                ways = [random.Random(f"{p.id} {p.t:.3f}").uniform(0, math.tau)]
            ways = [want] if want is not None else ways
            was = (p.x, p.y)
            if want is None and not words and b and not self.in_way(b, p.x, p.y):
                yield from self.pause(p, max(.05, b.move["until"] + .05 - p.t), "stand", "Watching out")
                return f"You were out of the way of {b.name} already, so you stayed where you were and watched it."
            for a in [w + turn for turn in (0, .5, -.5, .9, -.9) for w in ways]:
                x, y = p.x + math.cos(a) * 3.4, p.y + math.sin(a) * 3.4
                if want is None and b and self.in_way(b, x, y):
                    continue
                if self.open_line(p.x, p.y, x, y) and self.cost[int(y)][int(x)]:
                    yield from self.go(p, x, y, "Jumping out of the way")
                    break
            else:
                yield from self.pause(p, .03, "stand", "Looking for a way out")
                return "You wanted to jump aside, but there was something in the way."
        finally:
            p.haste, L.quick = 1, False
        yield from self.pause(p, .03, "stand", "Watching out")
        still = b and b.move and self.in_way(b, p.x, p.y) and (" That is the way it is about to run, so you are still in its path." if MOVES[b.move["do"]]["past"] > 1 else " It can still reach you there.")
        return f"You jumped {max(1, round(math.dist(was, (p.x, p.y))))} steps {self.compass(was, (p.x, p.y))}.{still or ''}"
