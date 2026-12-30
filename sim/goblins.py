"""A goblin camp in the forest, which now and then sends a few goblins to steal food from the village.

Goblins don't think with the language model. They follow the short list of rules in prowl(). To keep that from being an advantage:
- they have the same body as everybody else, only smaller: the same blows, holds and ropes from force.py work on them and for them
- before every blow, and after every blow or grip they take, they need as long to make up their mind as the villagers do (wits()), until the villager they are up against is fighting
- they walk a few steps at a time and only know what is around them
They never kill anybody and leave children alone. Villagers get no instructions about them, only what can be seen, heard and remembered."""
import math
import random

NAMES = "One-Ear Longnose Patch Stump Redcap Snaggle Limper Wart Bonebead Mudfoot Scar Bent-Tail Squint Rags Fishbreath Moss".split()
FIRST = 2             # the day on which a camp turns up, so that a new village has time to settle in
MOST = 5              # goblins in the camp
QUIET = (30, 60)      # village hours between two raids
NEWCOMER = 72         # hours until somebody new joins a camp that has lost people
EMPTY = 240           # hours until another band moves into a camp that has nobody left
SACK = 3.0            # days of food one goblin carries off
ENOUGH = 6            # they only come when the village has more than this many days of food, so that they never starve anybody
HURTS = 45            # below this health they only want to get away
SLOW = .1             # village hours to make up their mind when nobody is watching the clock
SIGHT = 24            # steps from which people notice them
ABOUT = "Goblins live in the forest and come to steal food from the granary. What they carry off is gone, and they keep coming back for more. They hit whoever is in their way, are smaller and weaker than a grown person, and don't understand your language."


class Goblins:
    band = None        # the camp: where it is, what is in store there, when the next raid is due, and the raid that is on now
    goblins_come = True

    def goblins(self):
        return [p for p in self.people if p.wild and p.alive and not p.beast] if self.band else []

    def bodies(self):
        """Everybody who can be seen, hit or held: the people of the village, the goblins and the monsters."""
        return self.alive() + self.goblins() + self.beasts()

    def goblin_called(self, name):
        """People shorten the names: "One-Ear", "the goblin One-Ear"."""
        n = name.lower()
        got = [q for q in self.goblins() if q.name.split()[1].lower() in n]
        return got[0] if len(got) == 1 else None

    def lost_goblin(self, p):
        """The goblin they saw last, if none is in sight."""
        lost = [(p.last_seen[q.id][2], q.id, q) for q in self.goblins() if q.id in p.last_seen and p.t - p.last_seen[q.id][2] < 3]
        return max(lost)[2] if lost else None

    def goblin_meant(self, d, sees, p=None):
        """Somebody who only says "the goblin" means the one closest to them, and hunting a goblin means going after it."""
        d = self.beast_meant(d, sees)
        who = d.get("who")
        if d.get("do") == "hunt" and "goblin" in f"{who} {d.get('what')}".lower() and any(q.wild and not q.beast for q, *_ in sees):
            d = {**d, "do": "hit", "who": who if isinstance(who, str) and "goblin" in who.lower() else str(d.get("what"))}
            who = d["who"]
        if isinstance(who, str) and "goblin" in who.lower() and not self.named(who):
            q = next((q for q, *_ in sees if q.wild and not q.beast), None) or (self.lost_goblin(p) if p else None)
            return {**d, "who": q.name} if q else d
        return d

    # ---- the camp -------------------------------------------------------------------------------------------
    def set_up_camp(self, t, far=(48, 74), many=3, near=None):
        """A fire, a tent and some mats in a clearing. Uses its own dice, so that nothing else in the village turns out differently."""
        r = random.Random(f"goblins {self.seed} {int(t)}")
        can, (fx, fy) = self.reachable(), self.fire
        room = lambda x, y: all((x + i, y + j) in can and self.terrain[y + j][x + i] != 0 for i in range(-3, 4) for j in range(-2, 4))
        taken = {(int(o["x"]), int(o["y"])) for o in self.objects}
        spots = sorted((x, y) for x, y in can if (math.dist((x, y), near) < 14 if near else far[0] < math.hypot(x - fx, y - fy) < far[1] and self.cost[y][x] > 1.5) and room(x, y))
        if not spots:
            return False
        x, y = min(spots, key=lambda q: (math.dist(q, near), q)) if near else min((spots[r.randrange(len(spots))] for _ in range(60)), key=lambda q: sum((q[0] + i, q[1] + j) in taken for i in range(-3, 4) for j in range(-2, 4)))
        for k, i, j, w, d in (("campfire", 0, 0, 1, 1), ("hide tent", -3, -2, 3, 2), ("straw sleeping mat", 2, -1, 1, 2), ("straw sleeping mat", 3, 1, 1, 2)):
            self.place(k, x + i, y + j, w, d, t)
        self.band = {"at": (x + .5, y + 1.8), "food": 0.0, "next": t + r.uniform(*QUIET) / 2, "raid": None, "newcomer": t + NEWCOMER, "found": t, "raids": 0}
        for _ in range(many):
            self.goblin_born(t)
        return True

    def goblin_born(self, t):
        from village import Person
        r = random.Random(f"goblin {self.seed} {len(self.people)}")
        used = {q.name for q in self.people}
        name = next((f"Goblin {n}" for n in r.sample(NAMES, len(NAMES)) if f"Goblin {n}" not in used), None) or f"Goblin {r.choice(NAMES)}-{len(self.people)}"
        p = Person(f"p{len(self.people)}", name, r.choice("fm"), 20, "goblin", -1, 1.0, "goblin")
        self.new_mind(p)
        p.dob, p.came, p.t, p.wild, p.pack, p.bag = t - 20 * 2304, round(t, 2), t, True, {}, None
        p.skills, p.knows, p.clues, p.master, p.shares, p.practised, p.tongues = {}, {}, {}, None, {}, {}, {}
        p.seen, p.places, p.notes, p.stores, p.deer = 0, {}, {}, None, None
        x, y = self.band["at"]
        p.x, p.y = self.free_spot(p, x + r.uniform(-2, 2), y + r.uniform(0, 1.5))
        if r.random() < .4:
            p.arms = ("club",)
        p.bed, p.fed = (p.x, p.y), t
        self.people.append(p)
        self.legs[p.id] = []
        return p

    def goblin_day(self, t0):
        """Once a day: wounds heal, and somebody new may turn up."""
        if not self.band:
            if self.goblins_come and self.day >= FIRST:
                self.set_up_camp(t0)
            return
        b, here = self.band, self.goblins()
        for p in here:
            if not self.captive(p, t0):
                p.health = min(100, p.health + 25)
        if len(here) >= MOST:
            b["newcomer"] = t0 + NEWCOMER
        elif not here and b["newcomer"] < t0 + EMPTY - NEWCOMER and not b.get("empty"):
            b.update(newcomer=t0 + EMPTY, empty=True)
        elif t0 >= b["newcomer"]:
            for _ in range(3 if not here else 1):
                self.goblin_born(t0)
            b.update(newcomer=t0 + NEWCOMER, empty=False)

    # ---- a raid ---------------------------------------------------------------------------------------------
    def larder(self):
        """Where there is food worth stealing."""
        b = next((b for b in self.buildings if b["kind"] == "granary" and b["p"] >= 1), None)
        return b if b and self.total_food() > ENOUGH * self.need() else None

    def raid_due(self, t):
        """Whoever is awake in the camp when it is time sets out with some of the others. At most one for every three grown villagers."""
        b = self.band
        if b["raid"] and not any(q.mood for q in self.goblins()):
            b["raid"], b["next"] = None, t + self.r.uniform(*QUIET)
        fit = [q for q in self.goblins() if q.health >= 70 and not self.captive(q, t) and math.dist((q.x, q.y), b["at"]) < 14]
        most = min(3, len(fit), b.get("size") or sum(q.age >= 13 for q in self.alive()) // 3)
        if b["raid"] or t < b["next"] or not most or not self.larder():
            return
        b["raids"] += 1
        b["raid"] = {"t": round(t, 2), "who": [q.id for q in fit[:most]], "seen": []}
        for q in fit[:most]:
            q.mood, q.blows = "raid", 0

    def spotted(self, p, t):
        """Whoever can see goblins coming notices it, once in every raid."""
        raid = self.band["raid"]
        if not raid or p.id not in raid["who"]:
            return
        gang, before = [q for i in raid["who"] if (q := self.by_id(i)).alive], dict(raid.get("saw", {}))
        for w, x, y, _ in self.near(p.x, p.y, t, SIGHT, raid["who"]):
            if w.wild:
                continue
            saw = raid.setdefault("saw", {})  # when each of them had a goblin in view last
            again, saw[w.id] = w.id in raid["seen"], t
            if again and t - before.get(w.id, t) < .4:
                continue
            if not again:
                raid["seen"].append(w.id)
            from lay import way
            there = [(q, *self.at(q, t)[:2]) for q in gang]
            there = [(q, a, b) for q, a, b in there if q is p or math.hypot(a - x, b - y) < SIGHT and self.clear(x, y, a, b)]
            said = ", ".join(f"{q.name}, {max(1, round(math.hypot(a - x, b - y)))} steps {way(a - x, b - y)}" for q, a, b in there)
            deaf = [o.name for o, a, b, _ in self.near(x, y, t, 32, (w.id,)) if not o.wild and o.age >= 13 and not any(self.clear(a, b, c, d) and math.hypot(a - c, b - d) < SIGHT for _, c, d in there)][:4]
            alone = f" {' and '.join(filter(None, [', '.join(deaf[:-1]), deaf[-1]]))} can't see {'it' if len(there) == 1 else 'them'} from where they are, but {'is' if len(deaf) == 1 else 'are'} close enough to hear you shout." if deaf else ""
            for q, a, b in there:
                w.last_seen = {**w.last_seen, q.id: (a, b, t)}
            if again:
                self.strike(w, t, f"You see {'the goblin' if len(there) == 1 else f'{len(there)} of the goblins'} again: {said}{', with a sack of food' if any(self.pack(q) for q, *_ in there) else ''}.")
                continue
            self.strike(w, t, f"You see {'a goblin' if len(there) == 1 else f'{len(there)} goblins'}{' coming towards the village' if p.mood == 'raid' else ''}: {said}.{alone}")
        if raid["seen"] and p.mood == "raid" and not raid.get("told"):
            raid["told"] = True
            self.event(t, f"{'Goblins come' if len(gang) > 1 else 'A goblin comes'} out of the forest.", 3, (p.x, p.y), raid["who"])

    def spill(self, p, q, t):
        """A goblin that is beaten or tied up drops what it was carrying, and whoever did it picks it up."""
        if not q.wild or not self.pack(q):
            return ""
        had, q.pack = dict(q.pack), {}
        self.packed(q, t)
        got = sum(self.put_in(p, t, had).values())
        from pack import days
        return f" {q.name} dropped the food it was carrying, and you picked up {days(got)} of it." if got else f" {q.name} dropped the food it was carrying, but you have no room for it."

    # ---- one goblin -------------------------------------------------------------------------------------------
    def wits(self, against=None):
        """How long a goblin needs to make up its mind, in village hours: as long as the villagers have needed lately.
        Whoever it is up against and who is fighting already doesn't have to think about every blow (fight.py), so neither does the goblin."""
        h = self.host
        if not h or against and self.manner(against):
            return SLOW
        sec = sorted(h.times)[len(h.times) // 2] if h.times else 5
        return max(SLOW, min(.8, max(3, sec) * (h.rate or 1 / h.hour)))

    def startle(self, p, t):
        """Something was done to it. It stops, and needs a moment before it does anything about it."""
        L = self.lives.get(p.id) if self.lives else None
        now, was = (self.captive(p, t), round(p.health)), p.felt
        if p.beast and not now[0]:  # it takes a lot to put it off
            return
        if not L or not p.alive or p.led or L.gen is not None and (now == was or L.gen.gi_running):
            return
        p.felt = now
        if L.gen is not None and L.shaken > t and was and now[0] == was[0]:  # it is still reeling from the last blow, and doesn't have to start over
            return
        if not now[0] and p.t > t and was and was[0]:  # it has just been let out
            t = p.t
        else:
            self.cut(p, t)
        if L.gen is not None:
            L.gen.close()
        by = max(p.foes, key=p.foes.get, default=None)
        L.shaken = t + self.wits(by and self.by_id(by))
        L.gen = self.prowl(p, L)
        self.turn_at(p, L)

    def threats(self, p, t):
        """The grown-ups close by who have been hitting or holding goblins."""
        after = {i for g in self.goblins() for i, s in g.foes.items() if t - s < 1}
        return [q for q, *_ in self.near(p.x, p.y, t, 9, (p.id,)) if q.id in after and not self.captive(q, t)]

    def prowl(self, p, L):
        """Everything a goblin does. The first rule that fits is followed, and then it looks again."""
        if p.beast:
            yield from self.stalk(p, L)
            return
        r = random.Random(f"{p.id} {p.t:.3f}")
        if L.shaken > p.t:
            yield from self.pause(p, L.shaken - p.t, "stand", "Reeling")
        while self.host or p.t < self.sunrise + 23.8:
            t, home, how = p.t, self.band["at"], self.captive(p, p.t)
            p.felt = (how, round(p.health))
            if how == "down":
                yield from self.pause(p, max(.05, p.down - t), "rest", "Lying on the ground")  # not "sleep": sleepers aren't seen by anybody
                p.mood = "home" if p.mood else None
                continue
            if how:  # held, tied or locked in
                yield from self.pause(p, self.wits() if how == "held" else 2.0, "fight" if how == "held" else "stand", {"held": "Struggling to get free", "tied": "Working at the ropes", "jail": "Locked in"}[how])
                if self.captive(p, p.t) == how:
                    self.wriggle(p, p.t)
                p.mood = "home"
                continue
            self.raid_due(t)
            self.spotted(p, t)
            foes = self.threats(p, t)
            gang = [q for q in self.goblins() if q.mood == "raid" and math.dist((q.x, q.y), (p.x, p.y)) < 12]
            if p.mood == "raid" and (p.health < HURTS or len(foes) > max(1, len(gang)) or p.pack or not self.larder()):
                p.mood = "home"
            if p.mood == "home" and math.dist((p.x, p.y), home) < 3.5:
                self.back_in_camp(p, t)
            if who := self.in_the_way(p, foes, t):
                yield from self.lash_out(p, who)
            elif p.mood == "raid":
                yield from self.towards_food(p, r)
            elif p.mood == "home" or math.dist((p.x, p.y), home) > 9:
                yield from self.steps(p, home, 1.35 if p.pack or foes or p.health < HURTS else 1.1, "Carrying off a sack of food" if p.pack else "Running back to the forest")
            else:
                if r.random() < .4:
                    yield from self.go(p, home[0] + r.uniform(-3, 3), home[1] + r.uniform(-.5, 2.5), "Shuffling around the camp")
                yield from self.pause(p, min(r.uniform(.3, .9), max(.05, self.band["next"] - p.t) if p.t < self.band["next"] else .3), "talk", "Sitting by the fire")

    def back_in_camp(self, p, t):
        p.mood = None
        if p.pack:
            self.band["food"] += sum(p.pack.values())
            p.pack = {}
            self.packed(p, t)

    def in_the_way(self, p, foes, t):
        """Whom it goes for: somebody who hurt it and is still close, or on the way in whoever stands right in front of it. A badly hurt goblin fights nobody."""
        if p.health < HURTS or p.pack or p.mood == "home" and len(foes) > 1:
            return None
        close = [(math.hypot(x - p.x, y - p.y), q) for q, x, y, act in self.near(p.x, p.y, t, 5, (p.id,)) if not q.wild and q.age >= 13 and self.captive(q, t) != "down" and act != "sleep"]
        hit_me = [(d, q) for d, q in close if t - p.foes.get(q.id, -9) < 1]
        near = [(d, q) for d, q in close if d < 3.2] if p.mood == "raid" and p.blows < 2 else []
        return min(hit_me or near, key=lambda c: (c[0], c[1].id))[1] if hit_me or near else None

    def lash_out(self, p, q):
        """One blow. It needs a moment first, in which the other can see it coming."""
        yield from self.pause(p, self.wits(q), "stand", f"Snarling at {q.name}")
        x, y, _ = self.at(q, p.t)
        if math.hypot(x - p.x, y - p.y) > 1.9:
            if math.hypot(x - p.x, y - p.y) > 6 or not (yield from self.go(p, *self.beside_person(x, y), f"Going for {q.name}")):
                return
            x, y, _ = self.at(q, p.t)
        yield from self.pause(p, .02, "fight", f"Fighting with {q.name}")
        x, y, _ = self.at(q, p.t)
        if q.alive and not self.captive(p, p.t) and math.hypot(x - p.x, y - p.y) < 2.4 and self.captive(q, p.t) != "down":
            p.blows += p.t - p.foes.get(q.id, -9) > 1  # those it wasn't provoked to
            self.blow(p, q, p.t)

    def towards_food(self, p, r):
        b = self.larder()
        if not p.goal_spot or math.dist(p.goal_spot[:2], self.door_of(b)) > 8:
            p.goal_spot = self.item_spot(b, ("grain sacks", "barrel"))
        if math.dist((p.x, p.y), p.goal_spot) > 2.2:
            before = (p.x, p.y)
            yield from self.steps(p, p.goal_spot, 1.0, "Sneaking towards the granary")
            if math.dist(before, (p.x, p.y)) < .3:  # no way through
                p.mood = "home"
                yield from self.pause(p, .05, "stand", "Looking around")
            return
        yield from self.pause(p, .2, "fetch", "Stuffing a sack with food")
        if self.captive(p, p.t):
            return
        got, left = {}, min(SACK, self.hold_most(p), sum(self.food.values()) * .15)
        for k in ("meat", "fish", "berries", "grain", "roots", "cabbages"):
            n = min(self.food.get(k, 0), left)
            if n > .04:
                self.food[k] -= n
                got[k], left = n, left - n
        p.goal_spot, p.mood = None, "home"
        self.put_in(p, p.t, got)
        self.event(p.t, f"{p.name} steals {round(sum(got.values()))} days of food from the granary.", 3, self.door_of(b), (p.id,))
        for w, *_ in self.near(p.x, p.y, p.t, SIGHT, (p.id,)):
            if not w.wild:
                self.strike(w, p.t, f"You see {p.name} come out with a sack of food from the granary.")

    def steps(self, p, to, haste, why):
        """A few steps along the way, so that it can look around again."""
        way = self.route((int(p.x), int(p.y)), (int(to[0]), int(to[1])))
        x, y = to
        if way:
            gone, here = 0, (p.x, p.y)
            for i, j in [(a + .5, b + .6) for a, b in way[1:-1]] + [tuple(to)]:
                d = math.dist(here, (i, j))
                if gone + d > 7:
                    k = (7 - gone) / d
                    x, y = here[0] + (i - here[0]) * k, here[1] + (j - here[1]) * k
                    break
                gone, here, x, y = gone + d, (i, j), i, j
        old, p.haste, t = p.haste, haste, p.t
        try:
            there = yield from self.go(p, x, y, why)
        finally:
            p.haste = old
        if not there or p.t < t + .004:
            yield from self.pause(p, .05, "stand", "Looking around")
        return there
