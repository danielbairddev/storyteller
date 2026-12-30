"""What people can tell with their own eyes and ears: where they last saw or heard somebody, where a finger points, whether a block is in its place.

Everything here is a plain fact about what is in front of somebody. None of it says what to do about it."""
import math
import re

from lay import heading, way

FORGET = 12           # hours after which it no longer matters where somebody was seen last
LOST = 3              # the same for a goblin, which doesn't stay anywhere for long
CLOSE = 6             # steps from which a watched enemy is close enough to think again
BLOCK = re.compile(r"\b(?:blocks?|walls?|floor|roof|parts?|pieces?|door)(?: (?:block|part|piece|number))? (\d+)\b")


class Eyes:
    # ---- where people were last ------------------------------------------------------------------------------
    def note_folk(self, p, t, sees):
        """Remember where everybody in sight is."""
        for q, x, y, _ in sees:
            p.last_seen = {**p.last_seen, q.id: (x, y, t, "saw")}

    def heard_from(self, p, q, t):
        """p heard q's voice, so they know where it came from."""
        x, y, _ = self.at(q, t)
        p.last_seen = {**p.last_seen, q.id: (x, y, t, "saw" if self.clear(p.x, p.y, x, y) and math.hypot(x - p.x, y - p.y) < 24 else "heard")}

    def out_of_sight(self, p, t, sees, just):
        """Those they have on their mind and can't see, as (who, what they know about where that is)."""
        text, here, out = " ".join([*just, *(g["what"] for g in p.goals), p.aim or ""]), {q.id for q, *_ in sees}, []
        foes = {q.id for q in self.enemies(p, t)}
        for q in self.bodies():
            spot = p.last_seen.get(q.id)
            named = not q.wild and re.search(rf"\b{re.escape(q.name)}\b", text)
            if named and q is not p and q.alive and q.id not in here and q.id not in foes and (not spot or t - spot[2] > FORGET):
                haunts = self.haunts(p, q)
                if haunts:
                    out.append((q, haunts))
                continue
            if q is p or q.id in here or not spot or t - spot[2] > (LOST if q.wild else FORGET) or not q.wild and not named:
                continue
            d = math.hypot(spot[0] - p.x, spot[1] - p.y)
            out.append((q, f"you last {spot[3] if len(spot) > 3 else 'saw'} them {self.back(t - spot[2])}, {round(d)} steps {way(spot[0] - p.x, spot[1] - p.y)} of here" if d > 2 else f"was right here {self.back(t - spot[2])}"))
        return out[:4]

    def unseen_lines(self, p, t, sees, away):
        """away: what out_of_sight gave."""
        foes = self.enemies(p, t)
        lines = ["Not in sight: " + "; ".join(f"{q.name} ({where})" for q, where in away) + "."] if away else []
        L = self.lives.get(p.id) if self.lives else None
        if L and self.goblins() and not foes and not any(q.wild for q, *_ in sees) and any(t - a < 2 and "goblin" in w.lower() for a, w in L.diary):  # the talk is of goblins, so they need to know that there are none here
            lines.append("There are no goblins in sight from where you are.")
        return lines

    def workplace(self, q):
        """Where everybody knows that q usually works, and the words for it. None if their work has no fixed place."""
        if q.role == "farmer" and self.fields:
            mid = sorted(self.fields, key=lambda f: f["x"])[len(self.fields) // 2]
            return (mid["x"], mid["y"]), "the fields"
        if q.role == "smith" and self.buildings[7]["p"] >= 1:
            return self.door_of(self.buildings[7]), "the workshop"
        return None

    def haunts(self, p, q):
        """What anybody in the village knows about where to find q: where they live and where they work."""
        if self.yours_now(q) or not 0 <= getattr(q, "home", -1) < len(self.buildings):
            return ""
        steps = lambda s: f"{round(math.hypot(s[0] - p.x, s[1] - p.y))} steps {way(s[0] - p.x, s[1] - p.y)} of here"
        work, home = self.workplace(q), self.door_of(self.buildings[q.home])
        known = [f"lives {'with you' if q.home == p.home else 'in the ' + self.buildings[q.home]['kind']}, {steps(home)}"]
        if work:
            known.append(f"often works in {work[1]}, {steps(work[0])}")
        return "you haven't seen them lately; " + ", and ".join(known)

    def where_to_look(self, p, q, hint=None):
        """The places where somebody would look for q, best guess first, each with the words for it."""
        out = [(hint, "where you expected them")] if hint else []
        spot = p.last_seen.get(q.id)
        if spot and p.t - spot[2] < FORGET:
            out.append((spot[:2], f"where you last {spot[3] if len(spot) > 3 else 'saw'} them"))
        work = self.workplace(q)
        if work:
            out.append((work[0], f"in {work[1]}"))
        out.append((self.item_spot(self.buildings[q.home], ("dining table",)), "at their home"))
        out.append(((self.fire[0] - 2, self.fire[1] + 1), "by the fire"))
        return out

    def in_view(self, p, q, far=40):
        x, y, _ = self.at(q, p.t)
        return math.hypot(x - p.x, y - p.y) < far and self.clear(p.x, p.y, x, y)

    def look_there(self, p, q, spot, why):
        """Walk to a spot a few steps at a time, and stop as soon as q comes into sight. False if there is no way to get there."""
        for _ in range(24):
            if self.in_view(p, q) or math.dist((p.x, p.y), spot) < 2:
                return True
            before = (p.x, p.y)
            yield from self.steps(p, spot, p.haste, why)
            if math.dist(before, (p.x, p.y)) < .3:
                return False
        return True

    def owner_in(self, p, name):
        """Whether the person whose house they walked to is there, as far as they can see."""
        q = next((q for q in self.alive() if q is not p and re.search(rf"\b{re.escape(q.name)}'s ", name, re.I)), None)
        return "" if not q else f" {q.name} is here." if self.in_view(p, q, 9) else f" You don't see {q.name} here."

    def not_found(self, p, q):
        """What they tell themselves after looking for somebody in vain."""
        w = getattr(p, "looked", None) or []
        return f" You looked {', '.join(w[:-1]) + ' and ' + w[-1] if len(w) > 1 else w[0]}." if w else ""

    # ---- pointing ---------------------------------------------------------------------------------------------
    def points_at(self, p, words, t):
        """Whoever speaks of goblins while they have one in sight points at it."""
        if p.wild:
            return None
        w = words.lower()
        g = [(math.hypot(x - p.x, y - p.y), x, y) for q in [*(self.goblins() if "goblin" in w else ()), *(b for b in self.beasts() if b.beast in w)] for x, y, _ in [self.at(q, t)] if math.hypot(x - p.x, y - p.y) < 24 and self.clear(p.x, p.y, x, y)]
        return min(g)[1:] if g else None

    def follow_finger(self, p, q, spot, t):
        """What q makes of p pointing somewhere."""
        a, b, _ = self.at(q, t)
        if not spot or not self.clear(a, b, p.x, p.y) or math.hypot(a - p.x, b - p.y) > 24:
            return ""
        sees = math.hypot(spot[0] - a, spot[1] - b) < 24 and self.clear(a, b, *spot)
        return "" if sees else f"{p.name} points {way(spot[0] - p.x, spot[1] - p.y)}, at something you can't see from where you stand."

    def points_out(self, p, words):
        """The very tree or bush somebody means by "that pine to the west", as they would find it themselves: its name with its number, and where it stands. None if they don't mean one they can see."""
        from labels import BUSHES, GONE, TREES
        words = words.lower()
        m = re.search(r"\b(?:that|this|the)( \w+)? (oak|birch|pine|dead tree|berry bush)( \d+)?\b", words)
        if not m or p.wild:
            return None
        there = lambda o: math.hypot(o["x"] - p.x, o["y"] - p.y) < 30 and self.clear(p.x, p.y, o["x"], o["y"])
        if m[3]:
            i = int(m[3]) - 1
            i = i if 0 <= i < len(self.objects) and self.objects[i]["k"] == m[2] else None
        else:
            a = heading(words)
            if a is None:
                return None
            was, p.aimed = p.aimed, {"at": (p.x + math.cos(a) * 14, p.y + math.sin(a) * 14), "kinds": {m[2]}, "far": 60, "way": a}
            i = next(iter(self.closest(p, (m[2],), 1)), None)
            p.aimed = was
        if i is None or self.changed.get(i) in GONE or not there(self.objects[i]):
            return None
        return f"{m[2]} {i + 1}", self.objects[i]["x"], self.objects[i]["y"]

    def can_follow(self, p, q, thing, t):
        """Whether q sees p pointing, and what at."""
        a, b, _ = self.at(q, t)
        return q.age >= 4 and math.hypot(a - p.x, b - p.y) < 24 and self.clear(a, b, p.x, p.y) and math.hypot(a - thing[1], b - thing[2]) < 34 and self.clear(a, b, thing[1], thing[2])

    # ---- watching ---------------------------------------------------------------------------------------------
    def act_watch(self, p, L, c, who, end):
        """Keep an eye on somebody or something for as long as they chose. With neither, walk round the village."""
        words, t = (c["what"] or "").lower(), p.t
        foes = [q for q in self.enemies(p, t) if self.in_view(p, q, 24)] if p.age >= 13 else []
        mark = who if who and who is not p and who.alive else next((q for q in self.bodies() if q is not p and re.search(rf"\b{re.escape(q.name.lower())}\b", words)), None)
        if not mark and foes and (not words or "goblin" in words):
            mark = min(foes, key=lambda q: math.dist(self.at(q, t)[:2], (p.x, p.y)))
        if mark:
            return (yield from self.keep_eye_on(p, mark, end))
        spot = self.find_place(p, words) if words and not re.search(r"\bvillage\b|\bedge\b|\bdanger\b", words) else None
        if not isinstance(spot, tuple) and not re.search(r"\bhere\b|where i\b", words):
            return (yield from self.labour(p, L, "watch", end, c["what"]))
        if isinstance(spot, tuple) and math.dist(spot, (p.x, p.y)) > 6 and not (yield from self.go(p, *spot, "Going to keep watch")):
            return "You couldn't get there."
        end, t = max(end, p.t + .25), p.t
        yield from self.stay(p, end, "watch", "Keeping watch")
        return f"You kept watch {self.place_name(p.x, p.y)} for {self.spell(p.t - t)}."

    @staticmethod
    def spell(h):
        return "a short while" if h < .4 else "half an hour" if h < .8 else f"about {round(h)} hour{'s' if h >= 1.5 else ''}"

    def keep_eye_on(self, p, q, end):
        near, foe = None, q in self.enemies(p, p.t)
        if not foe and not self.in_view(p, q, 24) and not (yield from self.walk_up(p, q, 12, f"Looking for {q.name}")):
            return f"You couldn't find {q.name}.{self.not_found(p, q)}"
        t = p.t
        while True:
            x, y, _ = self.at(q, p.t)
            d, where = math.hypot(x - p.x, y - p.y), way(x - p.x, y - p.y)
            if not q.alive:
                return self.gone(q)
            if d > 26 or not self.clear(p.x, p.y, x, y):
                return f"You watched {q.name} until they were out of sight, to the {where}."
            if foe and near is False and d < CLOSE:
                return f"You watched {q.name}, who is only {max(1, round(d))} steps {where} of you now."
            near = d < CLOSE
            if p.t >= end - .01 and p.t > t:
                does = self.short(next((l[4] for l in reversed(self.legs[q.id]) if l[0] <= p.t), "standing about")) if self.legs.get(q.id) else "standing about"
                return f"You watched {q.name} for {self.spell(p.t - t)}. They are {max(1, round(d))} steps {where} of you now, {does}."
            yield from self.pause(p, .1, "watch", f"Watching {q.name}")

    # ---- blocks ------------------------------------------------------------------------------------------------
    def block_lines(self, p, sites, heard):
        """Whether the blocks people talk about are really in place. Anybody who stands there can see it."""
        text, out = " ".join(heard).lower(), []
        for n in dict.fromkeys(int(k) for k in BLOCK.findall(text)):
            for b in sorted(sites, key=lambda b: (b["kind"].split()[-1] not in text, b["id"] != p.site)):
                j = next((j for j, i in self.block_numbers(b).items() if i == n), None)
                if j:
                    part = self.block_word(b, j)
                    out.append(f"{part} {n} of the {b['kind']} {'is still missing' if j in {tuple(k) for k in b['todo']} else f'is being put in place by {laid[j].name}' if j in (laid := self.being_laid(b)) else 'is in place'}")
                    break
        return ["You can see for yourself: " + "; ".join(out[:4]) + "."] if out else []
