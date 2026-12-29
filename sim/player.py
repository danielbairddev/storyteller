"""Somebody at the keyboard, inside the village: as a traveller of their own, or in the place of a villager.
A traveller walks, sees and talks like anyone else, but the village's own rules (meals, illness, love, work) leave them alone.
A villager who is taken over stays part of the village. They still eat, age and fall ill, and keep their own mind. Only what they do is no longer up to them."""
import math
import time
from mind import FEEL, OWN_SECRET, SYSTEM, text
from peoples import RACES, hears
from village import Person, Village, DAY, YEAR
from world import ROAD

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
    act_job, deliver, find_place = (guest_counts(n) for n in ("act_job", "deliver", "find_place"))
    window = .8  # in a live world people may stand and think for longer before time has to wait for them

    def alive(self):
        return [p for p in self.people if p.alive and (self.counting or not p.player)]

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
        return self.host is not None and p.id == self.me and not p.player

    def answering(self, L):
        return self.host is not None and self.me in L.listen and self.host.typing > time.time()

    def beat(self):
        return max(.004, (self.host.rate or 1 / self.host.hour) * .9) if self.host else .04

    def hurry(self, p):
        me = self.player if self.host else None
        if not me or not self.drive or not self.host.rate or math.hypot(p.x - me.x, p.y - me.y) > 45:
            return 1
        return max(1, min(3, 1 / self.host.hour / self.host.rate))

    def yours(self, p):
        return p.player or self.driven(p)

    # ---- taking someone over ----------------------------------------------------------------------------
    def take_over(self, q, t):
        """Step into a villager. Returns why not, if it can't be done now."""
        if not q or not q.alive or q.player:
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
            L.gen, L.listen, L.mull, L.urgent, L.done, L.job, L.doing = None, None, False, False, False, "", ""
            self.answered(q, t)
            self.turn_at(q, L)
        self.log.append({"k": "taken", "t": round(t, 2), "who": q.id, "on": True})
        self.wonder()

    def let_go(self, t):
        """Give a villager back to themselves. They pick up the rest of the day from wherever they were left."""
        q = self.by_id(self.me)
        if not q or q.player:
            return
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
            return "Everyone is asleep. Wait for the morning."
        q = self.by_id(to) if to else None
        if q and (not q.alive or q is me):
            q = None
        me.t, self.idea = t, None
        self.note_down({"t": round(t, 3), "who": me.id, "to": q.id if q else None, "say": words, "loud": loud, "thought": "", "in": None})
        n = self.fed
        asked = self.deliver(me, q, words, loud)
        L = self.lives.get(me.id)
        if L:
            self.jot(L, t, f'You said to {q.name if q else "everyone in earshot"}: "{words}"')
        if q and q not in asked:
            x, y, act = self.at(q, t)
            return f"{q.name} is asleep." if act == "sleep" else f"{q.name} is too far away to hear you. Shout, or go closer."
        if not asked:
            return "Nobody is close enough to hear you."

    def swing(self, to, t):
        """The player hits somebody."""
        me, q = self.player, self.by_id(to)
        if not self.lives or not q or not q.alive or q is me:
            return "There's nobody there."
        x, y, _ = self.at(q, t)
        if math.hypot(x - me.x, y - me.y) > 2.4 or not self.clear(me.x, me.y, x, y):
            return f"{q.name} is out of reach."
        me.t = t
        self.note_down({"t": round(t, 3), "text": self.blow(me, q, t), "big": True})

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
            got = self.model.ask([(system, prompt, effort, lambda d: self.check_act(d, ["say"]))], urgent=True)[0]
        finally:
            idea["asking"] = False
        if got:
            who = self.named(got["who"])
            idea.update(say=got["what"], thought=got["thought"], to=who.id if who else None)

    def waiting_for_me(self):
        """Those who have said something to the player and are waiting for an answer."""
        return [p for i, L in self.lives.items() if L.listen and self.me in L.listen and (p := self.by_id(i)).alive] if self.lives and self.me else []

    def near_minds(self, t):
        """Those close to the player who are making up their mind about something that just happened."""
        me = self.player
        return [p for i, L in self.lives.items() if L.mull and (L.urgent or L.late) and (p := self.by_id(i)).alive and math.hypot(p.x - me.x, p.y - me.y) < 14] if self.lives and me else []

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
        if not p or not self.driven(p):
            return None
        names = {q.id: q.name for q in self.people}
        do = {"talk": "talk to", "court": "ask to share a life with", "give": "bring food to", "teach": "teach", "gather": "call everyone to the fire", "hoard": "take extra food in secret", "count": "count the granary", "try": "follow up something odd", "wood": "cut timber", "farm": "work the fields", "craft": "mend tools", "watch": "keep watch", "forage": "gather wild food", "fish": "go fishing", "hunt": "go hunting", "build": "help with the building", "explore": "go exploring"}
        return {"id": p.id, "nature": p.nature, "want": p.want, "fear": p.fear, "secret": OWN_SECRET.get(p.name, p.secret) if p.secret else None, "story": p.story,
                "plan": f"{do.get(p.plan['do'], p.plan['do'])} {names.get(p.plan.get('who'), '')}".strip() + (f", about {p.plan['about'].rstrip('.')}" if p.plan.get("about") else "") if p.plan else p.aim or None,
                "body": "ill" if p.ill else "very hungry" if p.hunger > 45 else "hungry" if p.hunger > 15 else "weak" if p.health < 50 else "well", "think": self.thinking,
                "bonds": [[q.id, q.name, FEEL[f], why] for q, f, why in sorted(((q, *p.bonds[q.id]) for q in self.alive() if q.id in p.bonds), key=lambda b: -abs(b[1]))[:12] if f],
                "mem": [[self.ago(m), m["text"], names.get(m["src"]) if m["src"] else None, m["w"]] for m in sorted(p.mem, key=lambda m: (m["old"], -m["t"]))]}

    # ---- coming and going --------------------------------------------------------------------------
    def join(self, name, sex, age, race, t, trusted=False):
        """Walk in along the road, and be offered a bed in the house with the most room."""
        near = [q for q in self.reachable() if 15 < math.hypot(q[0] - self.fire[0], q[1] - self.fire[1]) < 22]
        built = lambda q: any(b["x"] - 3 < q[0] < b["x"] + b["w"] + 3 and b["y"] - 5 < q[1] < b["y"] + b["d"] + 3 for b in self.buildings)
        x, y = min(near, key=lambda q: (built(q), self.terrain[q[1]][q[0]] != ROAD, q[1], q[0]))
        folk = {}
        for q in self.alive():
            folk.setdefault(q.home, []).append(q)
        free = {h: len(self.sleepers(self.buildings[h])) - len(l) for h, l in folk.items() if self.buildings[h]["kind"] != "shelter" and any(not q.child for q in l)}
        home = max(free, key=lambda h: (free[h], -h))
        p = Person(f"p{len(self.people)}", name, sex, age, "traveller", home, 1.0, race)
        p.player, p.dob, p.came, p.t, p.x, p.y, p.moving = True, t - (age + .5) * YEAR * DAY, round(t, 2), t, x + .5, y + .6, False
        self.new_mind(p)
        self.new_skills(p, t)
        if p.tongues.get("vale", 0) < 1:
            p.tongues["vale"] = 1.0
            self.note("tongue", t, p.id, tongue="vale", level=1.0)
        p.seen, p.places, p.notes, p.stores, p.deer = 0, {}, {}, None, None
        self.people.append(p)
        self.legs[p.id], self.me = [[round(t, 3), round(t, 3), "stand", [round(p.x, 2), round(p.y, 2)], "Standing"]], p.id
        self.give_bed(p, t)
        for q in self.alive():
            q.bonds[p.id] = [0, f"a traveller who came to the village on day {self.day % 24 + 1} of this season, and is still a stranger"]
            if trusted:
                q.bonds[p.id] = [2 if q.child else 3, f"{name} got people through the worst of it on the pass"]
                self.remember(q, t, f"On the pass, {name} went back twice for people who had fallen behind, and told everyone the truth when it was bad. {name} is somebody worth listening to.", 5, about=[p.id], old=True)
        host = [q.name for q in folk[home] if not q.child][:2]
        self.event(t, f"{name}, {'who everyone knows from the pass' if trusted else 'a traveller'}, walks into Alderford. {' and '.join(host)} {'offer' if len(host) > 1 else 'offers'} them a bed.", 3, (p.x, p.y), (p.id,))
        self.look(p, p.x, p.y, t)
        return p

    def come_back(self, p, t):
        """The same traveller walks in again. Everyone remembers them, and they remember everyone."""
        near = [q for q in self.reachable() if 15 < math.hypot(q[0] - self.fire[0], q[1] - self.fire[1]) < 22]
        built = lambda q: any(b["x"] - 3 < q[0] < b["x"] + b["w"] + 3 and b["y"] - 5 < q[1] < b["y"] + b["d"] + 3 for b in self.buildings)
        x, y = min(near, key=lambda q: (built(q), self.terrain[q[1]][q[0]] != ROAD, q[1], q[0]))
        p.alive, p.left, p.t, p.x, p.y, p.moving = True, None, t, x + .5, y + .6, False
        self.legs[p.id], self.me = (self.legs.get(p.id) or []) + [[round(t, 3), round(t, 3), "stand", [round(p.x, 2), round(p.y, 2)], "Standing"]], p.id
        self.give_bed(p, t)
        self.event(t, f"{p.name} walks back into Alderford.", 3, (p.x, p.y), (p.id,))
        self.look(p, p.x, p.y, t)

    def leave(self, t):
        self.let_go(t)
        p = self.guest
        if p:
            self.event(t, f"{p.name} says goodbye and leaves Alderford.", 3, (p.x, p.y), (p.id,))
            p.alive, p.left = False, round(t, 2)

    def moved(self, x, y, moving, t):
        """The player is here now. Walking through walls or water is not on."""
        p = self.player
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
        return {k: v for k, v in self.__dict__.items() if k not in ("open", "chat", "said_last", "counting", "thinking", "today", "lives", "line", "convs", "feed", "idea")}
