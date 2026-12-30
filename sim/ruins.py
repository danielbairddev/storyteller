"""The old ruins across the river: what there is to find at each, and how a question about them gets an answer.
Whoever searches a ruin finds out all there is to it. It then stands on their card as something they know, and goes along when they tell others about the place."""
import math
import re

# say = what they find out, gist = the same in a few words, for their list of places
FINDS = {
    "broken tower": ("It was a watchtower. The stairs inside end in the open air, and from the last step you can see the river and the village. There is nothing else in it.", "an empty watchtower"),
    "fallen arch": ("It was a gate over the old road. The stones came down long ago, and nobody has moved them since.", "the old road's gate"),
    "cracked statue": ("It shows a woman holding out an empty bowl. There is no name on it.", "a woman with an empty bowl, no name"),
    "overgrown temple": ("There are stone benches in rows and a bare altar, all under ivy. Birds nest in it. Whoever came here took everything with them.", "benches and a bare altar, nothing left"),
    "sunken stairway": ("The stairs go down eleven steps and end in still water. The room below is flooded to the ceiling.", "leads to a flooded room"),
    "buried door": ("You clear the earth away. Behind the door is solid rubble, because the room has fallen in.", "only rubble behind it"),
    "standing stones": ("They stand in a ring, and the gap between the two tallest points at the glowing relic.", "a ring that points at the glowing relic"),
    "shattered dome": ("It was one big round hall. The floor is covered in broken blue glass from the roof.", "a round hall full of blue glass"),
    "stone tablet": ("Most of the signs are worn away. The pictures are still clear: people carry a shining stone here and set it down in the middle of a ring.", "pictures of people bringing a shining stone here"),
    "glowing relic": ("It is a shining stone as tall as you, and it hums. This is where the humming across the river comes from. You feel it when you put your hand on the stone, which is cool. It does you no harm, and the grass grows right up to it. "
                      "Small chips have fallen off, and they shine too.", "a shining stone that hums, which is the humming people hear. It is harmless"),
    "sealed vault": ("The lid has slid to one side. Somebody emptied it long ago, and there is only dust in it.", "already emptied"),
    "dry fountain": ("The pipe that fed it is broken, so no water comes. Leaves lie in the basin.", "no water, the pipe is broken"),
    "ruined wall": ("It once went all the way round the place. The stone is good and square.", "good square stone"),
    "mosaic floor": ("Under the moss is a picture of the river with a bridge and many houses, on the spot where your village is now.", "a picture of an old town where the village is now"),
}
HUM = "glowing relic"
SEARCH = 'search: look closely at the ruin you name as the target, to find out all there is to know about it. It takes about half an hour'


class Ruins:
    def knows_hum(self, p):
        return bool(p.places.get(HUM, {}).get("gist"))

    def ruins_here(self, p, far=16):
        """The ruins close by that they have seen for themselves, nearest first, as (steps, which)."""
        return sorted((math.hypot(x - p.x, y - p.y), k) for k, (x, y) in self.ruin_xy.items() if math.hypot(x - p.x, y - p.y) < far and k in p.places and not p.places[k]["by"])

    def in_ruins(self, x, y):
        return any(math.hypot(x - i, y - j) < 7 for i, j in self.ruin_xy.values())

    def to_ruins(self, p, hum=False):
        """Where "the ruins" are: the nearest one they haven't searched, or else the place where the old road ends. The humming can be followed by ear."""
        if hum and HUM in self.ruin_xy and (math.dist(self.ruin_xy[HUM], (p.x, p.y)) < 20 or HUM in p.places and not p.places[HUM]["by"]) and (spot := self.by_ruin(p, *self.ruin_xy[HUM])):
            return spot
        left = sorted((bool(q["by"]), math.hypot(q["x"] - p.x, q["y"] - p.y), q["x"], q["y"]) for k, q in p.places.items() if k in self.ruin_xy and not q.get("searched"))
        for x, y in [(x, y) for *_, x, y in left[:3]] + [tuple(self.world["ruins"])]:
            if spot := self.by_ruin(p, x, y):
                return spot
        return None

    def by_ruin(self, p, x, y):
        near = sorted((math.hypot(i - x, j - y), i, j) for i in range(int(x) - 5, int(x) + 6) for j in range(int(y) - 5, int(y) + 6) if 0 < i < len(self.cost[0]) and 0 < j < len(self.cost) and self.cost[j][i])
        return next(((i + .5, j + .6) for _, i, j in near[:12] if self.route((int(p.x), int(p.y)), (i, j)) is not None), None)

    def ruin_news(self, p, t, do):
        out, here = [], self.ruins_here(p)
        if HUM in self.ruin_xy:
            from lay import way
            x, y = self.ruin_xy[HUM]
            if (d := math.hypot(x - p.x, y - p.y)) < 20:
                out.append(f"You hear a low, steady humming. It comes from {'the glowing relic, ' if HUM in p.places else ''}{max(1, round(d))} steps {way(x - p.x, y - p.y)}.")
        if here:
            new, old = ([(d, k) for d, k in here if bool(p.places[k].get("searched")) == w] for w in (False, True))
            if new:
                out.append("Ruins here that you haven't searched: " + ", ".join(f"{k} ({max(1, round(d))} steps)" for d, k in new) + ".")
            if old:
                out.append("Ruins here that you have searched, with nothing more to find: " + ", ".join(k for _, k in old) + ".")
        if "search" in do and here:
            out.append("You can also choose:\n- " + SEARCH)
        return out

    def known_places(self, p):
        """For their card: the places, and what they know about each."""
        if not p.places:
            return ""
        def words(k, q):
            bits = [w for w in ("only heard of" if q["by"] else "", q.get("gist", "")) if w]
            return k + (f" ({': '.join(bits)})" if bits else "")
        return "Places you know across the river: " + "; ".join(words(k, q) for k, q in p.places.items()) + "."

    def wish(self, p, secret):
        """What they want, fear and hide. A question that has been answered stops being one."""
        done = [k for k, q in p.places.items() if q.get("searched")]
        met = "ruins" in p.want and self.knows_hum(p) and len(done) >= 4 or "treasure" in p.want and p.places.get("sealed vault", {}).get("gist")
        want = f"You wanted {p.want}. You have found out what there is to know there, so that is settled." if met else f"You want {p.want}."
        if secret and "humming" in secret and self.knows_hum(p):
            secret = "You used to wonder about a humming from across the river. Now you know that it comes from the glowing relic."
        return f"{want} You fear {p.fear}." + (f" Your secret: {secret}" if secret else "")

    def search_ruin(self, p, L, c, who, end):
        words = (c["what"] or "").lower()
        here = self.ruins_here(p, 40)
        k = next((k for _, k in here if k in words), None) or next((k for _, k in here if any(w in words for w in k.split()[1:])), None) or next((k for _, k in here if not p.places[k].get("searched")), None) or (here[0][1] if here else None)
        if not k:
            return "There is no ruin here to search."
        q = p.places[k]
        if q.get("searched"):
            return f"You have searched the {k} before. There is nothing more to find: {q['gist']}."
        spot = self.by_ruin(p, *self.ruin_xy[k])
        if not spot or not (yield from self.go(p, *spot, f"Going to the {k}")):
            return f"You found no way to get to the {k}."
        yield from self.stay(p, p.t + .45, "craft", f"Searching the {k}")
        say, gist = FINDS[k]
        first = not any(o.places.get(k, {}).get("searched") for o in self.people)
        q.update(searched=True, gist=gist)
        self.remember(p, p.t, f"{p.name} searched the {k} in the old ruins: {gist}.", 4 if k == HUM else 3, key="search " + k)
        if first:
            self.event(p.t, f"{p.name} searches the {k} in the old ruins: {gist}.", 4 if k == HUM else 2, (p.x, p.y), (p.id,))
        if k == HUM and "coldlight" not in p.knows and "coldlight" not in p.clues and not p.child:
            p.clues["coldlight"] = {"day": self.day, "tries": 0}
        return f"You searched the {k}. {say}"
