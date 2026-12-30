"""Families: growing up, falling in love, having children, ageing, dying, finding a home, and strangers arriving."""
import math
from peoples import FAMILIES, FEARS, NAMES, NATURES, RACES, WANTS, share
from knowhow import ROLE_SKILL, SKILL_ROLE

YEAR_H = 96 * 24.0
CARRY = 72  # days from conceiving to birth: nine months of a 96-day year


class Kin:
    def setup_kin(self):
        for p in self.people:
            p.dob = -(p.age + self.r.uniform(.02, .98)) * YEAR_H
            self.new_skills(p)
        self.waiting_out = [dict(f) for f in FAMILIES] if self.strangers else []

    def by_id(self, i):
        return self.people[int(i[1:])] if i else None

    @staticmethod
    def names(folk):
        n = [p.name for p in folk]
        return " and ".join(n) if len(n) < 3 else ", ".join(n[:-1]) + " and " + n[-1]

    # ---- growing older ---------------------------------------------------------------------------------------------
    def birthdays(self, t0):
        for p in self.alive():
            age = int((t0 + 12 - p.dob) // YEAR_H)
            if age == p.age:
                continue
            p.age, race = age, RACES[p.race]
            if age == 3:
                self.give_bed(p, t0)
            if age == race["grown"]:
                self.come_of_age(p, t0 + 7)
            if age == race["old"]:
                self.event(t0 + 7, f"{p.name} is {age} now, and slowing down.", 1, p.bed, (p.id,))

    def come_of_age(self, p, t):
        m = self.by_id(p.master) if p.master else None
        best = max(p.skills, key=p.skills.get)
        p.role = m.role if m and m.role not in ("elder", "child") else SKILL_ROLE[best]
        for k in p.skills:
            p.skills[k] = max(p.skills[k], round(self.r.uniform(.1, .22), 3))
        p.skills[ROLE_SKILL[p.role]] = max(p.skills[ROLE_SKILL[p.role]], .3)
        p.master = p.master if m and m.alive else None
        self.roles.append([round(t, 2), p.id, p.role])
        self.event(t, f"{p.name} is grown up now, and works as a {p.role}.", 2, p.bed, (p.id,))
        p.urge.append((4, "You are grown up now, and people expect you to pull your weight."))

    def old_age(self, p):
        """The chance of dying of old age, per day. It climbs steeply towards the end of a natural life."""
        life = RACES[p.race]["life"]
        return 0 if p.age < life * .5 else .5 * math.exp(9 * (p.age / life - 1)) / 96

    # ---- love ---------------------------------------------------------------------------------------------------------
    def related(self, a, b):
        up = lambda p: {p.id, *p.parents, *[g for i in p.parents for g in (self.by_id(i).parents if self.by_id(i) else [])]}
        return bool(up(a) & up(b))

    def free_to_court(self, p):
        return p.alive and not p.partner and p.age >= RACES[p.race]["court"] and self.day - p.widowed > 96

    def suits(self, a, b):
        """Whether two people could ever become a couple: both grown, single, unrelated, and at a similar point in life."""
        if not (self.free_to_court(a) and self.free_to_court(b)) or a.sex == b.sex and share("kind", *sorted((a.id, b.id))) > .06 or self.related(a, b):
            return False
        if min(a.age, b.age) < max(a.age, b.age) / 2 + 7:
            return False
        return abs(a.age / RACES[a.race]["life"] - b.age / RACES[b.race]["life"]) < .2

    def drawn(self, a, b):
        """How two people take to each other: part luck, part whether they can talk, part what has passed between them."""
        s = share("spark", *sorted((a.id, b.id))) * (1 if a.race == b.race else .75)
        return s * (.4 + .6 * self.understands(a, b)) + .08 * (a.bonds.get(b.id, [0])[0] + b.bonds.get(a.id, [0])[0])

    def love(self, t):
        single = [p for p in self.alive() if self.free_to_court(p) and not p.ill]
        for i, a in enumerate(single):
            for b in single[i + 1:]:
                if not self.suits(a, b) or a.bonds.get(b.id, [0])[0] < -1 or b.bonds.get(a.id, [0])[0] < -1:
                    continue
                pull = self.drawn(a, b)
                if pull < .32 or self.r.random() > pull * .035:
                    continue
                if not self.model:
                    self.pair(a, b, t)
                    return
                a, b = (a, b) if self.r.random() < .5 else (b, a)
                if self.day - a.smitten.get(b.id, -99) > 30:
                    a.smitten[b.id] = self.day
                    self.warm(a, b, 1, "can't stop thinking about them", t)
                    a.urge.append((5, f"You keep thinking about {b.name}. You could ask {b.name} to share a home and a life with you."))
                    return

    def pair(self, a, b, t):
        if not (a.alive and b.alive) or a.partner or b.partner:
            return
        a.partner, b.partner = b.id, a.id
        self.unions.append([round(t, 2), a.id, b.id])
        for x, y in ((a, b), (b, a)):
            x.bonds[y.id] = [max(4, x.bonds.get(y.id, [0])[0]), "they chose each other"]
            x.plan = None if x.plan and x.plan["do"] == "court" else x.plan
        self.event(t, f"{a.name} and {b.name} are a couple now.", 3, (a.x, a.y), (a.id, b.id))
        alone = lambda p: all(q.child and p.id in q.parents for q in self.alive() if q.home == p.home and q is not p)
        if alone(a) or alone(b):
            host, guest = (a, b) if alone(a) else (b, a)
            self.move([guest] + [k for k in self.alive() if k.child and guest.id in k.parents and k.home == guest.home], host.home, t)

    # ---- children --------------------------------------------------------------------------------------------------------
    def conceive(self):
        mouths, need = self.total_food() / max(1, self.need()), len(self.alive())
        for p in self.alive():
            q = self.by_id(p.partner) if p.partner else None
            if p.sex != "f" or not q or q.sex != "m" or not q.alive or p.due is not None or p.ill or p.hunger > 25:
                continue
            race, kids = RACES[p.race], [k for k in self.people if p.id in k.parents]
            if not race["court"] <= p.age <= race["last"] or any(k.alive and k.age < 1 for k in kids):
                continue
            odds = .0075 * race["fertile"] * (.45 if sum(k.alive and k.child for k in kids) > 3 else 1) * (.4 if mouths < 8 else 1)
            if self.r.random() < odds:
                p.due = self.day + CARRY
                self.remember(p, self.day * 24.0 + 7, f"{p.name} is expecting a child.", 4)

    def child_name(self, race, sex):
        used = {q.name for q in self.people}
        pool = [n for n in NAMES[race][0 if sex == "f" else 1] if n not in used]
        if pool:
            return self.r.choice(pool)
        while True:  # all used: make a new one from two old ones
            a, b = (self.r.choice(NAMES[race][0 if sex == "f" else 1]) for _ in range(2))
            name = a[:len(a) // 2 + 1] + b[len(b) // 2:].lower()
            if name not in used:
                return name

    def birth(self, p, t):
        from village import Person, DAY
        r, p.due = self.r, None
        helped = self.can("birthing")
        dad = self.by_id(p.partner) if p.partner else None
        if r.random() < (.02 if helped else .06):
            self.event(t, f"{p.name}'s baby dies at birth.", 3, p.bed, (p.id,))
        else:
            race, sex = p.race if not dad or r.random() < .5 else dad.race, r.choice("fm")
            c = Person(f"p{len(self.people)}", self.child_name(race, sex), sex, 0, "child", p.home, round(r.uniform(.8, 1.2), 2), race)
            c.parents, c.born, c.dob = [p.id] + ([dad.id] if dad else []), round(t, 2), t
            self.new_mind(c)
            self.new_skills(c, t)
            self.people.append(c)
            self.legs[c.id] = []
            self.give_bed(c, t, "baby's cradle")
            c.x, c.y = c.bed
            c.nature = f"{r.choice(NATURES)}, {r.choice(NATURES)}"
            c.want, c.fear = r.choice(WANTS), r.choice(FEARS)
            c.story = f"You were born in {self.town} to {p.name}{' and ' + dad.name if dad else ''}, and have never lived anywhere else."
            c.seen, c.places, c.notes, c.stores, c.deer = self.view(int(c.x), int(c.y), 6), {}, {}, None, None
            for i in c.parents:
                self.by_id(i).bonds[c.id] = [5, "their child"]
                c.bonds[i] = [4, "a parent"]
            for k in self.alive():
                if k is not c and set(k.parents) & set(c.parents):
                    k.bonds[c.id], c.bonds[k.id] = [2, "a little sibling"], [2, "an older sibling"]
            self.legs[c.id].append([round(t, 3), round(t + DAY - t % DAY, 3), "sleep", [round(c.x, 2), round(c.y, 2)], "Newly born"])
            c.t = t + DAY - t % DAY
            self.event(t, f"{c.name} is born to {p.name}.", 3, p.bed, (p.id, c.id))
        if r.random() < (.008 if helped else .025):
            self.die(p, t + .5, "dies in childbirth")

    # ---- death and those left behind -----------------------------------------------------------------------------------------
    def after_death(self, p, t):
        q = self.by_id(p.partner) if p.partner else None
        if q and q.alive:
            q.partner, q.widowed, q.widow_of = None, self.day, p.id
        if p.due is not None:
            p.due = None
        self.forget_dead(p, t)
        for k in self.alive():
            if k.home == p.home and k.child and not any(not x.child for x in self.alive() if x.home == p.home):
                kin = [x for x in self.alive() if not x.child and (x.id in k.parents or set(x.parents) & set(k.parents) or k.id in x.parents)]
                kin = kin or sorted((x for x in self.alive() if not x.child), key=lambda x: -k.bonds.get(x.id, [0])[0] - x.bonds.get(k.id, [0])[0] - (x.race == k.race))
                if kin:
                    self.move([k], kin[0].home, t + .2)
                    self.event(t + .2, f"{kin[0].name} takes in {k.name}.", 2, kin[0].bed, (k.id, kin[0].id))

    # ---- homes and beds --------------------------------------------------------------------------------------------------------
    def sleepers(self, b):
        """Every place to lie down in a house."""
        out = []
        for i in self.items:
            if b["x"] < i["x"] < b["x"] + b["w"] and b["y"] < i["y"] < b["y"] + b["d"]:
                n = {"double bed": 2, "single bed": 1, "straw sleeping mat": 1, "baby's cradle": 1}.get(i["k"], 0)
                out += [(i["k"], (i["x"] + .5 + j, i["y"] + (.7 if i["d"] == 1 else 1.2))) for j in range(n)]
        return out

    def give_bed(self, p, t, want=None):
        b = self.buildings[p.home]
        used = {tuple(q.bed) for q in self.alive() if q.home == p.home and q is not p and q.bed}
        free = [(k, s) for k, s in self.sleepers(b) if s not in used and (k == "baby's cradle") == (want == "baby's cradle")]
        mate = self.by_id(p.partner) if p.partner else None
        if mate and mate.home == p.home and mate.bed:  # couples share the double bed when they can
            beside = [s for k, s in free if k == "double bed" and abs(s[0] - mate.bed[0]) == 1 and s[1] == mate.bed[1]]
            if beside:
                p.bed = beside[0]
                return
        order = {"double bed": 0 if mate or not p.child else 3, "single bed": 1, "straw sleeping mat": 2}
        if free:
            p.bed = min(free, key=lambda f: (order.get(f[0], 0), f[1]))[1]
            return
        floor = [(x, y) for y in range(b["y"] + 1, b["y"] + b["d"] - 1) for x in range(b["x"] + 1, b["x"] + b["w"] - 1) if self.cost[y][x] == 1 and (x, y + 1) != tuple(b["door"])]
        taken = {(i["x"], i["y"]) for i in self.items}
        floor = [q for q in floor if q not in taken]
        if floor:
            x, y = min(floor, key=lambda q: (q[1], q[0]))
            self.place(want or "straw sleeping mat", x, y, 1, 1, t)
            p.bed = (x + .5, y + .7)
        else:  # no room left on the floor: squeeze in beside somebody
            s = self.sleepers(b)
            p.bed = s[int(p.id[1:]) % len(s)][1] if s else self.door_of(b)

    def move(self, who, home, t):
        for p in who:
            p.home = home
            self.homes.append([round(t, 2), p.id, home])
        for p in sorted(who, key=lambda p: (p.partner is None, -p.age)):
            p.bed = None
            self.give_bed(p, t, "baby's cradle" if p.infant else None)

    def wanting_homes(self):
        """Who needs a place of their own, the most pressing first: couples who live apart, couples under somebody else's roof, and crowded houses."""
        lives = {}
        for p in self.alive():
            lives.setdefault(p.home, []).append(p)
        need = []
        for h, folk in lives.items():
            if self.drive and self.buildings[h]["kind"] not in self.HOMES:  # settlers without a roof have to build one themselves
                continue
            grown = [p for p in folk if not p.child]
            for p in grown:
                q = self.by_id(p.partner) if p.partner else None
                if q and q.home != p.home and p.id < q.id:
                    need.append((0, [p, q]))
                elif q and p.id < q.id and any(not x.child and x not in (p, q) and x.age >= p.age and p.id not in x.parents for x in grown):
                    need.append((1, [p, q]))
            if len(folk) > 7 and len(grown) > 2:
                need.append((2, [max((p for p in grown if not p.partner), key=lambda p: p.age, default=grown[-1])]))
            if self.buildings[h]["kind"] == "shelter":
                need.append((1, folk))
        return lives, need

    def cramped(self, p):
        """Said to somebody whose home is too small, as long as no house stands empty."""
        lives, need = self.wanting_homes()
        if p.child or p not in lives.get(p.home, ()) or not any(p in group for _, group in need) and not (len(lives[p.home]) > 7 and self.buildings[p.home]["kind"] in self.HOMES) or any(b["kind"] in self.HOMES and b["p"] >= 1 and b["id"] not in lives for b in self.buildings):
            return ""
        q = self.by_id(p.partner) if p.partner else None
        if q and q.home != p.home and q.alive:
            return f" You and {q.name} live in separate homes, and no house stands empty."
        if len(lives[p.home]) > 7:
            return f" That is {len(lives[p.home])} people under one roof, and no house stands empty."
        if self.buildings[p.home]["kind"] == "shelter":
            return " Your home is only a shelter, and no house stands empty."
        return f" You and {q.name} have no home of your own, and no house stands empty." if q else ""

    def housing(self, t):
        """Couples living under someone else's roof, and crowded houses, get a place of their own when there is one."""
        lives, need = self.wanting_homes()
        ready = [b for b in self.buildings if b["kind"] in self.HOMES and b["p"] >= 1 and b["id"] not in lives]
        for _, group in sorted(need, key=lambda n: (n[0], n[1][0].id)):
            if ready:
                b = ready.pop(0)
                kids = [k for k in self.alive() if k.child and k not in group and any(p.id in k.parents for p in group)]
                olds = {p.home for p in group}
                self.move(group + kids, b["id"], t)
                self.event(t, f"{self.names([p for p in group if not p.child])} move{'s' if len([p for p in group if not p.child]) == 1 else ''} into the {b['kind']}.", 2, self.door_of(b), [p.id for p in group])
                for o in olds:
                    if self.buildings[o]["kind"] == "shelter" and not any(p.home == o for p in self.alive()):
                        self.buildings[b["id"]]["pantry"] += self.buildings[o]["pantry"]
                        self.buildings[o]["pantry"] = 0
        planned = [b for b in self.buildings if b["p"] < 1 and b["kind"] in self.HOMES]
        if len(need) > len(ready) + len(planned) and len(planned) < 2 and not self.drive:  # whoever decides for themselves also decides whether a house is needed
            self.lay_out("cottage", t)

    def clear_ground(self, w, d, near, far, side=None, beside=None):
        """An open patch big enough to build or plant on, close to the village, with nothing solid in the way."""
        from world import GRASS, EARTH, FIELD
        solid, lines = {"oak", "birch", "pine", "dead tree", "rocky outcrop", "boulder", "standing stones", "fallen arch", "ruined wall"}, {b["id"] for b in self.buildings if (b.get("plan") or {}).get("form") == "line"}
        if w * d > 250:  # for something as big as a castle, trees are felled
            solid -= {"oak", "birch", "pine", "dead tree"}
        fields = {(f["x"], f["y"]) for f in self.fields}
        def fits(x, y, fire=11):
            return (3 < x and x + w < 172 and 4 < y and y + d < 126
                    and not any(self.terrain[j][i] not in (GRASS, EARTH) or (i, j) in fields for j in range(y - 1, y + d + 2) for i in range(x - 1, x + w + 1))
                    and not (lines and any(not self.cost[j][i] for j in range(y - 1, y + d + 2) for i in range(x - 1, x + w + 1)))
                    and not any(b["id"] not in lines and b["x"] - 3 < x + w and x < b["x"] + b["w"] + 3 and b["y"] - 4 < y + d and y < b["y"] + b["d"] + 4 for b in self.buildings)
                    and math.hypot(x + w / 2 - self.fire[0], y + d / 2 - self.fire[1]) >= fire
                    and not any(self.objects[i]["k"] in solid and self.changed.get(i) != "tree stump" for j in range(y - 1, y + d + 2) for i in [n for c in range(x - 1, x + w + 1) for n in self.obj_at.get(j * 176 + c, ())])
                    and self.route((int(self.fire[0]), int(self.fire[1]) + 2), (x + w // 2, y + d + 1)) is not None)
        if beside:  # as close as possible to a place somebody named, but never on top of the fire or the well
            apart = lambda x, y: not any(i["x"] < x + w + 1 and x - 1 < i["x"] + i["w"] and i["y"] < y + d + 2 and y - 1 < i["y"] + i["d"] for i in self.items if i["k"] in ("campfire", "stone well"))
            fx, fy, near_well = int(self.fire[0]), int(self.fire[1]), apart
            apart = lambda x, y: near_well(x, y) and not (x < fx + 4 and fx - 3 < x + w and y < fy + 5 and fy - 2 < y + d)  # everybody meets around the fire, so that stays open
            around = sorted((math.hypot(i, j), i, j) for i in range(-44, 45) for j in range(-40, 41))
            small = w * d < 12
            loose = lambda x, y: (3 < x and x + w < 172 and 4 < y and y + d < 126 and all(self.cost[j][i] and self.terrain[j][i] != FIELD and (i, j) not in fields for j in range(y - 1, y + d + 1) for i in range(x - 1, x + w + 1))
                                  and not any(b["x"] - 1 < x + w and x < b["x"] + b["w"] + 1 and b["y"] - 2 < y + d and y < b["y"] + b["d"] + (3 if b["w"] > 4 else 1) for b in self.buildings))  # small things fit almost anywhere, but not in front of a door
            return next(((x, y) for _, i, j in around for x, y in [(int(beside[0] - w / 2) + i, int(beside[1] - d / 2) + j)] if apart(x, y) and (loose(x, y) if small else fits(x, y, 7.5))), None)
        best = None
        for _ in range(500):
            a, m = self.r.uniform(0, math.tau), self.r.uniform(near, far)
            x, y = int(self.fire[0] + math.cos(a) * m - w / 2), int(self.fire[1] + math.sin(a) * m * .85 - d / 2)
            if side and not side(x, y) or not fits(x, y):
                continue
            if best is None or m < best[0]:
                best = (m, x, y)
                if m < near + (far - near) * .3:
                    break
        return best and best[1:]

    def sweep(self, x, y, w, d, t):
        """Bushes and stumps go when the ground is cleared."""
        for j in range(y - 1, y + d + 1):
            for i in range(x - 1, x + w + 1):
                for n in self.obj_at.get(j * 176 + i, ()):
                    if self.changed.get(n) != "gone":
                        self.change(t, "o", n, "gone")

    def lay_out(self, kind, t, side=None, beside=None):
        w, d = self.PLANS[kind][:2]
        at = self.clear_ground(w, d, 14, 44, side, beside)
        if not at:
            return None
        return self.break_ground(kind, *at, w, d, t)

    def more_fields(self, t):
        """Before each spring, new ground is marked for clearing if there are more mouths than the fields can feed."""
        if self.drive and not self.fields:  # where there is no field at all, somebody has to think of it
            return
        want = 8.7 * self.need() * (.9 if self.can("manure") else 1)
        while len(self.fields) < want and self.total_food() < 40 * self.need():
            at = self.clear_ground(8, 6, 16, 50, lambda x, y: x < self.world["river"][y] - 14)
            if not at:
                return
            n = {c: sum(f["crop"] == c for f in self.fields) for c in ("wheat", "roots", "cabbages")}
            crop = min(n, key=lambda c: n[c] / {"wheat": .5, "roots": .25, "cabbages": .25}[c])
            self.sweep(*at, 8, 6, t)
            of = self.next_field()
            for y in range(at[1], at[1] + 6):
                for x in range(at[0], at[0] + 8):
                    self.fields.append({"x": x, "y": y, "crop": crop, "stage": 5, "grow": 0.0, "from": round(t, 2), "of": of})
                    self.change(t, "f", len(self.fields) - 1, 5)
            self.event(t, f"There are more people to feed, so a new field is marked out for {crop}.", 2, (at[0] + 4, at[1] + 3))

    # ---- strangers ------------------------------------------------------------------------------------------------------------
    def strangers_come(self, t0):
        from village import Person, W, H
        for f in [f for f in self.waiting_out if f["day"] <= self.day]:
            if self.weather["sky"] in ("storm", "blizzard"):
                return
            self.waiting_out.remove(f)
            ideal = {"north": (84, 1), "west": (1, 60), "east": (W - 2, 54)}[f["from"]]
            edge = sorted(q for q in self.reachable() if 0 < q[0] < W - 1 and 0 < q[1] < H - 1 and (q[0] < 3 or q[1] < 3 or q[0] > W - 4 or q[1] > H - 4))
            x, y = min(edge or [(int(self.fire[0]) + 20, int(self.fire[1]))], key=lambda q: math.hypot(q[0] - ideal[0], q[1] - ideal[1]) + q[0] * .001)
            t, made = t0 + 8.5, []
            b = self.lay_out("shelter", t0 + 14, {"north": lambda x, y: y < self.fire[1], "west": lambda x, y: x < self.fire[0] - 8, "east": lambda x, y: x > self.fire[0]}[f["from"]]) or self.lay_out("shelter", t0 + 14)
            if not b:
                b = self.buildings[0]
            race = f["race"]
            for i, (name, sex, age, role, nature, want, fear, secret, mem, ties) in enumerate(f["people"]):
                p = Person(f"p{len(self.people)}", name, sex, age, role, b["id"], round(self.r.uniform(.85, 1.2), 2), race)
                p.dob, p.came, p.t = t0 - (age + self.r.uniform(.05, .9)) * YEAR_H, round(t + i * .05, 2), t + i * .05
                p.x, p.y = x + .5, y + .6
                self.new_mind(p)
                self.new_skills(p, p.came)
                p.nature, p.want, p.fear, p.secret, p.story = nature, want, fear, secret, f["past"] + " Now you have come to a village of humans by a river. They call it Alderford."
                p.seen, p.places, p.notes, p.stores, p.deer = 0, {}, {}, None, None
                self.people.append(p)
                self.legs[p.id] = []
                made.append(p)
            if made[0].sex != made[1].sex and race != "elf":
                made[0].partner, made[1].partner = made[1].id, made[0].id
            by = {p.name: p for p in made}
            for p, row in zip(made, f["people"]):
                for m in row[8]:
                    self.remember(p, 0, m, 4, about=[q.id for q in made if q.name in m and q is not p], old=True)
                p.bonds = {by[n].id: [v, why] for n, v, why in row[9]}
                if not p.child:
                    for k in f["knows"]:
                        if p.role in ("smith", "forager", "hunter", "elder", "builder") or k in ("seed", "smoking"):
                            p.knows[k] = self.day
            pair = [p for p in made if p.partner]
            for p in made:
                if race == "elf":
                    p.parents = [by["Ereth"].id] if p.name == "Nimue" else []
                elif pair and (p.child or p.age < 30) and p not in pair:
                    p.parents = [q.id for q in pair]
            from knowhow import TREE
            for k in f["knows"]:
                if k not in self.lore:
                    self.lore[k] = {"name": TREE[k]["name"], "by": None, "day": self.day, "lost": None}
                    self.note("find", t0 + 9, made[0].id, what=k, name=TREE[k]["name"], desc=TREE[k]["what"], brought=race)
            for p in made:
                for k in p.knows:
                    self.note("know", t0 + 9, p.id, what=k, src=None)
            if b["kind"] == "shelter":  # they put up a rough shelter themselves that afternoon
                todo, b["todo"], b["p"], b["pantry"] = b["todo"], [], 1, 6.0
                for i, job in enumerate(todo):
                    self.build_piece(b, job, t0 + 14.2 + 4.3 * i / len(todo))
            for p in sorted(made, key=lambda p: (p.partner is None, -p.age)):
                self.give_bed(p, t0 + 18)
            self.food["grain"] += 7.0 * len(made)
            self.event(t0 + 9.5, f["text"], 4, self.fire, [p.id for p in made])

    def arrival_day(self, p, t0):
        """The first day: walk in, stand by the fire among strangers, put up a shelter, sleep."""
        b = self.buildings[p.home]
        yield from self.ring(p, "Walking into a village of strangers")
        yield from self.stay(p, max(p.t + .5, t0 + 14), "talk", "Trying to make the villagers understand")
        while p.t < t0 + 18:
            x, y = b["x"] + self.r.uniform(-.6, b["w"] + .6), b["y"] + b["d"] + self.r.uniform(.6, 1.8)
            if self.cost[int(y)][int(x)]:
                yield from self.go(p, x, y, "Putting up a shelter")
            yield from self.stay(p, p.t + self.r.uniform(.6, 1.3), "play" if p.child else "build", "Putting up a shelter")
        yield from self.go(p, *self.seat(b), "Eating what they brought with them")
        yield from self.stay(p, p.t + .8, "eat", "Eating what they brought with them")
        if self.nightless is not None:
            return
        yield from self.go(p, *p.bed, "Going to bed")
        yield from self.stay(p, t0 + 24, "sleep", "Asleep at home")
