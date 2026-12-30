"""The land as one person sees it: what lies in every direction, what stands out, and what they remember of the rest.
Everything named here can be walked to, so nobody depends on a list of places somebody thought of beforehand."""
from labels import BUSHES
import math
import re

from structures import SMALL, STRUCTURES, form_of, one
from world import BRIDGE, DEEP, EARTH, FIELD, FOREST, GRASS, H, MARSH, ROAD, ROCK, SAND, SHALLOW, W

WAYS = ("east", "south-east", "south", "south-west", "west", "north-west", "north", "north-east")  # clockwise, since y grows to the south
GROUND = {GRASS: "grass", FOREST: "forest", MARSH: "marsh", ROCK: "rocks", SAND: "sand", SHALLOW: "water", DEEP: "water", EARTH: "bare earth", ROAD: "a road", FIELD: "fields", BRIDGE: "a bridge"}
NAMED = {"berry bush": r"berr", "mushrooms": r"mushroom", "copper ore": r"copper|\bore\b", "iron ore": r"\biron|\bore\b", "glowing crystal": r"crystal|glow", "fallen log": r"\blog", "boulder": r"boulder|\bstone\b",
         "reeds": r"reed", "dead tree": r"dead tree", "oak": r"\boak", "pine": r"\bpine", "birch": r"birch", "rocky outcrop": r"outcrop"}  # things anybody would call by name
TREES = ("oak", "birch", "pine", "dead tree")
WORTH = ("berry bush", "mushrooms", "copper ore", "iron ore", "glowing crystal", "fallen log")  # and those worth pointing out
LIES = {FOREST: r"forest|wood|tree", MARSH: r"marsh|swamp|bog", ROCK: r"rock|hill|cliff", SHALLOW: r"river|water|lake|bank|shore", ROAD: r"\broad|path"}
DIRECTION = re.compile(r"\b(north|south)?[ -]?(east|west)?(?:ern|ward|wards)?\b")


def way(dx, dy):
    return WAYS[round(math.atan2(dy, dx) / (math.tau / 8)) % 8]


def heading(words):
    """The direction somebody names, as an angle, or None."""
    m = next((m for m in DIRECTION.finditer(words) if m[1] or m[2]), None)
    return WAYS.index("-".join(k for k in (m[1], m[2]) if k)) * math.tau / 8 if m else None


class Lay:
    def name_of(self, b):
        """What people call a building."""
        who = [q.name for q in self.alive() if q.home == b["id"] and not q.child and not q.player]
        return f"{' and '.join(who[:2])}'s {b['kind']}" if who and b["kind"] in self.HOMES else ("the " if b["p"] >= 1 else "an unfinished ") + b["kind"]

    def known(self, p, x, y, seen=None):
        return 0 <= x < W and 0 <= y < H and bool((p.seen if seen is None else seen) >> (int(y) * W + int(x)) & 1)

    def around(self, p, t):
        """The lines about the land for what they are told."""
        r = self.range_at(t)
        bits, inside, out = self.view(int(p.x), int(p.y), r), (int(p.x), int(p.y)) in self.roof or any(self.within(b, p.x, p.y) for b in self.buildings if b["kind"] not in ("bridge", "castle") and b["w"] * b["d"] > 12), []
        seen = lambda x, y: self.known(p, x, y, bits)
        far = lambda x, y: math.hypot(x - p.x, y - p.y)
        spot = lambda x, y: f"{max(1, round(far(x, y)))} steps {way(x - p.x, y - p.y)}"
        if not inside:
            looks = []
            for i, name in enumerate(WAYS):
                a, runs = i * math.tau / 8, []
                for d in range(2, r):
                    x, y = int(p.x + math.cos(a) * d), int(p.y + math.sin(a) * d)
                    if not seen(x, y):
                        break
                    g = GROUND.get(int(self.terrain[y][x]), "grass")
                    if runs and runs[-1][0] == g:
                        runs[-1][2] += 1
                    else:
                        runs.append([g, d, 1])
                runs = [q for q in runs if q[2] >= 3 or q[0] in ("water", "a bridge", "a road")]
                merged = [q for n, q in enumerate(runs) if n == 0 or runs[n - 1][0] != q[0]][:4]
                if merged:
                    looks.append(f"{name}: " + ", ".join(g + (f" from {d}" if n else "") for n, (g, d, _) in enumerate(merged)))
            out.append("The ground in each direction, with steps from you: " + "; ".join(looks) + "." if looks else "You can hardly see the ground around you.")
        else:
            out.append("You are indoors, so you only see the land through the door and the windows.")
        marks = []
        for b in self.buildings:
            x, y = b["x"] + b["w"] / 2, b["y"] + b["d"] / 2
            if b["kind"] in SMALL and b["p"] >= 1 and far(x, y) > 16 or self.within(b, p.x, p.y):
                continue
            if any(seen(i, j) for i, j in ((b["x"], b["y"]), (b["x"] + b["w"] - 1, b["y"]), (b["x"], b["y"] + b["d"] - 1), (b["x"] + b["w"] - 1, b["y"] + b["d"] - 1), (x, b["y"] + b["d"] - 1))):
                empty = " (nobody is in it)" if b["kind"] == "jail" and b["p"] >= 1 and not any(q.cell == b["id"] for q in self.bodies()) else ""
                state = " (unfinished)" if b["p"] < 1 else empty or (f" (finished {self.back(t - b['ready'])})" if t - b.get("ready", -99) < 12 else "")
                marks.append((far(x, y), f"{self.building_id(b)}{state} {spot(x, y)}"))
        marks = sorted(marks)[:7]
        things, had, trees = [], set(), []
        for d, i, o in self.things_near(p, bits, 40):
            if o["k"] in TREES and (len(trees) < 5 or not any(w.startswith(o["k"]) for w in trees)) and not inside:  # and the closest one of every other kind
                trees.append(f"{o['k']} {i + 1} ({spot(o['x'], o['y'])})")
            if (o["k"] in WORTH or o["k"] in self.ruin_xy) and o["k"] not in had:
                had.add(o["k"])
                things.append((d, f"{o['k']} {i + 1} ({spot(o['x'], o['y'])}{', no berries at this time of year' if o['k'] == 'berry bush' and self.season not in (1, 2) else ''})" if o["k"] in BUSHES else f"{o['k']} {spot(o['x'], o['y'])}"))
        herd = {}
        for a in self.animals:
            if a["alive"] and self.legs.get(a["id"]) and a["k"] in ("deer", "wolf", "bear", "boar"):
                x, y = self.where(a["id"], t)[:2]
                if seen(x, y):
                    herd.setdefault(a["k"], []).append((far(x, y), spot(x, y)))
        things = [w for _, w in things[:5]] + [f"{k if len(l) == 1 else f'{len(l)} ' + {'deer': 'deer', 'wolf': 'wolves'}.get(k, k + 's')} {min(l)[1]}" for k, l in herd.items()]
        if marks or things:
            out.append("You can also see: " + ", ".join([w for _, w in marks] + things) + ".")
        if trees and p.age >= 8:
            out.append("The closest trees: " + ", ".join(trees) + ".")
        rest = []
        shown = {w.rsplit(" ", 3)[0] for _, w in marks}
        for name, x, y in [("the village fire", *self.fire), ("your home", *self.door_of(self.buildings[p.home])), ("the granary", *self.door_of(self.buildings[6]))]:
            if self.level and name == "your home" and p.home == 6:
                continue
            if far(x, y) > 12 and name not in shown and self.known(p, x, y):
                rest.append(f"{name} {spot(x, y)}")
        for i, k in list(enumerate(WAYS))[::2]:
            a = i * math.tau / 8
            edge = next((d for d in range(4, 176) if not any(self.known(p, p.x + math.cos(a) * (d + k), p.y + math.sin(a) * (d + k)) for k in range(6))), None)
            x, y = (p.x + math.cos(a) * edge, p.y + math.sin(a) * edge) if edge else (-1, -1)
            if 0 <= x < W and 0 <= y < H:
                rest.append(f"land you have never seen from {edge} steps {k}")
        if rest:
            out.append("You know the way to: " + ", ".join(rest) + ".")
        return out

    def things_near(self, p, bits, limit):
        """Things on the ground among the tiles in bits, closest first."""
        out = []
        for y in range(max(0, int(p.y) - limit), min(H, int(p.y) + limit + 1)):
            row = bits >> (y * W) & ((1 << W) - 1)
            if row:
                for x in range(max(0, int(p.x) - limit), min(W, int(p.x) + limit + 1)):
                    if row >> x & 1:
                        for i in self.obj_at.get(y * W + x, ()):
                            if i not in self.changed or self.changed[i] not in ("picked", "gone", "tree stump"):
                                o = self.objects[i]
                                out.append((math.hypot(o["x"] - p.x, o["y"] - p.y), i, o))
        return sorted(out, key=lambda q: (q[0], q[1]))

    # ---- the very thing somebody means to work on ------------------------------------------------------------
    def within(self, b, x, y):
        """Is this inside a building? What people designed can have any shape."""
        if not (b["x"] <= x < b["x"] + b["w"] and b["y"] <= y < b["y"] + b["d"]):
            return False
        if b.get("parts"):
            return any(i <= x < i + w and j <= y < j + d for i, j, w, d in b["parts"])
        return "plan" not in b or (int(x), int(y)) in self.floor

    def worked(self, p, how, what):
        """Kept until the work is over, so that they can be told what they really did."""
        if self.drive:
            p.did_what = [*getattr(p, "did_what", ()), (how, what)]

    def what_was_done(self, p):
        """In words: You cut down 2 oaks and a birch."""
        ways = {}
        for how, what in getattr(p, "did_what", None) or ():
            ways.setdefault(how, {}).setdefault(what, 0)
            ways[how][what] += 1
        p.did_what = []
        return ways

    def aim_at(self, p, job, words):
        """Which tree, bush, plot or stretch of river somebody named. Returns what is wrong with it, if anything."""
        words, p.aimed = (words or "").lower(), None
        if not words:
            return ""
        if job in ("farm", "wood", "forage", "mine"):
            no, named = self.pick_things(p, job, words)
            if named:
                return no
        a, steps = heading(words), re.search(r"(\d+) ?(?:steps?|m\b|met)", words)
        at = (p.x + math.cos(a) * int(steps[1] if steps else 14), p.y + math.sin(a) * int(steps[1] if steps else 14)) if a is not None else (p.x, p.y) if re.search(r"closest|nearest|next to me|right here|close by", words) else None
        if at is None and (m := re.search(r"\b(?:by|near|beside|behind|around|along|in|at|next to|close to) (.+)", words)):
            q = self.find_place(p, m[1])
            at = (q.x, q.y) if hasattr(q, "x") else q
        kinds = {k for k, q in NAMED.items() if re.search(q, words)} & {"wood": {*TREES}, "forage": {"berry bush", "mushrooms", "leafy bush", "oak"}}.get(job, set())
        aim = {"at": at, "kinds": kinds, "far": 14 if steps else 60, "way": a if not steps and job in ("wood", "forage") else None}
        if job == "farm":
            aim["crop"] = next((c for c, q in (("wheat", r"wheat|grain|corn"), ("roots", r"\broot|turnip|carrot"), ("cabbages", r"cabbage")) if re.search(q, words)), None)
            stage = next((k for k, q in (("harvest", r"harvest|reap|bring in|\bpick"), ("plant", r"\bsow|\bplant|\bseed"), ("tend", r"weed|tend\b|\bwater|\bhoe"), ("clear", r"\bclear|\bdig|stubble|break|plough|plow")) if re.search(q, words)), None)
            if stage:
                have = {f["stage"] for f in self.fields if not aim["crop"] or f["crop"] == aim["crop"]}
                what = aim["crop"] or "crops"
                if stage == "harvest" and 3 not in have:
                    return f"There are no ripe {what} to harvest." if what != "wheat" else "There is no ripe wheat to harvest."
                if stage == "plant" and not self.season and 0 not in have and 5 in have:
                    stage = None  # they clear the ground first, and then sow it
                if stage == "plant" and (self.season or 0 not in have):
                    return ("Nothing can be sown now, that is only possible in spring." if self.season else "There is no bare plot to sow.")
                if stage == "tend" and not have & {1, 2}:
                    return f"There are no growing {what} to look after."
                if stage == "clear" and 5 not in have:
                    return "There is no new ground marked out to clear. Somebody has to mark out a field first, which counts as building."
                if stage:
                    aim["do"] = stage
        p.aimed = aim
        if job in ("wood", "forage") and (kinds or steps) and not self.closest(p, tuple(kinds) or (TREES if job == "wood" else ("berry bush", "mushrooms", "leafy bush")), 1):
            named = " or ".join(sorted(kinds)) or ("tree" if job == "wood" else "bush")
            p.aimed = {"kinds": kinds, "far": 200}
            i = next(iter(self.closest(p, tuple(kinds) or (TREES if job == "wood" else ("berry bush", "mushrooms", "leafy bush")), 1)), None)
            o, p.aimed = i is not None and self.objects[i], None
            known = f" The closest {o['k']} you know of is {max(1, round(math.hypot(o['x'] - p.x, o['y'] - p.y)))} steps {way(o['x'] - p.x, o['y'] - p.y)}." if o else ""
            return f"You found no {named} there to {'cut down' if job == 'wood' else 'gather food from'}.{known}"
        if kinds == {"berry bush"} and self.season not in (1, 2):
            p.aimed = None
            return "There are no berries on the bushes at this time of year."
        return ""

    def closest(self, p, kinds, n):
        """The closest things they know of, to where they meant to go first and from then on to themselves."""
        mine = self.still_picked(p, kinds, n)
        if mine is not None:
            return mine
        aim, can = p.aimed or {}, self.reachable()
        want = [k for k in kinds if k in aim.get("kinds", ())] or kinds
        towards = aim.get("way") if aim.get("at") else None  # "the pine to the west" is the closest one that way
        x, y = (p.x, p.y) if towards is not None else aim.get("at") or (p.x, p.y)
        got = []
        for i, o in enumerate(self.objects):
            if o["k"] in want and i not in self.taken and p.notes.get(i) not in ("picked", "tree stump", "gone") and self.known(p, o["x"], o["y"]):
                d = math.hypot(o["x"] - x, o["y"] - y)
                if towards is not None and math.cos(math.atan2(o["y"] - p.y, o["x"] - p.x) - towards) < .75:
                    continue
                if d < aim.get("far", 60):
                    got.append((d, i))
        out = []
        for _, i in sorted(got):
            q = self.beside(self.objects[i])
            if (int(q[0]), int(q[1])) in can:
                out.append(i)
                if len(out) == n:
                    break
        return out

    def next_plot(self, p, free):
        aim, f = p.aimed or {}, self.fields
        mine = [i for i in free if f[i]["crop"] == aim.get("crop")] or free
        x, y = aim.pop("at", None) or (p.x, p.y)
        return min(mine, key=lambda i: math.hypot(f[i]["x"] - x, f[i]["y"] - y))

    def fishing_spot(self, p):
        """How far north or south along the river they fish."""
        y = int(((p.aimed or {}).get("at") or (p.x, p.y))[1])
        return max(4, min(H - 5, y))

    def whereabouts(self, p):
        """How far from the middle of the village they are, once it is out of reach."""
        x, y = self.fire
        d = math.hypot(p.x - x, p.y - y)
        return f", {round(d)} steps {way(p.x - x, p.y - y)} of the village fire" if d > 22 else ""

    def find_in_land(self, p, words):
        """Somewhere to walk to, from words about the land: a distance and direction, a thing, or a kind of ground. None if it is none of these."""
        n, a = words.lower(), heading(words.lower())
        steps = re.search(r"(\d+) ?(?:steps?|m\b|met)", n)
        can = self.reachable()
        ok = lambda x, y: (int(x), int(y)) in can
        for k, i in re.findall(r"([a-z]+) (\d+)\b(?! ?(?:steps?|m\b|met))", n):  # one certain thing, by its number
            o = self.objects[int(i) - 1] if 0 < int(i) <= len(self.objects) else None
            if k == "plot" and 0 < int(i) <= len(self.fields):
                return self.fields[int(i) - 1]["x"] + .5, self.fields[int(i) - 1]["y"] + .95
            if o and o["k"].endswith(k) and self.known(p, o["x"], o["y"]) and ok(*self.beside(o)):
                return self.beside(o)
        toward = lambda x, y: a is None or math.cos(math.atan2(y - p.y, x - p.x) - a) > .7
        kinds = [k for k, q in NAMED.items() if re.search(q, n)]
        if kinds:
            for d, i, o in self.things_near(p, p.seen, 60):
                if o["k"] in kinds and d > 1.5 and toward(o["x"], o["y"]):
                    x, y = self.beside(o)
                    if ok(x, y):
                        return x, y
        if a is not None and steps:
            for far in range(min(120, int(steps[1])), 2, -1):
                x, y = p.x + math.cos(a) * far, p.y + math.sin(a) * far
                if ok(x, y):
                    return int(x) + .5, int(y) + .6
        ground = next((g for g, q in LIES.items() if re.search(q, n)), None)
        if ground is not None and a is not None:
            best = None
            for y in range(H):
                for x in range(W):
                    if self.terrain[y][x] == ground and self.known(p, x, y) and toward(x + .5, y + .5):
                        d = math.hypot(x - p.x, y - p.y)
                        if 3 < d and (best is None or d < best[0]):
                            best = (d, x, y)
            if best:  # as close as they can get to it: water can't be walked on
                near = min(((math.hypot(i - best[1], j - best[2]), i, j) for i in range(best[1] - 5, best[1] + 6) for j in range(best[2] - 5, best[2] + 6) if (i, j) in can), default=None)
                if near:
                    return near[1] + .5, near[2] + .6
        if a is not None:  # only a direction: a good stretch that way, as far as the ground allows
            for far in range(24, 5, -2):
                x, y = p.x + math.cos(a) * far, p.y + math.sin(a) * far
                if ok(x, y):
                    return int(x) + .5, int(y) + .6
        return None
