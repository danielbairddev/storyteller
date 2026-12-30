"""Floors: a map that ends at a gate in the north, and behind it a hall with a boss. So far only the hall."""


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
