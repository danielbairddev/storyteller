"""Skills, teaching and discoveries. Everything known lives in somebody's head: when the last person who knows a thing dies, it is lost.
People are never told what can be discovered. They notice something odd while working, and may choose to follow it up."""
import math
from peoples import RACES, TONGUES, fluency, hears, share

SKILLS = {"farm": "farming", "forage": "finding wild food", "fish": "fishing", "hunt": "hunting", "wood": "felling timber", "build": "building", "craft": "working with tools and metal"}
ROLE_SKILL = {"farmer": "farm", "forager": "forage", "hunter": "hunt", "fighter": "hunt", "builder": "build", "smith": "craft", "trader": "craft", "traveller": "craft", "god": "craft", "elder": "farm", "child": "farm"}
SKILL_ROLE = {"farm": "farmer", "forage": "forager", "hunt": "hunter", "build": "builder", "craft": "smith", "wood": "builder", "fish": "forager"}

# The first branches of the tree. job = the work in which it can be noticed, needs = what that person must already know,
# clue = what they notice, what = what it turns out to be, name = what it's called if nobody names it, at = where they try it out, tries = roughly how many attempts it takes.
TREE = {
    "smoking": {"job": "fish", "clue": "a fish left hanging in the smoke of the fire was still good to eat ten days later", "what": "hang meat and fish in smoke so they keep far longer", "name": "smoking", "at": "fire", "tries": 3},
    "pots": {"job": "fish", "clue": "a lump of river clay by the fire had gone as hard as stone", "what": "shape river clay and bake it into pots that keep food dry", "name": "fired pots", "at": "fire", "tries": 5},
    "seed": {"job": "farm", "clue": "the plants grown from the fattest seeds stood taller than the rest", "what": "keep back only the best seed for sowing", "name": "saving the best seed", "at": "field", "tries": 4},
    "manure": {"job": "farm", "clue": "the crop was greenest where the sheep had been", "what": "spread sheep dung on the fields so more grows", "name": "manuring", "at": "field", "tries": 4},
    "turns": {"job": "farm", "needs": ["manure"], "clue": "wheat did better where roots had grown the year before", "what": "grow a different crop on each field every year", "name": "rotating crops", "at": "field", "tries": 6},
    "weir": {"job": "fish", "clue": "fish were caught behind a fallen branch when the water dropped", "what": "weave a fence of sticks that traps fish in the shallows", "name": "fish trap", "at": "river", "tries": 4},
    "snares": {"job": "forage", "clue": "a rabbit had strangled itself in a loop of bramble", "what": "set loops of cord on rabbit runs, even in winter", "name": "loop snares", "at": "woods", "tries": 4},
    "willow": {"job": "forage", "clue": "chewing willow bark took an ache away", "what": "brew willow bark to bring down a fever", "name": "willow tea", "at": "hearth", "tries": 5},
    "birthing": {"job": "home", "clue": "mothers who squatted and were kept warm seemed to have an easier birth", "what": "turn a badly lying baby and keep mother and child from harm", "name": "midwifery", "at": "hearth", "tries": 6},
    "leaven": {"job": "home", "clue": "old dough had bubbled up and made the bread light", "what": "keep a sour dough alive so the same grain makes more bread", "name": "sourdough", "at": "hearth", "tries": 3},
    "ale": {"job": "home", "needs": ["pots"], "clue": "wet grain forgotten in a pot had turned into something that makes you tipsy", "what": "brew grain into ale", "name": "ale", "at": "hearth", "tries": 4},
    "cheese": {"job": "home", "clue": "sheep's milk carried in a skin had set into something firm and sour", "what": "turn sheep's milk into cheese that keeps", "name": "cheese", "at": "hearth", "tries": 4},
    "cloaks": {"job": "home", "clue": "wool rolled between wet hands had matted into a thick cloth", "what": "make thick felted cloaks that keep out the winter", "name": "felt cloaks", "at": "hearth", "tries": 4},
    "joints": {"job": "build", "clue": "two beams notched to fit held without any binding", "what": "cut timbers to lock together so houses go up faster", "name": "locking joints", "at": "workshop", "tries": 5},
    "stilts": {"job": "build", "clue": "rats never reached the sack that hung clear of the floor", "what": "raise the grain floor on capped posts so rats can't reach it", "name": "the rat-proof floor", "at": "workshop", "tries": 4},
    "yoke": {"job": "wood", "clue": "a load balanced on both ends of a pole felt half as heavy", "what": "carry with a shaped pole across the shoulders", "name": "the shoulder pole", "at": "workshop", "tries": 3},
    "sinew": {"job": "hunt", "clue": "dried deer sinew sprang back harder than any wood", "what": "back a bow with sinew so it shoots harder", "name": "the sinew bow", "at": "workshop", "tries": 5},
    "charcoal": {"job": "wood", "clue": "wood that had smouldered under turf burned far hotter afterwards", "what": "burn wood slowly under earth to make a much hotter fuel", "name": "charcoal", "at": "woods", "tries": 4},
    "smelting": {"job": "craft", "needs": ["charcoal"], "clue": "a green stone in the hottest part of the fire had left a bead of red metal", "what": "melt green stones into copper", "name": "copper", "at": "workshop", "tries": 6},
    "tools": {"job": "craft", "needs": ["smelting"], "clue": "a hammered copper edge bit deeper than stone and could be sharpened again", "what": "make copper axes, sickles and saws", "name": "copper tools", "at": "workshop", "tries": 6},
    "tally": {"job": "home", "clue": "a knot tied for each sack still told the right number a month later", "what": "keep count of the stores with knotted cords that anyone can check", "name": "counting cords", "at": "hearth", "tries": 3},
    "coldlight": {"job": "explore", "place": "glowing relic", "clue": "a chip that had fallen from the glowing relic still shone, with no heat at all", "what": "get light without fire from a chip of the old relic", "name": "cold light", "at": "fire", "tries": 8},
}


class Knowhow:
    def setup_knowhow(self):
        self.lore, self.lore_log, self.clue_rate = {}, [], .0011

    def new_skills(self, p, t=0):
        r, main = self.r, ROLE_SKILL[p.role]
        years = min(1, max(0, (p.age - 10) / 22))
        p.skills = {k: 0 if p.child else round(min(.9, (r.uniform(.45, .7) if k == main else r.uniform(.12, .32)) * (.5 + .7 * years)), 3) for k in SKILLS}
        p.knows, p.clues, p.master, p.shares, p.practised = {}, {}, None, {}, {}
        p.tongues = {} if p.age < 1 else {RACES[p.race]["tongue"]: min(1.0, .25 + p.age * .15)}
        for k, v in p.skills.items():
            if v >= .1:
                self.note("skill", t, p.id, skill=k, level=round(v, 2))
        for k, v in p.tongues.items():
            self.note("tongue", t, p.id, tongue=k, level=round(v, 2))

    def eff(self, p, k):
        """How well someone does a job: their own knack, times what they've learned."""
        return p.skill * (.72 + .7 * p.skills[k]) * self.vigour(p)

    def note(self, k, t, who, **rest):
        self.lore_log.append({"k": k, "t": round(t, 2), "who": who, **rest})

    def raise_skill(self, p, k, by, t):
        old = p.skills[k]
        p.skills[k] = min(1, old + by)
        if int(p.skills[k] * 10) != int(old * 10):
            self.note("skill", t, p.id, skill=k, level=round(p.skills[k], 2))

    def practise(self, p, job, t):
        """A stint of work teaches a little, and much more beside somebody better. It is also when odd things get noticed."""
        k = {"plant": "farm", "harvest": "farm", "tend": "farm", "clear": "farm", "forage": "forage", "fish": "fish", "hunt": "hunt", "wood": "wood", "build": "build", "craft": "craft", "mine": "craft"}.get(job)
        if k and p.practised.get(k) != self.day:
            p.practised[k] = self.day
            best = max((q.skills[k] * self.understands(p, q) for q in self.alive() if q is not p and (q.home == p.home or q.id == p.master or abs(q.x - p.x) < 6 and abs(q.y - p.y) < 6)), default=0)
            lead = max(0, best - p.skills[k])
            self.raise_skill(p, k, (.004 * (1 - p.skills[k]) + .02 * lead) * (1.5 if p.age < 25 else 1), t)
        self.notice(p, k or {"explore": "explore", "potter": "home"}.get(job), t)

    # ---- discoveries ------------------------------------------------------------------------------------------
    def notice(self, p, job, t):
        if p.child or len(p.clues) >= 2:
            return
        for key, d in TREE.items():
            if d["job"] != job or key in p.knows or key in p.clues or not all(n in p.knows for n in d.get("needs", ())):
                continue
            if d.get("place") and not (d["place"] in p.places and not p.places[d["place"]]["by"]):
                continue
            if key == "smelting" and not any(self.objects[i]["k"] == "copper ore" and p.seen >> (int(self.objects[i]["y"]) * 176 + int(self.objects[i]["x"])) & 1 for i in self.ores):
                continue
            once = 1.6 if key in self.lore else 1  # half-remembered things come back more easily
            if self.r.random() < self.clue_rate * once * (3 if d.get("place") else 1) * (1.6 if "curious" in p.nature or "learn" in p.nature else 1):
                p.clues[key] = {"day": self.day, "tries": 0}
                self.remember(p, t, f"{p.name} noticed that {d['clue']}.", 4, key="clue " + key)
                self.note("clue", t, p.id, what=key, text=d["clue"])
                if not self.model and self.r.random() < .75:
                    p.plan = {"do": "try", "who": None, "about": d["clue"], "days": 6, "until": self.day + 8, "tries": 0}
                return

    def try_place(self, p, at):
        if at == "workshop":
            return self.item_spot(self.buildings[7], ("anvil", "workbench with tools"))
        if at == "hearth":
            return self.item_spot(self.buildings[p.home], ("stone hearth with a fire",))
        if at == "field":
            f = self.r.choice([f for f in self.fields if f["stage"] != 5])
            return f["x"] + .5, f["y"] + .95
        if at == "river":
            y = int(self.fire[1] + self.r.uniform(-8, 14))
            return next((x for x in range(int(self.world["river"][y]) - 8, 170) if self.terrain[y][x + 1] == 1), int(self.fire[0]) + 20) + .6, y + .6
        if at == "woods":
            got = self.near_objects(p, ("oak", "birch", "pine"), 1)
            if got:
                return self.beside(self.objects[got[0]])
        return self.fire[0] + 2.2, self.fire[1] + 1.2

    def do_try(self, p, end, low):
        """Work on something half-noticed. Most tries fail."""
        if not p.clues:
            return False
        about = (p.plan or {}).get("about", "").lower()
        words = {w for w in about.split() if len(w) > 3}
        key = max(p.clues, key=lambda k: (sum(w in TREE[k]["clue"] for w in words), -p.clues[k]["day"]))
        d, c = TREE[key], p.clues[key]
        why = f"Trying something out, because {d['clue']}"
        if not (yield from self.go(p, *self.try_place(p, d["at"]), why)):
            return False
        yield from self.stay(p, max(p.t + .5, min(end, p.t + 3.5)), "craft", why)
        c["tries"] += 1
        skill = {"home": "craft", "explore": "craft"}.get(d["job"], d["job"])
        if self.r.random() < 1 / d["tries"] * (.6 + p.skills[skill]):
            del p.clues[key]
            if p.plan and p.plan["do"] == "try":
                p.plan = None
            self.found(p, key, p.t)
        elif c["tries"] >= d["tries"] * 2.5:
            del p.clues[key]
            if p.plan and p.plan["do"] == "try":
                p.plan = None
            self.remember(p, p.t, f"{p.name} tried again and again, because {d['clue']}, but nothing came of it.", 3)
            self.note("gaveup", p.t, p.id, what=key)
        return True

    def found(self, p, key, t):
        """Someone has worked a thing out. They name it, and decide who may learn it."""
        d, again = TREE[key], key in self.lore
        name, keep = d["name"], "everyone"
        others = [q for q in self.alive() if key in q.knows]
        if self.model and not others:
            got = self.model.ask([(self.system, self.person_card(p, t) + f"\n\nAfter many tries you have worked out how to {d['what']}. As far as you know, nobody here has ever done this.\nReply with JSON: "
                                   '{"thought": what goes through your mind, 1-2 sentences; "name": the short plain name you give this, 1-4 words; "share": "everyone", "family" or "nobody", for who you are willing to teach; "remember": one sentence, third person with names}' + self.ref() + "\nKIND:name", "low", self.check_name)])[0]
            if got:
                name, keep = got["name"], got["share"]
                self.remember(p, t, got["remember"] or f"{p.name} worked out how to {d['what']}.", 5, secret=keep == "nobody")
                self.log.append({"k": "thought", "t": round(t, 2), "who": p.id, "kind": "discovery", "cause": f"Worked out how to {d['what']}", "thought": got["thought"], "do": "nothing", "with": None, "about": ""})
        if others:
            name = self.lore[key]["name"]
        elif not again or self.lore[key]["lost"] is not None:
            self.lore[key] = {"name": name, "by": p.id, "day": self.day, "lost": None}
            self.note("find", t, p.id, what=key, name=name, desc=d["what"], again=again)
            self.event(t, f"{p.name} works out how to {d['what']}{', which had been forgotten' if again else ''}, and calls it {name}.", 4, (p.x, p.y), (p.id,))
        self.learn(p, key, t, None)
        p.shares[key] = keep

    def check_name(self, d):
        from mind import text
        n, th = text(d.get("name"), 40).strip(" .\"'"), text(d.get("thought"), 400)
        return {"name": n[0].lower() + n[1:], "thought": th, "share": d.get("share") if d.get("share") in ("everyone", "family", "nobody") else "everyone", "remember": text(d.get("remember"), 260)} if n and th else None

    def learn(self, p, key, t, src):
        p.knows[key] = self.day
        p.clues.pop(key, None)
        self.note("know", t, p.id, what=key, src=src.id if src else None)

    def can(self, key):
        """Whether anyone here is able to do this today."""
        return any(key in p.knows and not p.child and not p.ill for p in self.alive())

    def pass_on(self, a, b, t, chance=1.0):
        """a shows b something they know, if they are willing and can make themselves understood."""
        if b.age < 9:
            return None
        kin = b.home == a.home or b.id in a.parents or a.id in b.parents or a.partner == b.id
        for key in a.knows:
            if key in b.knows or not all(n in b.knows for n in TREE[key].get("needs", ())):
                continue
            keep = a.shares.get(key, "everyone")
            if keep == "nobody" or keep == "family" and not kin:
                continue
            odds = chance if chance >= 1 else chance * (4 if kin else 3 if b.master == a.id else 1.6 if b.role == a.role else 1)
            if self.r.random() < odds * self.understands(a, b):
                self.learn(b, key, t, a)
                self.remember(b, t, f"{a.name} showed {b.name} how to {TREE[key]['what']}.", 3, about=[a.id])
                return key
        return None

    def forget_dead(self, p, t):
        for key in p.knows:
            if self.lore[key]["lost"] is None and not any(key in q.knows for q in self.alive()):
                self.lore[key]["lost"] = self.day
                self.note("lost", t, p.id, what=key)
                self.event(t + .05, f"{p.name} was the last person who knew {self.lore[key]['name']}. Nobody left knows how to {TREE[key]['what']}.", 4, p.bed)
        for tongue in p.tongues:
            if p.tongues[tongue] >= .7 and not any(q.tongues.get(tongue, 0) >= .7 for q in self.alive()):
                self.note("silent", t, p.id, tongue=tongue)
                self.event(t + .06, f"{p.name} was the last person who spoke {TONGUES[tongue]['name']}.", 4, p.bed)

    # ---- learning a trade -------------------------------------------------------------------------------------
    def apprentices(self, t):
        """Children near working age attach themselves to somebody whose work they like."""
        for p in self.alive():
            if p.master and not next(q for q in self.people if q.id == p.master).alive:
                p.master = None
            if p.master or not RACES[p.race]["grown"] - 3 <= p.age < RACES[p.race]["grown"]:
                continue
            able = [q for q in self.alive() if not q.child and q is not p and max(q.skills.values()) > .4 and self.understands(p, q) > .3 and q.master != p.id]
            if not able:
                continue
            best = max(able, key=lambda q: p.bonds.get(q.id, [0])[0] + max(q.skills.values()) * 3 + (2 if q.id in p.parents else 0) + self.r.random() * 3)
            self.apprentice(p, best, t)

    def apprentice(self, p, q, t):
        p.master = q.id
        k = max(q.skills, key=q.skills.get)
        self.note("master", t, p.id, to=q.id, skill=k)
        self.event(t, f"{p.name} begins to learn {SKILLS[k]} from {q.name}.", 2, q.bed, (p.id, q.id))

    # ---- languages ------------------------------------------------------------------------------------------------
    def lingua(self, a, b):
        """The tongue two people get by in, and how well the weaker of them knows it. With nothing in common, each uses their own."""
        both = [(min(a.tongues[k], b.tongues[k]), k) for k in a.tongues if k in b.tongues]
        return max(both, default=(0, None))

    def understands(self, a, b):
        if a.race == b.race and a.age > 5 and b.age > 5:
            return 1.0
        return max(.1, self.lingua(a, b)[0])

    def own(self, p):
        return max(p.tongues, key=p.tongues.get) if p.tongues else RACES[p.race]["tongue"]

    def pick_up(self, p, tongue, rate, t):
        old = p.tongues.get(tongue, 0)
        if old >= 1:
            return
        p.tongues[tongue] = min(1.0, old + rate * (1 - old) * (3.2 if p.age < 12 else .5 if p.frail else 1) + (.004 if p.age < 12 else 0))
        if p.tongues[tongue] > .97:
            p.tongues[tongue] = 1.0
        if int(p.tongues[tongue] * 10) != int(old * 10):
            self.note("tongue", t, p.id, tongue=tongue, level=round(p.tongues[tongue], 2))

    def chatter(self, p, q, t):
        """Everyday words rub off on people, at most once a day for each tongue."""
        level, tongue = self.lingua(p, q)
        for a, b in ((p, q), (q, p)):
            hear = tongue if level >= .3 else self.own(b)
            if b.tongues.get(hear, 0) > .5 and a.heard_today.get(hear) != self.day:
                a.heard_today[hear] = self.day
                self.pick_up(a, hear, .016, t)

    def names_known(self):
        return {q.name for q in self.people} | {self.town, "Alderford", "Harrow", "Vale", "Karn", "Durra"}

    def spoken(self, p):
        return ", ".join(f"{TONGUES[k]['name']} ({fluency(v)})" for k, v in sorted(p.tongues.items(), key=lambda c: -c[1]) if v > .05)
