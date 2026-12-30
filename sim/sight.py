"""What people can see, and the map each of them carries in their head."""
import math
import numpy as np
from world import W, H, FOREST, FIELD, EARTH

# Lines of sight in every direction, one step a tile, out to the farthest anyone can see.
FAR = 70
TURN = np.arange(512) * math.tau / 512
DX, DY = np.cos(TURN)[:, None] * np.arange(1, FAR + 1), np.sin(TURN)[:, None] * np.arange(1, FAR + 1)
TALL = {"broken tower": 32, "shattered dome": 26, "overgrown temple": 26, "standing stones": 22, "cracked statue": 20, "fallen arch": 20}  # how far off each can be made out; the rest only from close by


def disc(cx, cy, r):
    bits = 0
    for y in range(max(0, int(cy - r)), min(H, int(cy + r) + 1)):
        half = int(math.sqrt(max(0, r * r - (y - cy) ** 2)))
        a, b = max(0, int(cx) - half), min(W - 1, int(cx) + half)
        bits |= ((1 << (b - a + 1)) - 1) << (y * W + a)
    return bits


class Sight:
    def setup_sight(self):
        self.views, self.murk = {}, None
        self.ruin_xy = {k: (x, y) for x, y, k in self.world["ruin_sites"]}
        self.obj_at, self.altered = {}, 0
        for i, o in enumerate(self.objects):
            self.obj_at.setdefault(int(o["y"]) * W + int(o["x"]), []).append(i)
        self.herd = next((a["home"] for a in self.animals if a["k"] == "deer"), None)
        near = {"hunter": 58, "forager": 46, "trader": 44, "elder": 40}
        for p in self.people:
            r = 18 if p.age < 13 else near.get(p.role, 34)
            p.seen = disc(*self.fire, r)
            p.places, p.notes, p.stores = {}, {}, None
            p.deer = (*self.herd, -1) if p.role == "hunter" and self.herd else None

    def range_at(self, t):
        """How far the eye reaches over open ground."""
        h, sky, dusk = t % 24, self.weather["sky"], 17.5 if self.season == 3 else 19.6
        if self.nightless is not None:
            h = 12
        if h < 5 or h > dusk + 1:
            return 7
        r = {"clear": FAR, "cloudy": FAR, "rain": 40, "snow": 24, "storm": 18, "blizzard": 9}[sky]
        return min(r, 24) if h < 5.8 or h > dusk else r

    def opaque(self, x, y):
        w = self.wall.get((x, y))
        return w is not None and w[:5] != "fence" and ":" not in w  # doors and windows let you see through

    def view(self, x, y, r):
        """Every tile visible from here. Open ground can be seen a long way; walls stop the eye and woods soon close it off."""
        key = (x, y, r)
        if key in self.views:
            return self.views[key]
        if self.murk is None:
            self.murk = np.where(np.array(self.terrain) == FOREST, 7.0, 1.0)
            for (i, j) in self.wall:
                if self.opaque(i, j):
                    self.murk[j, i] = 999
        i, j = (x + .5 + DX[:, :r]).astype(np.int32), (y + .5 + DY[:, :r]).astype(np.int32)
        inside = (i >= 0) & (j >= 0) & (i < W) & (j < H) & (x + .5 + DX[:, :r] >= 0) & (y + .5 + DY[:, :r] >= 0)
        spot = np.where(inside, j * W + i, 0)
        cost = np.where(inside, self.murk.ravel()[spot], 999)
        seen = (np.cumsum(cost, axis=1) - cost < r) & inside
        grid = np.zeros(W * H, np.uint8)
        grid[spot[seen]] = 1
        grid[y * W + x] = 1
        bits = int.from_bytes(np.packbits(grid, bitorder="little").tobytes(), "little")
        if len(self.views) > 9000:
            self.views.clear()
        self.views[key] = bits
        return bits

    def clear(self, ax, ay, bx, by):
        n = max(1, int(math.hypot(bx - ax, by - ay) * 2))
        a, b = (int(ax), int(ay)), (int(bx), int(by))
        for i in range(1, n):
            q = (int(ax + (bx - ax) * i / n), int(ay + (by - ay) * i / n))
            if q != a and q != b and self.opaque(*q):
                return False
        return True

    def at(self, p, t):
        """Where someone really is at a moment, and what they're doing."""
        for l in reversed(self.legs.get(p.id) or []):  # the dead have none once the day is over, but others may still look for them
            if l[0] <= t:
                q = l[3]
                if l[2] != "walk" or len(q) < 4:
                    return q[0], q[1], l[2]
                f = min(1, (t - l[0]) / max(1e-6, l[1] - l[0]))
                seg = [math.hypot(q[i + 2] - q[i], q[i + 3] - q[i + 1]) for i in range(0, len(q) - 2, 2)]
                d = f * sum(seg)
                for n, s in enumerate(seg):
                    if d <= s or n == len(seg) - 1:
                        k = min(1, d / s) if s else 0
                        return q[2 * n] + (q[2 * n + 2] - q[2 * n]) * k, q[2 * n + 1] + (q[2 * n + 3] - q[2 * n + 1]) * k, "walk"
                    d -= s
        return p.x, p.y, "sleep"

    def near(self, x, y, t, r, skip=()):
        """People awake within r tiles, with nothing solid in between."""
        out = []
        for q in self.bodies():
            if q.id in skip or q.infant:
                continue
            qx, qy, act = self.at(q, t)
            if act != "sleep" and abs(qx - x) <= r and abs(qy - y) <= r and math.hypot(qx - x, qy - y) <= r and self.clear(x, y, qx, qy):
                out.append((q, qx, qy, act))
        return out

    def look_along(self, p, pts, t0, t1):
        total = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])) or 1
        gone, due = 0, 0
        for a, b in zip(pts, pts[1:]):
            d = math.hypot(b[0] - a[0], b[1] - a[1])
            while due <= gone + d:
                k = (due - gone) / d if d else 0
                self.look(p, a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, t0 + (t1 - t0) * due / total)
                due += 3
            gone += d
        self.look(p, *pts[-1], t1)

    def look(self, p, x, y, t):
        if p.wild:
            return
        bits = self.view(int(x), int(y), self.range_at(t))
        p.seen |= bits
        old = bits & self.altered
        while old:  # trees felled and bushes picked, noticed only on sight
            low = old & -old
            n = low.bit_length() - 1
            for i in self.obj_at.get(n, ()) if abs(n % W - x) < 26 and abs(n // W - y) < 26 else ():
                if i in self.changed:
                    p.notes[i] = self.changed[i]
            old ^= low
        for k, (rx, ry) in self.ruin_xy.items():
            if math.hypot(rx - x, ry - y) < TALL.get(k, 9) and p.places.get(k, {"by": 1})["by"] and bits >> (ry * W + rx) & 1:
                heard = p.places.get(k)
                p.places[k] = {"x": rx, "y": ry, "by": None, "day": self.day, **({"gist": heard["gist"]} if heard and heard.get("gist") else {})}
                self.log.append({"k": "place", "t": round(t, 2), "who": p.id, "name": k, "x": rx, "y": ry, "by": None})
                if k not in self.known_ruins:
                    self.known_ruins.add(k)
                    self.event(t, f"{p.name} finds {self.a(k)} in the old ruins.", 4 if k in ("glowing relic", "sealed vault", "stone tablet") else 2, (rx, ry), (p.id,))
                else:
                    self.remember(p, t, f"{p.name} sees {self.a(k)} in the old ruins" + (", just as they were told." if heard else "."), 2, key="see " + k)
        if self.herd and math.hypot(self.herd[0] - x, self.herd[1] - y) < 45:
            seen = [a for a in self.animals if a["alive"] and a["k"] == "deer" and bits >> (int(self.where(a["id"], t)[1]) * W + int(self.where(a["id"], t)[0])) & 1]
            if seen:
                p.deer = (*self.where(seen[0]["id"], t), self.day)
            elif p.deer and bits >> (int(p.deer[1]) * W + int(p.deer[0])) & 1 and p.deer[2] < self.day - 1:
                p.deer = None

    def edge_of_map(self, p, end):
        """A reachable tile on the edge of what someone knows, near enough to be home by dark."""
        from village import SPEED
        reach = (end - p.t) / (1.3 if self.drive else 2.3) * SPEED
        for _ in range(260):
            a, d = self.r.uniform(0, math.tau), self.r.uniform(14, max(16, min(85, reach)))
            x, y = int(p.x + math.cos(a) * d), int(p.y + math.sin(a) * d)
            if not (6 < x < W - 6 and 6 < y < H - 6) or not self.cost[y][x] or not p.seen >> (y * W + x) & 1:
                continue
            ox, oy = int(x + math.cos(a) * 6), int(y + math.sin(a) * 6)
            if 0 <= ox < W and 0 <= oy < H and not p.seen >> (oy * W + ox) & 1 and (self.reach is None or (x, y) in self.reach):
                return x + .5, y + .6

    def tell_place(self, a, b, k):
        """b hears from a where something is. Directions are never perfect."""
        if k in a.places and k not in b.places:
            q = a.places[k]
            b.places[k] = {"x": q["x"] + self.r.uniform(-5, 5), "y": q["y"] + self.r.uniform(-5, 5), "by": a.id, "day": self.day, **({"gist": q["gist"]} if q.get("gist") else {})}
            self.log.append({"k": "place", "t": round(a.t, 2), "who": b.id, "name": k, "x": round(b.places[k]["x"], 1), "y": round(b.places[k]["y"], 1), "by": a.id})
            return True
        if k in a.places and a.places[k].get("gist") and not b.places[k].get("gist"):  # they knew of the place, and now hear what is there
            b.places[k]["gist"] = a.places[k]["gist"]
