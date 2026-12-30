"""Castles: whoever is in charge says how big it is, where the gate goes, which corners get towers and what stands inside. This turns it into single blocks."""
from design import HEAD, SIDES, TAIL, blocks, many, part, pick, room_for, sides, stuff, tiles_of, whole
from structures import THINGS

CORNERS = ("north-west", "north-east", "south-west", "south-east")
SYSTEM = HEAD + f"""- A castle is a high wall around a yard, with one gate, a keep inside, and towers on its corners. The walls get arrow slits by themselves. The yard is open to the sky.
- The outer wall can be 15 to 30 steps wide and 13 to 24 deep. The keep is a building of its own in the yard, 5 to 12 wide and 5 to 9 deep, and has to leave room around it.
- Things you can put in the keep and in the yard: {', '.join(THINGS)}. A place is the middle, a side such as north, or a corner such as south-east.""" + TAIL + '"name": what you call the castle, 1 to 3 words, "wide": steps from west to east, "deep": steps from north to south, "walls": "stone" or "timber", "gate": "north", "south", "east" or "west", "towers": [any of "north-west", "north-east", "south-west", "south-east"], "keep": {"wide": steps, "deep": steps, "walls": "stone" or "timber", "floor": "planks", "flagstone" or "straw earth", "roof": "thatch" or "shingle", "inside": [up to 8 things, each as "thing, place"]}, "yard": [up to 6 things, each as "thing, place"]}'


def read(d):
    keep = d.get("keep") if isinstance(d.get("keep"), dict) else {}
    w, h, gate = whole(d.get("wide"), 15, 30, 21), whole(d.get("deep"), 13, 24, 16), pick(d.get("gate"), SIDES, "south")
    k = part({"wide": 9, "deep": 6, "inside": ["hearth, north", "long table, middle", "chest, north-east"], "floor": "flagstone", "roof": "shingle", **keep, "shape": "box", "windows": ["east", "west"], "doors": [gate], "walls": keep.get("walls") or "stone"})
    k.update(wide=max(5, min(k["wide"], 12, w - 8)), deep=max(5, min(k["deep"], 9, h - 7)), walls=k["walls"] if k["walls"] in ("stone", "timber") else "stone", roof=k["roof"] or "shingle", rooms=[], form="house")
    return {"wide": w, "deep": h, "walls": pick(d.get("walls"), ("stone", "timber"), "stone"), "gate": gate, "keep": k, "towers": [c for c in CORNERS if any(c in str(q).lower() for q in many(d.get("towers")))] if "towers" in d else list(CORNERS),
            "yard": stuff(d["yard"], 6) if "yard" in d else stuff(["campfire, middle", "barrel, east", "grain sacks, west"]), "inside": [], "rooms": [], "shape": "box", "roof": None}


def castle_blocks(plan):
    """As blocks() in design.py, and the tiles of the gate. Everything sits one step in, because the towers stick out."""
    w, d, side, (dx, dy) = plan["wide"], plan["deep"], plan["gate"], SIDES[plan["gate"]]
    ring = {(x + 1, y + 1) for x in range(w) for y in range(d) if x in (0, w - 1) or y in (0, d - 1)}
    yard = {(x + 1, y + 1) for x in range(1, w - 1) for y in range(1, d - 1)}
    gate = [(w // 2, d if dy > 0 else 1), (w // 2 + 1, d if dy > 0 else 1)] if dy else [(w if dx > 0 else 1, d // 2), (w if dx > 0 else 1, d // 2 + 1)]
    wall = {q: plan["walls"] for q in ring}
    corner = {"north-west": (0, 0), "north-east": (w - 1, 0), "south-west": (0, d - 1), "south-east": (w - 1, d - 1)}
    towers = {(x + i, y + j) for c in plan["towers"] for x, y in [corner[c]] for i in range(3) for j in range(3)}
    for q in towers:
        wall[q] = plan["walls"]
    for x, y in sorted(ring - towers):
        along = x if y in (1, d) else y
        if along % 3 == 0 and all(abs(x - a) + abs(y - b) > 1 for a, b in gate) and (x, y) not in {(1, 1), (w, 1), (1, d), (w, d)}:
            wall[(x, y)] += ":window"
    for q in gate:
        wall[q] = "timber:door"
    k = blocks(plan["keep"])
    x0 = 1 + (w - k["w"]) // 2 - dx * max(0, (w - k["w"]) // 2 - 3)
    y0 = 1 + (d - k["d"]) // 2 - dy * max(0, (d - k["d"]) // 2 - 3)
    move = lambda q: (q[0] + x0, q[1] + y0)
    keep = {(x, y) for x in range(x0, x0 + k["w"]) for y in range(y0, y0 + k["d"])}
    wall.update({move(q): v for q, v in k["wall"].items()})
    free = yard - keep - towers
    clear = {(x - dx * n, y - dy * n) for x, y in gate for n in (1, 2)} | {move(k["front"])}
    items, full = [(n, x + x0, y + y0, i, j) for n, x, y, i, j in k["items"]], set()
    for n, words in plan["yard"]:
        spot = room_for(n, words, free, full, clear, plan, 1, 1, [])
        if spot:
            items.append((THINGS[n][1], *spot))
            full |= tiles_of(spot)
    return {"w": w + 2, "d": d + 2, "wall": wall, "floor": {move(q): v for q, v in k["floor"].items()}, "roof": {move(q): v for q, v in k["roof"].items()}, "items": items, "gate": gate,
            "door": gate[0], "front": (gate[0][0] + 2 * dx, gate[0][1] + 2 * dy), "parts": [[x0, y0, k["w"], k["d"]]]}


def in_words(plan):
    k = plan["keep"]
    return f"{plan['wide']} by {plan['deep']} steps, {plan['walls']} walls with a gate to the {plan['gate']}, {len(plan['towers']) or 'no'} tower{'s' if len(plan['towers']) != 1 else ''}, and a {k['walls']} keep of {k['wide']} by {k['deep']}"
