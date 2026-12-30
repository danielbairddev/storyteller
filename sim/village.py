"""The village: bodies, work, weather and food. Minds and eyesight live in mind.py and sight.py. Every movement is recorded for playback."""
import base64, heapq, math, random, zlib
from beasts import capital
from drive import Drive
from kin import Kin
from knowhow import Knowhow
from mind import Minds, JOBS
from pack import Pack
from structures import STRUCTURES, Structures
from peoples import RACES
from sight import Sight
from spirits import Spirits
from world import make_world, W, H, DEEP, SHALLOW, ROCK, FOREST, SAND, GRASS, MARSH, ROAD, EARTH, FIELD, BRIDGE

DAY, YEAR = 24.0, 96
SEASONS = ["spring", "summer", "autumn", "winter"]
SPEED = 30.0  # tiles an hour
COST = {DEEP: 0, SHALLOW: 0, ROCK: 2.2, FOREST: 1.6, MARSH: 2.4, FIELD: 1.7, SAND: 1.2, GRASS: 1.15, ROAD: .8, EARTH: .9, BRIDGE: .8}

# Outer size of each building in tiles, walls included, and what it is made of: wall, floor, roof
PLANS = {"long hut": (13, 7, "wattle", "straw earth", "thatch"), "cottage": (9, 7, "timber", "planks", "thatch"),
         "stone cottage": (9, 7, "stone", "flagstone", "shingle"), "granary": (7, 5, "timber", "planks", "thatch"),
         "workshop": (8, 6, "timber", "packed earth", "shingle"), "barn": (11, 8, "timber", "straw earth", "shingle"),
         "sheep pen": (9, 7, "fence", None, None), "shelter": (9, 6, "wattle", "straw earth", "thatch")}
PLANS = {**{k: (*q["size"], *q.get("made", (None, None, None))) for k, q in STRUCTURES.items()}, **PLANS}
HOMES = {"long hut", "cottage", "stone cottage", "shelter"}
WALKABLE = {"woven rug seen from above", "bench", "stool"}
SOCIAL = {"talk", "eat", "rest"}
BEDS = {"single bed", "double bed", "baby's cradle", "straw sleeping mat"}


class Person:
    moving = False
    half = None  # what they have begun to make: {what: hours put into it}
    aimed = part = None  # the very tree, plot or part of a building they mean to work on
    haste, aim, ate = 1, "", -1  # when they decide for themselves: running, what they mean to do, and the last day they ate
    fed = going = None  # when they last ate, and what they were doing when the day ended
    pack = bag = None  # what they carry, and what they carry it in
    haul = None  # what they have gathered on this trip
    met = {}  # whom they last spent time with, and on which day
    site = None  # the building they chose to work on
    struck = -99  # when they last hit out at somebody
    known, began = {}, {}  # what they know about others, and whom they went for, unprovoked
    lunge = {}  # who tried to grab them lately
    grip, tied, cell, led, down = {}, None, None, None, -1.0  # who has hold of them, tied up, which jail, who is leading them away, and until when they are beaten
    goals, goal_n = (), 0  # what they have set out to do, and how many goals they have ever had
    past, digest = (), None  # what they no longer know word for word, and what it was boiled down to
    diary, news = (), ()  # what they did and noticed lately
    shown, shown_at, struck_at = None, 0, -9.0  # their state as last written down for whoever is watching, and when they were last struck
    hurt_by = {}  # who has gone for them: since when, when last, and how often
    trained = {}  # what fights and lessons have taught them: "fighting" or "shooting with a bow" -> 0 to 1
    marks = {}  # deeds that still lift or weigh on them: kind -> (when, what)
    lost, widow_of = {}, None  # the dead they know of and when they heard, and the husband or wife who died
    wild, mood, felt, blows, goal_spot, foes, last_seen = False, None, None, 0, None, {}, {}  # a goblin, what it is up to, how it was when it last looked, how many it has hit in this raid, where the food is, and who hit or grabbed it when
    beast, move, spent, lair, saw, told_moves, belt, shunned = None, None, -9.0, None, {}, frozenset(), None, {}  # which kind of animal, the move it has announced, until when it is out of breath, where it lives, and who has noticed it when. See beasts.py
    loot = {}  # what they took from somebody by force and still have: {that person: (what, when)}
    arrows = None  # how many they have. None: nobody has counted yet
    arms, bleed, bled, shot_at, side = (), 0.0, 0.0, -9.0, None  # weapons, how fast they lose blood and since when that was worked out, and which group they belong to
    player, left = False, None  # someone at the keyboard, and when they left

    def __init__(s, pid, name, sex, age, role, home, skill, race="human"):
        s.id, s.name, s.sex, s.age, s.role, s.home, s.skill, s.race = pid, name, sex, age, role, home, skill, race
        s.grave = False
        s.dob, s.came, s.widowed, s.smitten, s.heard_today = 0.0, None, -999, {}, {}
        s.partner, s.parents, s.due = None, [], None
        s.hunger, s.health, s.ill, s.alive = 0.0, 100.0, 0, True
        s.x = s.y = s.t = 0.0
        s.bed, s.born, s.died = None, None, None

    child = property(lambda s: s.age < RACES[s.race]["grown"])
    frail = property(lambda s: s.age >= RACES[s.race]["old"])
    infant = property(lambda s: s.age < 3)


class Village(Spirits, Pack, Structures, Drive, Sight, Minds, Kin, Knowhow):
    PLANS, HOMES = PLANS, HOMES
    real_time, host, piece, today = False, None, None, None
    nightless = None  # the day from which on there is no day and night any more

    eased = False

    def __init__(self, seed=7, model=None, talks=2, choices=2, strangers=True, floor=False):
        self.eased = True
        self.seed, self.r, self.strangers = seed, random.Random(seed), strangers
        self.homes, self.roles, self.unions = [], [], []
        w = make_world(seed, floor)
        self.terrain = [[int(c) for c in row] for row in w["terrain"]]
        self.objects, self.fields, self.world = w["objects"], w["fields"], w
        for f in self.fields:
            f.update(stage=0, grow=0.0)
        self.day, self.food = 0, {"grain": 170.0, "roots": 60.0, "cabbages": 0.0, "berries": 0.0, "meat": 25.0, "fish": 20.0}
        self.wood, self.known_ruins, self.said = 30.0, set(), set()
        self.changed, self.paths, self.tiles_of, self.reach, self.flat = {}, {}, {}, None, None
        self.legs, self.events, self.changes, self.frames = {}, [], [], []
        self.buildings, self.people, self.animals = [], [], []
        cx, cy = w["village"]
        self.fire = (cx + .5, cy + .8)
        self.floor, self.wall, self.roof, self.items, self.stone = {}, {}, {}, [], 12.0
        self.cost = [[COST[c] for c in row] for row in self.terrain]
        for kind, x, y, built in [("long hut", cx - 22, cy - 14, 1), ("cottage", cx - 6, cy - 14, 1), ("cottage", cx + 6, cy - 14, 1),
                                  ("cottage", cx - 22, cy, 1), ("stone cottage", cx + 12, cy, 1), ("cottage", cx - 11, cy + 12, 1),
                                  ("granary", cx + 18, cy - 12, 1), ("workshop", cx + 2, cy + 12, 1), ("sheep pen", cx + 14, cy + 12, 1),
                                  ("cottage", cx - 24, cy + 11, 0), ("barn", cx - 38, cy - 13, 0)]:
            wd, d = PLANS[kind][:2]
            b = {"id": len(self.buildings), "kind": kind, "x": x, "y": y, "w": wd, "d": d, "p": 1 if built else 0, "todo": [], "seen": bool(built), "pantry": 12.0 if built else 0.0}
            self.buildings.append(b)
        self.objects[:] = [o for o in self.objects if not any(
            b["x"] - 2 < o["x"] < b["x"] + b["w"] + 2 and b["y"] - 2 < o["y"] < b["y"] + b["d"] + 3 for b in self.buildings)]
        self.found_people()
        for k, x, y, wd, d in [("campfire", cx, cy, 1, 1), ("stone well", cx + 7, cy + 4, 2, 1)]:
            self.place(k, x, y, wd, d)
        for b in self.buildings:
            b["todo"] = self.blueprint(b)
            if b["p"]:
                for job in b["todo"]:
                    self.build_piece(b, job, 0)
                b["todo"] = []
        self.changes, self.events = [], []
        self.found_animals()
        for a in self.people + self.animals:
            self.legs[a.id if isinstance(a, Person) else a["id"]] = []
        for p in self.people:
            p.x, p.y = p.bed
        self.weather, self.event_n = {"temp": 10, "sky": "clear"}, 0
        self.setup_sight()
        self.ores = [i for i, o in enumerate(self.objects) if o["k"] == "copper ore"]
        self.setup_knowhow()
        self.setup_minds(model, talks, choices)
        self.setup_kin()

    # ---- setting up -------------------------------------------------------
    def found_people(self):
        # (house, [(name, sex, age, role)]) ; the first two adults of a house are a couple when "pair" is set
        fam = [(0, True, [("Edda", "f", 37, "farmer"), ("Torvald", "m", 41, "farmer"), ("Hanne", "f", 68, "elder"), ("Wynn", "f", 15, "forager"), ("Pip", "m", 9, "child"), ("Lark", "f", 6, "child")]),
               (1, True, [("Maren", "f", 33, "farmer"), ("Cob", "m", 35, "builder"), ("Tansy", "f", 10, "child"), ("Bram", "m", 4, "child")]),
               (2, True, [("Isolde", "f", 29, "forager"), ("Garrick", "m", 31, "fighter"), ("Nell", "f", 7, "child")]),
               (3, True, [("Rowan", "f", 24, "forager"), ("Alder", "m", 26, "farmer")]),
               (4, False, [("Osric", "m", 63, "elder"), ("Sunniva", "f", 28, "trader"), ("Edric", "m", 22, "builder")]),
               (5, False, [("Kestrel", "f", 27, "hunter"), ("Dunstan", "m", 32, "smith")])]
        for house, pair, members in fam:
            made = []
            for n, sex, age, role in members:
                p = Person(f"p{len(self.people)}", n, sex, age, role, house, round(self.r.uniform(.8, 1.2), 2))
                made.append(p)
                self.people.append(p)
            if pair:
                made[0].partner, made[1].partner = made[1].id, made[0].id
                for k in made[2:]:
                    if k.age < 20:
                        k.parents = [made[0].id, made[1].id]
            elif house == 4:
                made[1].parents = made[2].parents = [made[0].id]
        next(p for p in self.people if p.name == "Rowan").due = 40 + self.r.randint(0, 10)

    def blueprint(self, b):
        """Every piece a building needs, in the order it gets built: floor, walls, door, furniture, roof."""
        wall, floor, roof = PLANS[b["kind"]][2:]
        x0, y0, wd, d = b["x"], b["y"], b["w"], b["d"]
        inner = [(x, y) for y in range(y0 + 1, y0 + d - 1) for x in range(x0 + 1, x0 + wd - 1)]
        ring = [(x, y) for y in range(y0, y0 + d) for x in range(x0, x0 + wd) if (x, y) not in set(inner)]
        gate = (x0 + wd // 2, y0 + d - 1)
        b["door"] = gate
        windows = {(gate[0] - 2, gate[1]), (gate[0] + 2, gate[1])} if b["kind"] in HOMES else set()
        jobs = [("floor", x, y, floor) for x, y in inner] if floor else []
        if b["kind"] == "bridge":  # plank by plank from the near bank
            b["door"] = (x0 - 2, y0 - 1)
            return [("floor", x, y, floor) for x in range(x0, x0 + wd) for y in range(y0, y0 + d)]
        jobs += [] if not wall else [("wall", x, y, wall + (":door" if (x, y) == gate else ":window" if (x, y) in windows else "")) for x, y in ring]
        jobs += [("item", *j) for j in self.furniture(b)]
        if roof:
            jobs += [("roof", x, y, roof) for y in range(y0, y0 + d) for x in range(x0, x0 + wd)]
        return jobs

    def furniture(self, b):
        """Real furniture on real tiles. Rows count from the back wall, columns from the left."""
        c, w, d = b["kind"], b["w"] - 2, b["d"] - 2
        at = lambda k, col, row, wd=1, dp=1: (k, b["x"] + 1 + col, b["y"] + 1 + row, wd, dp)
        if c == "granary":
            return [at("grain sacks", i, 0) for i in range(3)] + [at("barrel", 4, 0), at("shelf with jars", 3, 0)]
        if c == "barn":
            return [at("grain sacks", i, 0) for i in range(5)] + [at("barrel", i, 0) for i in range(6, 9)] + [at("wooden chest", 0, 3)]
        if c == "workshop":
            return [at("smith's forge hearth", 0, 0, 2), at("anvil", 1, 2), at("workbench with tools", 3, 0, 2), at("barrel", 5, 0), at("weapon rack", 5, 2)]
        if "thing" in STRUCTURES.get(c, ()):
            return [(STRUCTURES[c]["thing"], b["x"], b["y"], b["w"], b["d"])]
        if "inside" in STRUCTURES.get(c, ()):
            return [at(*j) for j in STRUCTURES[c]["inside"]]
        if c not in HOMES:
            return []
        who = [p for p in self.people if p.home == b["id"] and p.alive]
        pair, col, out = [p for p in who if p.partner], 0, []
        if c == "shelter":
            return [at("straw sleeping mat", i, 0) for i in range(5)] + [at("stone hearth with a fire", w - 2, 0, 2), at("wooden chest", 0, 3), at("stool", w - 3, 2), at("stool", w - 1, 3)]
        if not who:
            out, col = [at("single bed", 2, 0, 1, 2), at("single bed", 3, 0, 1, 2)], 2
        if pair or not who:
            out.append(at("double bed", 0, 0, 2, 2))
            for i, p in enumerate(pair):
                p.bed = (b["x"] + 1.5 + i, b["y"] + 2.2)
            col = 2
        for p in who:
            if not p.partner:
                out.append(at("single bed", col, 0, 1, 2))
                p.bed = (b["x"] + 1.5 + col, b["y"] + 2.2)
                col += 1
        return out + [at("stone hearth with a fire", w - 2, 0, 2), at("shelf with jars", w - 3, 0), at("wooden chest", 0, 3), at("barrel", w - 1, 1),
                      at("dining table", w - 2, 3, 2), at("bench", w - 2, 4, 2), at("stool", w - 3, 3), at("woven rug seen from above", 1, 4)]

    def place(self, k, x, y, wd=1, d=1, t=0):
        self.items.append({"k": k, "x": x, "y": y, "w": wd, "d": d, "from": round(t, 2)})
        self.flat = None
        for j in range(y, y + d):
            for i in range(x, x + wd):
                if k in BEDS:
                    self.cost[j][i] = 5
                elif k not in WALKABLE:
                    self.block(i, j)

    def build_piece(self, b, job, t):
        kind, rest = job[0], job[1:]
        if kind == "item":
            self.place(*rest, t)
            return
        x, y, v = rest
        self.flat = None
        {"floor": self.floor, "wall": self.wall, "roof": self.roof}[kind][(x, y)] = v
        self.changes.append([round(t, 2), kind, f"{x},{y}", v])
        if kind == "floor":
            if not self.cost[y][x]:  # a way across where there was none
                self.reach = None
                self.paths.clear()
                self.tiles_of.clear()
            self.cost[y][x] = 1
        elif kind == "wall":
            if v.endswith(":door"):
                if not self.cost[y][x]:  # a door where there was a wall
                    self.reach = None
                    self.paths.clear()
                    self.tiles_of.clear()
                self.cost[y][x] = 1.2
            else:
                self.block(x, y)

    def block(self, x, y):
        if getattr(self, "views", None):
            self.views, self.murk = {k: v for k, v in self.views.items() if math.hypot(k[0] - x, k[1] - y) > k[2] + 1}, None
        self.cost[y][x], self.reach, self.flat = 0, None, None
        for key in [k for k, tiles in self.tiles_of.items() if (x, y) in tiles]:
            self.paths.pop(key, None)
            del self.tiles_of[key]

    def item_spot(self, b, kinds, seat=False):
        """Where to stand (or sit) to use a piece of furniture in this building."""
        got = [i for i in self.items if i["k"] in kinds and b["x"] < i["x"] < b["x"] + b["w"] and b["y"] < i["y"] < b["y"] + b["d"]]
        if not got:
            return self.door_of(b)
        i = self.r.choice(got)
        x = i["x"] + (self.r.randrange(i["w"]) + .5)
        return (x, i["y"] + .6) if seat else (x, i["y"] + i["d"] + .5)

    @staticmethod
    def door_of(b):
        if b.get("front"):
            return b["front"]
        return (b["door"][0] + .5, b["door"][1] + 1.6)

    def seat(self, b):
        return self.item_spot(b, ("bench", "stool"), True)

    def found_animals(self):
        cx, cy = self.world["village"]
        pen = self.buildings[8]
        add = lambda k, x, y, home, roam: self.animals.append({"id": f"a{len(self.animals)}", "k": k, "x": x, "y": y, "t": 0.0, "home": home, "roam": roam, "alive": True, "died": None})
        for i in range(5):
            add("sheep", pen["x"] + 2 + i, pen["y"] + 3, (pen["x"] + pen["w"] / 2, pen["y"] + 3.9), (pen["w"] / 2 - 1.6, 1.9))
        for i in range(5):
            add("chicken", cx + 3 + i * .6, cy + 8, (cx + 3, cy + 8), (6, 2.5))
        add("dog", cx + 1, cy + 2, (cx, cy + 2), (9, 5))
        herd = self.spot(FOREST, (40, 100), 30) or (40, 100)
        for i in range(8):
            add("deer", herd[0] + i % 3 * 2, herd[1] + i // 3 * 2, herd, (9, 7))
        for i in range(4):
            q = self.spot(GRASS, (60 + i * 8, 50), 14)
            if q:  # there may be no meadow there
                add("rabbit", q[0], q[1], q, (4, 4))
        den = self.spot(FOREST, (150, 90), 30) or (150, 90)
        for i in range(3):
            add("wolf", den[0] + i, den[1], den, (8, 6))

    def spot(self, terrain, near, radius):
        for _ in range(400):
            x, y = int(near[0] + self.r.uniform(-radius, radius)), int(near[1] + self.r.uniform(-radius, radius))
            if 1 < x < W - 2 and 1 < y < H - 2 and self.terrain[y][x] == terrain and self.cost[y][x]:
                return (x + .5, y + .7)

    # ---- moving -----------------------------------------------------------
    def reachable(self):
        """Everywhere you can walk to from the village fire."""
        if self.reach is None:
            start = (int(self.fire[0]), int(self.fire[1]) + 1)
            self.reach, todo = {start}, [start]
            while todo:
                x, y = todo.pop()
                for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if q not in self.reach and 0 <= q[0] < W and 0 <= q[1] < H and self.cost[q[1]][q[0]]:
                        self.reach.add(q)
                        todo.append(q)
        return self.reach

    def route(self, a, b):
        """Shortest walk between two tiles, kept so repeated trips are free."""
        key = (a, b)
        if key in self.paths:
            return self.paths[key]
        self.reachable()
        if b not in self.reach and a in self.reach:
            return None
        if self.flat is None:  # one long list, with the edge of the map closed off so no step can leave it
            self.flat = [0 if y in (0, H - 1) or x in (0, W - 1) else c for y, row in enumerate(self.cost) for x, c in enumerate(row)]
        cost, s, e = self.flat, a[1] * W + a[0], b[1] * W + b[0]
        bx, by, best, came, heap = b[0], b[1], {s: 0}, {}, [(0, 0, s)]
        push, pop, seen, far = heapq.heappush, heapq.heappop, best.get, 1e9
        while heap:
            _, g, cur = pop(heap)
            if cur == e:
                break
            if g > best[cur]:
                continue
            r, l, d, u = cost[cur + 1], cost[cur - 1], cost[cur + W], cost[cur - W]
            steps = []
            if r: steps.append((cur + 1, r))
            if l: steps.append((cur - 1, l))
            if d: steps.append((cur + W, d))
            if u: steps.append((cur - W, u))
            if r and d and cost[cur + W + 1]: steps.append((cur + W + 1, 1.42 * cost[cur + W + 1]))
            if r and u and cost[cur - W + 1]: steps.append((cur - W + 1, 1.42 * cost[cur - W + 1]))
            if l and d and cost[cur + W - 1]: steps.append((cur + W - 1, 1.42 * cost[cur + W - 1]))
            if l and u and cost[cur - W - 1]: steps.append((cur - W - 1, 1.42 * cost[cur - W - 1]))
            for q, c in steps:
                n = g + c
                if n < seen(q, far):
                    best[q], came[q] = n, cur
                    dx, dy = abs(q % W - bx), abs(q // W - by)
                    push(heap, (n + 1.3 * (dx + .41 * dy if dx > dy else dy + .41 * dx), n, q))
        if e not in came and a != b:
            self.paths[key] = None
            return None
        path, cur = [b], e
        while cur != s:
            cur = came[cur]
            path.append((cur % W, cur // W))
        path.reverse()
        self.tiles_of[key] = frozenset(path)
        out = [path[0]] + [q for p, q, n in zip(path, path[1:], path[2:]) if (q[0] - p[0], q[1] - p[1]) != (n[0] - q[0], n[1] - q[1])] + [path[-1]]
        if len(self.paths) > 6000:
            self.paths.clear()
            self.tiles_of.clear()
        self.paths[key] = out
        return out

    def free_spot(self, p, x, y):
        """Nobody stops where someone else is standing, sitting or lying, though people can squeeze past each other."""
        there = [(q.x, q.y) for q in self.people if q.alive and q is not p and abs(q.x - x) < 5 and abs(q.y - y) < 5]
        free = lambda a, b: not any(abs(i - a) < .72 and abs(j - b) < .55 for i, j in there)
        if (x, y) == p.bed or free(x, y):
            return x, y
        for ring in (.8, 1.2, 1.7, 2.3, 3):
            for k in range(12):
                a = (k * 5 % 12) * math.tau / 12
                i, j = x + math.cos(a) * ring, y + math.sin(a) * ring * .85
                if 0 < i < W and 0 < j < H and 0 < self.cost[int(j)][int(i)] < 4 and free(i, j) and self.clear(x, y, i, j):
                    return i, j
        return x, y

    def speed_of(self, p):
        """How many steps somebody makes in an hour right now."""
        return SPEED * (.85 if p.child or p.frail else 1) * p.haste * self.hurry(p) * (self.slowed(p) if self.drive else 1)

    def go(self, p, x, y, why):
        """Walk to a point, going through doors rather than walls."""
        if self.drive and self.captive(p, p.t):
            return False
        x, y = self.free_spot(p, x, y)
        if math.hypot(p.x - x, p.y - y) < .3:
            return True
        mid = self.route((int(p.x), int(p.y)), (int(x), int(y)))
        if mid is None and self.drive and (out := self.way_out(p)):  # the walls went up around them
            self.legs[p.id].append([round(p.t, 3), round(p.t + .1, 3), "walk", [round(c, 2) for c in (p.x, p.y, *out)], "Climbing out over the wall"])
            p.t, (p.x, p.y) = p.t + .1, out
            yield
            mid = self.route((int(p.x), int(p.y)), (int(x), int(y)))
        if mid is None:
            return False
        pts = [(p.x, p.y)] + [(q[0] + .5, q[1] + .6) for q in mid[1:-1]] + [(x, y)]
        length = sum(math.hypot(q[0] - w[0], q[1] - w[1]) for w, q in zip(pts, pts[1:]))
        dt = length / self.speed_of(p)
        t0 = p.t
        self.legs[p.id].append([round(p.t, 3), round(p.t + dt, 3), "walk", [round(c, 2) for q in pts for c in q], why])
        p.t, p.x, p.y = p.t + dt, x, y
        yield
        self.look_along(p, pts, t0, t0 + dt)
        return True

    def pocket(self, x, y, but=None, most=12):
        """Whether a spot is shut in on all sides, with no more than a few steps of room. but: a tile that is about to be blocked."""
        seen, todo = {(x, y)}, [(x, y)]
        while todo:
            x, y = todo.pop()
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if q not in seen and q != but and 0 <= q[0] < W and 0 <= q[1] < H and self.cost[q[1]][q[0]]:
                    seen.add(q)
                    todo.append(q)
            if len(seen) > most:
                return False
        return True

    def way_out(self, p):
        """Where somebody gets to who climbs out of a gap that was built up around them."""
        x, y = int(p.x), int(p.y)
        if not self.pocket(x, y):
            return None
        can = self.reachable()
        spot = min(((i, j) for i in range(x - 6, x + 7) for j in range(y - 6, y + 7) if (i, j) in can), key=lambda q: math.dist(q, (x, y)), default=None)
        return spot and (spot[0] + .5, spot[1] + .6)

    def hurry(self, p):
        """In a live world people walk at a normal pace to the eye, even while time is slowed down."""
        return 1

    def stay(self, p, until, act, why):
        if act in SOCIAL and until > p.t:
            self.meet(p)
        if until <= p.t:
            return
        self.legs[p.id].append([round(p.t, 3), round(until, 3), act, [round(p.x, 2), round(p.y, 2)], why])
        p.t = until
        yield

    # ---- the record -------------------------------------------------------
    def event(self, t, text, weight, at=None, who=()):
        text = capital(self.local_words(text) if self.level else text)
        self.events.append({"t": round(t, 2), "text": text, "w": weight, "at": [round(c, 1) for c in at] if at else None, "who": list(who)})
        self.event_n += 1
        self.witness(self.events[-1], self.event_n)

    @staticmethod
    def a(k):
        return "some standing stones" if k == "standing stones" else ("an " if k[0] in "aeiou" else "a ") + k

    def once(self, key, *a, **k):
        if key not in self.said:
            self.said.add(key)
            self.event(*a, **k)

    def change(self, t, kind, i, v):
        self.changes.append([round(t, 2), kind, i, v])
        if kind == "o":
            self.changed[i] = v
            self.altered |= 1 << (int(self.objects[i]["y"]) * W + int(self.objects[i]["x"]))

    def new_maps(self, everyone=False):
        """Each person's map of where they've been, packed small, whenever it has grown."""
        out = {}
        for p in self.alive():
            if everyone or p.seen != getattr(p, "sent", 0):
                out[p.id] = base64.b64encode(zlib.compress(p.seen.to_bytes((W * H + 7) // 8, "little"), 9)).decode()
                p.sent = p.seen
        return out

    # ---- one day ----------------------------------------------------------
    def able(self, home):
        """The grown-ups of a house who are well enough to look after it."""
        return [q for q in self.alive() if q.home == home and not q.child and not q.ill and q.health >= 35]

    @property
    def season(self):
        return self.day % YEAR // 24

    def alive(self):
        return [p for p in self.people if p.alive and not p.wild]

    @property
    def bounty(self):
        """People who choose for themselves do more than look after food, so what they do bring in goes further."""
        return 1.6 if self.drive else 1

    def total_food(self):
        return sum(self.food.values())

    def need(self):
        return sum(.35 if p.infant else .65 if p.child else 1.0 for p in self.alive())

    def step(self):
        for _ in self.hours():
            pass

    def hours(self):
        """One day, a move at a time. Each yield gives a time, and everything before it is settled."""
        d, t0, r = self.day, self.day * DAY, self.r
        if self.drive and self.model and self.nightless is None:
            self.nightless = d
        self.legs = {k: v for k, v in self.legs.items()}
        season = self.season
        base = [9, 19, 10, -1][season] + 4 * math.sin((d % 24) / 24 * math.pi)
        temp = round(base + r.uniform(-5, 5))
        roll = r.random()
        wet = [.32, .2, .34, .36][season]
        sky = ("blizzard" if temp <= 1 else "storm") if roll < .04 else ("snow" if temp <= 1 else "rain") if roll < wet else "cloudy" if roll < wet + .25 else "clear"
        self.weather = {"temp": temp, "sky": sky}
        if sky in ("snow", "blizzard"):
            self.once(f"snow{d // YEAR}", t0 + 7, "The first snow of the year falls.", 2)
        if d % 24 == 0:
            self.event(t0 + 5, f"{SEASONS[season].capitalize()} begins.", 2)
            if season == 0:
                # Every year's growing weather is different, and nobody knows it in advance.
                self.luck = max(.12, min(1.35, r.gauss(.86, .36)))
                herd = [a for a in self.animals if a["k"] == "deer" and a["alive"]]
                if d and len(herd) < 14:
                    for i in range(2 + len(herd) // 2):
                        a = dict(self.animals[10 + i % 3], id=f"a{len(self.animals)}", k="deer", alive=True, died=None, born=round(t0, 1), t=t0)
                        deer = next(x for x in self.animals if x["k"] == "deer")
                        a.update(x=deer["home"][0], y=deer["home"][1], home=deer["home"], roam=deer["roam"])
                        self.animals.append(a)
                        self.legs[a["id"]] = []
                for i, o in enumerate(self.objects):
                    if self.changed.get(i) == "picked":
                        del self.changed[i]
                        self.changes.append([t0, "o", i, None])
                        for p in self.people:
                            p.notes.pop(i, None)
        self.grow(t0, temp, sky)
        for a in self.animals:
            if a["alive"]:
                self.roam(a, t0)
        self.taken, self.claimed = set(), set()
        self.birthdays(t0)
        self.strangers_come(t0)
        if d % 4 == 0:
            self.housing(t0 + 6)
            self.apprentices(t0 + 6.5)
        if d % YEAR == 90:
            self.more_fields(t0 + 6)
        self.love(t0 + 6)
        self.conceive()
        self.morning(t0)
        if self.drive and self.model:
            self.goblin_day(t0)
            self.beast_day(t0)
            self.floor_day(t0)
            yield from self.swarm(t0, sky)
            yield from self.dusk(t0)
            return
        # Everyone lives through the day together: whoever is furthest behind moves next.
        days, line = {}, []
        for n, p in enumerate(self.alive()):
            p.t = max(p.t, t0)
            days[n] = (p, self.live(p, t0, sky))
            line.append((p.t, n))
        heapq.heapify(line)
        self.today = days
        while line:
            yield line[0][0]
            when, n = heapq.heappop(line)
            p, day = days[n]
            if self.real_time and self.driven(p):  # somebody else is deciding for them
                if when < t0 + DAY:
                    heapq.heappush(line, (when + .05, n))
                continue
            if self.real_time and p.t > when + 1e-6:  # held up since, by a conversation
                heapq.heappush(line, (p.t, n))
                continue
            if next(day, "over") != "over":
                heapq.heappush(line, (p.t, n))
        self.today = None
        yield from self.dusk(t0)

    def dusk(self, t0):
        """The day is over: food is eaten, and the night takes its share."""
        yield t0 + DAY
        self.eat(t0)
        self.night(t0)
        self.settle_talks()
        self.fade()
        self.frames.append({**self.frame(), "seen": self.new_maps()})
        self.day += 1

    def frame(self):
        """The state of the stores and of everyone's health today."""
        return {"d": self.day, "sky": self.weather["sky"], "temp": self.weather["temp"], "food": {k: round(v) for k, v in self.food.items()}, "wood": round(self.wood),
                "need": round(self.need(), 1), "pantry": {b["id"]: round(b["pantry"]) for b in self.buildings if b["kind"] in HOMES},
                "people": {p.id: [round(p.hunger), round(p.health), p.ill] for p in self.alive()}}

    def grow(self, t, temp, sky):
        ripe = {}
        for i, f in enumerate(self.fields):
            if f["stage"] in (1, 2):
                f["grow"] += (.6 if temp < 5 else 1) * (1.15 if sky == "rain" else .94)
                full = {"wheat": 58, "roots": 50, "cabbages": 38}[f["crop"]]
                s = 3 if f["grow"] > full else 2 if f["grow"] > full * .35 else 1
                if s != f["stage"]:
                    f["stage"] = s
                    self.change(t + 5, "f", i, s)
                    if s == 3:
                        ripe[f["crop"]] = f
            if f["stage"] == 3 and self.season == 3:
                f["stage"] = 4
                self.change(t + 5, "f", i, 4)
                self.once(f"frost{self.day // YEAR}", t + 6, "Frost takes the crops still standing in the fields.", 3, (f["x"], f["y"]))
            if f["stage"] == 4 and self.day % YEAR == 0:
                f.update(stage=0, grow=0.0)
                self.change(t + 5, "f", i, 0)
        if self.day % YEAR == 40 and self.luck < .62:
            self.event(t + 6, "It has been a dry summer, and the crops are thin and yellow." if self.luck > .45 else "Blight is spreading through the fields. The harvest will be poor.", 3, (self.fields[0]["x"], self.fields[0]["y"]))
        for crop, f in ripe.items():
            self.once(f"ripe{crop}{self.day // YEAR}", t + 5.2, "The wheat is ripe." if crop == "wheat" else f"The first {crop} are ripe.", 2, (f["x"], f["y"]))

    def roam(self, a, t0):
        r, t = self.r, t0
        homing = {"sheep": 9, "chicken": 11, "dog": 12, "rabbit": 9}.get(a["k"], 7)
        cuts = sorted(r.uniform(6, 20) for _ in range(homing))
        for c in cuts:
            for _ in range(8):
                x = a["home"][0] + r.uniform(-1, 1) * a["roam"][0]
                y = a["home"][1] + r.uniform(-1, 1) * a["roam"][1]
                if 1 < x < W - 1 and 1 < y < H - 1 and (a["k"] == "sheep" or self.cost[int(y)][int(x)]):
                    break
            else:
                continue
            dist = math.hypot(x - a["x"], y - a["y"])
            speed = {"sheep": 5, "chicken": 8, "deer": 14, "wolf": 15}.get(a["k"], 16)
            s, e = max(t, t0 + c), max(t, t0 + c) + dist / speed
            self.legs[a["id"]].append([round(t, 2), round(s, 2), "graze", [round(a["x"], 2), round(a["y"], 2)], ""])
            self.legs[a["id"]].append([round(s, 2), round(e, 2), "walk", [round(a["x"], 2), round(a["y"], 2), round(x, 2), round(y, 2)], ""])
            a["x"], a["y"], t = x, y, e
        self.legs[a["id"]].append([round(t, 2), t0 + DAY, "graze", [round(a["x"], 2), round(a["y"], 2)], ""])

    def live(self, p, t0, sky):
        r, winter = self.r, self.season == 3
        home = self.buildings[p.home]
        p.t = max(p.t, t0)
        if p.came is not None and p.came // DAY == self.day:
            yield from self.arrival_day(p, t0)
            return
        cook = p in self.able(p.home)[:1]
        wake = t0 + (6.6 if winter else 5.6) + r.uniform(0, .9) + (.8 if p.child else 0) - (.8 if cook else 0)
        (yield from self.stay(p, wake, "sleep", "Asleep at home"))
        if p.infant or p.ill or p.health < 35:
            why = "Too young to leave home" if p.infant else "Ill and resting in bed" if p.ill else "Too weak to work"
            if p.ill and p.ill % 3 == 0:
                (yield from self.go(p, *self.seat(home), why))
                (yield from self.stay(p, p.t + 1, "eat", why))
                (yield from self.go(p, *p.bed, why))
            (yield from self.stay(p, t0 + DAY, "sleep", why))
            return
        if cook:
            (yield from self.fetch_and_cook(p, home))
        (yield from self.go(p, *self.seat(home), "Sitting down to breakfast"))
        (yield from self.stay(p, p.t + .5, "eat", "Eating breakfast at home"))
        yield from self.daytime(p, t0, sky)

    def daytime(self, p, t0, sky):
        """From breakfast to bed."""
        r, winter, home = self.r, self.season == 3, self.buildings[p.home]
        dusk = t0 + (16.5 + (.8 if self.can("coldlight") else 0) if winter else 18.2)
        if p.child:
            (yield from self.play(p, t0, dusk))
        else:
            for end in (t0 + 12, dusk):
                if end - p.t < 1.2:
                    continue
                if sky in ("storm", "blizzard"):
                    (yield from self.go(p, *self.seat(home), "Sheltering from the storm"))
                    (yield from self.stay(p, end, "rest", "Sheltering from the storm"))
                    continue
                yield from self.deeds(p, end)
                yield from self.work(p, end)
                if end < dusk and p.t < end + 1.5 and math.hypot(p.x - self.fire[0], p.y - self.fire[1]) < 30:
                    (yield from self.ring(p, "Walking back to eat"))
                    (yield from self.stay(p, p.t + .7, "eat", "Sharing the midday meal"))
        (yield from self.go(p, *self.seat(home), "Going home for the evening meal"))
        (yield from self.stay(p, min(p.t + .8, t0 + DAY), "eat", "Eating the evening meal"))
        bed = t0 + (19.4 if p.child else 20.8) + r.uniform(0, .9)
        if self.meeting and p.t < bed - .4:
            (yield from self.ring(p, "Going to the fire to hear what is said"))
            if self.meeting and self.meeting["by"] == p.id:
                yield from self.stay(p, max(p.t + .1, t0 + 19.9), "talk", "Waiting for everyone to come")
                if self.meeting:
                    self.hold_meeting(p)
        elif p.plan and p.plan["do"] in ("talk", "court") and p.t < bed - .5:
            yield from self.seek(p, t0)
        elif sky not in ("rain", "snow", "storm", "blizzard") and p.t < bed - .8:
            (yield from self.ring(p, "Joining the others at the fire"))
        (yield from self.stay(p, bed, "talk", "Spending the evening with the others"))
        (yield from self.go(p, *p.bed, "Going to bed"))
        (yield from self.stay(p, t0 + DAY, "sleep", "Asleep at home"))

    def fetch_and_cook(self, p, home):
        mouths = sum(.35 if q.infant else .65 if q.child else 1.0 for q in self.alive() if q.home == home["id"])
        if home["pantry"] < mouths * 1.2 and self.total_food() > 1:
            store = self.buildings[6]
            if (yield from self.go(p, *self.item_spot(store, ("grain sacks", "barrel", "shelf with jars")), "Going to the granary, because the shelves at home are nearly bare")):
                (yield from self.stay(p, p.t + .2, "fetch", "Taking food from the granary"))
                p.stores = (round(self.total_food() / max(self.need(), 1)), self.day)
                want = min(mouths * 3.2, self.total_food() * mouths / max(self.need(), 1) * 1.05)
                for k in ("berries", "fish", "meat", "cabbages", "roots", "grain"):
                    use = min(self.food[k], want)
                    self.food[k] -= use
                    want -= use
                    home["pantry"] += use
        (yield from self.go(p, *self.item_spot(home, ("stone hearth with a fire",)), "Carrying food to the hearth"))
        (yield from self.stay(p, p.t + .6, "cook", "Cooking breakfast"))

    def ring(self, p, why):
        a = self.r.uniform(0, math.tau)
        d = self.r.uniform(1.7, 2.9)
        if not (yield from self.go(p, self.fire[0] + math.cos(a) * d * 1.25, self.fire[1] + math.sin(a) * d * .8, why)):
            (yield from self.go(p, self.fire[0] + 1.8, self.fire[1], why))

    def play(self, p, t0, dusk):
        why = "Playing with the other children" if p.age < 9 else "Helping with small chores"
        m = self.by_id(p.master) if p.master else None
        while m and m.alive and not m.ill and p.t < t0 + 13:  # mornings beside the person they are learning from
            x, y, act = self.at(m, p.t)
            if act == "sleep" or not (yield from self.go(p, x + (1.1 if self.cost[int(y)][min(W - 1, int(x + 1.1))] else -1.1), y, f"Following {m.name} to learn the work")):
                break
            k = max(m.skills, key=m.skills.get)
            self.raise_skill(p, k, .006 * max(0, m.skills[k] - p.skills[k]) * self.understands(m, p), p.t)
            (yield from self.stay(p, p.t + 1.4, "craft", f"Learning the work from {m.name}"))
        while p.t < dusk - .8:
            q = self.spot(self.r.choice([EARTH, EARTH, GRASS]), self.fire, 14)
            if q:
                (yield from self.go(p, *q, why))
            (yield from self.stay(p, min(p.t + self.r.uniform(.4, 1.6), dusk), "play", why))
        if p.age >= 9 and self.season in (1, 2):
            self.food["berries"] += .5

    # ---- choosing and doing work --------------------------------------------
    def work(self, p, end):
        r, s, left = self.r, self.season, p.stores[0] if p.stores else 25
        stages = [f["stage"] for f in self.fields]
        skill = lambda role, v=1.7: v if p.role == role else 1
        m = self.by_id(p.master) if p.master and p.age < 24 else None
        opts = {
            "forage": (.9 if s < 3 else .12) * skill("forager", 2.2) * (1.9 if left < 14 else 1.2 if left < 40 else .7),
            "fish": .55 * (1.6 if left < 14 else 1) * (.55 if s == 3 else 1),
            "wood": (1.5 if self.wood < 25 else .7 if self.wood < 90 else .1) * skill("builder", 1.4),
            "potter": .25 + (.9 if p.role == "elder" else 0),
        }
        if s == 0 and stages.count(0):
            opts["plant"] = 1.9 * skill("farmer", 2)
        if stages.count(5) and (s == 3 or s == 0 and not stages.count(0)):
            opts["clear"] = 1.6 * skill("farmer", 1.4)
        if stages.count(3):
            opts["harvest"] = 2.6 * skill("farmer", 1.6)
        if stages.count(1) + stages.count(2) and s < 3:
            opts["tend"] = .55 * skill("farmer", 2)
        if p.role in ("hunter", "fighter"):
            opts["hunt"] = (2 if p.role == "hunter" else .6) * (1.3 if left < 30 else .8)
        if p.role in ("fighter", "trader"):
            opts["watch"] = 1.0
        if p.role == "smith":
            opts["craft"] = 2.0
        site = self.site()
        if site and self.wood > 12:
            opts["build"] = (1.3 if site["kind"] in HOMES else .9) * skill("builder", 2.6)
        if left > 16 and end - p.t > 5 and p.role in ("trader", "hunter", "forager") and self.weather["sky"] in ("clear", "cloudy"):
            opts["explore"] = .5
        if m and m.alive:  # someone learning a trade mostly does what their teacher does
            job = {"farm": "tend", "build": "build", "hunt": "hunt", "forage": "forage", "fish": "fish", "wood": "wood", "craft": "craft"}[max(m.skills, key=m.skills.get)]
            opts[job] = max(opts.get(job, 0), .8) * 1.6 if job != "build" or site else 0
        if p.role == "elder" or p.frail:
            opts = {k: v * (1 if k in ("potter", "tend", "craft") else .15) for k, v in opts.items()}
        if p.plan and p.plan["do"] in JOBS:  # what they decided to do comes first
            for k in ("plant", "harvest", "tend") if p.plan["do"] == "farm" else (p.plan["do"],):
                opts[k] = max(opts.get(k, 0), 1) * 5 if k != "build" or site else 0
        if p.clues and not (p.plan and p.plan["do"] == "try") and not self.model:
            opts["try"] = .5
        order = sorted(opts, key=lambda k: -opts[k] * r.uniform(.6, 1.4))
        low = "food is running low" if left < 14 else "the village needs food put by"
        for job in order:
            if (yield from getattr(self, "do_" + job)(p, end, low)):
                self.practise(p, job, p.t)
                return
        (yield from self.stay(p, end, "rest", "Nothing useful to do"))

    def tiles(self, p, end, stage, act, why, hours, effect):
        done = False
        while p.t < end - .3:
            free = [i for i, f in enumerate(self.fields) if f["stage"] == stage and i not in self.claimed]
            if self.drive and (mine := self.plots_left(p)) is not None:  # only the plots they chose
                free = [i for i in mine if i in free][:1]
            if not free:
                break
            i = self.next_plot(p, free) if self.drive else min(free, key=lambda i: math.hypot(self.fields[i]["x"] - p.x, self.fields[i]["y"] - p.y))
            f = self.fields[i]
            self.claimed.add(i)
            try:
                if not (yield from self.go(p, f["x"] + .5, f["y"] + .95, why)):
                    return False
                (yield from self.stay(p, p.t + hours / self.eff(p, "farm") * (.85 if self.can("tools") else 1) * self.handy(p, "farm"), act, why))
            except GeneratorExit:  # they left before it was done, so somebody else can take over
                self.claimed.discard(i)
                raise
            effect(i, f)
            if self.drive and f["stage"] != stage:  # what was cleared can be sown next
                self.claimed.discard(i)
            if self.drive:
                self.plot_done(p, i, stage)
            self.worked(p, {0: "sowed", 3: "harvested", 5: "cleared"}.get(stage, "weeded"), "plot of " + f["crop"])
            done = True
        return done

    def do_plant(self, p, end, low):
        def sow(i, f):
            f["stage"] = 1
            self.change(p.t, "f", i, 1)
            self.once(f"sow{self.day // YEAR}", p.t, f"{p.name} sows the first seed of the year.", 2, (f["x"], f["y"]), (p.id,))
        return (yield from self.tiles(p, end, 0, "farm", "Sowing, because it's spring and the fields are bare", .75, sow))

    def do_harvest(self, p, end, low):
        def reap(i, f):
            f["stage"] = 4
            self.change(p.t, "f", i, 4)
            self.food["grain" if f["crop"] == "wheat" else f["crop"]] += {"wheat": 2.9, "roots": 2.8, "cabbages": 2.3}[f["crop"]] * self.bounty * self.luck * self.r.uniform(.8, 1.15) * (1.1 if self.can("seed") else 1) * (1.12 if self.can("manure") else 1) * (1.1 if self.can("turns") else 1)
            self.once(f"reap{f['crop']}{self.day // YEAR}", p.t, f"{p.name} brings in the first {f['crop']}.", 2, (f["x"], f["y"]), (p.id,))
            if not any(g["stage"] in (1, 2, 3) for g in self.fields):
                self.once(f"home{self.day // YEAR}", p.t, "The last of the harvest is in.", 3, (f["x"], f["y"]))
        return (yield from self.tiles(p, end, 3, "farm", "Harvesting, because the crop is ripe", .5, reap))

    def do_clear(self, p, end, low):
        def break_ground(i, f):
            f["stage"] = 0 if self.drive and self.season == 0 else 4  # in spring it can be sown straight away
            self.change(p.t, "f", i, f["stage"])
        return (yield from self.tiles(p, end, 5, "farm", "Breaking new ground for a field, because there are more people to feed", 1.1, break_ground))

    def do_tend(self, p, end, low):
        def weed(i, f):
            f["grow"] += .3
        st = 2 if any(f["stage"] == 2 and i not in self.claimed for i, f in enumerate(self.fields)) else 1
        if self.drive and (mine := self.plots_left(p)):
            st = self.fields[mine[0]]["stage"]
        return (yield from self.tiles(p, end, st, "farm", "Weeding, so the crops grow well", .8, weed))

    def near_objects(self, p, kinds, n, limit=60, skip=("picked", "tree stump", "gone")):
        if self.drive:
            return self.closest(p, kinds, n)
        got = []
        for i, o in enumerate(self.objects):
            if o["k"] in kinds and p.notes.get(i) not in skip and i not in self.taken and p.seen >> (int(o["y"]) * W + int(o["x"])) & 1:
                d = math.hypot(o["x"] - self.fire[0], o["y"] - self.fire[1])
                if d < limit and abs(o["x"] - self.world["river"][int(o["y"])]) > 5 and o["x"] < self.world["river"][int(o["y"])]:
                    got.append((d + self.r.uniform(0, 14), i))
        return [i for _, i in sorted(got)[:n]]

    def beside(self, o):
        for dx, dy in ((.9, .2), (-.9, .2), (0, .7), (1.2, 0), (-1.2, 0)):
            x, y = o["x"] + dx, o["y"] + dy
            if self.cost[int(y)][int(x)]:
                return x, y
        return o["x"], o["y"]

    def do_forage(self, p, end, low):
        got, why = 0, f"Foraging, because {low}"
        kinds = ("berry bush", "mushrooms") if self.season in (1, 2) else ("mushrooms", "leafy bush", "oak")
        for i in self.near_objects(p, kinds, 4):
            o = self.objects[i]
            walk = math.hypot(o["x"] - p.x, o["y"] - p.y) / SPEED
            if p.t + walk * 2.2 > end:
                break
            self.taken.add(i)
            if not (yield from self.go(p, *self.beside(o), why)):
                continue
            if self.changed.get(i) in ("picked", "tree stump", "gone"):
                p.notes[i] = self.changed[i]
                yield from self.stay(p, p.t + .1, "forage", "Someone has already been here")
                continue
            (yield from self.stay(p, p.t + .9, "forage", why))
            if o["k"] == "berry bush":
                self.change(p.t, "o", i, "picked")
                more = 2.3
            else:
                more = .8 if self.season < 3 else .2
            got += more
            self.worked(p, "gathered food from", {"mushrooms": "patch of mushrooms"}.get(o["k"], o["k"]))
            if self.drive and self.bring(p, "berries", more * self.bounty * self.eff(p, "forage")):  # nothing more fits
                break
        if "snares" in p.knows:
            more = self.r.uniform(.3, 1.6)
            if self.drive:
                self.bring(p, "meat", more * self.bounty)
            else:
                self.food["meat"] += more
            got += .1
        if got and not self.drive:
            self.food["berries"] += got * self.eff(p, "forage")
        return got > 0

    def do_fish(self, p, end, low):
        y = int(self.fire[1] + self.r.uniform(-12, 22)) if not self.drive else self.fishing_spot(p)
        bank = next((x for x in range(int(self.world["river"][y]) - 8, W - 1) if self.terrain[y][x + 1] == SHALLOW), None)
        if self.drive:  # as long as they chose to, and what they catch is in their pack at once, so stopping early doesn't lose it
            if bank is None or not (yield from self.go(p, bank + .6, y + .6, f"Going fishing, because {low}")):
                return False
            end = max(end, p.t + .5)
            while p.t < end - .05 and self.room(p) >= .3:
                n = min(.5, end - p.t)
                yield from self.stay(p, p.t + n, "fish", f"Fishing, because {low}")
                self.bring(p, "fish", n * self.eff(p, "fish") * self.r.uniform(.1, .7) * (.4 if self.season == 3 else 1) * (1.6 if "weir" in p.knows else 1) * self.handy(p, "fish") * self.bounty)
            return True
        if bank is None or p.t + 6 > end + 2.5 or not (yield from self.go(p, bank + .6, y + .6, f"Going fishing, because {low}")):
            return False
        n = max(0, end - p.t)
        (yield from self.stay(p, end, "fish", f"Fishing, because {low}"))
        got = n * self.eff(p, "fish") * self.r.uniform(.1, .7) * (.4 if self.season == 3 else 1) * (1.6 if "weir" in p.knows else 1) * self.handy(p, "fish")
        self.food["fish"] += got
        return True

    def do_wood(self, p, end, low):
        why = "Cutting wood for fires and building"
        for i in self.near_objects(p, ("oak", "birch", "pine", "dead tree"), 1):
            o = self.objects[i]
            self.taken.add(i)
            try:
                if not (yield from self.go(p, *self.beside(o), why)):
                    return False
                if self.changed.get(i) in ("tree stump", "gone"):
                    p.notes[i] = self.changed[i]
                    return False
                (yield from self.stay(p, min(p.t + 2.6 / self.eff(p, "wood") * (.7 if self.can("tools") else 1) * self.handy(p, "wood"), max(end, p.t + 1)), "chop", why))
                self.change(p.t, "o", i, "tree stump")
            finally:
                if self.drive and self.changed.get(i) != "tree stump":  # whoever leaves a tree standing leaves it to others, and can come back to it
                    self.taken.discard(i)
            self.worked(p, "cut down", o["k"])
            site = self.site_near(p) if self.drive else None
            if site:
                (yield from self.go(p, *self.door_of(site), f"Carrying wood to the {site['kind']}"))
                self.worked(p, "took the timber to", f"{site['kind']} that is being built")
                site["stock"] = site.get("stock", 0) + (15 if "yoke" in p.knows else 11)
                return True
            (yield from self.go(p, *self.pile(), "Carrying wood home"))
            self.wood += 15 if "yoke" in p.knows else 11
            return True
        return False

    def site(self):
        """What is being built now. Homes come before barns."""
        return min((b for b in self.buildings if b["p"] < 1), key=lambda b: (b["kind"] not in HOMES, not b["seen"], b["id"]), default=None)

    def drop_plots(self):
        """The first village comes with a cottage and a barn marked out that nobody asked for. Where people decide for themselves they would only be told about them all the time, and drift off to build them."""
        while self.buildings[-1]["p"] == 0 and not self.buildings[-1].get("by") and not self.buildings[-1].get("placed") and not self.buildings[-1].get("stock"):
            self.buildings.pop()
        for p in self.people:
            if p.site is not None and p.site >= len(self.buildings):
                p.site = None

    def do_build(self, p, end, low):
        if self.drive and p.site is not None and p.site < len(self.buildings) and self.buildings[p.site]["p"] >= 1:
            return False  # what they came for is finished, and they decide for themselves what comes next
        b = next((b for b in self.buildings if b["id"] == p.site and b["p"] < 1), None) or self.site()  # whoever decides for themselves picks what to work on
        if not b:
            return False
        name, total = b["kind"], len(self.blueprint(b)) if not b["seen"] else b["total"]
        why, done = f"Building a {name}, piece by piece", 0
        if not b["seen"]:
            b["seen"], b["total"] = True, total
            self.event(p.t, f"{p.name} marks out the ground for a {name}.", 1, self.door_of(b), (p.id,))
        load = 0
        while b["todo"] and p.t < end - .3:
            if self.drive and self.pick_piece(p, b) is None:  # everything they chose is in place
                break
            job = b["todo"][self.pick_piece(p, b) if self.drive else 0]
            fence = self.drive and job[0] == "wall" and job[3].startswith("fence")  # a fence is lighter work than a wall
            need = .5 if fence else {"wall": 1.0, "floor": .4, "roof": .5, "item": 3.0}[job[0]]
            if self.drive and load < need and b.get("stock", 0) >= need:  # what others left lying there comes first
                load, b["stock"] = load + min(14, b["stock"]), b["stock"] - min(14, b["stock"])
            if load < need:
                trip = math.hypot(self.buildings[6]["x"] - b["x"], self.buildings[6]["y"] - b["y"]) * 1.3 / SPEED
                if self.wood < 6 or p.t + trip * (1 if done else 2) > end and (done or not self.drive):
                    break
                if self.drive:  # whoever chose to build brings at least one load and gets to use it, however far the walk
                    end = max(end, p.t + trip + (0 if done else math.hypot(self.buildings[6]["x"] - p.x, self.buildings[6]["y"] - p.y) * 1.3 / SPEED) + 1.6)
                haul = min(14, int(self.wood))
                (yield from self.go(p, *self.pile(), "Fetching timber"))
                (yield from self.stay(p, p.t + .1, "fetch", "Fetching timber"))
                self.wood -= haul
                load += haul
            if not b["todo"] or self.drive and self.pick_piece(p, b) is None:
                break
            if self.drive:
                self.block_numbers(b)  # every block has its number before the first one leaves the list
            job = b["todo"].pop(self.pick_piece(p, b) if self.drive else 0)  # several people may be building at once
            if job[0] == "wall" and getattr(b, "get", None) and job[3].endswith(":door") and tuple(job[1:3]) in self.wall and any(j[0] == "wall" for j in b["todo"]):
                b["todo"].append(job)  # the way through comes last
                job = b["todo"].pop(next(i for i, j in enumerate(b["todo"]) if j[0] == "wall"))
            x, y = job[1:3] if job[0] != "item" else job[2:4]
            p.laying = b["id"], tuple(job)
            try:
                beside = ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, 1), (0, 0))
                if self.drive and job[0] == "wall":  # they stand where they can still get away once the block is up
                    beside = sorted(beside, key=lambda d: self.pocket(x + d[0], y + d[1], (x, y)))
                for dx, dy in beside:
                    if job[0] == "roof" or self.cost[y + dy][x + dx]:
                        spot = self.door_of(b) if job[0] == "roof" and done else (x + dx + .5, y + dy + .6)
                        if self.cost[int(spot[1])][int(spot[0])] and (dx or dy or job[0] == "floor") and (yield from self.go(p, *spot, why)):
                            break
                (yield from self.stay(p, p.t + {"wall": .19 if fence else .38, "floor": .16, "roof": .12, "item": .8}[job[0]] * self.handy(p, "build") / self.eff(p, "build") * (.8 if self.can("joints") else 1) * (.85 if self.can("tools") else 1), "build", why))
            except GeneratorExit:  # called away: the piece and the timber stay for whoever comes next
                p.laying = None
                b["todo"].insert(0, job)
                self.leave_timber(b, load)
                raise
            load -= need
            p.laying = None
            self.build_piece(b, job, p.t)
            self.worked(p, "put up" if job[0] != "floor" else "laid", {"wall": "wall block", "roof": "piece of roof", "floor": "floor block"}.get(job[0]) or job[1])
            done += 1
            if self.drive and p.id not in b.setdefault("hands", []):
                b["hands"].append(p.id)
            b["placed"] = b.get("placed", 0) + 1
            b["p"] = min(.99, b["placed"] / total)
        self.leave_timber(b, max(0, load))
        if b["p"] < 1 and b.get("placed", 0) >= total:
            b["p"] = 1
            if self.drive:
                b["ready"] = round(p.t, 3)
            self.event(p.t, f"The {name} is finished.", 3, self.door_of(b), (p.id,))
            self.stays_with(p, p.t, "built", f"finished the {name}")
            self.settled(p, b)
        return done > 0

    def leave_timber(self, b, n):
        """What is left over stays where it is, for whoever goes on building."""
        if self.drive and b["todo"]:
            b["stock"] = b.get("stock", 0) + n
        else:
            self.wood += n

    def site_near(self, p):
        """The building site their timber should go to: the one they work on, or one that is closer than the woodpile."""
        g, far = self.buildings[6], lambda b: math.hypot(self.door_of(b)[0] - p.x, self.door_of(b)[1] - p.y)
        going = [b for b in self.buildings if b["p"] < 1 and b["seen"] and b["todo"] and b.get("stock", 0) < 30 and (b["id"] == p.site or far(b) < far(g))]
        return min(going, key=lambda b: (b["id"] != p.site, far(b)), default=None)

    def pile(self):
        g = self.buildings[6]
        return g["x"] + self.r.uniform(1, 6), g["y"] + g["d"] + .9

    def do_craft(self, p, end, low):
        why = "Mending tools in the workshop"
        at = self.bench_spot(p)
        if at and not (yield from self.go(p, *at, why)):
            return False
        (yield from self.stay(p, end, "craft", why if at else "Making something by hand"))
        return True

    def do_watch(self, p, end, low):
        why = "Walking the edge of the village, watching for danger"
        while p.t < end - .5:
            a = self.r.uniform(0, math.tau)
            q = (self.fire[0] + math.cos(a) * 26, self.fire[1] + math.sin(a) * 21)
            if not (1 < q[0] < W - 1 and 1 < q[1] < H - 1) or not self.cost[int(q[1])][int(q[0])] or not (yield from self.go(p, *q, why)):
                (yield from self.stay(p, min(end, p.t + .4), "watch", why))
                continue
            (yield from self.stay(p, min(end, p.t + .6), "watch", why))
        return True

    def do_potter(self, p, end, low):
        why = "Sitting by the fire, telling old stories" if p.role == "elder" else "Doing chores around the house"
        if p.role == "elder":
            (yield from self.ring(p, why))
            (yield from self.stay(p, end, "talk", why))
        else:
            b = self.buildings[p.home]
            (yield from self.go(p, *self.item_spot(b, ("shelf with jars", "wooden chest", "stone hearth with a fire")), why))
            (yield from self.stay(p, end, "craft", why))
        return True

    def do_hunt(self, p, end, low):
        sees = lambda: [a for a in self.animals if a["alive"] and a["k"] == "deer" and math.hypot(self.where(a["id"], p.t)[0] - p.x, self.where(a["id"], p.t)[1] - p.y) < 15]
        why = f"Hunting deer, because {low}"
        if p.deer:
            if p.t + math.hypot(p.deer[0] - p.x, p.deer[1] - p.y) / SPEED * 1.5 > end or not (yield from self.go(p, p.deer[0], p.deer[1], "Going where they last saw deer")):
                return False
            herd = sees()
            if not herd:
                yield from self.stay(p, p.t + .6, "hunt", "The deer have moved on. Looking for tracks")
                p.deer = None
                return True
        else:
            herd = sees()
            if not herd:  # nothing known: search the woods they know
                q = next((q for q in (self.spot(FOREST, self.fire, 60) for _ in range(12)) if q and p.seen >> (int(q[1]) * W + int(q[0])) & 1), None)
                if not q or not (yield from self.go(p, *q, "Searching the woods for deer")):
                    return False
                yield from self.stay(p, p.t + .8, "hunt", "Searching the woods for deer")
                return True
        hx, hy = (p.aimed or {}).get("at") or (p.x, p.y)
        a = min(herd, key=lambda a: math.hypot(self.where(a["id"], p.t)[0] - hx, self.where(a["id"], p.t)[1] - hy))
        x, y = self.where(a["id"], p.t)
        if self.cost[int(y)][min(W - 1, int(x + 1.5))]:
            yield from self.go(p, x + 1.5, y, why)
        yield from self.stay(p, p.t + 1.2, "hunt", why)
        if a["alive"] and self.r.random() < (.5 if "sinew" in p.knows else .38) * self.eff(p, "hunt"):
            self.kill_animal(a, p.t)
            rest = 20
            if self.drive:
                rest = self.bring(p, "meat", 20)
            else:
                self.food["meat"] += 20
            self.once(f"deer{self.day // 24}", p.t, f"{p.name} brings down a deer.", 1, (p.x, p.y), (p.id,))
            if self.drive:
                try:
                    yield from self.go(p, *self.door_of(self.buildings[6]), "Dragging a deer to the granary")
                finally:  # called away: somebody else drags it the last stretch
                    self.food["meat"] += rest
                p.haul["dragged"] = rest
                return True
            yield from self.go(p, self.fire[0] + 2, self.fire[1] + 1, "Carrying meat home")
        elif not self.drive:
            yield from self.go(p, self.fire[0] + 2, self.fire[1] + 1, "Coming home with nothing")
        return True

    def where(self, aid, t):
        for l in reversed(self.legs[aid]):
            if l[0] <= t:
                return l[3][-2], l[3][-1]
        return self.legs[aid][0][3][0], self.legs[aid][0][3][1]

    def kill_animal(self, a, t):
        a["alive"], a["died"] = False, round(t, 2)

    def do_explore(self, p, end, low):
        heard = [k for k, q in p.places.items() if q["by"]]
        back = 1.2 if self.drive else 2.4  # nobody has to be home by dark any more
        far = lambda q: k is not None and k == named or math.hypot(q[0] - p.x, q[1] - p.y) / SPEED * back < end - p.t
        k, named = None, (p.aimed or {}).get("place") if self.drive else None
        for k in sorted(heard, key=lambda k: k != named) if named else heard:
            q = p.places[k]
            spot = next(((x + .5, y + .6) for r in range(6) for x in range(int(q["x"]) - r, int(q["x"]) + r + 1) for y in range(int(q["y"]) - r, int(q["y"]) + r + 1) if 0 < x < W and 0 < y < H and self.cost[y][x]), None)
            if spot and far(spot):
                why = f"Looking for the {k} that {next(x.name for x in self.people if x.id == q['by'])} described"
                if not (yield from self.go(p, *spot, why)):
                    continue
                yield from self.stay(p, p.t + 1, "explore", why)
                if p.places[k]["by"]:
                    del p.places[k]
                    self.remember(p, p.t, f"{p.name} went to look for the {k} but could not find it.", 3)
                return True
        k = None
        q = self.edge_of_map(p, end)
        if not q or not far(q) or not (yield from self.go(p, *q, "Walking out past the places they know")):
            return False
        yield from self.stay(p, p.t + (.3 if self.drive else .8), "explore", "Looking over country they've never seen")
        return True

    # ---- hunger, illness, birth and death -------------------------------------
    def eat(self, t0):
        lack, rots = {}, {}
        alone = lambda q: self.drive and q.fed is not None and q.age >= 5 and not q.ill and q.health >= 25  # they see to their own meals
        for b in self.buildings:
            mouths = sum(.35 if q.infant else .65 if q.child else 1.0 for q in self.alive() if q.home == b["id"] and not alone(q))
            if mouths:
                if self.nightless is not None or not self.able(b["id"]):  # nobody at home is well enough, so neighbours bring food
                    for k in self.food:
                        use = min(self.food[k], max(0, mouths - b["pantry"]))
                        self.food[k] -= use
                        b["pantry"] += use
                mouths *= .93 if self.can("leaven") else 1
                use = min(b["pantry"], mouths)
                b["pantry"] -= use
                lack[b["id"]] = 1 - use / mouths
        short = max(lack.values(), default=0)
        crammed = .012 if self.total_food() > 50 * self.need() else 0  # there is only so much dry room
        for k, rot in (("berries", .06), ("fish", .06), ("meat", .035), ("cabbages", .015), ("roots", .006), ("grain", .0045)):
            if k in ("meat", "fish") and self.can("smoking"):
                rot *= .35
            if k in ("grain", "roots", "berries") and self.can("pots"):
                rot *= .5
            if k == "grain" and self.can("stilts"):
                rot *= .6
            rot += crammed
            self.food[k] *= 1 - rot
            rots[k] = rot
        if self.drive:
            self.chores()
            self.packs_overnight(rots)
        if self.season < 2 and self.can("cheese"):
            self.food["meat"] += .3 * sum(a["alive"] and a["k"] == "sheep" for a in self.animals)
        cold = self.season == 3
        homes = len({p.home for p in self.alive()})
        self.wood = max(0, self.wood - homes / 6 * (4.2 if cold else 1.4) * (.8 if self.can("cloaks") else 1))
        for p in self.alive():
            mine = lack.get(p.home, 0)
            if alone(p):
                mine = self.everyday_meal(p, t0) if p.fed < t0 and not p.player else 0
            p.hunger = min(100, p.hunger + 16 * mine) if mine > .02 else max(0, p.hunger - 14)
            p.health += -4 if p.hunger > 70 else -1.5 if p.hunger > 40 else 1.5
            if cold and self.wood <= 0:
                p.health -= 2
            p.health = min(82 if p.frail else 100, p.health)
        if short > .3:
            self.once(f"hungry{self.day // 12}", t0 + 19, "The stores are empty and people go hungry." if self.nightless is not None else "The stores are empty and people go to bed hungry.", 3, self.fire)

    def night(self, t0):
        r = self.r
        if self.drive:
            self.word_of_death(t0 + 24)
        for p in self.alive():
            if p.ill:
                p.ill -= 1
                p.health -= r.uniform(1, 7) * (1.6 if p.frail or p.age < 5 else 1) * (.6 if self.can("willow") else 1) * (3.2 if p.grave else 1)
                if not p.ill and p.health > 0:
                    self.event(t0 + 8, f"{p.name} is well again.", 1, p.bed, (p.id,))
            elif r.random() < (.0045 if self.season == 3 else .0014) * (2.6 if p.frail or p.age < 5 else 1) * (1 + p.hunger / 40) * (.65 if self.season == 3 and self.can("cloaks") else 1):
                p.ill = r.randint(4, 11)
                p.grave = r.random() < (.2 if p.frail or p.age < 5 else .11)  # a few fevers are the dangerous kind
                self.event(t0 + 21, f"{p.name} falls {'badly ' if p.grave else ''}ill.", 2, p.bed, (p.id,))
            elif self.drive and (foul := self.foul_air(p, t0 + 21)) and r.random() < min(.3, .12 * foul):
                p.ill, p.grave = r.randint(4, 9), r.random() < .08
                self.event(t0 + 21, f"{p.name} falls {'badly ' if p.grave else ''}ill from a dead body that is rotting close by.", 3, p.bed, (p.id,))
            if p.health <= 0:
                self.die(p, t0 + 23.5, "starves" if p.hunger > 70 else "dies of a fever")
            elif r.random() < self.old_age(p):
                self.die(p, t0 + 23.5, "dies of old age")
            elif p.due == self.day:
                self.birth(p, t0 + 22)
        if self.season == 3 or self.season == 2 and r.random() < .3:
            sheep = [a for a in self.animals if a["alive"] and a["k"] == "sheep"]
            if sheep and r.random() < .055:
                a = r.choice(sheep)
                if any(p.role == "fighter" and not p.ill for p in self.alive()) and r.random() < .5:
                    self.event(t0 + 22.5, "Wolves come to the sheep pen, but the watch drives them off.", 2, a["home"])
                else:
                    self.kill_animal(a, t0 + 22.5)
                    self.event(t0 + 22.5, "Wolves take a sheep while nobody is looking." if self.nightless is not None else "Wolves take a sheep in the night.", 3, a["home"])

    def die(self, p, t, how):
        p.alive, p.died = False, round(t, 2)
        self.let_dead_go()
        self.event(t, f"{p.name} {how}, aged {p.age}.", 3, p.bed, (p.id,))
        self.after_death(p, t)
        self.fell_dead(p, t)
        if not self.alive():
            self.event(t + .1, "The village is empty.", 3, self.fire)
