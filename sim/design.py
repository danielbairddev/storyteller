"""Villagers design what they build. Whoever starts something is asked, in a request of its own, what it should be like: size, shape, materials, rooms and what
stands where. This file turns the answer into single blocks, and only steps in where something couldn't stand, be entered or be crossed.
Without a usable answer the plain layout from structures.py is used."""
import math
import re

from goals import text
from lay import way
from structures import SMALL, STRUCTURES, THINGS, one
from world import BRIDGE, DEEP, FIELD, SHALLOW

WAYS = ("east", "south-east", "south", "south-west", "west", "north-west", "north", "north-east")
SIDES = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
WALLS, FLOORS, ROOFS = ("timber", "stone", "wattle", "fence"), ("planks", "flagstone", "straw earth"), ("thatch", "shingle")
CROPS = ("wheat", "roots", "cabbages")
WET = (DEEP, SHALLOW)

HEAD = """You are the villager described below, and you are about to build something out of blocks. You decide what it will be like. Go by what it is for, who it is for, what was asked of you, and your own taste. One block is one step wide.
"""
TAIL = '\nReply with one JSON object and nothing else:\n{"thought": why you build it like this, 1 short sentence, '
ROOM = f'"shape": "box" or "round", "wide": steps from west to east, "deep": steps from north to south, "walls": "timber", "stone", "wattle", "fence", or null for none, "floor": "planks", "flagstone", "straw earth", or null for bare ground, "roof": "thatch", "shingle", or null for open sky, "doors": [sides that get a door], "windows": [sides that get windows], "inside": [up to 8 things, each as "thing, place"]'
INSIDE = f"""- The outer blocks are the walls, so 7 by 6 leaves 5 by 4 inside. At most 16 wide and 12 deep.
- It doesn't have to be a plain box. With null for walls and roof it is an open place, such as a garden or a square.
- Things you can put in it: {', '.join(THINGS)}. A place is the middle, a side such as north, or a corner such as south-east."""
SYSTEMS = {
    "house": HEAD + INSIDE + "\n- Rooms are built on to a side of it, with a door between. Only add one if there is a use for it." + TAIL + '"name": what kind of thing it is, 1 to 3 words, ' + ROOM + ', "rooms": [up to 3, each {"for": what it is for, "side": "north", "south", "east" or "west", "wide": steps, "deep": steps, "walls": as above, "inside": [as above]}]}',
    "room": HEAD + INSIDE + "\n- It is built on to a building that already stands, with a door between. You choose which one." + TAIL + '"building": the number of the building it goes on, ' + ROOM + ', "side": the side of the building it goes on}',
    "bridge": HEAD + "- Whatever it is like, it reaches from bank to bank. It can be straight or slanted, narrow or wide, and it can have places to stand along the way." + TAIL
    + '"wide": steps from rail to rail, 1 to 5, "slant": how many steps further north (below 0) or south (above 0) it ends on the other bank, -8 to 8, "rails": true or false, "places": [up to 3, each {"for": what it is for, "at": "start", "middle" or "end", "side": "north" or "south", "wide": steps, "deep": steps, "things": [any of "bench", "lantern", "barrel"]}]}',
    "line": HEAD + "- It is laid in straight stretches, one after the other. Each one goes on where the last one ended." + TAIL + '"of": "fence", "timber" or "stone", "stretches": [up to 8, each {"way": "north", "south", "east" or "west", "steps": how many}], "gate": true or false}',
    "field": HEAD + "- It will be a field for crops. The ground has to be cleared first, then it can be sown in spring and harvested in late summer. One plot is one step by one step and feeds one person for about 2 days." + TAIL + '"wide": steps from west to east, 2 to 12, "deep": steps from north to south, 2 to 10, "crop": "wheat", "roots" or "cabbages"}',
}


def heading(words):
    """The side or corner somebody names, as an angle, or None."""
    m = re.search(r"\b(north|south)?[ -]?(east|west)?(?:ern|ward|wards)?\b", " ".join(re.findall(r"\b(?:north|south|east|west)\S*", words)))
    return WAYS.index("-".join(k for k in (m[1], m[2]) if k)) * math.tau / 8 if m and (m[1] or m[2]) else None


def whole(v, low, high, usual):
    try:
        return max(low, min(high, round(float(v))))
    except (TypeError, ValueError):
        return usual


def pick(v, of, usual=None):
    v = str(v or "").lower()
    return next((k for k in of if k in v), usual)


def many(v):
    return v if isinstance(v, list) else [v] if isinstance(v, (str, dict)) else []


def sides(v):
    return list(dict.fromkeys(k for q in many(v) for k in SIDES if k in str(q).lower()))


def stuff(v, most=8):
    """Things and where they go, as (name in THINGS, words for the place)."""
    out = []
    for q in many(v)[:12]:
        q = " ".join(str(w) for w in q.values()) if isinstance(q, dict) else str(q)
        k = next((k for k, (words, *_) in THINGS.items() if re.search(words, q.lower())), None)
        if k:
            out.append((k, q.lower()))
    return out[:most]


def part(d, base=None):
    base = base or {}
    round_, had = d.get("shape") == "round", lambda k: k in d
    walls = pick(d.get("walls"), WALLS) if had("walls") else base.get("walls", "timber")
    low = 7 if round_ and walls else 4 if walls else 2
    w, dp = whole(d.get("wide"), low, 16, 7), whole(d.get("deep"), low, 12, 6)
    roof = pick(d.get("roof"), ROOFS) if had("roof") else base.get("roof")
    return {"shape": "round" if round_ else "box", "wide": w, "deep": dp, "walls": walls, "floor": pick(d.get("floor"), FLOORS) if had("floor") else base.get("floor"),
            "roof": roof if walls in ("timber", "stone", "wattle") else None, "doors": sides(d.get("doors")), "windows": sides(d.get("windows")), "inside": stuff(d.get("inside"))}


def read(form):
    """How to tidy up an answer. None if it is no use."""
    def tidy(d):
        if not isinstance(d, dict):
            return None
        out = {"form": form, "thought": text(d.get("thought"), 240) or ""}
        if form == "castle":
            import castle
            return {**castle.read(d), **out, "name": text(d.get("name"), 30) or ""}
        if form in ("house", "room"):
            if "wide" not in d or "deep" not in d:
                return None
            out |= part(d)
            out["name"] = re.sub(r"^(the |a |an |my |our |\w+['’]s )+", "", (text(d.get("name"), 30) or "").lower()).strip(" .\"'")
            out["side"] = pick(d.get("side"), SIDES)
            out["building"] = int(m[0]) if (m := re.search(r"\d+", str(d.get("building")))) else None
            out["rooms"] = [{**part(r, out), "for": text(r.get("for"), 40) or "room", "side": pick(r.get("side"), SIDES, "east")} for r in many(d.get("rooms"))[:3] if isinstance(r, dict) and "wide" in r] if form == "house" else []
        elif form == "bridge":
            if "wide" not in d:
                return None
            out |= {"wide": whole(d["wide"], 1, 5, 2), "slant": whole(d.get("slant"), -8, 8, 0), "rails": d.get("rails") is True,
                    "places": [{"for": text(q.get("for"), 40) or "place to stand", "at": pick(q.get("at"), ("start", "end"), "middle"), "side": pick(q.get("side"), ("north", "south"), "south"), "wide": whole(q.get("wide"), 1, 6, 3), "deep": whole(q.get("deep"), 1, 3, 2),
                                "things": [k for k, _ in stuff(q.get("things"), 3) if k in ("bench", "lantern", "barrel")]} for q in many(d.get("places"))[:3] if isinstance(q, dict)]}
        elif form == "line":
            runs = [(pick(q.get("way"), SIDES), whole(q.get("steps"), 1, 24, 6)) for q in many(d.get("stretches"))[:8] if isinstance(q, dict)]
            if not runs or not all(k for k, _ in runs):
                return None
            out |= {"of": pick(d.get("of"), WALLS), "stretches": runs, "gate": d.get("gate") is True}
        else:
            if "wide" not in d or "deep" not in d:
                return None
            out |= {"wide": whole(d["wide"], 2, 12, 6), "deep": whole(d["deep"], 2, 10, 4), "crop": pick(d.get("crop"), CROPS, "wheat")}
        return out
    return tidy


# ---- from an answer to blocks ---------------------------------------------------------------------------------
def outline(p, x0, y0):
    """The tiles of one part: its walls and what lies inside them."""
    w, d = p["wide"], p["deep"]
    all_ = {(x, y) for y in range(d) for x in range(w) if p["shape"] == "box" or ((x + .5 - w / 2) / (w / 2)) ** 2 + ((y + .5 - d / 2) / (d / 2)) ** 2 <= 1.02}
    ring = {(x, y) for x, y in all_ if any((x + i, y + j) not in all_ for i in (-1, 0, 1) for j in (-1, 0, 1))} if p["walls"] else set()
    move = lambda s: {(x + x0, y + y0) for x, y in s}
    return move(ring), move(all_ - ring)


def blocks(plan):
    """Every block of a building, counted from the top left corner of the smallest box around it: walls, floor, roof, things, doors and where to stand outside."""
    whole_, placed = [plan, *plan["rooms"]], []
    for n, p in enumerate(whole_):
        if not n:
            placed.append((p, 0, 0, *outline(p, 0, 0)))
            continue
        m, over = placed[0][0], 1 if p["walls"] and plan["walls"] else 0
        taken = set().union(*(i for *_, i in placed)) | set().union(*(r for q, _, _, r, _ in placed[1:]))
        for side in dict.fromkeys((p["side"], *SIDES)):
            dx, dy = SIDES[side]
            x, y = (m["wide"] - over if dx > 0 else over - p["wide"] if dx < 0 else (m["wide"] - p["wide"]) // 2), (m["deep"] - over if dy > 0 else over - p["deep"] if dy < 0 else (m["deep"] - p["deep"]) // 2)
            slide = next((s for s in sorted(range(-9, 10), key=abs) for ring, inner in [outline(p, x + (s if dy else 0), y + (s if dx else 0))]
                          if not (ring | inner) & taken and not inner & placed[0][3] and between(placed[0][3] | ring, placed[0][4], inner)), None)
            if slide is not None:
                x, y = x + (slide if dy else 0), y + (slide if dx else 0)
                placed.append((p, x, y, *outline(p, x, y)))
                break
    wall, floor, roof, doors, gaps = {}, {}, {}, [], []
    for p, _, _, ring, inner in placed:
        for q in ring:
            wall.setdefault(q, p["walls"])
        for q in inner:
            floor[q] = p["floor"]
        if p["roof"]:
            roof.update({q: p["roof"] for q in ring | inner})
    for q in wall:
        floor.pop(q, None)
    main = placed[0]
    for p, _, _, ring, inner in placed[1:]:
        gap = between(set(wall), main[4], inner)
        if gap:
            gaps.append(gap)
    solid = lambda q: q in wall or q in floor
    def way_out(ring, inner, side):
        dx, dy = SIDES[side]
        can = [(x, y) for x, y in ring if (x - dx, y - dy) in inner and not solid((x + dx, y + dy)) and (x, y) not in gaps]
        xs, ys = [q[0] for q in ring], [q[1] for q in ring]
        return min(can, key=lambda q: (abs(q[0] - (min(xs) + max(xs)) / 2 - .1) if dy else abs(q[1] - (min(ys) + max(ys)) / 2 - .1), q), default=None)
    if plan["walls"]:
        for side in (*plan["doors"], *(k for k in ("south", "east", "west", "north") if k not in plan["doors"])):
            if side not in plan["doors"] and doors:
                break
            q = way_out(main[3], main[4], side)
            if q:
                doors.append((q, side))
        doors.sort(key=lambda q: q[1] != "south")
    windows = []
    for p, _, _, ring, inner in placed:
        if p["walls"] in ("timber", "stone", "wattle"):
            for side in p["windows"]:
                dx, dy = SIDES[side]
                can = sorted(q for q in ring if (q[0] - dx, q[1] - dy) in inner and not solid((q[0] + dx, q[1] + dy)) and q not in gaps and not any(abs(q[0] - a) + abs(q[1] - b) < 2 for (a, b), _ in doors))
                windows += can[1::3] or can[:1]
    marks = {**{q: ":window" for q in windows}, **{q: ":door" for q in gaps}, **{q: ":door" for q, _ in doors}}
    wall = {q: k + marks.get(q, "") for q, k in wall.items()}
    clear = {(x + i, y + j) for x, y in [*gaps, *(q for q, _ in doors)] for i, j in SIDES.values()}
    items, full = [], set()
    for p, x0, y0, _, inner in placed:
        free = {q for q in inner if q not in wall}
        for k, words in p["inside"]:
            spot = room_for(k, words, free, full, clear, p, x0, y0, items)
            if spot:
                items.append((THINGS[k][1], *spot))
                full |= tiles_of(spot)
    tiles = [*wall, *floor]
    left, top = min(x for x, _ in tiles), min(y for _, y in tiles)
    move = lambda q: (q[0] - left, q[1] - top)
    w, d = max(x for x, _ in tiles) - left + 1, max(y for _, y in tiles) - top + 1
    door, side = doors[0] if doors else ((left + w // 2, top + d - 1), "south")
    return {"w": w, "d": d, "wall": {move(q): k for q, k in wall.items()}, "floor": {move(q): k for q, k in floor.items()}, "roof": {move(q): k for q, k in roof.items()},
            "items": [(k, x - left, y - top, i, j) for k, x, y, i, j in items], "door": move(door), "front": move((door[0] + SIDES[side][0], door[1] + SIDES[side][1])),
            "parts": [[x - left, y - top, p["wide"], p["deep"]] for p, x, y, *_ in placed]}


def between(wall, a, b):
    """The wall tile that opens a way from one part into the other, as close to the middle as possible."""
    can = sorted((x, y) for x, y in wall for dx, dy in ((1, 0), (0, 1)) if (x + dx, y + dy) in a and (x - dx, y - dy) in b or (x + dx, y + dy) in b and (x - dx, y - dy) in a)
    return can[len(can) // 2] if can else None


def tiles_of(spot):
    return {(x, y) for x in range(spot[0], spot[0] + spot[2]) for y in range(spot[1], spot[1] + spot[3])}


def room_for(k, words, free, full, clear, p, x0, y0, others):
    """Where a thing can stand inside, close to where it was wanted, without cutting anything off."""
    _, _, w, d = THINGS[k]
    a, open_ = heading(words.split(",", 1)[-1] if "," in words else words), free - full
    gx, gy = x0 + p["wide"] / 2, y0 + p["deep"] / 2
    if a is not None and "middle" not in words:
        gx, gy = gx + round(math.cos(a), 3) * p["wide"], gy + round(math.sin(a), 3) * p["deep"]
    for x, y in sorted(free, key=lambda q: (round(math.hypot(q[0] + w / 2 - gx, q[1] + d / 2 - gy), 2), q)):
        own = tiles_of((x, y, w, d))
        rest = open_ - own
        by = lambda tiles: any((i + di, j + dj) in rest for i, j in tiles for di, dj in SIDES.values())
        if not own <= open_ or own & clear or not rest or not by(own) or any(tiles_of(q[1:]) & free and not by(tiles_of(q[1:])) for q in others):
            continue
        reach, todo = set(), [next(iter(sorted(rest & clear)), next(iter(sorted(rest))))]
        while todo:
            q = todo.pop()
            if q in rest and q not in reach:
                reach.add(q)
                todo += [(q[0] + i, q[1] + j) for i, j in SIDES.values()]
        if reach == rest:
            return x, y, w, d
    return None


def in_words(kind, plan):
    """A design in one line."""
    form = plan["form"]
    if form == "castle":
        import castle
        return castle.in_words(plan)
    if form == "bridge":
        bits = [f"{plan['wide']} step{'s' if plan['wide'] > 1 else ''} wide", f"slanting {abs(plan['slant'])} steps to the {'south' if plan['slant'] > 0 else 'north'}" if plan["slant"] else "straight across"] + (["with rails"] if plan["rails"] else [])
        return ", ".join(bits) + (". Along the way: " + ", ".join(f"{q['for']} ({ {'start': 'near bank', 'end': 'far bank'}.get(q['at'], 'middle')})" for q in plan["places"]) if plan["places"] else "")
    if form == "line":
        return f"{ {'fence': 'wooden fence'}.get(plan['of'] or kind, plan['of'] or kind)}, " + ", then ".join(f"{n} steps {k}" for k, n in plan["stretches"]) + (", with a gate" if plan["gate"] else "")
    if form == "field":
        return f"{plan['wide']} by {plan['deep']} steps, for {plan['crop']}"
    made = [w for w in (f"{plan['walls']} walls" if plan["walls"] not in (None, "fence") else "a fence around it" if plan["walls"] else "no walls", f"{plan['roof']} roof" if plan["roof"] else "open to the sky") if w]
    things = list(dict.fromkeys(k for q in (plan, *plan["rooms"]) for k, _ in q["inside"]))
    return f"{'round, ' if plan['shape'] == 'round' else ''}{plan['wide']} by {plan['deep']} steps, {', '.join(made)}" + "".join(f", {r['for']} on the {r['side']} side" for r in plan["rooms"]) + (f". In it: {', '.join(things)}" if things else "")


class Design:
    # ---- asking for it ------------------------------------------------------------------------------------------
    def design_job(self, p, L, kind, words, where, form):
        t = p.t
        who = self.brief(p, t, [q for q, *_ in self.near(p.x, p.y, t, 24, (p.id,))][:6], words).split("\nOthers here:")[0]
        last = [*L.past, *L.diary][-6:]
        out = [who, self.aims_of(p, t, []).split("\n\n")[0] if p.goals else "", "WHAT HAPPENED LAST:\n" + "\n".join(f"- ({self.back(t - a)}) {w}" for a, w in last) if last else "",
               f"WHAT YOU ARE ABOUT TO BUILD: {one(kind) if kind else words}. Your words for it were: \"{words}\"."]
        if form == "bridge" and where:
            out.append(f"The river is about {self.bridge_at(int(where[1]))[1]} steps wide there, and runs from north to south.")
        if form == "room":
            up = sorted(self.can_grow(), key=lambda b: (not re.search(STRUCTURES[b["kind"]]["words"] if b["kind"] in STRUCTURES else re.escape(b["kind"]), words.lower()), self.how_near(p, b)))[:12]  # the one they named comes first
            out.append("BUILDINGS IT COULD GO ON: " + ", ".join(f"{'your home, ' if b['id'] == p.home else ''}{b['kind']} {b['id']} ({round(self.how_near(p, b))} steps {way(b['x'] + b['w'] / 2 - p.x, b['y'] + b['d'] / 2 - p.y)})" for b in up) + ".")
        if form in ("house", "room", "bridge", "line", "castle"):
            out.append(f"There is timber {'and stone ' if form == 'castle' else ''}for about {int(self.wood)} blocks of wall. For comparison: a plain cottage of 9 by 7 steps takes one person around 35 hours, or four people 9. A hall of 12 by 10 takes one person around 70 hours. An open floor without walls takes one person around 28 hours at 12 by 12, and around 7 at 6 by 6. There are no nights here, but nobody works for more than a few hours at a stretch.")
        if form == "castle":
            import castle
            out.append("A castle of 21 by 16 with a keep of 9 by 6 and four towers takes one person around 80 hours, or ten people 8.")
        return SYSTEMS[form] if form != "castle" else castle.SYSTEM, "\n".join(q for q in out if q) + self.ref() + "\nKIND:design", "none", read(form)

    def can_grow(self):
        """The buildings that a room can be added to."""
        roofed = lambda b: any((x, y) in self.roof for x in range(b["x"], b["x"] + b["w"]) for y in range(b["y"], b["y"] + b["d"]))
        return [b for b in self.buildings if b["p"] >= 1 and b["kind"] not in SMALL and b.get("of") is None and roofed(b)]

    @staticmethod
    def how_near(p, b):
        return math.hypot(b["x"] + b["w"] / 2 - p.x, b["y"] + b["d"] / 2 - p.y)

    def ask_for_plan(self, job, box):
        try:
            box["got"] = self.model.ask([job])[0]
        finally:
            box["over"] = True

    def draw_up(self, p, L, kind, words, where, form):
        """They work out what it should be like. The world goes on meanwhile."""
        if not self.model or form is None:
            return None
        why, job, box = f"Working out what the {kind or 'new building'} should be like", self.design_job(p, L, kind, words, where, form), {}
        if not self.host:
            self.ask_for_plan(job, box)
            yield from self.pause(p, .3, "stand", why)
        else:
            self.host.spawn(self.ask_for_plan, job, box)
            for _ in range(80):  # four minutes at the very most, and then it gets the plain layout
                yield from self.pause(p, .1, "stand", why)
                if box.get("over"):
                    break
        got, said = box.get("got"), re.search(r"\b(north|south|east|west)(?:ern)?\b(?= side| end| wall)", (words or "").lower())
        if got and form == "room" and said:  # the side they named before counts
            got["side"] = said[1]
        return got

    # ---- finding room for it --------------------------------------------------------------------------------------
    def put_down(self, kind, plan, t, at, host=None):
        """Mark out a design as close as possible to a place. Returns the building, or None if there is no room."""
        form = plan["form"]
        if form == "bridge":
            return self.span(plan, t, at)
        if form == "line":
            return self.run_line(kind, plan, t, at)
        if form == "room" and host:
            return self.join_on(kind, plan, t, host)
        if form == "castle":
            import castle
            s = castle.castle_blocks(plan)
        else:
            s = blocks({**plan, "rooms": plan.get("rooms", [])})
        spot = self.clear_ground(s["w"], s["d"], 14, 44, None, at)
        return self.mark(kind, plan, s, *spot, t) if spot else None

    def mark(self, kind, plan, s, x, y, t, jobs=None):
        """A new building site with these blocks."""
        b = {"id": len(self.buildings), "kind": kind, "x": x, "y": y, "w": s["w"], "d": s["d"], "p": 0, "todo": [], "seen": False, "pantry": 0.0, "from": round(t, 2),
             "door": (s["door"][0] + x, s["door"][1] + y), "front": (s["front"][0] + x + .5, s["front"][1] + y + .6), "parts": [[a + x, c + y, w, d] for a, c, w, d in s["parts"]], "plan": plan, "text": in_words(kind, plan)}
        self.buildings.append(b)
        if jobs is None:
            self.sweep(x, y, s["w"], s["d"], t)
            row = lambda d: sorted(d.items(), key=lambda q: (q[0][1], q[0][0]))
            jobs = [("floor", a + x, c + y, k) for (a, c), k in row(s["floor"]) if k] + [("wall", a + x, c + y, k) for (a, c), k in row(s["wall"])] + [("item", k, a + x, c + y, w, d) for k, a, c, w, d in s["items"]] + [("roof", a + x, c + y, k) for (a, c), k in row(s["roof"])]
            if plan["walls"] is None:  # stones and bushes go, and it can be used from every side
                b["front"] = (x + s["w"] / 2, y + s["d"] + .6)
        b["todo"], b["jobs"] = jobs, len(jobs)
        if s.get("gate"):
            b["gate"] = [(a + x, c + y) for a, c in s["gate"]]
        return b

    def join_on(self, kind, plan, t, b):
        """A new room against a building that already stands, with a door between the two."""
        plan, inner_b = {**plan, "rooms": []}, {(x, y) for x in range(b["x"], b["x"] + b["w"]) for y in range(b["y"], b["y"] + b["d"]) if (x, y) not in self.wall and self.cost[y][x] and ((x, y) in self.floor or (x, y) in self.roof)}
        old = {(x, y) for x in range(b["x"], b["x"] + b["w"]) for y in range(b["y"], b["y"] + b["d"]) if (x, y) in self.wall}
        over, items = 1 if plan["walls"] else 0, {(i, j) for q in self.items for i in range(q["x"], q["x"] + q["w"]) for j in range(q["y"], q["y"] + q["d"])}
        asked, least = (plan["wide"], plan["deep"]), 5 if plan["walls"] else 3
        smaller = sorted({(w, d) for w in range(min(least, asked[0]), asked[0] + 1) for d in range(min(least, asked[1]), asked[1] + 1)}, key=lambda q: (-q[0] * q[1], abs(q[0] - q[1])))
        for side, (wide, deep) in [(side, size) for side in dict.fromkeys((plan["side"] or "east", "east", "west", "north", "south")) for size in smaller]:  # rather a smaller room where they want it than a big one elsewhere
            dx, dy = SIDES[side]
            plan = {**plan, "wide": wide, "deep": deep}
            s = blocks(plan)
            x = b["x"] + b["w"] - over if dx > 0 else b["x"] + over - s["w"] if dx < 0 else b["x"] + (b["w"] - s["w"]) // 2
            y = b["y"] + b["d"] - over if dy > 0 else b["y"] + over - s["d"] if dy < 0 else b["y"] + (b["d"] - s["d"]) // 2
            for n in sorted(range(-12, 13), key=abs):
                x0, y0 = x + (n if dy else 0), y + (n if dx else 0)
                ring, inner = {(i + x0, j + y0) for i, j in s["wall"]}, {(i + x0, j + y0) for i, j in s["floor"]}
                new = (ring | inner) - old
                if not all(3 < i < 172 and 4 < j < 126 and self.cost[j][i] and self.terrain[j][i] not in (FIELD, *WET) and (i, j) not in self.floor and (i, j) not in items for i, j in new) or inner & old:
                    continue
                if any(q is not b and any(q["x"] - 1 <= i <= q["x"] + q["w"] and q["y"] - 1 <= j <= q["y"] + q["d"] + 1 for i, j in new) for q in self.buildings if q["kind"] not in SMALL) or any((i, j + 1) in new or (i, j) in new for i, j in [b["door"]]):
                    continue
                gap = between(old, inner_b - items, inner - items)
                if not gap or gap == tuple(b["door"]):
                    continue
                row = lambda q: sorted(q, key=lambda r: (r[1], r[0]))
                self.sweep(x0, y0, s["w"], s["d"], t)
                jobs = [("floor", i, j, s["floor"][i - x0, j - y0]) for i, j in row(inner) if s["floor"][i - x0, j - y0]] + [("wall", i, j, s["wall"][i - x0, j - y0].split(":door")[0]) for i, j in row(ring - old)]
                put, full, clear = [], set(), {(gap[0] + i, gap[1] + j) for i, j in SIDES.values()}
                for k, words in plan["inside"]:
                    spot = room_for(k, words, inner, full, clear, plan, x0, y0, put)
                    if spot:
                        put.append((THINGS[k][1], *spot))
                        full |= tiles_of(spot)
                jobs += [("item", *q) for q in put] + [("wall", *gap, self.wall[gap].split(":")[0] + ":door")] + [("roof", i, j, plan["roof"]) for i, j in row(ring | inner) if plan["roof"] and (i, j) not in self.roof]
                n = self.mark(kind, plan, s, x0, y0, t, jobs)
                n["text"] = f"on the {side} side of the {b['kind']}, " + n["text"]
                if plan["side"] and side != plan["side"]:
                    n["changed"] = f"There was no room for it on the {plan['side']} side of the {b['kind']}, so it goes on the {side} side."
                elif (wide, deep) != asked:
                    n["changed"] = f"There was only room for {wide} by {deep} steps on the {side} side of the {b['kind']}, so it is smaller than you had planned."
                n["door"], n["front"], n["of"] = tuple(b["door"]), self.door_of(b), b["id"]
                return n
        return None

    def span(self, plan, t, at):
        """A bridge as somebody drew it up, as close as possible to where they want it."""
        w, slant = plan["wide"] + (2 if plan["rails"] else 0), plan["slant"]
        over = [y for y, row in enumerate(self.terrain) if BRIDGE in row] + [y for b in self.buildings if b["kind"] == "bridge" for y in range(b["y"], b["y"] + b["d"])]
        can = self.reachable()
        for y0 in sorted(range(8, len(self.terrain) - 9 - w), key=lambda y: abs(y - at[1])):
            y1 = y0 + slant
            if not 8 <= y1 < len(self.terrain) - 9 - w or any(min(y0, y1) - 5 < o < max(y0, y1) + w + 5 for o in over):
                continue
            a, b = min(self.bridge_at(y)[0] for y in range(y0, y0 + w)), max(sum(self.bridge_at(y)) for y in range(y1, y1 + w))
            if not 2 < b - a < 26 or b > len(self.terrain[0]) - 4 or (a - 2, y0) not in can or not all(self.cost[y][x] for ys, xs in ((range(y0, y0 + w), (a - 1, a - 2)), (range(y1, y1 + w), (b, b + 1))) for y in ys for x in xs):
                continue
            n, deck, last = b - a, {}, y0
            for i in range(n):
                y = y0 + round(slant * i / max(1, n - 1))
                for q in (y, last):
                    deck.update({(a + i, q + j): True for j in range(w)})
                last = y
            walk, items = set(deck), []
            for q in plan["places"]:
                mid = a + {"start": .2, "end": .8}.get(q["at"], .5) * n
                xs = range(max(a, int(mid - q["wide"] / 2)), min(b, int(mid - q["wide"] / 2) + q["wide"] + (2 if plan["rails"] else 0)))
                new = set()
                for x in xs:
                    ys = [y for i, y in walk if i == x]
                    new |= {(x, min(ys) - 1 - j if q["side"] == "north" else max(ys) + 1 + j) for j in range(q["deep"])} if ys else set()
                deck.update({k: True for k in new})
                q = dict(q, tiles=new)
                items.append(q)
            wet = lambda x, y: self.terrain[y][x] in WET and (x, y) not in deck
            rail = {(x, y) for x, y in deck if plan["rails"] and any(wet(x + i, y + j) for i, j in ((0, -1), (0, 1)))} | {(x, y) for q in items for x, y in q["tiles"] if plan["rails"] and any(wet(x + i, y + j) for i, j in SIDES.values())}
            jobs = [("floor", x, y, "planks") for x, y in sorted(deck)] + [("wall", x, y, "fence") for x, y in sorted(rail)]
            for q in items:
                free = sorted((k for k in q["tiles"] if k not in rail), key=lambda k: (-k[1] if q["side"] == "south" else k[1], k[0]))
                for k in q["things"]:
                    _, name, i, j = THINGS[k]
                    spot = next((k for k in free if all((k[0] + c, k[1]) in free for c in range(i)) and (len(free) > i or k not in walk)), None)
                    if spot:
                        jobs.append(("item", name, *spot, i, j))
                        free = [k for k in free if not spot[0] <= k[0] < spot[0] + i or k[1] != spot[1]]
            x0, top = min(x for x, _ in deck), min(y for _, y in deck)
            s = {"w": max(x for x, _ in deck) - x0 + 1, "d": max(y for _, y in deck) - top + 1, "door": (a - 2 - x0, y0 - 1 - top), "front": (a - 2 - x0, y0 + w // 2 - top), "parts": []}
            return self.mark("bridge", plan, s, x0, top, t, jobs)
        return None

    def run_line(self, kind, plan, t, at):
        """A fence or a wall, one block after the other, that never shuts anything off."""
        x = y = 0
        line, gate = [(0, 0)], None
        for k, n in plan["stretches"]:
            dx, dy = SIDES[k]
            here = []
            for _ in range(n - (len(line) == 1)):
                x, y = x + dx, y + dy
                here.append((x, y))
            line += here
            if len(here) > 2 and (gate is None or len(here) > gate[0]):
                gate = (len(here), here[len(here) // 2])
        line = list(dict.fromkeys(line))[:80]
        ends = line[0], line[-1]
        closed = len(line) > 7 and max(abs(ends[0][0] - ends[1][0]), abs(ends[0][1] - ends[1][1])) <= 1 or len(set(line)) < sum(n for _, n in plan["stretches"])
        gate = gate[1] if gate and (plan["gate"] or closed) else None
        of, can = plan["of"] or {"wall": "stone"}.get(kind, "fence"), self.reachable()
        cx, cy = (min(q[0] for q in line) + max(q[0] for q in line)) / 2, (min(q[1] for q in line) + max(q[1] for q in line)) / 2
        keep = [(int(q[0]), int(q[1])) for b in self.buildings for q in [self.door_of(b)]] + [(int(self.fire[0]), int(self.fire[1]) + 2)]
        items, fields = {(i, j) for q in self.items for i in range(q["x"], q["x"] + q["w"]) for j in range(q["y"], q["y"] + q["d"])}, {(f["x"], f["y"]) for f in self.fields}
        for _, i, j in sorted((math.hypot(i, j), i, j) for i in range(-16, 17) for j in range(-16, 17)):
            x0, y0 = round(at[0] - cx) + i, round(at[1] - cy) + j
            tiles = [(x + x0, y + y0) for x, y in line]
            if not all(q in can and q not in fields and q not in items and q not in self.floor and q not in keep and not any(b["x"] - 1 <= q[0] <= b["x"] + b["w"] and b["y"] - 1 <= q[1] <= b["y"] + b["d"] + 1 for b in self.buildings if b["kind"] not in SMALL) for q in tiles):
                continue
            wall, way = set(tiles) - ({(gate[0] + x0, gate[1] + y0)} if gate else set()), set()
            todo = [keep[-1]]
            while todo:  # everybody still has to get everywhere
                q = todo.pop()
                if q in can and q not in wall and q not in way:
                    way.add(q)
                    todo += [(q[0] + a, q[1] + b) for a, b in SIDES.values()]
            if len(way) < len(can) - len(wall) - 6:
                continue
            left, top = min(q[0] for q in tiles), min(q[1] for q in tiles)
            by = min((q for x, y in tiles for i, j in SIDES.values() for q in [(x + i, y + j)] if q in way), key=lambda q: abs(q[0] - tiles[0][0]) + abs(q[1] - tiles[0][1]))
            s = {"w": max(q[0] for q in tiles) - left + 1, "d": max(q[1] for q in tiles) - top + 1, "door": (tiles[0][0] - left, tiles[0][1] - top), "front": (by[0] - left, by[1] - top), "parts": []}
            return self.mark(kind, plan, s, left, top, t, [("wall", *q, of + (":door" if gate and q == (gate[0] + x0, gate[1] + y0) else "")) for q in tiles])
        return None

    def lay_field(self, p, plan, t, at):
        """New ground for crops. It is cleared, sown and harvested like any other field."""
        w, d = plan["wide"], plan["deep"]
        spot = self.clear_ground(w, d, 14, 44, None, at)
        if not spot:
            return "There is no open ground for a field there."
        self.sweep(*spot, w, d, t)
        of = self.next_field()
        for y in range(spot[1], spot[1] + d):
            for x in range(spot[0], spot[0] + w):
                self.fields.append({"x": x, "y": y, "crop": plan["crop"], "stage": 5, "grow": 0.0, "from": round(t, 2), "of": of})
                self.change(t, "f", len(self.fields) - 1, 5)
        p.laid = f"field {of}, " + in_words("field", plan)
        self.log.append({"k": "design", "t": round(t, 3), "who": p.id, "kind": "field", "why": plan["thought"], "text": in_words("field", plan)})
        self.event(t, f"{p.name} marks out a new field, field {of}: {in_words('field', plan)}.", 2, (spot[0] + w / 2, spot[1] + d / 2), (p.id,))
        return ""

    def redraw(self, p, b, plan):
        """Something nobody has begun to build yet gets the shape its first builder has in mind, if there is room for it."""
        if plan:
            was = {k: b[k] for k in ("x", "y", "w", "d")}
            b.update(x=-99, y=-99, w=0, d=0)
            new = self.put_down(b["kind"], plan, p.t, (was["x"] + was["w"] / 2, was["y"] + was["d"] / 2))
            if new:
                self.buildings.pop()
                b.update({k: v for k, v in new.items() if k not in ("id", "from", "pantry")})
            else:
                b.update(was)
        self.site_begun(p, b)

    def settled(self, p, b):
        """Whoever has no home of their own moves into the one they designed."""
        q = self.by_id(b["by"]) if self.drive and b.get("by") else None
        if q and q.alive and b["kind"] in self.HOMES and self.buildings[q.home]["kind"] not in self.HOMES:
            kin = lambda q: [k for k in self.alive() if k is q or k.id == q.partner or k.child and (q.id in k.parents or q.partner in k.parents)]
            group = kin(q)
            for i in b.get("hands", ()):  # and whoever helped and has nowhere to live either, as long as there is room
                k = self.by_id(i)
                more = [m for m in kin(k) if m not in group]
                if k.alive and self.buildings[k.home]["kind"] not in self.HOMES and len(group) + len(more) <= max(4, len(self.sleepers(b))):
                    group += more
            self.move(group, b["id"], p.t)
            self.event(p.t, f"{self.names([k for k in group if not k.child])} move{'s' if len([k for k in group if not k.child]) == 1 else ''} into the {b['kind']}.", 2, self.door_of(b), [k.id for k in group])

    # ---- working on it -----------------------------------------------------------------------------------------------
    STAGE = {"roof": r"\broof|thatch|shingle", "wall": r"\bwalls?\b|\bdoor|window|\brail|gate", "floor": r"\bfloor|plank|deck", "item": r"inside|furni|bench|table|hearth|shelf|shelves|\bbeds?\b"}

    def part_of(self, words):
        """Which blocks somebody wants to work on: what kind, and on which side."""
        kind = next((k for k, q in self.STAGE.items() if re.search(q, words)), None)
        return (kind, heading(words)) if kind else None

    def pick_piece(self, p, b):
        """The next block: the one they chose by number, or the closest one of the part they named, or of whatever comes first."""
        mine = self.next_picked(p, b)
        if mine is not False:
            return mine
        todo, (kind, a) = b["todo"], getattr(p, "part", None) or (None, None)
        if b["kind"] == "bridge" or b["kind"] in SMALL:
            return 0
        if kind == "roof" and any(j[0] == "wall" for j in todo) or not any(j[0] == kind for j in todo):
            kind, a = todo[0][0], None
        spot = lambda j: j[1:3] if j[0] != "item" else j[2:4]
        mine = [i for i, j in enumerate(todo) if j[0] == kind]
        plain = a is not None and kind == "wall" and next((k for k, (x, y) in SIDES.items() if x * math.cos(a) + y * math.sin(a) > .99), None)
        if plain and any(self.side_of(b, todo[i]) == plain for i in mine):  # one certain wall, from end to end
            mine = [i for i in mine if self.side_of(b, todo[i]) == plain]
        elif a is not None:  # that side of the building
            mx, my = b["x"] + b["w"] / 2, b["y"] + b["d"] / 2
            toward = [i for i in mine if (spot(todo[i])[0] + .5 - mx) / b["w"] * math.cos(a) + (spot(todo[i])[1] + .5 - my) / b["d"] * math.sin(a) > .24]
            mine = toward or mine
        return min(mine, key=lambda i: (math.hypot(spot(todo[i])[0] + .5 - p.x, spot(todo[i])[1] + .5 - p.y), i))

    def how_far(self, b):
        """What still has to be done, for whoever thinks of working on it."""
        return self.finished_parts(b) + "still missing: " + self.missing(b) + f", about {self.hours_left(b)} hours of work for one person" if b["todo"] else self.last_ones(b)

    def finished_parts(self, b):
        """The floor and the walls that are all in place, so that nobody keeps calling people to them."""
        if b["kind"] == "bridge" or b["kind"] in SMALL:
            return ""
        name = lambda j: f"{self.side_of(b, j)} wall" if j[0] == "wall" else j[0]
        left = {name(j) for j in (*map(tuple, b["todo"]), *self.being_laid(b))}
        done = [k for k in dict.fromkeys(name(j) for j in self.block_numbers(b) if j[0] != "item") if k not in left]
        return f"finished: {', '.join(done)}; " if done else ""

    def last_ones(self, b):
        """Every block is taken: who is putting the last ones in place."""
        laid, no = self.being_laid(b), self.block_numbers(b)
        return "and " + " and ".join(f"{q.name} is putting block {no[j]} in place" for j, q in laid.items()) + ". Nothing else is left to do" if laid else "nearly done"

    @staticmethod
    def hours_left(b):
        """Roughly, with the walks for timber."""
        return max(1, round(1.35 * sum({"wall": .2 if j[0] == "wall" and j[3].startswith("fence") else .4, "floor": .17, "roof": .13, "item": .85}[j[0]] for j in b["todo"])))
