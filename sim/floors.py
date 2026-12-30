"""Floors: a land closed in by mountains. People arrive in the south with little, monsters live in the wilds between, and a boss stands in a hall in the far north.
Monsters keep away from fires and from finished buildings, so wherever people settle the wilds draw back. Nobody is told; they see it happen."""
import math
import random
import re

ARRIVE = ("Edda", "Torvald", "Maren", "Cob", "Isolde", "Garrick", "Rowan", "Alder", "Sunniva", "Edric", "Kestrel", "Dunstan")
WEAPONS = ("spear", "spear", "axe", "bow", "shield", "club")
FOOD = {"grain": 70.0, "roots": 30.0, "cabbages": 0.0, "berries": 5.0, "meat": 10.0, "fish": 5.0}
SAFE, SETTLED = 13, 8     # steps around a fire, and around a finished building, that monsters stay out of
WILDS = {"near": (60, 86), "far": (38, 58)}  # from which row of the map to which
LIVE = (("near", "boar", 3), ("near", "wolf", 2), ("far", "wolf", 4), ("far", "boar", 2))  # how many of each the wilds hold
FULL, FEW, EVERY = 24, 6, 4  # nobody new comes when this many live here. They come sooner when fewer than FEW are left. Otherwise every so many days
NEW = [("Bryn", "f", 24, "hunter", "restless, brave, impatient"), ("Oswin", "m", 38, "builder", "patient, dry-humoured, stubborn"), ("Tamsin", "f", 31, "farmer", "warm, blunt, hardworking"), ("Leif", "m", 21, "fighter", "cheerful, reckless, loyal"),
       ("Marit", "f", 44, "smith", "precise, quiet, proud"), ("Corin", "m", 27, "forager", "curious, careless, generous"), ("Ysolt", "f", 35, "trader", "charming, calculating, fair"), ("Hale", "m", 29, "farmer", "steady, shy, kind"),
       ("Signe", "f", 22, "fighter", "bold, competitive, honest"), ("Perrin", "m", 33, "hunter", "watchful, sceptical, calm"), ("Elspeth", "f", 40, "forager", "gentle, thoughtful, firm"), ("Rurik", "m", 36, "smith", "loud, warm-hearted, touchy"),
       ("Linnet", "f", 26, "builder", "eager, talkative, exact"), ("Tobin", "m", 23, "forager", "nervous, clever, loyal"), ("Asta", "f", 30, "fighter", "stern, protective, fair"), ("Wilf", "m", 45, "farmer", "slow, cheerful, stubborn")]
# On a floor there is no village and no granary, so whatever the engine tells people about those gets other words
WORDS = [("in a small village long ago", "in a land closed in by mountains, long ago"), ("at home or in the granary", "in the supply pile"), ("outside the village", "away from the landing"), ("in the village", "at the landing"),
         ("the village fire", "the fire at the landing"), ("the village", "the landing"), ("The village", "The landing"), ("granary", "supply pile")]
SWAP = re.compile('"[^"\\n]*"|' + "|".join(a for a, _ in WORDS))
LAND = "Mountains close this land in on all sides. People say that the only way out is a gate in the far north, and that nobody who went there has come back."


class Floors:
    level, town, cleared, came_last, boss = None, "Alderford", None, 0, None

    @staticmethod
    def local_words(text):
        """The same text in the words of a floor. What somebody said stands in quotes and stays as it is."""
        to = dict(WORDS)
        return SWAP.sub(lambda m: to.get(m[0], m[0]), text)

    def plain_place(self, name):
        """A place in the words of a floor, back in the words of the engine."""
        return re.sub(r"\blanding\b", "village fire", re.sub(r"\b(supply pile|pile of supplies|supplies|pile)\b", "granary", name)) if self.level else name

    # ---- the wilds ------------------------------------------------------------------------------------------------
    def havens(self):
        """Every fire, and every finished building with a roof, with how far monsters keep from it. Goblins' own fires don't count."""
        key = (len(self.items), sum(b["p"] >= 1 for b in self.buildings), len(self.buildings))
        if getattr(self, "safe", (None,))[0] != key:
            camp = self.band["at"] if self.band else (-99, -99)
            self.safe = key, [(i["x"] + .5, i["y"] + .5, SAFE) for i in self.items if "fire" in i["k"] and math.dist((i["x"], i["y"]), camp) > 5] + \
                [(b["x"] + b["w"] / 2, b["y"] + b["d"] / 2, SETTLED) for b in self.buildings if b["p"] >= 1 and b["w"] > 2 and b["kind"] in self.PLANS and b["kind"] != "granary"]
        return self.safe[1]

    def haven(self, x, y, more=0):
        return any(math.hypot(x - a, y - b) < r + more for a, b, r in self.havens())

    def outside(self, p, close, t):
        """Whoever stands close to a fire is left alone. They see the animal stop, as long as it is near."""
        free = [c for c in close if not self.haven(*self.at(c[2], t)[:2])]
        for d, i, q in close:
            if d < 11 and (d, i, q) not in free and t - p.shunned.get(i, -9) > 3:
                p.shunned = {**p.shunned, i: t}
                self.strike(q, t, f"{p.name} stops {max(1, round(d))} steps away from you, at the edge of the firelight, and comes no closer.", False)
        return free

    def wild_spots(self, row, seed=0):
        """Places around that row where a monster could live: far from every fire, and out of everybody's sight."""
        r, can = random.Random(f"{self.seed} {self.day} {row:.0f} {seed}"), self.reachable()
        folk = [(q.x, q.y) for q in self.alive()]
        for _ in range(300):
            x, y = r.uniform(18, 100), row + r.uniform(-6, 6)
            if (int(x), int(y)) in can and not self.haven(x, y, 14) and all(math.dist((x, y), f) > 26 for f in folk):
                yield x, y

    def restock(self, t):
        """The wilds fill up again, one animal of a kind a day, as long as there are wilds left."""
        for n, (belt, kind, most) in enumerate(LIVE):
            here = [b for b in self.beasts() if b.beast == kind and b.belt == belt]
            a, b = WILDS[belt]
            for i in range(most - len(here) if not self.stocked else min(1, most - len(here))):
                pack = here[0].lair if here and kind == "wolf" else None
                spot = (pack[0] + i - 1, pack[1] + 1) if pack and not self.haven(*pack, 10) else next(self.wild_spots(random.Random(f"{self.seed} {t} {n} {i}").uniform(a, b), n * 9 + i), None)
                if not spot:
                    continue
                q = self.beast_born(kind, *spot, t)
                q.belt = belt
                here.append(q)
        self.stocked = True

    stocked = False

    # ---- people who arrive --------------------------------------------------------------------------------------------
    def floor_day(self, t):
        if not self.level:
            return
        if self.model:
            self.model.words = self.local_words
        self.restock(t)
        n = len([p for p in self.alive() if not p.player])
        if self.day - self.came_last >= (1 if n < FEW else EVERY) and n < FULL:
            self.newcomers(t, 2)

    def newcomers(self, t, many):
        """Now and then somebody new stands at the landing in the morning."""
        used, r, made = {q.name for q in self.people}, random.Random(f"new {self.seed} {self.day}"), []
        for name, sex, age, role, nature in r.sample([n for n in NEW if n[0] not in used], min(many, len([n for n in NEW if n[0] not in used]))):
            from village import Person
            p = Person(f"p{len(self.people)}", name, sex, age, role, 6, round(r.uniform(.85, 1.2), 2))
            p.dob, p.came, p.t = t - (age + r.uniform(.05, .9)) * 2304, round(t, 2), t
            self.new_mind(p)
            self.new_skills(p, t)
            p.nature = nature
            p.seen, p.places, p.notes, p.stores, p.deer = 0, {}, {}, None, None
            p.x, p.y = self.free_spot(p, self.fire[0] + r.uniform(-4, 4), self.fire[1] + r.uniform(2, 5))
            p.bed, p.fed = (p.x, p.y), None
            self.people.append(p)
            self.legs[p.id] = []
            made.append(p)
        for p in made:
            p.story = f"You arrived in this land today{' with ' + made[1 - made.index(p)].name if len(made) == 2 else ''}. {LAND} Other people have been here for {self.day - self.began} days, and you don't know them yet."
        if made:
            self.came_last = self.day
            for p in made:
                self.food["grain"] += 4
            self.event(t, f"{' and '.join(p.name for p in made)} arrive{'s' if len(made) == 1 else ''} at the landing.", 3, (made[0].x, made[0].y), [p.id for p in made])
            for q in self.alive():
                if q not in made and math.dist((q.x, q.y), self.fire) < 26:
                    self.remember(q, t, f"{' and '.join(p.name for p in made)} arrived at the landing, as you once did.", 3)
        return made

    began = 0

    # ---- the end of a floor -----------------------------------------------------------------------------------------
    def boss_dead(self, q, t):
        if not self.level or q.id != self.boss or self.cleared is not None:
            return
        self.cleared, b = round(t, 2), next(b for b in self.buildings if b["kind"] == "great hall")
        x, y = b["x"] + b["w"] // 2, b["y"]
        for i in (-1, 0, 1):
            self.build_piece(b, ("wall", x + i, y, "stone:door"), t)
        self.event(t, f"{q.name} is dead, and the gate at the north end of its hall opens.", 5, (x + .5, y + 1.5), ())
        for p in self.alive():
            near = math.dist(self.at(p, t)[:2], (x, y)) < 34
            what = "The gate at the north end of the hall swings open by itself. Behind it stairs lead up, with daylight at the top." if near else "A long, deep horn sounds from the far north, louder than thunder. You have never heard it before."
            self.strike(p, t, what)
            self.remember(p, t, what, 5)


def clear_land(v, pile):
    """No village at all: grass, a fire, and a pile of supplies that has to do for a granary."""
    from village import COST
    from world import EARTH, FIELD, GRASS, ROAD
    v.terrain[:] = [[GRASS if c in (EARTH, ROAD, FIELD) and not (v.level and c == ROAD) else c for c in row] for row in v.terrain]
    v.cost[:] = [[COST[c] for c in row] for row in v.terrain]
    v.floor, v.wall, v.roof, v.items, v.fields, v.reach, v.flat = {}, {}, {}, [], [], None, None
    v.paths.clear()
    v.tiles_of.clear()
    v.cost[0][0] = 0
    for b in v.buildings:
        b.update(x=0, y=0, w=0, d=0, p=1, todo=[], seen=True, pantry=0.0, front=(.5, .5), door=(0, 0), kind="nothing")
    x, y = int(v.fire[0]) + pile[0], int(v.fire[1]) + pile[1]
    v.buildings[6].update(kind="granary", x=x, y=y, w=7, d=3, front=(x + 3.5, y + 3.6))
    v.place("campfire", int(v.fire[0]), int(v.fire[1]))
    for k, i in (("grain sacks", 1), ("grain sacks", 2), ("barrel", 3), ("barrel", 4), ("wooden chest", 5)):
        v.place(k, x + i, y + 1)


def first_floor(v):
    """Turn a village that has just been made on the land of a floor into the first morning at the landing."""
    v.level, v.town, v.began = 1, "the landing", v.day
    v.drop_plots()
    clear_land(v, (5, -3))
    v.animals = [a for a in v.animals if a["k"] in ("deer", "rabbit")]
    v.food, v.wood, v.stone, v.equipped = dict(FOOD), 30.0, 0.0, True
    v.buildings[6]["goods"] = {"iron": 2.0}
    x, y = 65, 6
    v.sweep(x, y, 27, 23, 0)
    raise_hall(v, x, y)["seen"] = True
    v.setup_sight()
    here, r = [p for p in v.people if p.name in ARRIVE], random.Random(f"landing {v.seed}")
    for p in v.people:
        p.mem, p.want, p.fear, p.secret, p.arms, p.due, p.parents = [], "", "", None, (), None, []
        p.bonds = {p.partner: [4, "married"]} if p.partner else {}
        if p not in here:
            p.alive, p.left = False, -1
    v.log = [m for m in v.log if m["k"] != "mem"]
    for n, p in enumerate(here):
        a = n / len(here) * math.tau
        p.x, p.y = v.free_spot(p, v.fire[0] + math.cos(a) * r.uniform(3, 6), v.fire[1] + math.sin(a) * r.uniform(2.5, 4.5))
        p.home, p.bed = 6, (p.x, p.y)
        p.story = f"You arrived in this land this morning with eleven others. {LAND} There are no houses and no fields here, only a fire and a supply pile with food for about ten days, and a few weapons that lie on the ground."
    v.lay_arms(0, [(k, v.fire[0] - 7 + i * 1.1, v.fire[1] - 2.5) for i, k in enumerate(WEAPONS)] + [("arrow", v.fire[0] - 3.7 + i * .15, v.fire[1] - 1.6) for i in range(12)])
    g = v.beast_born("giant", x + 13.5, y + 7.5, 0)
    g.x, g.y = g.lair = g.bed = (x + 13.5, y + 7.5)
    v.boss = g.id
    v.set_up_camp(0, near=(94, 50))
    v.restock(0)
    return v


def hall_blocks(w=27, d=23):
    """A stone hall without a roof, open to the south, with six thick pillars. As blocks() in design.py."""
    mid = w // 2
    way_in = {(mid + i, d - 1) for i in (-1, 0, 1)}
    wall = {(x, y): "stone" for x in range(w) for y in range(d) if (x in (0, w - 1) or y in (0, d - 1)) and (x, y) not in way_in}
    for x in (6, w - 8):
        for y in (4, 10, 16):
            wall.update({(x + i, y + j): "stone" for i in (0, 1) for j in (0, 1)})
    floor = {(x, y): "flagstone" for x in range(w) for y in range(d) if (x, y) not in wall}
    return {"w": w, "d": d, "wall": wall, "floor": floor, "roof": {}, "items": [("standing lantern", mid - 5, 1, 1, 1), ("standing lantern", mid + 5, 1, 1, 1)],
            "door": (mid, d - 1), "front": (mid, d + 1), "parts": [[0, 0, w, d]]}


def raise_hall(v, x, y, t=0):
    """The hall of a floor, finished long ago, with its north west corner here."""
    b = v.mark("great hall", {"form": "house", "walls": "stone", "floor": "flagstone", "roof": None, "shape": "square", "wide": 27, "deep": 23, "rooms": [], "inside": [], "thought": ""}, hall_blocks(), x, y, t)
    for job in b["todo"]:
        v.build_piece(b, job, t)
    b.update(todo=[], p=1, by=None, text="a great stone hall without a roof, with thick pillars")
    return b
