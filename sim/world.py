"""Builds the land: terrain, river, forests, ruins and the starting village site."""
import numpy as np

W, H = 176, 132  # one tile is roughly one metre
DEEP, SHALLOW, SAND, GRASS, FOREST, MARSH, ROCK, EARTH, ROAD, FIELD, BRIDGE = range(11)


def noise(rng, w, h, scale):
    gw, gh = int(w / scale) + 3, int(h / scale) + 3
    g = rng.random((gh, gw))
    ys, xs = np.mgrid[0:h, 0:w] / scale
    x0, y0 = xs.astype(int), ys.astype(int)
    fx, fy = xs - x0, ys - y0
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    top = g[y0, x0] * (1 - fx) + g[y0, x0 + 1] * fx
    bot = g[y0 + 1, x0] * (1 - fx) + g[y0 + 1, x0 + 1] * fx
    return top * (1 - fy) + bot * fy


def fractal(rng, w, h, scale):
    return sum(noise(rng, w, h, scale / 2 ** i) / 2 ** i for i in range(3)) / 1.75


def make_floor(seed):
    """The land of a floor: a meadow in the south where everybody arrives, woods and an old broken road, and stony ground in the north where the hall of the boss stands."""
    return make_world(seed, True)


def make_world(seed, floor=False):
    rng = np.random.default_rng(seed)
    height, wet = fractal(rng, W, H, 36), fractal(rng, W, H, 26)
    ys, xs = np.mgrid[0:H, 0:W]
    height = height + 0.38 * np.clip((44 - ys) / 44, 0, 1) - 0.10 * np.clip((ys - 96) / 36, 0, 1)

    village = (78, 106) if floor else (78, 68)
    if floor:
        wet = wet + .07 * np.clip((96 - ys) / 40, 0, 1)
    dist = np.hypot(xs - village[0], (ys - village[1]) * 1.15)

    t = np.full((H, W), GRASS)
    t[wet > 0.53] = FOREST
    t[height > 0.80] = ROCK
    t[(wet > 0.70) & (height < 0.42)] = MARSH
    t[dist < (20 if floor else 27)] = GRASS
    if floor:  # room for the hall, and hills all around that nobody gets over
        t[2:34, 60:97] = GRASS
        t[np.minimum(np.minimum(xs, W - 1 - xs), np.minimum(ys, H - 1 - ys)) < 2 + 3 * wet] = ROCK

    # A river runs from the northern hills into a southern lake.
    course, x = [], 112.0
    drift = noise(rng, H, 2, 16)[0]
    for y in range(H):
        x += (drift[y] - 0.5) * 1.7
        x = float(np.clip(x, 104, 120))
        course.append(x)
        width = 2.4 + y / H * 1.8
        d = np.abs(xs[y] - x)
        t[y, d < width + 1.1] = SAND
        t[y, d < width] = SHALLOW
        t[y, d < width - 1.3] = DEEP
    lake = np.hypot((xs - course[-1]) / 1.7, ys - 126) + (wet - 0.5) * 8
    t[lake < 18] = SAND
    t[lake < 16.4] = SHALLOW
    t[lake < 13] = DEEP

    # The old imperial road crosses the river and climbs to the ruins, with gaps.
    ruins = (38, 48) if floor else (134, 40)
    by = village[1] - 2
    pts = [(village[0] + 6, by), (int(course[by]) + 8, by), (128, 54), ruins]
    if floor:  # it runs from the landing to the hall, and little of it is left
        pts = [(78, 98), (71, 80), (82, 58), (78, 33)]
    for (ax, ay), (bx, bye) in zip(pts, pts[1:]):
        n = max(abs(bx - ax), abs(bye - ay)) * 2
        for i in range(n + 1):
            px, py = round(ax + (bx - ax) * i / n), round(ay + (bye - ay) * i / n)
            gap = rng.random() < .55 if floor else px > course[py] + 9 and rng.random() < 0.25
            for qy in (py, py + 1):
                if t[qy, px] in (DEEP, SHALLOW):
                    t[qy, px] = BRIDGE
                elif t[qy, px] != BRIDGE and not gap:
                    t[qy, px] = ROAD
    for y in range(H):
        for x in range(W):
            d = np.hypot(x - village[0], (y - village[1]) * 1.2)
            if not floor and d < 8 + wet[y, x] * 6 and t[y, x] in (GRASS, FOREST):
                t[y, x] = EARTH

    # Three field plots south and west of the houses.
    plots = [] if floor else [("wheat", 58, 91, 12, 7), ("cabbages", 75, 92, 8, 6), ("roots", 46, 72, 8, 6)]
    fields = []
    for crop, fx, fy, fw, fh in plots:
        for y in range(fy, fy + fh):
            for x in range(fx, fx + fw):
                t[y, x] = FIELD
                fields.append({"x": x, "y": y, "crop": crop})

    objs, used = [], {(f["x"], f["y"]) for f in fields}

    def put(kind, x, y):
        used.add((x, y))
        objs.append({"k": kind, "x": round(x + rng.uniform(-.25, .25) + .5, 2),
                     "y": round(y + rng.uniform(-.2, .2) + .8, 2)})

    ruin_kinds = ["broken tower", "fallen arch", "cracked statue", "overgrown temple", "sunken stairway",
                  "buried door", "standing stones", "shattered dome", "stone tablet", "glowing relic",
                  "sealed vault", "dry fountain", "ruined wall", "mosaic floor"]
    ruin_sites = []
    for i, k in enumerate(ruin_kinds):
        a, r = i * 2.4, 3 + 3.6 * np.sqrt(i)
        x, y = int(ruins[0] + np.cos(a) * r * 1.3), int(ruins[1] + np.sin(a) * r)
        t[y, x] = GRASS if t[y, x] in (DEEP, SHALLOW) else t[y, x]
        put(k, x, y)
        ruin_sites.append((x, y, k))
    for k, x, y in [("fallen arch", 70, 77), ("standing stones", 96, 62), ("ruined wall", 87, 44)] if floor else [("fallen arch", 96, 50), ("standing stones", 40, 44), ("ruined wall", 96, 88)]:
        put(k, x, y)

    # Trees and stones keep a true-to-life distance from each other.
    BIG = {"oak", "pine", "birch", "dead tree", "rocky outcrop"}
    room = np.zeros((H, W), bool)
    for x, y in used:
        room[max(0, y - 1):y + 2, max(0, x - 1):x + 2] = True
    cells = [(x, y) for y in range(1, H - 1) for x in range(1, W - 1)]
    rng.shuffle(cells)
    for x, y in cells:
        if room[y, x] or np.hypot(x - ruins[0], y - ruins[1]) < 13:
            continue
        r, k, kind = rng.random(), t[y, x], None
        near = np.hypot(x - village[0], (y - village[1]) * 1.1) < 24
        if k == FOREST:
            tree = "pine" if height[y, x] > .6 else "birch" if wet[y, x] > .66 else "oak"
            kind = tree if r < .5 else "berry bush" if r < .56 else "mushrooms" if r < .6 else \
                "dead tree" if r < .61 else "leafy bush" if r < .66 else "fallen log" if r < .665 else None
        elif k == GRASS and not near:
            kind = "oak" if r < .006 else "leafy bush" if r < .014 else "berry bush" if r < .02 else "boulder" if r < .023 else None
        elif k == ROCK:
            kind = "rocky outcrop" if r < .03 else "boulder" if r < .08 else "pine" if r < .16 else "iron ore" if r < .166 \
                else "copper ore" if r < .172 else "glowing crystal" if r < .175 else None
        elif k == MARSH and r < .25 or k == SAND and r < .1:
            kind = "reeds"
        if kind:
            put(kind, x, y)
            g = 1 if kind in BIG else 0
            if g:
                room[max(0, y - 1):y + 2, max(0, x - 2):x + 3] = True
            room[y, x] = True
    objs.sort(key=lambda o: o["y"])
    return {"w": W, "h": H, "terrain": t, "objects": objs, "fields": fields, "plots": plots,
            "village": village, "ruins": ruins, "ruin_sites": ruin_sites, "river": course}
