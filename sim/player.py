"""Somebody at the keyboard, inside the village: as a traveller of their own, or in the place of a villager.
A traveller walks, sees and talks like anyone else, but the village's own rules (meals, illness, love, work) leave them alone.
A villager who is taken over stays part of the village. They still eat, age and fall ill, and keep their own mind. Only what they do is no longer up to them."""
import hashlib
import math
import re
import time
from drive import CALLED, DRIVE, Life
from force import GRIP
from lay import way
from goods import TOOLS, counted
from labels import BUSHES, GONE, NEEDS, TREES
from mind import FEEL, OWN_SECRET, SYSTEM, text
from pack import BAGS, FOOD
from peoples import RACES, hears
from village import Person, Village, DAY, YEAR
from structures import USES
from world import ROAD, SHALLOW

ORDERS = """You turn what somebody asks of their character into steps. The character lives in a small village long ago. What is written below is everything the character knows.
Rules:
- One step for each thing that was asked, in the same order, at most 6. Then stop. What people answer, and what might be useful afterwards, is not your business.
- Every step does its own walking. To speak to somebody, hand them something, or work on something, use that step straight away. A step "go" is only for when they asked to go or come somewhere, or to somebody.
- Use only people and places that are written below.
- They can only give away or unload what they carry by then. If they don't have it, the step before is to take it.
- Usually nothing is missing. But if they name a person or a place that is written nowhere below, the character doesn't know where that is. Name it in "missing". Then the steps are only: walk to where people live, and ask there.
- If it can't be done at all, give no steps and say why in "note".
What the steps mean:
""" + "\n".join(l for l in DRIVE.split('What the choices for "do" mean:\n')[1].split("\nReply with")[0].split("\n") if not l.startswith("- on:")) + """
Reply with one JSON object and nothing else:
{"finished": true if all they asked for stands under DONE SO FAR, otherwise false, "steps": [{"do": one of the steps they can use now, "target": who or what they do it to, or null, "what": see above, or null, "loud": "quiet", "normal" or "shout", "hours": how long, 0.25 to 4}], "missing": null, or what has to be found out before the rest can be done, @UNSAID@"note": null, or one short sentence on why it can't be done}"""
SILENT = """- The character never speaks. Whenever they asked to tell, ask, greet, thank or answer somebody, leave that out of the steps and write it in "unsaid". It isn't written down or passed on in any other way either. There may be no steps left at all.
"""
UNSAID = '"unsaid": null, or who still has to be told or asked what, '
ALOUD, HUSHED = ORDERS.replace("@UNSAID@", ""), ORDERS.replace("@UNSAID@", UNSAID).replace("What the steps mean:\n", SILENT + "What the steps mean:\n").replace(re.search(r"- say: .*\n", ORDERS)[0], "")
WENT_WRONG = re.compile(r"couldn't|don't know how|isn't there|isn't in the village|nothing you could do|found no way|didn't work out|is asleep|is dead|nothing to eat|nothing to give|wasn't right|too busy|didn't stay")

REACH, PART, CRAWL = 4.2, 6.5, 1.5  # tiles to start talking, tiles that end a talk, most hours two villagers stand talking


def guest_counts(name):
    """The same as in Village, but with the player included among the living."""
    base = getattr(Village, name)

    def f(self, *a, **k):
        old, self.counting = self.counting, True
        try:
            return base(self, *a, **k)
        finally:
            self.counting = old
    return f


class LiveVillage(Village):
    """A village that runs against a clock. host is the program that keeps the time; without one it behaves like any other season."""
    real_time, me, counting, open = True, None, False, ()

    near, person_card, give_bed, witness, menu = (guest_counts(n) for n in ("near", "person_card", "give_bed", "witness", "menu"))
    act_job, spread, find_place = (guest_counts(n) for n in ("act_job", "deliver", "find_place"))

    def alive(self):
        return [p for p in self.people if p.alive and not p.wild and (self.counting or not p.player)]

    @property
    def player(self):
        p = self.by_id(self.me)
        return p if p and p.alive else None

    @property
    def guest(self):
        """The player's own traveller, if they have walked in."""
        return next((p for p in self.people if p.player and p.alive), None)

    def driven(self, p):
        """A villager the player has taken over."""
        return self.host is not None and p.id == self.me and not p.player and not self.led(p)

    def answering(self, L):
        return self.host is not None and self.me in L.listen and self.host.typing > time.time()

    def beat(self):
        return max(.004, (self.host.rate or 1 / self.host.hour) * .9) if self.host else .04

    def hurry(self, p):
        me = self.player if self.host else None
        if not me or not self.drive or not self.host.rate or self.host.tied or math.dist((p.x, p.y), self.at(me, self.host.now)[:2]) > 45:
            return 1
        return max(1, min(3, 1 / self.host.hour / self.host.rate))

    def yours(self, p):
        return (p.player or self.driven(p)) and not self.led(p)

    yours_now = yours

    # ---- taking someone over ----------------------------------------------------------------------------
    def take_over(self, q, t):
        """Step into a villager. Returns why not, if it can't be done now."""
        if not q or not q.alive or q.player or q.wild:
            return "There's nobody there to take over."
        if q.age < 4:
            return f"{q.name} is too young."
        if q.id == self.me:
            return f"You already are {q.name}."
        if any(q in c["speakers"] for c in self.open if c is not self.chat):
            return f"{q.name} is in the middle of a conversation. Try again when it's over."
        self.end_chat("")
        self.let_go(t)
        self.halt(q, t, "")
        L = self.legs[q.id]
        n = next(i for i in range(len(L) - 1, -1, -1) if L[i][2] == "talk" and L[i][4] == "")
        q.x, q.y = L[n][3]
        L[n:] = [[round(t, 3), round(t, 3), "stand", [q.x, q.y], "Standing"]]
        if not self.cost[int(q.y)][int(q.x)]:
            q.x, q.y = self.door_of(self.buildings[q.home])
        q.t, q.busy, q.moving, q.told = t, -1, False, None
        if self.meeting and self.meeting["by"] == q.id:
            self.meeting = None
        me = self.guest
        if me:  # one body at a time: the traveller is simply gone
            self.event(t, f"{me.name} is gone. Nobody saw them leave.", 2, (me.x, me.y), (me.id,))
            me.alive, me.left, me.moving = False, round(t, 2), False
        self.me, self.since, self.thinking = q.id, t, None
        L = self.lives.get(q.id) if self.lives else None
        if L:  # whatever they were doing or making up their mind about is off
            self.drop(L)
            if L.gen:
                L.gen.close()
            L.gen, L.listen, L.mull, L.urgent, L.done, L.job, L.doing, L.aside, L.late, L.choice = None, None, False, False, False, "", "", False, False, None
            self.answered(q, t)
            self.turn_at(q, L)
        self.log.append({"k": "taken", "t": round(t, 2), "who": q.id, "on": True})
        self.wonder()

    def let_go(self, t):
        """Give a villager back to themselves. They pick up the rest of the day from wherever they were left."""
        self.stop_plan(t)
        self.scheme = None
        q = self.by_id(self.me)
        if not q or q.player:
            return
        self.lay_down(q, t)
        self.me, self.thinking = None, None
        self.log.append({"k": "taken", "t": round(t, 2), "who": q.id, "on": False})
        if not q.alive:
            return
        q.t, q.busy, q.moving, t0 = t, -1, False, self.day * DAY
        if t - self.since > .4:
            self.remember(q, t, f"{q.name} did things on a whim for a few hours, and can't quite say why.", 3)
        L = self.lives.get(q.id) if self.lives else None
        if L:
            self.jot(L, t, "For a while you did things on a whim, and you can't quite say why.")
            self.mull(q, L)
        elif self.today:
            n = next((n for n, (p, _) in self.today.items() if p is q), None)
            if n is not None:
                self.today[n] = (q, self.carry_on(q, t0, self.weather["sky"]))

    def carry_on(self, p, t0, sky):
        h = p.t - t0
        if h < 5 or h > 20.4 or p.ill or p.infant or p.health < 35:
            yield from self.go(p, *p.bed, "Going to bed")
            yield from self.stay(p, t0 + (5.5 if h < 5 else DAY), "sleep", "Asleep at home")
        if p.t - t0 < 8.5:
            yield from self.live(p, t0, sky)
        elif p.t - t0 < 20.4:
            yield from self.daytime(p, t0, sky)

    # ---- the mind of the one taken over ---------------------------------------------------------------------
    thinking, since = None, 0.0

    def wonder(self):
        """Ask them what is going through their mind, here and now."""
        p = self.by_id(self.me)
        if p and self.driven(p) and not (self.thinking and self.thinking["asking"]):
            old = self.thinking["text"] if self.thinking else ""
            self.thinking = {"text": old, "t": self.host.now, "asking": True}
            self.host.spawn(self.ponder, p, self.host.now)

    def ponder(self, p, t):
        close, L = [q for q, *_ in self.near(p.x, p.y, t, 12, (p.id,))], self.lives.get(p.id) if self.lives else None
        about = f"You are {self.place_name(p.x, p.y)}. " + (f"You can see {', '.join(q.name for q in close[:8])}." if close else "Nobody else is near.")
        last = self.said_last
        if last and p in last["speakers"] and last["lines"] and t - last["t"] < 6:
            about += f" A little earlier you talked with {next(q.name for q in last['speakers'] if q is not p)}:\n{self.said_to(p, last['lines'][-6:], None)}"
        if L and (L.diary or L.news):
            about += "\nToday so far:\n" + "\n".join(f"- {w}" for w in [w for _, w in L.diary] + L.news)
        mine = self.thinking
        got = None
        try:
            got = self.model.ask([(SYSTEM, self.person_card(p, t, close[:3]) + f"\n\n{about}\nStop for a moment. What is going through your mind right now? Be honest, nobody can hear you."
                                   + '\nReply with JSON: {"thought": 2-4 short sentences, in the first person, with what matters most to you at this moment}' + self.ref() + "\nKIND:think", "low", self.check_think)], urgent=True)[0]
        finally:
            mine["asking"] = False
        if got:
            mine.update(text=got["thought"], t=t)
            self.log.append({"k": "think", "t": round(t, 2), "who": p.id, "thought": got["thought"]})

    def check_think(self, d):
        t = text(d.get("thought"), 500)
        return {"thought": t} if t else None

    # ---- speech and fists, when everyone decides for themselves -------------------------------------------------
    feed, idea = (), None

    def told(self, p, t, what, line, urgent):
        """Something the player hears, sees or feels. A villager who is taken over notices it too."""
        self.note_down({"t": round(t, 3), **line} if line else {"t": round(t, 3), "text": what, "big": urgent})
        L = self.lives.get(p.id) if self.lives else None
        if L:
            L.news = [*L.news, what][-14:]

    def note_down(self, row):
        self.fed = getattr(self, "fed", 0) + 1
        self.feed = [*self.feed, {"n": self.fed, **row}][-60:]

    def speak(self, words, to, loud, t):
        """The player says something, to one person or to everyone in earshot."""
        me = self.player
        if not self.lives:
            return "The village is only just waking up. Try again in a moment."
        q = self.by_id(to) if to else None
        if q and (not q.alive or q is me):
            q = None
        was, self.idea = (me.t, me.x, me.y), None
        me.x, me.y, _ = self.at(me, t)
        me.t = t
        self.note_down({"t": round(t, 3), "who": me.id, "to": q.id if q else None, "say": words, "loud": loud, "thought": "", "in": None})
        asked = self.spread(me, q, words, loud)
        if self.led(me):  # they are on their way somewhere, and carry on
            me.t, me.x, me.y = was
        L = self.lives.get(me.id)
        if L:
            self.jot(L, t, f'You said to {q.name if q else "everyone in earshot"}: "{words}"')
        if q and q not in asked:
            x, y, act = self.at(q, t)
            return f"{q.name} is asleep." if act == "sleep" else f"{q.name} is too far away to hear you. Shout, or go closer."
        if not asked:
            return "Nobody is close enough to hear you."

    def beside_building(self, p, b):
        return b["x"] - 1.5 < p.x < b["x"] + b["w"] + 1.5 and b["y"] - 1.5 < p.y < b["y"] + b["d"] + 2.5

    def hands(self, t):
        """What the player can do with their pack here and now: what, with what words, for whom, and how to say it on a button."""
        me = self.player
        if not me or not self.lives or self.led(me):
            return []
        has, out = self.pack(me), []
        food, wood = self.fed_for(me), has.get("wood", 0)
        if food:
            out.append(["eat", "", None, "Eat something"])
        q = min(((math.hypot(x - me.x, y - me.y), q) for q, x, y, _ in self.near(me.x, me.y, t, 3.4, (me.id,)) if q.age >= 4), key=lambda c: c[0], default=(0, None))[1]
        if q:
            if food:
                out.append(["give", "one day of food", q.id, f"Give {q.name} food for {'a day' if food >= 1 else 'less than a day'}"])
            if wood:
                out.append(["give", "one load of firewood", q.id, f"Give {q.name} firewood"])
            for k in [k for k in has if k not in FOOD and k not in BAGS and k != "wood"][:3]:
                out.append(["give", k, q.id, f"Give {q.name} {counted(k)}"])
            spare = next((k for k in ("backpack", "basket") if has.get(k)), me.bag)
            if spare:
                out.append(["give", spare, q.id, f"Give {q.name} your {'spare ' if has.get(spare) else ''}{spare}"])
        if o := self.offered(me, t):
            out.append(["agree", "", o["from"], f"Accept {self.by_id(o['from']).name}'s swap: {o['gives']} for {o['wants']}"])
        at = "granary" if self.beside_building(me, self.buildings[6]) else "home" if self.beside_building(me, self.buildings[me.home]) else ""
        if at:
            shelf = self.buildings[6 if at == "granary" else me.home].get("goods") or {}
            out += [["load", f"one {k} {at}", None, f"Take {counted(k)}"] for k in list(shelf)[:3] if shelf[k] >= .9 and self.room(me) >= self.weigh({k: 1})]
            out += [["unload", f"one {k} {at}", None, f"Leave {counted(k)} here"] for k in [k for k in has if k not in FOOD and k not in BAGS and k != "wood"][:3]]
            where = "the granary" if at == "granary" else "your shelves"
            if self.room(me) >= .3:
                out.append(["load", f"two days of food {at}", None, f"Take food for 2 days from {where}"])
                if at == "granary" and self.wood >= 1:
                    out.append(["load", "one load of firewood", None, "Take a load of firewood"])
            if food or wood:
                out.append(["unload", at, None, f"Leave {'all of it' if food and wood else 'your food' if food else 'your firewood'} in {where}" if at == "granary" or not wood else "Leave your food on your shelves"])
        return out

    def jobs(self, t):
        """The work within reach of the player's hands: what, on what, for how many hours, and how to say it on a button. It is done by the same rules as for everybody else."""
        me = self.player
        if not me or not self.drive or not self.lives or self.led(me) or self.captive(me, t) or me.age < 8:
            return []
        out, off = [], lambda q: math.hypot(q["x"] - me.x, q["y"] - me.y)
        if self.weather["sky"] not in ("storm", "blizzard"):
            plot = min((i for i, f in enumerate(self.fields) if f["stage"] in NEEDS and (f["stage"] or self.season == 0) and off(f) < 5), key=lambda i: off(self.fields[i]), default=None)
            if plot is not None:
                f = self.fields[plot]
                out.append(["farm", f"plot {plot + 1}", 1, {"harvest": f"Harvest the {f['crop']}", "plant": f"Sow {f['crop']}", "tend": f"Weed the {f['crop']}", "clear": "Clear the ground for sowing"}[NEEDS[f["stage"]]]])
            near = {}
            food = ("berry bush", "mushrooms") if self.season in (1, 2) else tuple(k for k in BUSHES if k not in ("berry bush", "oak"))
            for i, o in enumerate(self.objects):
                d = off(o)
                job = d < 4 and ("wood" if o["k"] in TREES else "forage" if o["k"] in food else "mine" if o["k"] == "iron ore" else None)
                if job and self.changed.get(i) not in GONE and i not in self.taken and self.known(me, o["x"], o["y"]) and d < near.get(job, (9, 0))[0]:
                    near[job] = d, i
            say = {"wood": "Cut down the {} and carry the wood back", "forage": "Look for food in the {}", "mine": "Break iron out of the rock"}
            out += [[job, f"{self.objects[i]['k']} {i + 1}", 1, say[job].format(self.objects[i]["k"])] for job, (_, i) in near.items() if job == "wood" or self.room(me) >= (1 if job == "mine" else .3)]
            y = int(me.y)
            if self.room(me) >= .3 and any(self.terrain[y][x] == SHALLOW for x in range(max(0, int(me.x) - 4), min(len(self.terrain[y]), int(me.x) + 5))):
                out.append(["fish", "right here", 1, "Fish for an hour"])
            site = next((b for b in self.buildings if b["p"] < 1 and self.beside_building(me, b)), None)
            if site:
                out.append(["build", f"{site['kind']} {site['id']}", 1, f"Work on the {site['kind']} ({round(site['p'] * 100)}% done)"])
        out += [["search", k, 1, f"Search {k}"] for _, k in self.ruins_here(me, 7) if not me.places[k].get("searched")][:1]
        bench = self.workbench(me)
        if bench and (self.beside_building(me, bench[1]) if bench[1] else math.dist(bench[0], (me.x, me.y)) < 3.5):
            has, begun = self.pack(me), list(me.half or {})
            for k in begun + [k for k in (*TOOLS, "spear", "sword", "shield", "bow", "backpack") if k not in begun and not has.get(k) and k not in me.arms and k != me.bag]:
                if len(out) < 9 and not self.no_metal(me, k):
                    out.append(["craft", k, 1 if k in begun else 2, f"Go on with {counted(k)}" if k in begun else f"Make {counted(k)}"])
        at = min(((math.hypot(x - me.x, y - me.y), k) for k, x, y, _ in self.usable() if USES[k][3] != "make"), default=(9, ""))
        if at[0] < 3.5:
            name, look = USES[at[1]][:2]
            out.append(["use", f"the {name}", 1, f"{name[0].upper()}{name[1:]}: {look}"])
        return out

    def do_job(self, do, what, t):
        """A button for work. Returns why not, if it can't be done."""
        me = self.player
        job = next((j for j in self.jobs(t) if j[0] == do and j[1] == what), None)
        if not job:
            return "You can't do that here any more."
        return self.take_orders(job[3], t, quiet=True, ready={"do": do, "who": None, "what": what, "loud": "normal", "hours": job[2], "thought": "", "aim": "", "goal": None, "remember": "", "feel": None})

    def by_hand(self, do, what, to, t):
        """The player does something with their pack. Returns why not, if it can't be done."""
        me = self.player
        if do not in ("eat", "give", "load", "unload", "agree"):
            return "You can't do that."
        if not self.lives:
            return "The village is only just waking up. Try again in a moment."
        at = "granary" if self.beside_building(me, self.buildings[6]) else "home" if self.beside_building(me, self.buildings[me.home]) else ""
        me.t = t
        if do == "agree":
            o = self.offered(me, t)
            if not o:
                return "The offer doesn't stand any more."
            q = self.by_id(o["from"])
            x, y, _ = self.at(q, t)
            if math.hypot(x - me.x, y - me.y) > 4 or not self.clear(me.x, me.y, x, y):
                return f"{q.name} is too far away. Go closer."
            how = self.swap(me, q, o, t)
        elif do == "eat":
            how = self.bite(me, t)
        elif do == "give":
            q = self.by_id(to)
            if not q or not q.alive or q is me:
                return "There's nobody there."
            x, y, _ = self.at(q, t)
            if math.hypot(x - me.x, y - me.y) > 4 or not self.clear(me.x, me.y, x, y):
                return f"{q.name} is too far away. Go closer."
            how = self.cannot_give(me, what) or self.hand_over(me, q, t, what)
        elif not at:
            return "You need to be at the granary or at home for that."
        elif do == "load":
            how = self.load_up(me, t, what, at == "home")
        else:
            how = self.unload(me, t, what if self.things_named(what, self.pack(me)) else "food" if at == "home" else "", at == "home")
        self.note_down({"t": round(t, 3), "text": how, "big": False})
        L = self.lives.get(me.id)
        if L:
            self.jot(L, t, how)

    def swing(self, to, t):
        """The player hits somebody."""
        me, q = self.player, self.by_id(to)
        if me and self.captive(me, t):
            return f"You can't fight: you are {self.plight(me, t)}."
        if not self.lives or not q or not q.alive or q is me:
            return "There's nobody there."
        x, y, _ = self.at(q, t)
        if math.hypot(x - me.x, y - me.y) > 2.4 or not self.clear(me.x, me.y, x, y):
            return f"{q.name} is out of reach."
        me.t = t
        self.note_down({"t": round(t, 3), "text": self.blow(me, q, t), "big": True})

    # ---- force, by the same rules as for everybody else ---------------------------------------------------------
    def placed(self, q):
        """Somebody else changed where the player is or what they can do, so the page starts again from here."""
        if self.host and q.id == self.me:
            if self.scheme and self.scheme["on"] and not q.led and self.captive(q, self.host.now):
                self.stop_plan(self.host.now, "You couldn't go on.")
            self.host.jump += 1

    def force_hands(self, t):
        """What the player can do by force here and now, like hands()."""
        me = self.player
        if not me or not self.drive or not self.lives or self.led(me):
            return []
        how = self.captive(me, t)
        if how:
            return [["struggle", "", None, {"held": "Struggle to get free", "tied": "Work at the ropes", "jail": "Work at the door"}[how]]] if how != "down" else []
        near = sorted((q for q, *_ in self.near(me.x, me.y, t, 3, (me.id,)) if q.age >= 4), key=lambda q: math.dist(self.at(q, t)[:2], (me.x, me.y)))
        mine = [q for q in self.bodies() if q.led == me.id or q.grip.get(me.id, -1) > t]
        jail, out = self.jail(), []
        for q in dict.fromkeys(mine + near[:1]):
            how, have, name = self.captive(q, t), q in mine, q.name
            if not how or how == "down" or how == "held" and not have:
                out.append(["stop", "", q.id, f"Help hold {name}" if how == "held" else f"Grab hold of {name}"])
            if self.can_tie(q, t):
                out.append(["tie", "", q.id, f"Tie {name} up"])
            if how == "tied":
                if q.led and jail and self.beside_building(me, jail):
                    out.append(["lock", "", q.id, f"Lock {name} in the jail"])
                out.append(["lead", "", q.id, f"Leave {name} here" if q.led == me.id else f"Take {name} with you"])
            if how in ("held", "tied"):
                out.append(["free", "", q.id, f"Untie {name}" if how == "tied" else f"Let go of {name}" if have else f"Pull them off {name}"])
            if self.helpless(q, t):
                armed = self.armed and self.armed[0] == q.id and t - self.armed[1] < 1
                out.append(["kill", "", q.id, f"Kill {name} now" if armed else f"Kill {name}"])
        x = next((q for q in near[:1] if q not in mine or self.helpless(q, t)), None) or next((q for q in mine if self.captive(q, t)), None)
        if x and not x.wild and (has := self.belongings(x)) != "nothing":
            out.append(["rob", "", x.id, f"Take everything from {x.name}: {has}" if self.captive(x, t) else f"Try to take something from {x.name}: {has}"])
        load = next((b for b in self.remains if b["by"] == me.id), None)
        for d, b in [(0, load)] if load else self.dead_here(me, 3)[:1]:
            if d < 3 and not mine:
                q, name = self.by_id(b["id"]), b["name"]
                looked = me.id in b.get("looked", ())
                if load:
                    out.append(["lay", "", q.id, f"Lay {name}'s body down"])
                else:
                    if not looked:
                        out.append(["look", "", q.id, f"Search {name}'s body"])
                    elif (has := self.belongings(q)) != "nothing":
                        out.append(["rob", "", q.id, f"Take everything from {name}'s body: {has}"])
                    out.append(["lift", "", q.id, f"Pick up {name}'s body"])
                out.append(["bury", "", q.id, f"Bury {name}"])
        if jail and self.beside_building(me, jail):
            out += [["free", "", q.id, f"Let {q.name} out of the jail"] for q in self.bodies() if q.cell == jail["id"]]
        return out

    armed = None  # whom the player is about to kill, and since when

    def by_force(self, do, to, t):
        """One of those. Returns why not, if it can't be done."""
        if not any(k == do and i == to for k, _, i, _ in self.force_hands(t)):
            return "You can't do that now."
        me, q = self.player, self.by_id(to) if to else None
        me.t = t
        if do == "struggle":
            if t - getattr(self, "tugged", -9) < (.04 if self.captive(me, t) == "held" else .2):
                return "You need a moment before you can try again."
            self.tugged, how = t, self.wriggle(me, t)
        elif do == "stop":
            how, _ = self.grab(me, q, t)
        elif do == "tie":
            how = self.bind(me, q, t)
        elif do == "lead":
            if q.led == me.id:
                self.break_off(me, t)
                how = f"You left {q.name} where they are, still tied up."
            else:
                self.still(q, t)
                q.led, how = me.id, f"You have {q.name} by the rope. They come along when you walk."
        elif do == "lock":
            self.cut(q, t)
            how = self.shut_in(me, q, t)
        elif do == "free":
            how = self.release(me, q, t)
        elif do == "rob" and q.alive:
            if t - getattr(self, "tugged", -9) < .08:
                return "You need a moment before you can try again."
            self.tugged, how = t, self.take_away(me, q, "everything", t)
        elif do in ("look", "rob"):
            how = self.rob(me, next(b for b in self.remains if b["id"] == to), "everything" if do == "rob" else "", t)
        elif do == "lift":
            next(b for b in self.remains if b["id"] == to).update(by=me.id)
            self.shift_dead(t)
            how = f"You picked up the body of {q.name}."
        elif do == "lay":
            self.lay_down(me, t)
            how = f"You laid down the body of {q.name}."
        elif do == "bury":
            return self.take_orders(f"Bury {q.name}", t, True, {"do": "bury", "who": q.name, "what": "", "loud": "normal", "hours": 4, "thought": "", "aim": "", "goal": None, "remember": "", "feel": None})
        elif self.armed and self.armed[0] == q.id and .12 < t - self.armed[1] < 1:
            self.armed, how = None, self.slay(me, q, t)
        elif self.armed and self.armed[0] == q.id and t - self.armed[1] < 1:
            return "You need a moment."
        else:  # everybody around gets a moment to step in, as with anybody else
            self.armed = (q.id, t)
            self.strike(q, t, f"{me.name} is about to kill you.")
            self.seen_fight(me, q, t, f"{me.name} stand over {q.name}, about to kill them", first=True)
            how = f"You stand over {q.name}. Everybody can see what you are about to do."
        self.note_down({"t": round(t, 3), "text": how, "big": True})
        L = self.lives.get(me.id)
        if L:
            self.jot(L, t, how)

    def hold_on(self, t):
        """The player keeps hold of whoever they grabbed as long as they stay close, and whoever they lead comes along."""
        me = self.player
        if not me or not self.drive or not self.lives:
            return
        if self.captive(me, t):
            self.lay_down(me, t)
        for q in self.bodies():
            if q.grip.get(me.id, -1) > t:
                if math.dist(self.at(q, t)[:2], (me.x, me.y)) < 2.8 and not self.captive(me, t):
                    q.grip = {**q.grip, me.id: t + GRIP}
                else:
                    self.loosen_grip(me, t)
            if q.led == me.id:
                d, legs = math.hypot(me.x - q.x, me.y - q.y), self.legs[q.id]
                if d > 1.5 and t > q.t:
                    x, y, last = me.x - (me.x - q.x) / d * 1.2, me.y - (me.y - q.y) / d * 1.2, legs[-1] if legs else None
                    if last and last[2] == "walk" and last[4].startswith("Being led") and t - last[1] < .1 and len(last[3]) < 200:
                        last[3] += [round(x, 2), round(y, 2)]
                        last[1] = round(t, 3)
                    else:
                        legs.append([round(q.t, 3), round(t, 3), "walk", [round(q.x, 2), round(q.y, 2), round(x, 2), round(y, 2)], f"Being led away by {me.name}"])
                    q.x, q.y, q.t = x, y, t
                elif t > q.t + .05:
                    legs.append([round(q.t, 3), round(t, 3), "stand", [round(q.x, 2), round(q.y, 2)], "Tied up"])
                    q.t = t

    def deliver(self, p, who, words, loud, thought=""):
        if self.led(p):  # the page shows what they say for the player
            self.note_down({"t": round(p.t, 3), "who": p.id, "to": who.id if who else None, "say": words, "loud": loud, "thought": "", "in": None})
        return self.spread(p, who, words, loud, thought)

    # ---- told what to do: Qwen works out the steps, and the character carries them out ------------------------
    scheme = None

    def led(self, p):
        return self.host is not None and p is not None and p.id == self.me and (p.led is not None or self.scheme is not None and self.scheme["on"])

    def take_orders(self, words, t, quiet=False, ready=None):
        """The player says in their own words what they want done. quiet: their character does it without a word, since the player wants to do the talking. ready: the one step it takes, when a button says it all."""
        p = self.player
        if not self.drive or not self.lives:
            return "The village is only just waking up. Try again in a moment."
        self.stop_plan(t)
        L = self.lives.get(p.id)
        if L is None or L.gone:  # travellers aren't part of the village's day, so they have none yet
            new = Life(False)
            new.token = L.token + 1 if L else 0
            L = self.lives[p.id] = new
        self.scheme = {"text": words, "steps": [], "at": 0, "asking": True, "on": False, "over": False, "note": "", "tries": 0, "more": False, "quiet": quiet}
        if ready:
            self.scheme.update(asking=False, on=True, one=True, mark="", steps=[{"c": ready, "label": words, "state": "next", "how": ""}])
            return self.next_step(p, L)
        self.host.spawn(self.work_out, p, L, self.scheme)

    def stop_plan(self, t, note="You stopped."):
        s, p = self.scheme, self.player
        if not s or s["over"]:
            return
        L = self.lives.get(self.me) if self.lives else None
        if s["on"] and p and L:
            L.listen = None
            self.hold(p, L, t)
            self.drop(L)
        for q in s["steps"]:
            if q["state"] == "now":
                q["state"] = "stopped"
        self.plan_over(p, L, note)

    def plan_over(self, p, L, note):
        s = self.scheme
        s.update(on=False, over=True, asking=False, note=note)
        if p:
            p.moving, p.haste = False, 1
        if L:
            L.gen, L.listen, L.quick, L.job = None, None, False, ""
            L.token += 1
            if p and self.driven(p):
                self.turn_at(p, L)
        self.host.jump += 1

    def heard_lately(self):
        """What the player's character has heard, said and seen in the last hours."""
        names = {q.id: q.name for q in self.people}
        return [r["text"] if r.get("text") else f'{"You" if r["who"] == self.me else names.get(r["who"], "Somebody")} said to {"you" if r["to"] == self.me else names.get(r["to"], "everyone")}: "{r["say"]}"' for r in self.feed if self.host.now - r["t"] < 12][-14:]

    def plan_job(self, p, L, s):
        t = self.host.now
        x, y, _ = self.at(p, t)
        sees = sorted(self.near(x, y, t, 24, (p.id,)), key=lambda q: math.hypot(q[1] - x, q[2] - y))
        lately = self.heard_lately()
        told = " ".join(lately + [m["text"] for m in p.mem])
        lines = self.brief(p, t, [q for q, *_ in sees[:9]]).split("\n")
        do = [k for k in self.choices(p, L, t, sees) if k not in ("on", "court", "accept", "play") and not (s.get("quiet") and k == "say")]
        do += [k for k in ("give", "put") if "take" in do and k not in do]  # they may load up first
        spots = {"the granary": self.door_of(self.buildings[6]), "the workshop": self.door_of(self.buildings[7]), "the village fire": self.fire}
        if self.fields:
            spots["the fields"] = (self.fields[0]["x"], self.fields[0]["y"])
        if any(i["k"] == "stone well" for i in self.items):
            spots["the well"] = self.find_place(p, "the well")
        if p.player:  # a traveller only knows who and what they have come across
            wide = len(self.cost[0])
            knows = [k for k, (a, b) in spots.items() if p.seen >> (int(b) * wide + int(a)) & 1 or k.split()[-1] in told.lower()]
            if "the granary" not in knows:
                do = [k for k in do if k not in ("take", "count")]
            close = {q.id for q, *_ in sees}
            met = [q.name for q in self.alive() if q is not p and (q.id in close or q.name in told)]
            lines = [f"People you know of: {', '.join(met) or 'nobody yet'}." if l.startswith("Others here:") else l for l in lines]
        else:
            knows = list(spots)
        far = lambda k: (lambda a, b: f"{k} ({round(math.hypot(a - x, b - y))} steps {way(a - x, b - y)})")(*spots[k][:2])
        out = ["\n".join(lines), "", f"NOW: {self.weather['sky']}. You are {self.place_name(x, y)}." + (f" You last heard the granary held {p.stores[0]} days of food." if p.stores else "") + f" {self.carrying(p)}",
               f"Places you know in the village: {', '.join([far(k) for k in knows] + ['your home'])}.",
               "You see: " + (", ".join(f"{q.name} ({self.sort_of(q)}, {max(1, round(math.hypot(a - x, b - y)))} steps {way(a - x, b - y)})" for q, a, b, _ in sees[:9]) or "nobody") + ".", *self.dead_news(p, t, do), *self.around(p, t)]
        if lately:
            out.append("LATELY:\n" + "\n".join(f"- {w}" for w in lately))
        out.append(f"WHAT THEY WANT DONE: {s['text']}")
        if s["at"]:
            out.append("DONE SO FAR:\n" + "\n".join(f"- {q['label']}: {q['how'] or 'done'}" for q in s["steps"][:s["at"]]) + "\nGive only the steps still to come. If all of it is done, it is finished and there are none.")
        if s.get("quiet"):
            out.append("The character doesn't speak. Whatever has to be said goes in \"unsaid\".")
        out.append("Steps they can use now: " + ", ".join(CALLED.get(k, k) for k in do) + "." + self.ref() + "\nKIND:order")

        def check(d):
            l = d.get("steps")
            if not isinstance(l, list) or not all(isinstance(q, dict) for q in l):
                return None
            got = [self.check_act(self.step_words(q), do) for q in l[:6]]
            if None in got:
                return None
            got = [c for c in got if not any(q["c"] and c["do"] == "say" == q["c"]["do"] and c["who"] == q["c"]["who"] and q["state"] == "done" for q in s["steps"][:s["at"]])]  # said once is enough
            over, untold = d.get("finished") is True and s["at"] > 0, text(d.get("unsaid"), 200) if s.get("quiet") else ""
            if s.get("quiet") and not untold and re.search(r"\b(tell|ask|say|answer|greet|thank|invite|warn|apolog\w+)\b", s["text"].lower()):
                untold = "it"  # the small model forgets this now and then, and the player would wait for words that never come
            return {"steps": [] if over else got, "more": bool(got) and not over and bool(text(d.get("missing"), 200)), "note": ("You still have to say it yourself, with /say" + (f": {untold.rstrip('.')}." if " " in untold else ".")) if untold else "" if got else text(d.get("note"), 200)}
        return HUSHED if s.get("quiet") else ALOUD, "\n".join(out), "none", check

    def work_out(self, p, L, s):
        s["asking"], job, got = True, self.plan_job(p, L, s), None
        s["mark"] = hashlib.md5((job[0] + job[1]).encode()).hexdigest()[:12]
        try:
            got = self.model.ask([job], urgent=True)[0]
        finally:
            s["asking"] = False
        if self.scheme is not s or s["over"] or not self.lives or self.lives.get(p.id) is not L or self.player is not p:
            return
        if not got:
            return self.plan_over(p, L, "Couldn't work out how to do that. Try saying it another way.")
        s["steps"] = s["steps"][:s["at"]] + [{"c": c, "label": self.step_label(c), "state": "next", "how": ""} for c in got["steps"]]
        s["more"], s["note"] = got["more"], got["note"]
        if not got["steps"]:
            return self.plan_over(p, L, got["note"] or ("Done." if s["at"] else "There's no way to do that right now."))
        s["on"] = True
        self.next_step(p, L)

    def next_step(self, p, L):
        s, now = self.scheme, self.host.now
        if now > p.t + .005:
            self.legs[p.id].append([round(p.t, 3), round(now, 3), "stand", [round(p.x, 2), round(p.y, 2)], "Working out what to do"])
            p.t = now
        if s["at"] >= len(s["steps"]):
            if s["more"] and s["tries"] < 3:
                s["tries"] += 1
                s["asking"] = True
                return self.host.spawn(self.work_out, p, L, s)
            return self.plan_over(p, L, s["note"] or "Done.")
        step = s["steps"][s["at"]]
        c, step["state"] = step["c"], "now"
        who = self.named(c["who"])
        self.log.append({"k": "act", "t": round(p.t, 3), "who": p.id, "ask": s["mark"], "do": c["do"], "thought": "", "args": {k: c[k] for k in ("who", "what", "loud", "hours") if c[k]}})
        L.act = s["mark"]
        L.listen, L.doing, L.gen = None, c["do"], self.carry_out(p, L, {**c, "who": who.name if who else c["who"]})
        self.turn_at(p, L)

    def finish(self, p, L, how):
        if not self.led(p):
            return super().finish(p, L, how)
        s = self.scheme
        L.gen, L.quick, L.job = None, False, ""
        if how:
            self.jot(L, p.t, how)
        self.came_of(p, L, p.t, how or "done")
        step, wrong = s["steps"][s["at"]], bool(how and WENT_WRONG.search(how.split(': "')[0]))
        step.update(state="failed" if wrong else "done", how=how or "")
        s["at"] += 1
        if s.get("one"):  # a button for one piece of work: nothing to think about, only to hear how it went
            return self.plan_over(p, L, "" if wrong else how or "Done.")
        if wrong and s["tries"] >= 3:
            return self.plan_over(p, L, how)
        if wrong:  # think again, knowing what went wrong
            s["steps"], s["more"] = s["steps"][:s["at"]], True
        self.next_step(p, L)

    @staticmethod
    def step_label(c):
        who, what, to = c["who"], c["what"], "everyone" if not c["who"] or c["who"].lower() == "everyone" else c["who"]
        work = {"farm": "Work in the fields", "forage": "Gather wild food", "fish": "Go fishing", "hunt": "Go hunting", "wood": "Cut wood", "build": "Help with the building", "craft": f"Make {what}" if what else "Mend tools", "mine": "Break iron ore", "watch": "Keep watch", "explore": "Go exploring", "try": "Follow up something odd"}
        if c["do"] in work:
            return f"{work[c['do']]} for about {c['hours']:g} hour{'' if c['hours'] == 1 else 's'}"
        return {"say": f'{"Shout" if c["loud"] == "shout" else "Say"} to {to}: "{what}"', "go": f"Go to {what or who or 'your home'}", "eat": "Eat something", "rest": "Sit down for a while", "join": f"Go along with {who}", "give": f"Give {who} {what or 'some food'}", "trade": f"Offer {who} a swap: {what}", "agree": "Accept the swap",
                "take": f"Load up: {what or 'food from the granary'}", "put": f"Unload {what or 'at the granary'}", "count": "Count what's in the granary", "teach": f"Teach {who}", "hit": f"Hit {who}", "stop": f"Grab {who} and hold on", "tie": f"Tie {who} up", "lock": f"Take {who} to the jail", "free": f"Set {who} free", "search": f"Search {who + chr(39) + 's body' if who else what or 'the ruins'}", "carry": f"Carry {who}'s body to {what}", "bury": f"Bury {who}", "kill": f"Kill {who}", "rob": f"Take {what or 'everything'} from {who} by force", "struggle": "Try to get loose", "run": f"Get away from {who}"}.get(c["do"], c["do"].capitalize())

    def plan_seen(self):
        """The plan, for the page."""
        s = self.scheme
        return s and {**{k: s[k] for k in ("text", "asking", "on", "over", "note")}, "steps": [{k: q[k] for k in ("label", "state", "how")} for q in s["steps"]]}

    def hint(self):
        """Ask the villager who is taken over what they would say themselves."""
        me, L = self.player, self.lives.get(self.me) if self.lives else None
        if me and L and not (self.idea and self.idea["asking"]):
            self.idea = {"n": getattr(self, "fed", 0), "asking": True, "say": "", "thought": "", "to": None}
            self.host.spawn(self.hint_now, me, L, self.idea)

    def hint_now(self, me, L, idea):
        me.t = self.host.now
        system, prompt, effort, _ = self.act_job(me, L)
        prompt = prompt[:prompt.rindex("Your choices now: ")] + "Your choices now: say." + self.ref() + "\nKIND:idea"
        try:
            got = self.model.ask([(system, prompt, effort, lambda d: self.check_act({**d, "who": d.get("target")}, ["say"]))], urgent=True)[0]
        finally:
            idea["asking"] = False
        if got:
            who = self.named(got["who"])
            idea.update(say=got["what"], thought=got["thought"], to=who.id if who else None)

    def near_minds(self, t):
        """Those close to the player who are making up their mind about something that just happened."""
        me = self.player
        return [p for i, L in self.lives.items() if L.mull and (L.urgent or L.late) and (p := self.by_id(i)).alive and math.dist((p.x, p.y), self.at(me, t)[:2]) < 14] if self.lives and me else []

    def suggest(self):
        """What would they say themselves? The player can use it, change it, or ignore it."""
        c, p = self.chat, self.player
        if c and p and self.driven(p) and not c["asking"] and not c["musing"]:
            c["musing"] = True
            self.host.spawn(self.muse, c, p)

    def muse(self, c, p):
        c["order"] = [None] * (len(c["lines"]) + 9)
        try:
            system, prompt, *rest = self.line_job(c, p)
            got = self.model.ask([(system, prompt.replace("\nKIND:line", "\nKIND:idea"), *rest)], urgent=True)[0]
        finally:
            c["musing"] = False
        if got and not c["over"]:
            c["idea"] = {"n": len(c["lines"]), "say": got["say"], "thought": got["thought"]}

    def inside(self):
        """Everything in the head of the one taken over, for the page. Nobody else's."""
        p = self.player
        if not p or p.player:
            return None
        names = {q.id: q.name for q in self.people}
        do = {"talk": "talk to", "court": "ask to share a life with", "give": "bring food to", "teach": "teach", "gather": "call everyone to the fire", "hoard": "take extra food in secret", "count": "count the granary", "try": "follow up something odd", "wood": "cut timber", "farm": "work the fields", "craft": "mend tools", "watch": "keep watch", "forage": "gather wild food", "fish": "go fishing", "hunt": "go hunting", "build": "help with the building", "explore": "go exploring"}
        return {"id": p.id, "nature": p.nature, "want": p.want, "fear": p.fear, "secret": OWN_SECRET.get(p.name, p.secret) if p.secret else None, "story": p.story,
                "plan": f"{do.get(p.plan['do'], p.plan['do'])} {names.get(p.plan.get('who'), '')}".strip() + (f", about {p.plan['about'].rstrip('.')}" if p.plan.get("about") else "") if p.plan else p.aim or None,
                "digest": p.digest and {k: p.digest[k] for k in ("story", "learned")},
                "goals": [g["what"] + (f" (for {g['for']})" if g["for"] else "") for g in p.goals],
                "body": "ill" if p.ill else "very hungry" if p.hunger > 45 else "hungry" if p.hunger > 15 else "weak" if p.health < 50 else "well", "think": self.thinking,
                "bonds": [[q.id, q.name, FEEL[f], why] for q, f, why in sorted(((q, *p.bonds[q.id]) for q in self.alive() if q.id in p.bonds), key=lambda b: -abs(b[1]))[:12] if f],
                "lost": [f"{q.name}{', ' + kin + ',' if kin else ''} died {when}." for q, kin, when, *_ in self.losses(p, p.t)] if self.drive else [],
                "mem": [[self.ago(m), m["text"], names.get(m["src"]) if m["src"] else None, m["w"]] for m in sorted(p.mem, key=lambda m: (m["old"], -m["t"]))]}

    # ---- coming and going --------------------------------------------------------------------------
    def join(self, name, sex, age, race, t, standing=""):
        """Walk in along the road, and be offered a bed in the house with the most room."""
        near = [q for q in self.reachable() if 15 < math.hypot(q[0] - self.fire[0], q[1] - self.fire[1]) < 22]
        built = lambda q: any(b["x"] - 3 < q[0] < b["x"] + b["w"] + 3 and b["y"] - 5 < q[1] < b["y"] + b["d"] + 3 for b in self.buildings)
        x, y = min(near, key=lambda q: (built(q), self.terrain[q[1]][q[0]] != ROAD, q[1], q[0]))
        folk = {}
        for q in self.alive():
            folk.setdefault(q.home, []).append(q)
        free = {h: len(self.sleepers(self.buildings[h])) - len(l) for h, l in folk.items() if self.buildings[h]["kind"] != "shelter" and any(not q.child for q in l)}
        home = max(free, key=lambda h: (free[h], -h))
        p = Person(f"p{len(self.people)}", name, sex, age, "god" if standing == "god" else "traveller", home, 1.0, race)
        p.player, p.dob, p.came, p.t, p.x, p.y, p.moving = True, t - (age + .5) * YEAR * DAY, round(t, 2), t, x + .5, y + .6, False
        self.new_mind(p)
        self.new_skills(p, t)
        self.pack(p)
        if p.tongues.get("vale", 0) < 1:
            p.tongues["vale"] = 1.0
            self.note("tongue", t, p.id, tongue="vale", level=1.0)
        p.seen, p.places, p.notes, p.stores, p.deer = 0, {}, {}, None, None
        self.people.append(p)
        self.legs[p.id], self.me = [[round(t, 3), round(t, 3), "stand", [round(p.x, 2), round(p.y, 2)], "Standing"]], p.id
        self.give_bed(p, t)
        for q in self.alive():
            q.bonds[p.id] = [0, f"a traveller who came to the village on day {self.day % 24 + 1} of this season, and is still a stranger"]
            if standing == "god":
                q.bonds[p.id] = [5, f"{name} is a god, standing here in a body like yours. You have seen the proof yourself, and so has everyone else"]
                self.remember(q, t, f"Today {name}, the god that everyone in {self.town} has prayed to all their lives, walked into the village in person. There is no doubt about it: the sky went bright, the fire rose without wood, and {name} knew every one of them by name.", 5, about=[p.id])
                self.remember(q, t, f"On the pass, when all seemed lost, everyone prayed to {name}, and the snow stopped at once and the way opened.", 5, about=[p.id], old=True)
            elif standing:
                q.bonds[p.id] = [2 if q.child else 3, f"{name} got people through the worst of it on the pass"]
                self.remember(q, t, f"On the pass, {name} went back twice for people who had fallen behind, and told everyone the truth when it was bad. {name} is somebody worth listening to.", 5, about=[p.id], old=True)
        host = [q.name for q in folk[home] if not q.child][:2]
        self.event(t, f"{name}, {'a god in human form' if standing == 'god' else 'who everyone knows from the pass' if standing else 'a traveller'}, walks into {self.town}. {' and '.join(host)} {'offer' if len(host) > 1 else 'offers'} them a bed.", 3, (p.x, p.y), (p.id,))
        self.look(p, p.x, p.y, t)
        return p

    def come_back(self, p, t):
        """The same traveller walks in again. Everyone remembers them, and they remember everyone."""
        near = [q for q in self.reachable() if 15 < math.hypot(q[0] - self.fire[0], q[1] - self.fire[1]) < 22]
        built = lambda q: any(b["x"] - 3 < q[0] < b["x"] + b["w"] + 3 and b["y"] - 5 < q[1] < b["y"] + b["d"] + 3 for b in self.buildings)
        x, y = min(near, key=lambda q: (built(q), self.terrain[q[1]][q[0]] != ROAD, q[1], q[0]))
        p.grip, p.tied, p.cell, p.led, p.down = {}, None, None, None, -1.0
        p.alive, p.left, p.t, p.x, p.y, p.moving = True, None, t, x + .5, y + .6, False
        self.legs[p.id], self.me = (self.legs.get(p.id) or []) + [[round(t, 3), round(t, 3), "stand", [round(p.x, 2), round(p.y, 2)], "Standing"]], p.id
        self.give_bed(p, t)
        self.event(t, f"{p.name} walks back into {self.town}.", 3, (p.x, p.y), (p.id,))
        self.look(p, p.x, p.y, t)

    def leave(self, t):
        self.let_go(t)
        p = self.guest
        if p:
            self.event(t, f"{p.name} says goodbye and leaves {self.town}.", 3, (p.x, p.y), (p.id,))
            self.break_off(p, t)
            self.loosen_grip(p, t)
            self.lay_down(p, t)
            p.alive, p.left = False, round(t, 2)

    def moved(self, x, y, moving, t):
        """The player is here now. Walking through walls or water is not on, and neither is walking off while somebody has hold of them."""
        p = self.player
        how = self.captive(p, t)
        if how == "jail":
            b = self.buildings[p.cell]
            if not (b["x"] < x < b["x"] + b["w"] and b["y"] < y < b["y"] + b["d"] - .9):
                return False
        elif how and math.hypot(x - p.x, y - p.y) > .02:
            return False
        if not (0 < x < len(self.cost[0]) and 0 < y < len(self.cost) and self.cost[int(y)][int(x)]):
            return False
        L, d, here = self.legs[p.id], math.hypot(x - p.x, y - p.y), [round(x, 2), round(y, 2)]
        last = L[-1] if L else None
        since, t = last[1] if last else round(t, 3), round(t, 3)
        if d > .02:
            if last and last[2] == "walk" and len(last[3]) < 200:
                last[3] += here
                last[1] = max(t, since)
            else:
                L.append([since, max(t, since), "walk", [round(p.x, 2), round(p.y, 2), *here], "Walking"])
        elif not moving:
            why = f"Talking with {self.chat['q'].name}" if self.chat else "Standing"
            if last and last[2] == "stand" and last[4] == why:
                last[1] = max(t, since)
            else:
                L.append([since, max(t, since), "stand", here, why])
        tile = (int(p.x), int(p.y)) != (int(x), int(y))
        p.x, p.y, p.t, p.moving = x, y, t, moving
        if tile:
            self.look(p, x, y, t)
        return True

    def at(self, p, t):
        if self.yours(p):
            return p.x, p.y, "walk" if p.moving else "stand"
        return super().at(p, t)

    # ---- being held up by a conversation ----------------------------------------------------------------
    def halt(self, p, t, why):
        """Stop someone where they are, even halfway along a path. What they were doing waits behind the talk."""
        L, t = self.legs[p.id], round(t, 3)
        x, y, act = self.at(p, t)
        i = max((n for n, l in enumerate(L) if l[0] <= t), default=-1)
        later, rest = L[i + 1:], []
        if i >= 0 and L[i][1] > t:
            cur = L[i]
            if cur[2] == "walk" and len(cur[3]) >= 4:
                q, gone = cur[3], (t - cur[0]) / max(1e-6, cur[1] - cur[0])
                pts = list(zip(q[::2], q[1::2]))
                seg = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
                d, k = gone * sum(seg), 0
                while k < len(seg) - 1 and d > seg[k]:
                    d -= seg[k]
                    k += 1
                spot = (round(x, 2), round(y, 2))
                rest = [[t, cur[1], "walk", [c for w in [spot, *pts[k + 1:]] for c in w], cur[4]]]
                cur[3] = [c for w in [*pts[:k + 1], spot] for c in w]
            else:
                rest = [[t, *cur[1:]]]
            cur[1] = t
        leg = [t, round(t + .06, 3), "talk", [round(x, 2), round(y, 2)], why]
        L[i + 1:] = [leg] + rest + later
        self.push_back(p, leg)
        return leg

    def push_back(self, p, leg):
        """Whatever comes after this leg starts when it ends. Walks move along; the rest is cut short."""
        L = self.legs[p.id]
        i = next((n for n, l in enumerate(L) if l is leg), None)
        if i is None:  # a new piece of the recording began in the meantime
            L.insert(0, leg)
            i = 0
        end, out = leg[1], []
        for l in L[i + 1:]:
            if l[2] == "walk":
                l[0], l[1] = end, round(end + l[1] - l[0], 3)
            elif l[1] > end + .001:
                l[0] = end
            else:
                continue
            end = l[1]
            out.append(l)
        L[i + 1:] = out
        p.t, p.busy = max(end, leg[1]), leg[1]

    def tick(self, t, ahead):
        """Keep everyone who is talking where they are for a little longer."""
        self.hold_on(t)
        p = self.player
        if p and not self.legs.get(p.id):  # a new piece of the recording has begun, and nobody else writes down where they are
            self.legs[p.id] = [[round(self.day * DAY, 3), round(t, 3), "sleep" if self.host.skip else "stand", [round(p.x, 2), round(p.y, 2)], "Asleep" if self.host.skip else "Standing"]]
        for c in list(self.open):
            if c["over"]:
                continue
            for p, leg in c["holds"]:
                if leg[1] < t + ahead and (c is self.chat or leg[1] - c["t"] < CRAWL):
                    leg[1] = round(t + ahead + .02, 3)
                    self.push_back(p, leg)
        c = self.chat
        if c and not self.player:
            self.end_chat("")
        elif c and math.hypot(c["q"].x0 - self.player.x, c["q"].y0 - self.player.y) > PART:
            self.end_chat("You walked away.")

    # ---- thinking while the day goes on ------------------------------------------------------------------
    def decide(self, who, jobs, t):
        """Nobody waits for anyone else's thoughts: people get up as usual, and act on a decision once they've made it."""
        if self.host:
            self.host.spawn(super().decide, who, jobs, t)
        else:
            super().decide(who, jobs, t)

    def found(self, p, key, t):
        if self.host:
            p.clues.pop(key, None)
            self.host.spawn(super().found, p, key, t)
        else:
            super().found(p, key, t)

    # ---- villagers among themselves: worked out at once, since someone may be listening ----------------------
    def begin(self, speakers, order, heard, t, topic, kind, scene, why):
        if any(self.yours(p) for p in speakers):  # the player speaks when they want to, not when it's their turn
            heard = heard + [p for p in speakers if self.yours(p)]
            speakers, order = [p for p in speakers if not self.yours(p)], [p for p in order if not self.yours(p)]
            if len(speakers) < 2:
                return
        super().begin(speakers, order, heard, t, topic, kind, scene, why)
        if not self.host:
            return
        c = self.queue.pop()
        c.update(over=False, asking=None, holds=[(p, next(l for l in reversed(self.legs[p.id]) if l[2] == "talk")) for p in speakers])
        self.open = [*self.open, c]
        self.host.spawn(self.play_out, c)

    def play_out(self, c):
        """One villager after another, each from their own mind. The lock is free while Qwen thinks."""
        try:
            while len(c["lines"]) < len(c["order"]):
                p = c["asking"] = c["order"][len(c["lines"])]
                got = self.model.ask([self.line_job(c, p)])[0]
                if not got:
                    self.log.append({"k": "miss", "t": round(c["t"], 2), "who": p.id})
                    break
                c["lines"].append((p, {**got, "in": c["tongues"][p.id]}))
                if got["end"] and len(c["lines"]) > 1 and c["kind"] != "gathering":
                    break
        finally:
            c["over"], c["asking"] = True, None
            self.open = [x for x in self.open if x is not c]
        self.wind_up(c)

    def wind_up(self, c):
        """Afterwards, what each of them made of it."""
        if not c["lines"]:
            return
        c["t1"] = max(c["t"] + .05, max((leg[1] for _, leg in c["holds"]), default=c["t1"]))
        minds = [p for p in c["speakers"] if not p.player]
        got = {p.id: g for p, g in zip(minds, self.model.ask([self.after_job(c, p) for p in minds]))}
        for p in c["speakers"]:
            if p.player:
                other = next(q for q in c["speakers"] if q is not p)
                got[p.id] = {"remember": f"{p.name} talked with {other.name}.", "feel": 0, "why": "", "next": None, "yes": False}
        self.close_talk(c, got)

    # ---- the player in conversation ---------------------------------------------------------------------------
    chat = None

    def talk(self, a, b, t):
        if not self.yours(b):
            return super().talk(a, b, t)
        if self.host and not self.chat and b.id == self.me and not (a.plan and a.plan["do"] == "court"):
            self.today_talks += 1
            a.gone_to[b.id] = a.last_talk = self.day
            topic, a.plan = (a.plan["about"], None) if a.plan and a.plan.get("who") == b.id else ("", a.plan)
            self.interrupt(a, t, t + .06, f"Talking with {b.name}")
            self.open_chat(a, t, self.legs[a.id][-1], topic, first=True)

    def pull(self, p, q, t):
        if self.yours(q):
            if self.chat or not self.host or q.id != self.me or p.gone_to.get(q.id) == self.day or p.busy > t:
                return 0
            return super().pull(p, q, t) + (0 if not q.player or q.id in p.gone_to or p.child else 2.5)
        return super().pull(p, q, t)

    def suits(self, a, b):
        return not self.yours(a) and not self.yours(b) and super().suits(a, b)

    def interrupt(self, p, t0, t1, why):
        if not self.yours(p):
            super().interrupt(p, t0, t1, why)

    def greet(self, q, t):
        """The player goes up to someone. Returns why not, if they can't talk now."""
        x, y, act = self.at(q, t)
        me = self.player
        if self.chat:
            self.end_chat("")
        if not q.alive or q is me:
            return "There's nobody there to talk to."
        if q.age < 4:
            return f"{q.name} is too young to talk."
        if act == "sleep":
            return f"{q.name} is asleep."
        if any(q in c["speakers"] for c in self.open):
            return f"{q.name} is busy talking. You can listen if you stay close."
        if math.hypot(x - me.x, y - me.y) > REACH or not self.clear(me.x, me.y, x, y):
            return f"{q.name} is too far away."
        self.open_chat(q, t, self.halt(q, t, f"Talking with {me.name}"), "", first=False)

    def open_chat(self, q, t, leg, topic, first):
        me = self.player
        x, y, _ = self.at(q, t)
        q.x0, q.y0 = x, y
        heard = [p for p, *_ in self.near(x, y, t, 6, (q.id, me.id)) if p.age >= 5]
        by = f" {', '.join(p.name for p in heard[:6])} {'is' if len(heard) == 1 else 'are'} close enough to hear." if heard else " Nobody else is close enough to hear."
        days = self.day - int((me.came or 0) // DAY)
        self.begun = getattr(self, "begun", 0) + 1
        best = lambda a, b: max(a.tongues, key=lambda k: (a.tongues[k] >= .3) * min(a.tongues[k], b.tongues.get(k, 0)) + a.tongues[k] * .05)
        self.chat = c = {"n": self.begun, "t": t, "t1": t, "kind": "talk", "speakers": [q, me] if first else [me, q], "order": [], "heard": heard, "topic": topic, "why": ("talk about: " + topic if topic else "find out who this traveller is" if me.player else "") if first else "",
                         "scene": {q.id: f"You are {self.place_name(x, y)}, face to face with {me.name}.{by}" + (f" {me.name} is a traveller who came to the village {'today' if days < 1 else 'yesterday' if days == 1 else f'{days} days ago'}. You know nothing about them beyond what you have seen or been told." if me.player else "")},
                         "tongues": {q.id: best(q, me), me.id: best(me, q)}, "lines": [], "since": {}, "at": [round(x, 1), round(y, 1)], "where": self.place_name(x, y),
                         "card": {q.id: self.person_card(q, t, [me], topic)}, "holds": [(q, leg)], "over": False, "asking": None, "musing": False, "idea": None, "q": q, "note": "", "stamp": 0}
        if self.driven(me):  # they have a mind of their own, which can be asked what it makes of this
            c["scene"][me.id] = f"You are {c['where']}, face to face with {q.name}.{by}"
            c["card"][me.id] = self.person_card(me, t, [q], topic)
        self.open = [*self.open, c]
        if first:
            self.host.spawn(self.reply, c)

    def say(self, text):
        c = self.chat
        if c and not c["asking"] and text:
            me = self.player
            c["idea"] = None
            c["lines"].append((me, {"say": text, "thought": "", "share": [], "end": False, "in": c["tongues"][me.id]}))
            self.host.spawn(self.reply, c)

    def reply(self, c):
        q = c["asking"] = c["q"]
        c["order"] = [None] * (len(c["lines"]) + (9 if len(c["lines"]) < 36 else 1))
        try:
            got = self.model.ask([self.line_job(c, q)], urgent=True)[0]
        finally:
            c["asking"] = None
        if c["over"]:
            return
        if not got:
            c["note"] = f"{q.name} doesn't answer. Try saying it another way."
            return
        c["note"] = ""
        c["lines"].append((q, {**got, "in": c["tongues"][q.id]}))
        if got["end"] and len(c["lines"]) > 1:
            self.end_chat(f"{q.name} ends the talk there.")

    def end_chat(self, note):
        c, self.chat = self.chat, None
        if c:
            c["over"], c["note"] = True, note
            self.open = [x for x in self.open if x is not c]
            self.said_last = c
            if c["lines"] and self.thinking:
                self.thinking["t"] = -99  # that will be on their mind now
            if c["lines"]:
                self.host.spawn(self.wind_up, c)

    said_last = None

    def heard_as(self, c):
        """A conversation the way the player hears it, plus private thoughts, which the page keeps hidden unless asked."""
        me, out = self.player, []
        for p, l in c["lines"]:
            say = l["say"] if p is me or not me else hears(l["say"], l["in"], me.tongues.get(l["in"], 0), self.names_known())
            out.append({"who": p.id, "say": say, "thought": l["thought"], "in": l["in"] if say != l["say"] else None})
        return {"n": c["n"], "who": [p.id for p in c["speakers"]], "at": c["at"], "lines": out, "asking": c["asking"].id if c["asking"] else None, "over": c["over"], "note": c.get("note", ""), "musing": c.get("musing", False), "idea": c.get("idea")}

    def __getstate__(self):
        """Conversations still going on when the world is saved are let go."""
        return {k: v for k, v in self.__dict__.items() if k not in ("open", "chat", "said_last", "counting", "thinking", "today", "lives", "line", "convs", "feed", "idea", "scheme")}
