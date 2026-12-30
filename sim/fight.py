"""How people fight.

The model decides whether somebody fights, whom, and in what manner. The rest is done by their body, straight away and without asking:
stepping out of the way, closing in, striking. A fight can't wait seconds for every step, and nobody thinks about each of them.
While it goes on they think about it alongside, and can change their manner, go for somebody else, call out or run."""
import math
import random
import re
from beasts import BEASTS, MOVES, SPEED, off_line

# aside: how often they get out of the way of what they see coming. gap: hours between two blows. missed: how much harder they are to hit
MANNERS = {"careful": {"aside": .93, "gap": .15, "missed": 1.6}, "steady": {"aside": .78, "gap": .1, "missed": 1.0}, "all out": {"aside": .35, "gap": .07, "missed": .5}}
STARTLED = .62        # the same for somebody who isn't fighting
HOW = '''"what" is how you fight: "careful" (you keep out of reach and step in when there is an opening: fewer blows, and much harder to hit), "steady", or "all out" (as many blows as you can, hardly looking out for yourself). An enemy is fought until one of you is beaten or you choose something else. Your body does the stepping aside and striking by itself, as well as it can'''
WORN = 40             # as in force.py


def manner_of(words):
    w = (words or "").lower()
    return "careful" if re.search(r"careful|cautio|distance|defen|out of reach", w) else "all out" if re.search(r"all.?out|reckless|everything", w) else "steady"


class Fight:
    def manner(self, p):
        """How they fight at the moment, or None if they don't."""
        L = self.lives.get(p.id) if self.lives else None
        return L.manner if L else None

    # ---- getting out of the way -------------------------------------------------------------------------------------
    def footwork(self, p):
        """How likely they are to get moving in time."""
        m = self.manner(p)
        return min(.97, (MANNERS[m]["aside"] if m else STARTLED) + .12 * self.fights(p)) * (.7 if p.health < WORN else 1) * (.8 if p.child or p.frail else 1)

    def way_clear(self, p, b, x, y):
        """The closest spot where nothing that is coming hits them, or None."""
        (ax, ay), (bx, by), m = b.move["from"], b.move["to"], MOVES[b.move["do"]]
        if m.get("reach") == 0:  # it hits all around
            ways, off = [math.atan2(y - ay, x - ax)], math.dist((x, y), (ax, ay))
        else:
            line, side = math.atan2(by - ay, bx - ax), (bx - ax) * (y - ay) - (by - ay) * (x - ax)
            ways, off = [line + math.pi / 2, line - math.pi / 2][::1 if side >= 0 else -1], off_line(x, y, (ax, ay), (bx, by))
        need = max(.6, m["wide"] + .5 - off)
        for d in (need, need + .8, need + 1.8, need + 3):
            for a in (w + turn for turn in (0, .5, -.5, .9, -.9) for w in ways):
                i, j = x + math.cos(a) * d, y + math.sin(a) * d
                if 1 < i < len(self.cost[0]) - 1 and 1 < j < len(self.cost) - 1 and self.cost[int(j)][int(i)] and self.open_line(x, y, i, j) and not any(self.in_way(o, i, j) for o in self.beasts()):
                    return i, j
        return None

    def step_aside(self, p, b, t):
        """b has begun a move. If they stand in its way, or are running into it, their body reacts. Returns whether it did."""
        L = self.lives.get(p.id) if self.lives else None
        if not L or not p.alive or p.led or p.infant or self.yours_now(p) or self.captive(p, t) or not MOVES[b.move["do"]]["hurt"]:
            return False
        x, y, act = self.at(p, t)
        here, soon = self.in_way(b, x, y), self.in_way(b, p.x, p.y)
        r = random.Random(f"{p.id} {t:.3f} aside")
        if act == "sleep" or not (here or soon) or r.random() > self.footwork(p):
            return False
        spot = self.way_clear(p, b, x, y) if here else (x, y)
        if not spot:
            return False
        busy = L.gen is not None and not L.held and not L.quick
        if busy:
            self.hold(p, L, t)  # their work is kept for afterwards
        until = p.t if L.gen is not None else t
        self.cut(p, t)
        legs, d = self.legs[p.id], math.dist((x, y), spot)
        def leg(hours, act, where, why):
            if hours > .001:
                legs.append([round(p.t, 3), round(p.t + hours, 3), act, [round(c, 2) for c in where], why])
                p.t += hours
        leg(r.uniform(.003, .012), "stand", (p.x, p.y), "Watching out")
        leg(d / (SPEED * 2.4 * (.85 if p.child or p.frail else 1) * self.slowed(p)), "walk", (x, y, *spot), "Jumping out of the way")
        p.x, p.y = spot
        over = b.move["until"] + math.dist(b.move["from"], b.move["to"]) / (SPEED * MOVES[b.move["do"]].get("speed", 99)) + .01
        if self.manner(p) != "all out" or here:
            leg(max(until, over) - p.t, "stand", (p.x, p.y), "Watching out")
        if L.held:  # back to where they were, and then on with it
            back = math.dist(spot, L.held["from"])
            if back > .3:
                L.held["rest"].insert(0, [round(p.t, 3), round(p.t + back / SPEED, 3), "walk", [round(c, 2) for c in (*spot, *L.held["from"])], L.held["why"]])
                L.held["from"] = spot
        if busy and not L.mull:
            self.resume(p, L)
        elif L.gen is not None:
            self.turn_at(p, L)
        self.placed(p)
        return True

    # ---- striking ---------------------------------------------------------------------------------------------------
    def arm_length(self, p, q):
        return (2.6 if self.weapon(p) == "spear" else 1.9) + (BEASTS[q.beast].get("size", 0) if q.beast else 0)

    def wait_for_it(self, p, L, q):
        """Not yet: something is coming, or a careful fighter waits for an opening. Returns whether they waited."""
        if not q.beast or L.manner == "all out":
            return False
        coming = q.move and MOVES[q.move["do"]]["hurt"]
        if not coming and (L.manner != "careful" or q.spent > p.t):
            return False
        x, y, _ = self.at(q, p.t)
        d = math.dist((x, y), (p.x, p.y))
        if d < 3.6 and not self.in_way(q, p.x, p.y):  # a step back
            for a in (0, .6, -.6, 1.2, -1.2):
                a += math.atan2(p.y - y, p.x - x)
                i, j = p.x + math.cos(a) * 1.6, p.y + math.sin(a) * 1.6
                if self.cost[int(j)][int(i)] and self.open_line(p.x, p.y, i, j) and not self.in_way(q, i, j):
                    self.legs[p.id].append([round(p.t, 3), round(p.t + .03, 3), "walk", [round(c, 2) for c in (p.x, p.y, i, j)], f"Keeping out of reach of {q.name}"])
                    p.t, p.x, p.y = p.t + .03, i, j
                    yield
                    return True
        elif d > 9 and not coming:
            yield from self.close_in(p, L, q, f"Going for {q.name}", 5)
            if math.dist(self.at(q, p.t)[:2], (p.x, p.y)) > 9:
                yield from self.pause(p, .05, "stand", f"Watching {q.name}")
            return True
        yield from self.pause(p, .03, "stand", f"Watching {q.name}")
        return True

    def think_on(self, p, L, q, n, said):
        """In a live world they think while they fight. Their body goes on in the manner they chose until they decide something else."""
        if not self.host or L.mull or L.held or self.yours_now(p):
            return
        since, shape = p.t - L.thought, self.look_of(p)
        if since > .8 or since > .3 and (L.unread or shape != L.shape):
            L.thought, L.shape = p.t, shape
            if n:
                L.news.append(f"You have struck at {q.name} {n} time{'s' if n > 1 else ''} so far. The last time: {said}")
            L.mull = L.aside = True
            self.wonder_what(p, L)

    def new_manner(self, L, c):
        """The answer only says how to go on with the fight they are in."""
        if not (c and c["do"] == "hit" and L.manner and L.fights is not None and self.named(c["who"]) is L.fights):
            return False
        L.manner = manner_of(c["what"])
        return True

    def act_hit(self, p, L, c, who, end):
        L.manner, L.fights, L.thought, L.shape = manner_of(c["what"]) if c["do"] == "hit" else "steady", who, p.t, self.look_of(p)
        try:
            return (yield from self.fight(p, L, who))
        finally:
            L.manner = L.fights = None

    def fight(self, p, L, who):
        """Until one of them is beaten or gone, or they choose something else. Somebody who doesn't fight back gets one blow, and then it is up to them again."""
        start, n, said, L.quick = p.t, 0, "", True
        long, most = (4, 999) if self.host else (.9, 1)  # in a recording the clock waits for them, so every blow is a decision of its own
        while True:
            L.quick = True
            if self.captive(p, p.t):
                if not n:
                    yield from self.pause(p, .02, "stand", "Being held")
                    return f"You tried to get at {who.name}, but you were being held."
                break
            if not who.alive or p.down > p.t or n and who.down > p.t:
                break
            if n and (p.t - start > long or n >= most or who not in self.enemies(p, p.t) or not self.host and p.health <= WORN):
                break
            if not n and p.t - start > max(long, 1.5):
                return f"You found no opening to strike at {who.name}."
            self.think_on(p, L, who, n, said)
            if (yield from self.wait_for_it(p, L, who)):
                continue
            x, y, _ = self.at(who, p.t)
            if not n or math.hypot(x - p.x, y - p.y) > self.arm_length(p, who) + 1 or not self.clear(p.x, p.y, x, y):
                if not (yield from self.close_in(p, L, who, f"Going {'after' if n else 'for'} {who.name}", self.arm_length(p, who) - (BEASTS[who.beast].get("size", 0) if who.beast else 0))):
                    if n:
                        return said + f" Then {who.name} got away."
                    return f"You couldn't get to {who.name}, because the gate is barred." if self.walled_off(p, who, p.t) else f"{who.name} got away from you."
                if who.beast and who.move and MOVES[who.move["do"]]["hurt"] and L.manner != "all out":  # it has begun something in the meantime
                    continue
            yield from self.pause(p, max(.02, p.struck + MANNERS[L.manner]["gap"] - p.t), "fight", f"Fighting with {who.name}")  # an interruption doesn't make anybody's arm faster
            x, y, _ = self.at(who, p.t)
            if self.captive(p, p.t) or not who.alive:
                break
            if math.hypot(x - p.x, y - p.y) > self.arm_length(p, who) + 1.2:  # one of them has stepped aside
                if p.t - start > 2 and not n:
                    return f"{who.name} got away from you."
                continue
            said, n = self.blow(p, who, p.t), n + 1
            if who.alive and who in self.enemies(p, p.t) and not who.down > p.t:
                yield from self.pause(p, MANNERS[L.manner]["gap"] - .02, "fight", f"Fighting with {who.name}")
        return f"You couldn't hit {who.name}." if not n else said if n == 1 else f"You struck at {who.name} {n} times. The last time: {said}"
