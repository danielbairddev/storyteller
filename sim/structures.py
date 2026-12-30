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
    "barn": dict(words=r"\bbarn|storehouse|\bshed", size=(11, 8), made=("timber", "straw earth", "shingle")),
    "hall": dict(words=r"\bhall|tavern|\binn\b|(?<!keep )(?<!on )(?<!with )(?<!start )(?<!continue )building", size=(11, 8), made=("timber", "flagstone", "shingle"),
                 inside=[("stone hearth with a fire", 0, 0, 2), ("large carved chair", 4, 0, 1), ("shelf with jars", 7, 0, 1), ("feasting table", 2, 3, 4), ("bench", 2, 4, 2), ("bench", 4, 4, 2)]),
    "shrine": dict(words=r"\bshrine|\btemple|church|chapel", size=(7, 6), made=("timber", "flagstone", "shingle"),
                   inside=[("standing lantern", 0, 0, 1), ("stone altar", 1, 0, 2), ("standing lantern", 4, 0, 1), ("bench", 1, 2, 2)]),
    "watchtower": dict(words=r"tower", size=(5, 5), made=("timber", "planks", "shingle"), use="lookout"),
    "library": dict(words=r"library|school|archive", size=(8, 6), made=("timber", "planks", "shingle"), inside=[("bookshelf", 0, 0, 1), ("bookshelf", 1, 0, 1), ("writing desk", 3, 0, 1), ("stool", 3, 1, 1), ("bench", 0, 2, 2)]),
    "bakery": dict(words=r"bakery|bakehouse", size=(8, 6), made=("timber", "flagstone", "shingle"), inside=[("bread oven", 0, 0, 2), ("dining table", 3, 0, 2), ("grain sacks", 5, 0, 1)]),
    "workshop": dict(words=r"workshop|forge|smithy", size=(8, 6), made=("timber", "packed earth", "shingle")),
    "jail": dict(words=r"jail|prison|gaol|lockup|dungeon", size=(6, 6), made=("stone", "flagstone", "shingle"), inside=[("bench", 0, 0, 2), ("barrel", 3, 0, 1)]),
    "castle": dict(words=r"castle|fortress|stronghold|citadel|\bfort\b", size=(23, 18), made=("stone", None, None), form="castle"),
    "sheep pen": dict(words=r"\bpen\b|fold", size=(9, 7), made=("fence", None, None)),
    "bridge": dict(words=r"bridge", size=(0, 2), made=(None, "planks", None), form="bridge"),
    "fence": dict(words=r"fence", size=(7, 1), made=("fence", None, None), form="line"),
    "wall": dict(words=r"\bwall", size=(7, 1), made=("stone", None, None), form="line"),
    "field": dict(words=r"\bfields?\b|farmland|\bplots?\b", size=(6, 4), made=(None, None, None), form="field"),
    "room": dict(words=r"\brooms?\b|annex|extension|\bwing\b|porch|kitchen|pantry", size=(6, 5), made=("timber", "planks", "thatch"), form="room"),
    "well": dict(words=r"\bwell\b", size=(2, 1), thing="stone well"),
    "campfire": dict(words=r"campfire|bonfire|fire pit", size=(1, 1), thing="campfire"),
    "oven": dict(words=r"\boven", size=(2, 1), thing="bread oven"),
    "bench": dict(words=r"bench|\bseat", size=(2, 1), thing="bench"),
    "table": dict(words=r"\btable", size=(4, 1), thing="feasting table"),
    "market stall": dict(words=r"\bstall|\bmarket|\bshop\b", size=(3, 1), thing="market stall"),
    "altar": dict(words=r"altar", size=(2, 1), thing="stone altar"),
    "statue": dict(words=r"statue|monument|memorial|grave", size=(2, 1), thing="statue"),
    "notice board": dict(words=r"notice|\bboard\b|sign\b|signpost", size=(2, 1), thing="notice board"),
    "lantern": dict(words=r"lantern|lamp", size=(1, 1), thing="standing lantern"),
    "loom": dict(words=r"\bloom", size=(2, 1), thing="loom"),
}
# Whatever is on the list, people decide for themselves what it looks like (design.py). "form" says what they are asked about; the default is a building.
SMALL = {k for k, q in STRUCTURES.items() if "thing" in q} | {"fence", "wall", "bridge", "field"}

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

# What can stand in a building: how people call it, the thing itself, and how many tiles it takes from west to east and from north to south
THINGS = {
    "hearth": (r"hearth|fireplace|stove", "stone hearth with a fire", 2, 1), "oven": (r"\boven", "bread oven", 2, 1), "forge": (r"\bforge", "smith's forge hearth", 2, 1), "anvil": (r"anvil", "anvil", 1, 1),
    "long table": (r"long table|feast", "feasting table", 4, 1), "table": (r"table", "dining table", 2, 1), "workbench": (r"workbench|counter", "workbench with tools", 2, 1), "bench": (r"bench|\bseat", "bench", 2, 1), "stool": (r"stool", "stool", 1, 1), "chair": (r"chair|throne", "large carved chair", 1, 1),
    "double bed": (r"double bed", "double bed", 2, 2), "bed": (r"\bbeds?\b|\bcot\b", "single bed", 1, 2), "chest": (r"chest|trunk", "wooden chest", 1, 1), "shelf": (r"\bshel|cupboard", "shelf with jars", 1, 1), "bookshelf": (r"book", "bookshelf", 1, 1), "writing desk": (r"desk", "writing desk", 1, 1),
    "barrel": (r"barrel|\bkeg|trough", "barrel", 1, 1), "grain sacks": (r"sack|grain", "grain sacks", 1, 1), "loom": (r"\bloom", "loom", 2, 1), "altar": (r"altar", "stone altar", 2, 1), "statue": (r"statue", "statue", 2, 1),
    "lantern": (r"lantern|lamp|torch", "standing lantern", 1, 1), "campfire": (r"campfire|fire pit|bonfire", "campfire", 1, 1), "notice board": (r"notice|board", "notice board", 2, 1), "market stall": (r"stall", "market stall", 3, 1),
}


# Any piece of furniture can also stand by itself, such as a chair by the fire. The names in the prompt stay the short list above.
LOOSE = {k: dict(words=w, size=(wide, deep), thing=thing) for k, (w, thing, wide, deep) in THINGS.items() if k not in STRUCTURES and not any(q.get("thing") == thing for q in STRUCTURES.values())}
STRUCTURES.update(LOOSE)
SMALL |= set(LOOSE)


def called(text):
    """Which structure somebody means, going by the first one they name. "building" only counts when nothing else is named."""
    found = sorted((m.start(), k) for k, q in STRUCTURES.items() for m in [re.search(rf"(?:{q['words']})\w*\s*$" if k in LOOSE else q["words"], text)] if m)  # a "grain store" is no pile of grain sacks
    plain = [f for f in found if not (f[1] == "hall" and not re.search(r"\bhall|tavern|\binn\b", text))]
    return (plain or found or [(0, None)])[0][1]


def form_of(kind):
    """What somebody is asked about when they start one, or None for things that are simply put down."""
    q = STRUCTURES.get(kind, {})
    return None if "thing" in q else q.get("form", "house")


def one(kind):
    return f"{'an' if kind[0] in 'aeio' else 'a'} {kind}"


def heading_side(words):
    m = re.search(r"\b(north|south|east|west)", words)
    return m and m[1]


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

    def choose_site(self, p, what, plan=None):
        """Which structure somebody means to work on. They may mark out a new one. Returns what went wrong, if anything."""
        no, new = self.plan_site(p, what)
        return no or (self.start_site(p, new, plan) if new else "")

    def plan_site(self, p, what):
        """What is wrong with it, and what is needed to start something new. Neither means they go on with something that was already begun."""
        thing, by, where = (re.split(r"\b(beside|next to|near|by|at|in|inside|on|behind|close to|across|outside|between|opposite|for)\b", what, maxsplit=1) + ["", ""])[:3]
        b = None if getattr(p, "anew", False) else self.site_named(what)
        if b:
            p.site = b["id"]
            return "", None
        thing = re.split(r"\bwith\b", thing)[0]  # a garden with a bench is a garden
        kind, going, room = called(thing), [b for b in self.buildings if b["p"] < 1], None
        fresh = re.match(r"\s*(?:start |build |make |put up )*(?:on )?(?:an?|another|one|new|some|my own)\b", thing)
        extra = re.search(STRUCTURES["room"]["words"], what)
        if kind and extra and form_of(kind) != "room" and any(b["p"] >= 1 and b["kind"] == kind for b in self.buildings):  # "hall east side kitchen": the hall stands already, so it is the kitchen they want
            thing, kind, where = f"{extra[0]} {what.replace(extra[0], '', 1)}", "room", ""
        anew = getattr(p, "anew", False)
        bit = not fresh and not anew and (self.part_of(thing) or re.search(r"\d+ of\b|\bblocks?\b|\bpieces?\b|missing|section|\brest\b|remaining|unfinished|frame|foundation", thing))
        if bit and kind and "thing" in STRUCTURES[kind] and not re.search(r"\d", thing):  # "bench by the well" is a bench of its own, unless one belongs in something that is being built
            has = lambda b: b["kind"] in STRUCTURES and re.search(STRUCTURES[b["kind"]]["words"], where) or b["kind"] not in STRUCTURES and b["kind"] in where
            if not any(has(b) for b in going) and (where.strip() or not any(j[0] == "item" and re.search(STRUCTURES[kind]["words"], str(j)) for b in going for j in b["todo"])):
                bit = None
        if bit and form_of(kind) == "line" and not re.search(r"\d|walls|fences|block|piece|missing|section|\brest\b|remaining|\bthe\b", thing) and where.strip() and not re.search(r"\b(north|south|east|west|side|end|front|back|corner|it)\b", where) \
                and not any(b["kind"] in STRUCTURES and re.search(STRUCTURES[b["kind"]]["words"], where) or b["kind"] in where for b in going):  # "stone wall near the ruins" is a wall of its own
            bit = None
        if bit and going:  # part of something that was begun: the one they name, or else theirs, or else the closest
            rest = re.sub("|".join(self.STAGE.values()) + r"|\bwall blocks?", " ", what)
            calls = lambda b: re.search(STRUCTURES[b["kind"]]["words"], rest) if b["kind"] in STRUCTURES else b["kind"] in rest or b["kind"].split()[-1] in rest
            far = lambda b: math.hypot(b["x"] + b["w"] / 2 - p.x, b["y"] + b["d"] / 2 - p.y)
            named = [b for b in going if calls(b)]
            mine = named or ([] if kind and re.search(STRUCTURES[kind]["words"], rest) else [b for b in going if b["id"] == p.site] or [b for b in going if far(b) < 30])
            if mine:
                p.site = min(mine, key=lambda b: (b["id"] != p.site, far(b)))["id"]
                return "", None
        old = next((b for b in going if b["kind"] == kind or kind == "cottage" and b["kind"] in self.HOMES or b["kind"] not in STRUCTURES and b["kind"] in what), None)
        if old and not anew and not (form_of(kind) in ("line", "field") and re.search(r"\b(another|second|new|more)\b", thing)):
            p.site = old["id"]
            return "", None
        up = not anew and re.match(r"\s*(?:on |finish |work on )?the (.+?)\s*$", thing)
        if up and (kind in ("room", "fence", "wall") or not kind):  # one that stands already, not a new one
            stands = next((b for b in reversed(self.buildings) if b["p"] >= 1 and b.get("plan") and re.search(rf"\b{re.escape(b['kind'])}\b", thing)), None)
            if stands:
                return f"The {stands['kind']} is finished already. If you want one more, say so: another {stands['kind']}.", None
        own = not kind and re.match(r"\s*(?:start |build |make |put up )?(?:an?|another|my|our|one|new|some) (?!thing|building|structure|place|new one)(.+)", thing)
        if own and re.search(r"timber|\bwood|\blogs?\b|frame|foundation|material|\bpile|\bstack|\bpiece|\bpart\b|\bsupport|roof|floor|\bdoor|window|start|\bbit\b|\bboat|\braft|\bplan\b|\bfew\b|village", own[1]):
            own = None
        if not kind and not own and not bit and re.match(r"(?!(?:the|this|that|these|those|it|its|my|our|your|his|her|their|more|next|same|other|both|all|every|each|any|no|on|up|with|something|anything|nothing|whatever|everything|work\w*|build\w*|help\w*|continu\w*|finish\w*|complet\w*|keep\w*|fix\w*|repair\w*|start\w*|go\w*|lay\w*|put\w*|add\w*|\d+)\b)[a-z][a-z' -]{2,}$", thing.strip()) \
                and len(thing.split()) < 6 and not re.search(r"timber|\bwood|\blogs?\b|material|\bpile|\bstack|\bpart\b|support|building|structure|\bbit\b|\bboat|\braft|\bplan\b|village", thing):
            own = [thing, thing.strip()]  # "small round garden" without "a" is a garden all the same, and not whatever happens to stand there half done
        if not kind and not own:
            if going:
                p.site = min(going, key=lambda b: (b["id"] != p.site, math.hypot(b["x"] + b["w"] / 2 - p.x, b["y"] + b["d"] / 2 - p.y)))["id"]
                return "", None
            return f"{'Nobody knows what you mean by that' if thing.strip() else 'Nothing is being built'}. Say what it is, such as one of these, or anything else made of walls, floors and furniture: {NAMES}.", None
        if p.age < 13:
            return "The grown-ups decide what gets built.", None
        if len(going) >= 5:
            return "Too many things are half done already: " + ", ".join(b["kind"] for b in going) + ". Finish one of those first.", None
        at = self.find_place(p, where) if where.strip() and by != "for" else self.find_place(p, m[1]) if (m := re.search(r"\b(?:beside|next to|near|by|behind|at|around|across) (.+)", where)) else None
        at = (at.x, at.y) if hasattr(at, "x") else at or (p.x, p.y)
        form = form_of(kind)
        again = anew or re.search(r"\b(another|second|third|new|more|bigger)\b", what)
        done = next((b for b in self.buildings if b["p"] >= 1 and b["kind"] == kind and kind != "cottage" and form not in ("room", "line", "field") and (kind not in SMALL or kind == "bridge" or math.hypot(b["x"] - at[0], b["y"] - at[1]) < 14)), None)
        if done and not again:
            return f"There is already {one(kind)} {'there' if kind in SMALL and kind != 'bridge' else 'in the village'}. If you want one more, say so: another {kind}.", None
        host, named = None, []
        if form == "room":
            kind = re.search(STRUCTURES["room"]["words"], thing)[0].replace("rooms", "room").replace("extension", "room")
            up = self.can_grow()
            words = what.replace(kind, "", 1)
            named = [b for b in up if re.search(STRUCTURES[b["kind"]]["words"] if b["kind"] in STRUCTURES else re.escape(b["kind"]), words)]
            if re.search(r"\bmy\b|\bour\b|\bhome\b|\bhouse\b", words):
                named = [self.buildings[p.home]] if self.buildings[p.home] in up else named
            host = min(named or up, key=lambda b: self.how_near(p, b), default=None)  # only if they don't choose one themselves
            if not host:
                return "There is no finished building there to add it to.", None
        if kind and "thing" in STRUCTURES.get(kind, ()):
            w, d = STRUCTURES[kind]["size"]
            room = self.inside_of(w, at) if by in ("in", "inside") else None
            if by in ("in", "inside") and not room and re.search("|".join(q["words"] for k, q in STRUCTURES.items() if k not in SMALL), where):
                return f"There is no room for {one(kind)} in there, or no such building yet.", None
        return "", {"kind": kind, "form": form, "at": at, "room": room, "host": host, "named": [b["id"] for b in named], "words": what.strip()}

    def start_site(self, p, new, plan=None):
        """Mark it out, the way they drew it up or else the plain way."""
        kind, form, at = new["kind"], new["form"], new["at"]
        if not plan and form in ("room", "field"):
            from design import read
            plan = read(form)({"wide": STRUCTURES[form]["size"][0], "deep": STRUCTURES[form]["size"][1], "walls": "timber", "floor": "planks", "roof": "thatch", "side": heading_side(new["words"])})
        if not plan and form == "castle":
            from design import read
            plan = read(form)({})
        if form == "field":
            return self.lay_field(p, plan, p.t, at)
        if not kind:
            if not plan or not plan["name"]:
                return "You couldn't work out how to build that."
            kind = plan["name"]
        if plan and kind == "jail":  # it has to hold somebody
            plan = {**plan, "walls": plan["walls"] if plan["walls"] in ("stone", "timber") else "stone", "doors": plan["doors"][:1]}
        host = next((b for b in self.can_grow() if plan and b["id"] == plan.get("building") and not (new.get("named") and b["id"] not in new["named"])), new["host"]) if form == "room" else new["host"]
        b = self.put_down(kind, plan, p.t, at, host) if plan else None
        if not b and kind in STRUCTURES and form not in ("room", "field"):
            w, d = STRUCTURES[kind]["size"]
            b = self.lay_bridge(p.t, at) if kind == "bridge" else self.break_ground(kind, *new["room"], w, d, p.t) if new["room"] else self.lay_out(kind, p.t, beside=at)
        if not b:
            return f"There is no good place for {one(kind)} there."
        self.site_begun(p, b)
        return ""

    def site_begun(self, p, b):
        p.site, b["by"], b["seen"], b["total"] = b["id"], p.id, True, len(b["todo"])
        if b.get("plan"):
            self.log.append({"k": "design", "t": round(p.t, 3), "who": p.id, "b": b["id"], "kind": b["kind"], "why": b["plan"]["thought"], "text": b["text"]})
        self.event(p.t, f"{p.name} starts on {one(b['kind'])}." if "thing" in STRUCTURES.get(b["kind"], ()) else f"{p.name} marks out the ground for {one(b['kind'])}{': ' + b['text'] if b.get('plan') else ''}.", 2, self.door_of(b), (p.id,))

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
        if not named and not kind and (no := self.not_there(p, said)):  # something people carry, and not a thing that stands here
            yield from self.pause(p, .05, "stand", "Looking around")
            return no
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
            some = self.things_named(text, lying)
            got = self.put_in(p, t, some or dict(lying))
            for k, n in got.items():
                if isinstance(n, (int, float)):
                    lying[k] = lying.get(k, 0) - n
            i["goods"] = {k: n for k, n in lying.items() if n > .05}
            return f"You took {self.in_words(got)} from the stall." if got else "There is nothing on the stall."
        some = self.things_named(words, self.pack(p)) if re.search(r"\b(leave|put|give|sell|offer|lay)\b", text) else {}
        for k, n in some.items():
            p.pack[k] -= n
            lying[k] = lying.get(k, 0) + n
        if some:
            self.packed(p, t)
        elif re.search(r"\b(leave|put|give|sell|offer|lay)\b", text):
            for k, n in self.take_out(p, t, [k for k in self.pack(p) if k in FOOD or k == "wood"], max(.5, sum(self.pack(p).values()) / 2)).items():
                lying[k] = lying.get(k, 0) + n
        return f"On the stall there is {self.in_words(lying)} for anyone to take."

    def use_make(self, p, t, name, i, words, hours, said):
        return "You worked at it for two hours." + self.make(p, words or said, 2)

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
