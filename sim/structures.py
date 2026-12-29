"""Everything villagers can build and use, in one list. Add a line here and it can be asked for, marked out, built, found and used, with no other code to change.
Only a new kind of effect needs a new use_ function below, and only a new piece of furniture needs a drawing in viewer/pixel.js."""
import math
import re

from pack import FOOD
from world import BRIDGE, DEEP, SHALLOW

# words: how people may call it, as a pattern. size: in tiles, walls included. wall, floor, roof: what it is made of, or None.
# inside: furniture as (what, column, row, width), counted from the back left corner. use: something the whole building is good for.
STRUCTURES = {
    "cottage": dict(words=r"cottage|house|home|\bhut", size=(9, 7), made=("timber", "planks", "thatch")),
    "barn": dict(words=r"barn|storehouse|shed", size=(11, 8), made=("timber", "straw earth", "shingle")),
    "hall": dict(words=r"\bhall|tavern|\binn\b|building", size=(11, 8), made=("timber", "flagstone", "shingle"),
                 inside=[("stone hearth with a fire", 0, 0, 2), ("large carved chair", 4, 0, 1), ("shelf with jars", 7, 0, 1), ("feasting table", 2, 3, 4), ("bench", 2, 4, 2), ("bench", 4, 4, 2)]),
    "shrine": dict(words=r"shrine|temple|church|chapel", size=(7, 6), made=("timber", "flagstone", "shingle"),
                   inside=[("standing lantern", 0, 0, 1), ("stone altar", 1, 0, 2), ("standing lantern", 4, 0, 1), ("bench", 1, 2, 2)]),
    "watchtower": dict(words=r"tower", size=(5, 5), made=("timber", "planks", "shingle"), use="lookout"),
    "library": dict(words=r"library|school|archive", size=(8, 6), made=("timber", "planks", "shingle"), inside=[("bookshelf", 0, 0, 1), ("bookshelf", 1, 0, 1), ("writing desk", 3, 0, 1), ("stool", 3, 1, 1), ("bench", 0, 2, 2)]),
    "bakery": dict(words=r"bakery|bakehouse", size=(8, 6), made=("timber", "flagstone", "shingle"), inside=[("bread oven", 0, 0, 2), ("dining table", 3, 0, 2), ("grain sacks", 5, 0, 1)]),
    "workshop": dict(words=r"workshop|forge|smithy", size=(8, 6), made=("timber", "packed earth", "shingle")),
    "jail": dict(words=r"jail|prison|gaol|lockup|dungeon", size=(6, 6), made=("stone", "flagstone", "shingle"), inside=[("bench", 0, 0, 2), ("barrel", 3, 0, 1)]),
    "sheep pen": dict(words=r"\bpen\b|fold", size=(9, 7), made=("fence", None, None)),
    "bridge": dict(words=r"bridge", size=(0, 2), made=(None, "planks", None)),
    "fence": dict(words=r"fence", size=(7, 1), made=("fence", None, None)),
    "wall": dict(words=r"\bwall", size=(7, 1), made=("stone", None, None)),
    "well": dict(words=r"\bwell\b", size=(2, 1), thing="stone well"),
    "campfire": dict(words=r"campfire|bonfire|fire pit", size=(1, 1), thing="campfire"),
    "oven": dict(words=r"\boven", size=(2, 1), thing="bread oven"),
    "bench": dict(words=r"bench|\bseat", size=(2, 1), thing="bench"),
    "table": dict(words=r"table", size=(4, 1), thing="feasting table"),
    "market stall": dict(words=r"stall|market|shop\b", size=(3, 1), thing="market stall"),
    "altar": dict(words=r"altar", size=(2, 1), thing="stone altar"),
    "statue": dict(words=r"statue|monument|memorial|grave", size=(2, 1), thing="statue"),
    "notice board": dict(words=r"notice|\bboard\b|sign\b|signpost", size=(2, 1), thing="notice board"),
    "lantern": dict(words=r"lantern|lamp", size=(1, 1), thing="standing lantern"),
    "loom": dict(words=r"\bloom", size=(2, 1), thing="loom"),
}
SMALL = {k for k, q in STRUCTURES.items() if "thing" in q} | {"fence", "wall", "bridge"}

# What the things themselves are good for: how people call them, what they can do there (told to them), how it looks, and which use_ function it calls
USES = {
    "campfire": ("campfire", "warm up, or cook for company", "cook", "cook"), "stone hearth with a fire": ("hearth", "warm up, or cook for company", "cook", "cook"),
    "bread oven": ("oven", "bake", "cook", "bake"),
    "stone well": ("well", "drink and wash", "fetch", "wash"),
    "stone altar": ("altar", "pray", "rest", "pray"), "statue": ("statue", "stand and remember", "rest", "pray"),
    "bench": ("bench", "sit with whoever is there", "rest", "sit"), "feasting table": ("table", "sit with whoever is there", "rest", "sit"), "large carved chair": ("carved chair", "sit in it for all to see", "rest", "sit"),
    "notice board": ("notice board", "read it, or write something on it", "craft", "write"), "writing desk": ("writing desk", "read what others wrote, or write something down", "craft", "write"), "bookshelf": ("bookshelf", "read what others wrote", "craft", "write"),
    "market stall": ("market stall", "leave things for others, or take what lies there", "craft", "stall"),
    "anvil": ("anvil", "make a basket or a backpack", "craft", "make"), "loom": ("loom", "make a basket or a backpack", "craft", "make"),
    "lookout": ("watchtower", "look out over the whole country", "explore", "lookout"),
}
NAMES = ", ".join(STRUCTURES)


def called(text):
    """Which structure somebody means, going by the first one they name. "building" only counts when nothing else is named."""
    found = sorted((m.start(), k) for k, q in STRUCTURES.items() for m in [re.search(q["words"], text)] if m)
    plain = [f for f in found if not (f[1] == "hall" and not re.search(r"\bhall|tavern|\binn\b", text))]
    return (plain or found or [(0, None)])[0][1]


def one(kind):
    return f"{'an' if kind[0] in 'aeio' else 'a'} {kind}"


class Structures:
    # ---- putting them somewhere -----------------------------------------------------------------------------
    def bridge_at(self, y):
        """The water a bridge would have to cross at this height: the first tile and how many."""
        x = int(self.world["river"][y])
        row = self.terrain[y]
        while x > 0 and row[x - 1] in (DEEP, SHALLOW):
            x -= 1
        while x < len(row) - 1 and row[x] not in (DEEP, SHALLOW):
            x += 1
        n = 0
        while x + n < len(row) and row[x + n] in (DEEP, SHALLOW):
            n += 1
        return x, n

    def lay_bridge(self, t, beside):
        """Two planks wide, straight across, as close as possible to where somebody wants it."""
        over = [y for y, row in enumerate(self.terrain) if BRIDGE in row] + [b["y"] for b in self.buildings if b["kind"] == "bridge"]
        for y in sorted(range(6, len(self.terrain) - 7), key=lambda y: abs(y - beside[1])):
            if any(abs(y - o) < 6 for o in over):
                continue
            (x, n), (x2, n2) = self.bridge_at(y), self.bridge_at(y + 1)
            a, b = min(x, x2), max(x + n, x2 + n2)
            if 2 < n and b - a < 22 and b < len(self.terrain[0]) - 3 and all(self.cost[j][i] for j in (y, y + 1) for i in (a - 1, a - 2, b, b + 1)) and (a - 2, y) in self.reachable():
                return self.break_ground("bridge", a, y, b - a, 2, t)
        return None

    def break_ground(self, kind, x, y, w, d, t):
        b = {"id": len(self.buildings), "kind": kind, "x": x, "y": y, "w": w, "d": d, "p": 0, "todo": [], "seen": False, "pantry": 0.0, "from": round(t, 2)}
        self.buildings.append(b)
        if kind != "bridge":
            self.sweep(x, y, w, d, t)
        b["todo"] = self.blueprint(b)
        return b

    def inside_of(self, w, target):
        """Room for something small against the back wall of a building, or None."""
        b = next((b for b in self.buildings if b["p"] >= 1 and b["kind"] not in SMALL and b["x"] <= target[0] < b["x"] + b["w"] and b["y"] <= target[1] < b["y"] + b["d"] + 3), None)
        for y in range(b["y"] + 1, b["y"] + b["d"] - 2) if b else ():
            for x in range(b["x"] + 1, b["x"] + b["w"] - w):
                if all(self.cost[y][i] == 1 and self.cost[y + 1][i] and i != b["door"][0] for i in range(x, x + w)) and not any(i["y"] <= y < i["y"] + i["d"] and i["x"] < x + w and x < i["x"] + i["w"] for i in self.items):
                    return x, y
        return None

    def choose_site(self, p, what):
        """Which structure somebody means to work on. They may mark out a new one. Returns what went wrong, if anything."""
        thing, by, where = (re.split(r"\b(beside|next to|near|by|at|in|inside|on|behind|close to|across|outside|between|opposite)\b", what, maxsplit=1) + ["", ""])[:3]
        kind, going = called(thing), [b for b in self.buildings if b["p"] < 1]
        old = next((b for b in going if b["kind"] == kind or kind == "cottage" and b["kind"] in self.HOMES), None)
        if old or not kind and going:
            p.site = (old or self.site())["id"]
            return ""
        if not kind:
            return f"{'Nobody knows how to build that' if thing.strip() else 'Nothing is being built'}. What people can build: {NAMES}."
        if p.age < 13:
            return "The grown-ups decide what gets built."
        if len(going) >= 5:
            return "Too many things are half done already: " + ", ".join(b["kind"] for b in going) + ". Finish one of those first."
        at = self.find_place(p, where) if where.strip() else None
        at = (at.x, at.y) if hasattr(at, "x") else at or (p.x, p.y)
        again = re.search(r"\b(another|second|third|new|more|bigger)\b", what)
        done = next((b for b in self.buildings if b["p"] >= 1 and b["kind"] == kind and kind != "cottage" and (kind not in SMALL or kind == "bridge" or math.hypot(b["x"] - at[0], b["y"] - at[1]) < 14)), None)
        if done and not again:
            return f"There is already {one(kind)} {'there' if kind in SMALL and kind != 'bridge' else 'in the village'}. If you want one more, say so: another {kind}."
        w, d = STRUCTURES[kind]["size"]
        room = self.inside_of(w, at) if by in ("in", "inside") and "thing" in STRUCTURES[kind] else None
        if by in ("in", "inside") and "thing" in STRUCTURES[kind] and not room and re.search("|".join(q["words"] for k, q in STRUCTURES.items() if k not in SMALL), where):
            return f"There is no room for {one(kind)} in there, or no such building yet."
        b = self.lay_bridge(p.t, at) if kind == "bridge" else self.break_ground(kind, *room, w, d, p.t) if room else self.lay_out(kind, p.t, beside=at)
        if not b:
            return f"There is no good place for {one(kind)} there."
        p.site, b["by"], b["seen"], b["total"] = b["id"], p.id, True, len(b["todo"])
        self.event(p.t, f"{p.name} starts on {one(kind)}." if "thing" in STRUCTURES[kind] else f"{p.name} marks out the ground for {one(kind)}.", 2, self.door_of(b), (p.id,))
        return ""

    # ---- using them -------------------------------------------------------------------------------------------
    def usable(self):
        """Everything that can be used now: what it is, where to stand, and the thing itself."""
        for i in self.items:
            if i["k"] in USES:
                yield i["k"], i["x"] + i["w"] / 2, i["y"] + i["d"] + .5, i
        for b in self.buildings:
            use = STRUCTURES.get(b["kind"], {}).get("use")
            if use and b["p"] >= 1:
                yield use, b["x"] + b["w"] / 2, b["y"] + b["d"] / 2, b

    def stand_at(self, x, y, i):
        """Where somebody could stand to use a thing: in front of it, behind it or to either side."""
        ways, can = [(x, y), (x, y + 1), (x, y - i["d"] - .8), (i["x"] - .5, i["y"] + .6), (i["x"] + i["w"] + .5, i["y"] + .6)], self.reachable()
        return [q for q in ways if (int(q[0]), int(q[1])) in can][:1]

    def close_by(self, p, far=11, most=4):
        """The closest things to use, each kind once."""
        out = {}
        for k, x, y, i in sorted(self.usable(), key=lambda q: math.hypot(q[1] - p.x, q[2] - p.y)):
            if math.hypot(x - p.x, y - p.y) > far or len(out) >= most:
                break
            out.setdefault(USES[k][0], USES[k][1])
        return out

    def act_use(self, p, L, c, who, end):
        said, _, words = (c["what"] or "").partition(":")
        rows = sorted(self.usable(), key=lambda q: math.hypot(q[1] - p.x, q[2] - p.y))
        kind = called(said.lower())
        named = [q for q in rows if USES[q[0]][0] in said.lower()] or [q for q in rows if kind and re.search(STRUCTURES[kind]["words"], USES[q[0]][0])]
        inside = [q for q in rows for b in self.buildings if b["kind"] == kind and b["p"] >= 1 and b["x"] < q[1] < b["x"] + b["w"] and b["y"] < q[2] < b["y"] + b["d"] + 1]
        k, x, y, i, spot = next(((*q, s) for q in (named or inside or ([] if kind else [q for q in rows if math.hypot(q[1] - p.x, q[2] - p.y) < 11])) for s in self.stand_at(*q[1:])), (None, 0, 0, None, None))
        if not k:
            yield from self.pause(p, .05, "stand", "Looking around")
            return f"There is no {kind or said.strip() or 'such thing'} to use here."
        name, _, look, does = USES[k]
        if not (yield from self.go(p, *spot, f"Going to the {name}")):
            return f"You couldn't get to the {name}."
        hours = min(max(end - p.t, .15), {"wash": .2, "write": .5, "stall": .2, "lookout": 1, "pray": 1}.get(does, 3))
        yield from self.stay(p, p.t + (max(hours, 2) if does == "make" else hours), look, f"{ {'cook': 'Cooking at', 'bake': 'Baking at', 'wash': 'Washing at', 'sit': 'Sitting at', 'write': 'Reading and writing at', 'lookout': 'Looking out from', 'make': 'Working at'}.get(does, 'Standing at')} the {name}")
        return getattr(self, "use_" + does)(p, p.t, name, i, (words or ("" if named or inside else said)).strip(), hours, said.lower())

    def others(self, p, t, far=3.5):
        x, y, _ = self.at(p, t)
        return [q for q, *_ in self.near(x, y, t, far, (p.id,)) if q.age >= 3]

    def company(self, p, t, why):
        """People who spend time together warm to each other, once a day."""
        met = [q for q in self.others(p, t)]
        for q in met:
            for a, b in ((p, q), (q, p)):
                if a.met.get(b.id) != self.day and not a.player:
                    a.met = {**a.met, b.id: self.day}
                    self.warm(a, b, 1, why, t)
        return met

    def use_sit(self, p, t, name, i, words, hours, said):
        met = self.company(p, t, f"you sat together at the {name}")
        return f"You sat at the {name} for a while" + (f" with {self.names(met[:4])}." if met else ", on your own.")

    def use_cook(self, p, t, name, i, words, hours, said):
        b, guests = self.buildings[p.home], [q for q in self.others(p, t) if not q.player][:6]
        want = sum(.4 if q.child else .6 for q in (p, *guests))
        got = sum(self.take_out(p, t, FOOD, want).values())
        if got < want and b["x"] < i["x"] < b["x"] + b["w"] and b["y"] < i["y"] < b["y"] + b["d"]:
            more = min(b["pantry"], want - got)
            b["pantry"], got = b["pantry"] - more, got + more
        if got < .3:
            return "You have no food with you to cook."
        fed = (p, *guests) if got >= want * .6 else (p,)
        for q in fed:
            q.fed, q.hunger, q.health = max(q.fed or 0, t), max(0, q.hunger - 10), min(100, q.health + 1)
        self.company(p, t, "you shared a hot meal")
        return "You cooked a hot meal" + (f" and shared it with {self.names(guests)}." if len(fed) > 1 else " and ate it.")

    def use_bake(self, p, t, name, i, words, hours, said):
        grain = sum(self.take_out(p, t, ["grain"], 4).values())
        if grain < .3:
            return "You have no grain with you to bake with. There is some in the granary."
        self.put_in(p, t, {"grain": grain * 1.25})
        return f"You baked bread, and have {self.in_words({'grain': grain * 1.25})} with you."

    def use_wash(self, p, t, name, i, words, hours, said):
        p.health = min(100, p.health + .5)
        return "You drank some water and washed. You feel fresher."

    def use_pray(self, p, t, name, i, words, hours, said):
        met = self.company(p, t, f"you stood together at the {name}")
        return f"You spent some time at the {name}{' with ' + self.names(met[:4]) if met else ''}. It settled your mind." + (f" {self.reads(i)}" if i.get("notes") else "")

    def use_write(self, p, t, name, i, words, hours, said):
        if name in ("bookshelf", "writing desk"):  # what is written in one library can be read anywhere in it
            b = next((b for b in self.buildings if b["x"] < i["x"] < b["x"] + b["w"] and b["y"] < i["y"] < b["y"] + b["d"]), None)
            i = b or i
        had = self.reads(i, p)
        if words:
            i["notes"] = [*i.get("notes", []), [p.id, round(t, 2), words[:160]]][-6:]
            self.log.append({"k": "deed", "t": round(t, 2), "who": p.id, "do": "write", "text": f"{p.name} writes at the {name}: \"{words[:160]}\"", "seen": [q.id for q in self.others(p, t, 8)]})
            return f"You wrote at the {name}: \"{words[:160]}\"." + (f" {had}" if had else "")
        return had or f"There is nothing to read at the {name} yet."

    def reads(self, i, p=None):
        rows = [f"{self.by_id(w).name} wrote: \"{s}\"" for w, _, s in i.get("notes", []) if p is None or w != p.id]
        return " ".join(rows[-4:])

    def use_stall(self, p, t, name, i, words, hours, said):
        lying = i.setdefault("goods", {})
        text = f"{said} {words}".lower()
        if re.search(r"\b(take|get|buy|fetch)\b", text):
            got = self.put_in(p, t, dict(lying))
            for k, n in got.items():
                if isinstance(n, (int, float)):
                    lying[k] = lying.get(k, 0) - n
            i["goods"] = {k: n for k, n in lying.items() if n > .05}
            return f"You took {self.in_words(got)} from the stall." if got else "There is nothing on the stall."
        if re.search(r"\b(leave|put|give|sell|offer|lay)\b", text):
            for k, n in self.take_out(p, t, [k for k in self.pack(p) if k in FOOD or k == "wood"], max(.5, sum(self.pack(p).values()) / 2)).items():
                lying[k] = lying.get(k, 0) + n
        return f"On the stall there is {self.in_words(lying)} for anyone to take."

    def use_make(self, p, t, name, i, words, hours, said):
        return "You worked at it for two hours." + self.sew(p, words or said if re.search("basket|backpack", words + said) else "basket", 2)

    def use_lookout(self, p, t, name, i, words, hours, said):
        out = []
        for q in self.alive():
            x, y, act = self.at(q, t)
            d = math.hypot(x - p.x, y - p.y)
            if q is not p and 12 < d < 75 and act != "sleep":
                out.append((d, f"{q.name} {self.place_name(x, y)}"))
        beasts = sorted({a["k"] for a in self.animals if a["alive"] and a["k"] in ("deer", "wolf", "bear", "boar") and math.hypot(a["x"] - p.x, a["y"] - p.y) < 75})
        self.look(p, p.x, p.y, t)
        return "From up here you can see " + ("; ".join(w for _, w in sorted(out)[:8]) or "nobody") + "." + (f" There are also {' and '.join(beasts)} about." if beasts else "")
