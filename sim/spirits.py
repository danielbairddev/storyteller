"""Spirits: what is around people and what they have done makes them a little stronger or weaker for a while.

They hear it as a feeling with its reason, never as a number, and nobody tells them what to do about it. The effect is small on purpose:
it should be worth burying a body in the square, and never worth handing out bread all day. So the same kind of deed counts only once.
A new reason needs a line in causes(), or a kind of deed in DEEDS."""
import math

EACH, MOST = .04, 3    # how much one step changes work and fights, and how many steps there are at most
LASTS = 30             # hours a deed stays with somebody
SQUARE = 14            # steps from the fire that count as the middle of the village
DEEDS = {"bury": 1, "gift": 1, "teach": 1, "kept": 1, "built": 1, "hit": -1, "rob": -2, "kill": -2}


class Spirits:
    def stays_with(self, p, t, kind, what, to=None):
        """Something they did stays with them. Defending yourself, war and goblins don't weigh on anybody."""
        if kind not in DEEDS or p.wild or what.startswith("tried"):
            return
        if DEEDS[kind] < 0 and to and (to.wild or p.side or kind == "kill" and "in a fight" in what and to.id not in p.began):
            return
        p.marks = {**{k: m for k, m in p.marks.items() if t - m[0] < LASTS}, kind: (round(t, 2), what)}

    def causes(self, p, t):
        """Why they feel better or worse than usual, as (how much, the reason), the heaviest first."""
        if not self.drive or p.wild or p.infant:
            return []
        out, near = [], lambda b, x, y, r: math.hypot(b["x"] - x, b["y"] - y) < r
        close = {q.id: q for q, *_ in self.losses(p, t)} if p.lost else {}
        bodies = []
        for b in self.remains:
            if b["grave"] or b["by"]:
                continue
            age = t - b["t"]
            home = p.bed and near(b, *p.bed, 12)
            if 24 < age < 240 and (home or near(b, p.x, p.y, 12)):
                bodies.append((-2, f"the dead body of {b['name']} is rotting close to {'your home' if home else 'you'}"))
            elif age > 6 and b["id"] in close:
                bodies.append((-1, f"{b['name']} still lies unburied"))
            elif age > 2 and near(b, *self.fire, SQUARE) and near(b, p.x, p.y, 40):
                bodies.append((-1, f"the dead body of {b['name']} is lying in the middle of the village"))
        out += sorted(bodies)[:1]  # one is enough, or a battle would leave everybody helpless
        out += [(DEEDS[k], f"you {what} {self.back(t - at)}") for k, (at, what) in p.marks.items() if 0 <= t - at < LASTS]
        return sorted(out, key=lambda c: -abs(c[0]))

    def spirit(self, p, t):
        return max(-MOST, min(MOST, sum(n for n, _ in self.causes(p, t))))

    def vigour(self, p):
        """What it does to their work and their strength."""
        return 1 + EACH * self.spirit(p, p.t) if self.drive and (p.marks or self.remains) else 1

    def spirits_line(self, p, t):
        n = self.spirit(p, t)
        why = [w for k, w in self.causes(p, t) if k * n > 0][:2]
        return f" You are in {'good' if n > 0 else 'low'} spirits and a little {'stronger' if n > 0 else 'weaker'} for it, because {' and '.join(why)}." if why else ""
