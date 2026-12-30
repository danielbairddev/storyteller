"""What people can do to each other by force, with the same rules for villagers and for the player.

Held:   somebody has hold of them. Every pair of hands counts, and it only lasts while those hands are there. They can struggle free.
Tied:   only somebody who is held or beaten, and either worn down, held by two and hurt, or held by three or more. The ropes give in the end.
Jailed: only somebody who is tied, and only once a jail has been built. Anybody can open the door from outside.
Down:   beaten so badly that they can't get up for a while. Fists alone don't kill. Killing somebody who can't defend themselves is a decision of its own.
Nobody who is held, tied, jailed or down can walk or fight, but they can always talk and, unless they are down, try to get loose."""
import math

from arms import ARMS, OPEN, listed, one
from beasts import BEASTS
from pack import FOOD

GRIP = .35    # village hours a hold lasts without being renewed, so that people can think or speak while holding on
WORN = 40     # below this health somebody can be tied up by whoever has hold of them
HURT = 70     # below this, two are enough
CROWD = 3     # this many hold anybody, however strong
FLOOR = 18    # fists don't take anybody below this
FORCE = ("hit", "run", "stop", "tie", "lock", "free", "kill", "struggle", "shoot", "guard", "break", "bar", "open", "tend", "rob", "dodge")  # these can't wait
GRIPS = {"say", "stop", "tie", "lock", "kill", "hit", "rob", "on"}  # what people can do without letting go

RULES = """- hit: attack "who" with your weapon, or with your fists if you have none. It hurts them. run: get away from "who". stop: grab "who" and hold on to them, so that they can't fight or leave. While you hold somebody you can also hit them or tie them up. The more people hold on, the better it works
- tie: tie up "who". free: let go of "who", untie them, pull others off them or let them out of the jail. lock: take "who", who is tied up, to the jail and lock them in. kill: end the life of "who", who can't defend themselves. struggle: try to get loose
- rob: take something away from "who" by force. "what" is what you want, such as "the axe" or "food". Somebody who is held, tied up or beaten can't stop you. Anybody else holds on to it and may keep it, and everybody who sees it knows it was you. The same way something stolen can be taken back"""


class Force:
    # ---- the state somebody is in ---------------------------------------------------------------------------
    def brawn(self, p):
        """How hard somebody hits, and how hard they are to hold."""
        if p.beast:
            return BEASTS[p.beast]["brawn"]
        k = {"fighter": 1.45, "smith": 1.25, "hunter": 1.15, "builder": 1.15}.get(p.role, 1.0) * {"orc": 1.25, "dwarf": 1.1, "elf": .95, "goblin": .7}.get(p.race, 1)
        return k * (.3 if p.age < 9 else .55 if p.age < 14 else .7 if p.frail else 1) * (.45 + .55 * p.health / 100) * self.vigour(p)

    def holders(self, q, t):
        return [w for i, until in q.grip.items() if until > t and (w := self.by_id(i)).alive]

    def captive(self, p, t):
        return "jail" if p.cell is not None else "tied" if p.tied else "held" if p.grip and self.holders(p, t) else "down" if p.down > t else ""

    def can_tie(self, q, t):
        """Worn down and held or beaten, or simply outnumbered."""
        if q.beast:
            return False
        how = self.captive(q, t)
        return how == "down" or how == "held" and self.hands_short(q, t) <= 0

    def hands_short(self, q, t):
        """How many more people have to hold on before somebody can be tied up."""
        need = 1 if q.health < WORN or q.wild else CROWD - 1 if q.health < HURT else CROWD  # a goblin is so small that one person will do
        return need - len(self.holders(q, t))

    def tying(self, q, t):
        """The same in words."""
        n = self.hands_short(q, t)
        return "can be tied up now" if n <= 0 else f"can be tied up once {['', 'one', 'two', 'three'][n]} more {'person holds' if n == 1 else 'people hold'} on"

    def helpless(self, q, t):
        return self.captive(q, t) in ("tied", "down") or self.can_tie(q, t)

    def plight(self, q, t):
        """The state somebody is in, in words."""
        how = self.captive(q, t)
        return {"held": "held by " + self.names(self.holders(q, t)), "jail": "locked in the jail", "tied": "tied up", "down": "lying beaten on the ground"}.get(how, "")

    def plight_seen(self, q, t):
        """The same for whoever is watching, with what could be done about it."""
        how, said = self.captive(q, t), self.plight(q, t)
        return said + (f" after hitting people, {self.tying(q, t)}" if how == "held" and t - q.struck < 3 else ", but not in the jail yet, and can be locked in there" if how == "tied" and self.jail() else "")

    def jail(self):
        return next((b for b in self.buildings if b["kind"] == "jail" and b["p"] >= 1), None)

    def force_choices(self, p, t, sees):
        """What the state of the people around makes possible."""
        out, rest = [], [q for q, *_ in sees]
        if any(self.can_tie(q, t) or self.captive(q, t) == "held" for q in rest):
            out.append("tie")
        if any(q.tied and q.cell is None for q in rest) and self.jail():
            out.append("lock")
        if any(self.captive(q, t) in ("held", "tied") for q in rest) or any(q.cell is not None for q in self.bodies()):
            out.append("free")
        if any(self.helpless(q, t) for q in rest):
            out.append("kill")
        if any(not q.wild and self.belongings(q) != "nothing" for q in rest):
            out.append("rob")
        return out if p.age >= 13 else [k for k in out if k == "free"]

    def force_news(self, p, t):
        """What they are told about it: their own state, and who is locked up."""
        out, how = self.danger_to(p, t), self.captive(p, t)
        if how:
            out.append(f"You are {self.plight(p, t)}. You can't walk or fight{'' if how == 'down' else ', but you can talk, or struggle to get loose'}.")
        for q in self.bodies():
            if q.grip.get(p.id, 0) > t:
                out.append(f"You have hold of {q.name}, who {self.tying(q, t)}. A hold doesn't last: sooner or later they get loose. You let go if you do anything but talk, stop, tie, lock, hit, rob or kill.")
        shut = [f"{q.name} (for {max(1, round(t - q.tied['t'])) if q.tied else 1} hours, by {self.by_id(q.tied['by']).name})" for q in self.bodies() if q.cell is not None and q is not p]
        if shut and p.age >= 8:
            out.append("Locked in the jail: " + ", ".join(shut) + ".")
        return out

    def show_bodies(self, t):
        """What whoever is watching should see of everybody: how hurt they are and what state they are in. Only written down when it changes."""
        for p in self.people:
            if not p.alive and (p.shown is None or p.shown[1] == "dead"):
                continue
            state = self.captive(p, t) if p.alive else "dead"
            now = (round(max(0, p.health)) if p.alive else 0, state, bool(p.alive and p.bleed), tuple(p.arms))
            was = p.shown or (100, "", False, ())
            if abs(now[0] - was[0]) >= 3 or now[1:] != was[1:]:
                p.shown, p.shown_at = now, max(t, p.shown_at, p.struck_at if now[0] < was[0] else 0)
                self.log.append({"k": "body", "t": round(p.shown_at, 3), "who": p.id, "hp": now[0], "state": state, "bleed": now[2], "arms": list(now[3])})

    # ---- stopping somebody in their tracks --------------------------------------------------------------------
    def cut(self, q, t):
        """They get no further than where they are at time t."""
        legs, (x, y, _) = self.legs[q.id], self.at(q, t)
        while legs and legs[-1][0] >= t - 1e-6:
            legs.pop()
        if legs and legs[-1][1] > t:
            legs[-1] = self.split(legs[-1], t, (round(x, 2), round(y, 2)))[0]
        q.x, q.y, q.t = x, y, max(t, legs[-1][1] if legs else t)

    def still(self, q, t):
        """Whatever they were doing or thinking is off, and nothing new starts until something happens to them."""
        L = self.lives.get(q.id) if self.lives else None
        if L and not self.yours_now(q):
            if L.asked is not None:
                self.model.collect(L.asked)
            self.drop(L)
            if L.gen:
                L.gen.close()
            L.gen, L.listen, L.asked, L.mull, L.aside, L.urgent, L.late, L.quick, L.job = None, None, None, False, False, False, False, False, ""
            L.token += 1
            L.asks += 1
        if not self.yours_now(q):
            self.cut(q, t)

    def break_off(self, p, t):
        """p is being attacked or grabbed, so whoever they were leading away isn't being led any more."""
        L = self.lives.get(p.id) if self.lives else None
        for q in self.bodies():
            if q.led == p.id:
                self.cut(q, t)
                q.led = None
                if L:
                    L.quick = False
                self.placed(q)
                self.strike(q, t, f"{p.name} isn't leading you away any more. Your hands are still tied.")

    def placed(self, q):
        """Their position was changed by somebody else. The live world tells the page."""

    def loosen_grip(self, p, t, but=None):
        """p lets go of everybody they have hold of."""
        for q in self.bodies():
            if p.id in q.grip and q is not but:
                was = q.grip[p.id] > t
                q.grip = {i: u for i, u in q.grip.items() if i != p.id}
                if was and not self.captive(q, t):
                    self.strike(q, t, f"{p.name} lets go of you.")

    # ---- one step of each, for villagers and the player alike -------------------------------------------------
    def grab(self, p, q, t):
        """Take hold of somebody, or keep hold of them. Returns what came of it and whether it worked."""
        had = self.holders(q, t)
        if q.tied or q.cell is not None:
            return f"{q.name} is {self.plight(q, t)} already.", False
        if p in had:
            q.grip = {**q.grip, p.id: t + GRIP}
            return f"You still have hold of {q.name}.", True
        q.lunge = {**{i: s for i, s in q.lunge.items() if t - s < .3}, p.id: t}  # whoever goes for them at about the same time counts together
        if q.wild:
            q.foes = {**q.foes, p.id: t}
        if q.beast:
            return f"You tried to hold {q.name}, but it is far too strong for that and shook you off.", False
        if not had and q.down <= t and sum(self.brawn(self.by_id(i)) for i in q.lunge) * self.r.uniform(.6, 1.5) <= self.brawn(q) * .85:
            self.strike(q, t, f"{p.name} tries to hold you, but you shake them off.")
            alone = len(q.lunge) < 2
            return f"You tried to hold {q.name}{' on your own' if alone else ''}, but {q.name} shook you off.{' Two people who grab somebody at about the same time are much harder to shake off.' if alone else ''}", False
        q.grip = {**{w.id: q.grip[w.id] for w in had}, p.id: t + GRIP}
        self.loosen_grip(q, t)
        self.break_off(q, t)
        M = self.lives.get(q.id) if self.lives else None
        if M:
            M.quick = False
        self.placed(q)
        self.strike(q, t, f"{p.name} {'also takes hold of you' if had else 'grabs you and holds you'}. You can't walk or fight while {'they have' if had else p.name + ' has'} hold of you.")
        self.seen_fight(p, q, t, f"{p.name} hold {q.name}")
        return f"You have hold of {q.name}" + (f", together with {self.names(had)}." if had else "."), True

    def bind(self, p, q, t):
        if q.tied or q.cell is not None:
            return f"{q.name} is {self.plight(q, t)} already."
        if not self.can_tie(q, t):
            return f"You can't tie up {q.name} yet. {q.name} has to be {'held first' if q.wild else f'badly hurt and held, hurt and held by two people, or held by {CROWD}'}."
        q.tied, q.grip = {"by": p.id, "t": round(t, 2), "tries": 0}, {}
        self.event(t, f"{p.name} ties up {q.name}.", 3, (q.x, q.y), (p.id, q.id))
        self.placed(q)
        self.remember(q, t, f"{p.name} tied {q.name} up.", 4)
        self.strike(q, t, f"{p.name} ties you up. You can't walk or fight, but you can talk, and work at the ropes.")
        self.seen_fight(p, q, t, f"{p.name} tie up {q.name}", first=True)
        dropped = self.spill(p, q, t)
        self.drop_arms(q, t)
        self.deed(p, t, "tie", f"tied up {q.name}{self.after_what(q, t)}", q)
        return f"You tied up {q.name}.{dropped}" + (" They can be locked in the jail now." if self.jail() else "")

    def shut_in(self, p, q, t):
        """Into the jail, and the door is barred."""
        b = self.jail()
        x, y = self.seat(b)
        self.legs[q.id].append([round(q.t, 3), round(q.t + .02, 3), "walk", [round(c, 2) for c in (q.x, q.y, x, y)], "Being locked up"])
        q.led, q.cell, q.grip, q.x, q.y, q.t = None, b["id"], {}, x, y, q.t + .02
        q.tied = {**(q.tied or {"by": p.id}), "t": round(t, 2), "tries": 0, "by": p.id}
        self.event(t, f"{p.name} locks {q.name} in the jail.", 4, self.door_of(b), (p.id, q.id))
        self.placed(q)
        self.remember(q, t, f"{p.name} locked {q.name} in the jail.", 5)
        self.strike(q, q.t, f"{p.name} locks you in the jail. Your hands are free, but the door is barred from outside.")
        self.seen_fight(p, q, t, f"{p.name} lock {q.name} in the jail", first=True)
        self.deed(p, t, "jail", f"locked {q.name} in the jail{self.after_what(q, t)}", q)
        return f"You locked {q.name} in the jail."

    def release(self, p, q, t):
        """Let go, untie, unlock, or pull others off."""
        how, had = self.captive(q, t), self.holders(q, t)
        if how not in ("held", "tied", "jail"):
            return f"Nobody is holding {q.name}."
        if how == "held" and p not in had:
            if self.brawn(p) * self.r.uniform(.6, 1.6) <= .8 * sum(self.brawn(w) for w in had):
                for w in had:
                    self.strike(w, t, f"{p.name} tries to pull you off {q.name}.")
                return f"You tried to pull {self.names(had)} off {q.name}, but they held on."
            for w in had:
                self.strike(w, t, f"{p.name} pulls you off {q.name}, who is free again.")
        self.out(q, t)
        if how != "held":
            self.event(t, f"{p.name} {'lets ' + q.name + ' out of the jail' if how == 'jail' else 'unties ' + q.name}.", 3, (q.x, q.y), (p.id, q.id))
            self.remember(q, t, f"{p.name} set {q.name} free.", 4)
        self.strike(q, t, f"{p.name} {'lets you out of the jail' if how == 'jail' else 'unties you' if how == 'tied' else 'lets go of you' if p in had else 'pulls them off you'}. You are free.")
        self.seen_fight(p, q, t, f"{p.name} set {q.name} free", first=True)
        if p not in had:
            self.deed(p, t, "free", f"{'let ' + q.name + ' out of the jail' if how == 'jail' else 'set ' + q.name + ' free'}", q)
        return f"You {'let ' + q.name + ' out' if how == 'jail' else 'untied ' + q.name if how == 'tied' else 'let go of ' + q.name if p in had else 'pulled them off ' + q.name}."

    def out(self, q, t):
        """Nothing holds them any longer."""
        if q.led:
            self.cut(q, t)
        if q.cell is not None:
            x, y = self.door_of(self.buildings[q.cell])
            if not self.yours_now(q):
                self.cut(q, t)
            self.legs[q.id].append([round(t, 3), round(t + .03, 3), "walk", [round(c, 2) for c in (q.x, q.y, x, y)], "Coming out of the jail"])
            q.x, q.y, q.t = x, y, t + .03
        q.grip, q.tied, q.cell, q.led = {}, None, None, None
        self.placed(q)

    def wriggle(self, p, t):
        """One try at getting loose. Ropes and doors give way a little more each time, so nobody is stuck for ever."""
        how, r = self.captive(p, t), self.r
        if how == "held":
            had = self.holders(p, t)
            if self.brawn(p) * r.uniform(.4, 1.7) > sum(self.brawn(w) for w in had) * r.uniform(.8, 1.2):
                p.grip = {}
                for w in had:
                    self.strike(w, t, f"{p.name} breaks free from you.")
                self.placed(p)
                return f"You broke free from {self.names(had)}."
            for w in had:
                self.strike(w, t, f"{p.name} struggles, but you hold on.", False)
            return f"You struggled, but {self.names(had)} held on."
        if how in ("tied", "jail"):
            n = p.tied["tries"] + 1
            p.tied = {**p.tied, "tries": n}
            if r.random() < (.05 * n if how == "tied" else .02 * n) * (.5 + p.health / 200):
                spot = (p.x, p.y)
                self.out(p, t)
                self.event(t, f"{p.name} {'gets out of the ropes' if how == 'tied' else 'breaks out of the jail'}.", 3, spot, (p.id,))
                for w, *_ in self.near(p.x, p.y, t, 20, (p.id,)):
                    self.strike(w, t, f"You see {p.name} {'get out of the ropes' if how == 'tied' else 'break out of the jail'}.")
                return "You got out of the ropes. You are free." if how == "tied" else "The door gave way. You are out of the jail."
            return f"You worked at the {'ropes' if how == 'tied' else 'door'}, and {'it feels looser' if n > 2 else 'it held'}. That was try number {n}."
        return "You are too badly beaten to get up yet." if how == "down" else "Nobody is holding you."

    def slay(self, p, q, t):
        q.alive, q.died, q.health, dropped = False, round(t, 2), 0, self.spill(p, q, t)
        q.grip, q.tied, q.cell, q.led = {}, None, None, None
        self.loosen_grip(q, t)
        self.drop_arms(q, t)
        self.event(t, f"{p.name} kills {q.name}.", 5, (q.x, q.y), (p.id, q.id))
        self.after_death(q, t)
        self.fell_dead(q, t)
        self.let_dead_go()
        for w, *_ in self.near(q.x, q.y, t, 26, (p.id, q.id)):
            self.remember(w, t, f"{p.name} killed {q.name}, who couldn't fight back.", 5)
        self.seen_fight(p, q, t, f"{p.name} kill {q.name}", first=True)
        self.deed(p, t, "kill", f"killed {q.name}, who couldn't fight back", q)
        return f"You killed {q.name}.{dropped}"

    # ---- blows ------------------------------------------------------------------------------------------------
    def blow(self, p, q, t):
        M, r, p.struck = self.lives.get(q.id) if self.lives else None, self.r, t
        if q.wild:
            q.foes = {**q.foes, p.id: t}
        self.under_attack(p, q, t)
        fighting, began = M is not None and M.doing in ("hit", "run"), self.goes_for(p, q, t)
        self.toughen(p, q)
        if fighting:
            self.toughen(q, p)
        if q.beast and q.spent > t:
            pass
        elif not self.captive(q, t) and r.random() < (.32 if fighting else .12) * min(1.5, self.brawn(q) / max(.2, self.brawn(p))) * (1 + self.gained(q)) / (1 + self.gained(p)):
            self.strike(q, t, f"{p.name} swings at you and misses.")
            self.seen_fight(p, q, t, f"{p.name} swing at {q.name} and miss")
            return f"You swung at {q.name} and missed."
        w = self.weapon(p)
        if "shield" in q.arms and not self.captive(q, t) and r.random() < .3:
            self.strike(q, t, f"{p.name} strikes at you{f' with {one(w)}' if w else ''}, but your shield stops it.")
            self.seen_fight(p, q, t, f"{p.name} strike at {q.name}, whose shield stops it")
            return f"You struck at {q.name}, but the shield stopped it."
        hurt = max(0 if q.beast else 2, min(34 if not w else 60, 13 * (ARMS[w]["hurt"] if w else 1) * (1 + .3 * self.gained(p)) * self.brawn(p) * (BEASTS[q.beast]["hide"] if q.beast else 1 / max(.35, self.brawn(q) ** .5)) * (BEASTS[q.beast].get("open", OPEN) if q.beast and q.spent > t else 1) * r.uniform(.5, 1.5)))
        if w and w != "club":
            return self.wound(p, q, t, hurt, w, began)
        hurt *= .5 if "armour" in q.arms else 1
        q.health = max(min(q.health, 0 if q.beast else FLOOR), q.health - hurt)
        self.break_off(q, t)
        self.loosen_grip(q, t)
        self.once(f"fight{min(p.id, q.id)}{max(p.id, q.id)}{int(t // 3)}", t, f"{p.name} hits {q.name}.", 3, (q.x, q.y), (p.id, q.id))
        if not any(m["t"] > t - 3 and m["text"].startswith(f"{p.name} attacked") for m in q.mem[-12:]):
            self.remember(q, t, f"{p.name} attacked {q.name}.", 4)
        if q.beast and q.health <= 0:
            self.seen_fight(p, q, t, f"{p.name} kill {q.name}", first=True)
            self.dies(q, t, "", p)
            return f"You killed {q.name}."
        if q.health <= FLOOR and not q.beast:
            q.down = t + 1.5
            self.placed(q)
        dropped = self.spill(p, q, t) if q.down > t else ""
        down = hurt > 21 or q.health < 22
        beaten = " You can't get up or fight back for now." if q.down > t else ""
        self.strike(q, t, f"{p.name} hits you{' with a club' if w else ''}{' and knocks you to the ground' if down else ''}. You are {self.look_of(q) if q.health < 75 else 'bruised but all right'}.{beaten}")
        self.hit_seen(p, q, t, began)
        self.seen_fight(p, q, t, f"{p.name} {'knock ' + q.name + ' to the ground' if down else 'hit ' + q.name}")
        return f"You hit {q.name}{', who went down' if down else ''}. {q.name} looks {self.look_of(q) if q.health < 75 else 'bruised but all right'}." + (f" {q.name} can't defend themselves any more.{dropped}" if q.down > t else "")

    @staticmethod
    def under_attack(p, q, t):
        """q knows who is going for them, since when, and how often they have struck."""
        q.struck_at = t
        since, _, n = q.hurt_by.get(p.id, (t, t, 0)) if t - q.hurt_by.get(p.id, (0, -9))[1] < 1 else (t, t, 0)
        q.hurt_by = {**q.hurt_by, p.id: (since, t, n + 1)}

    def attackers(self, p, t):
        """Whoever has gone for them within the last hour and still could, goblins and the other side in a battle aside."""
        return [q for i, (_, last, _) in p.hurt_by.items() if t - last < 1 and (q := self.by_id(i)) and q.alive and not q.wild and not self.captive(q, t)]

    def danger_to(self, p, t):
        """What another few blows would mean, so that nobody takes a beating for bad weather."""
        out = []
        for q in self.attackers(p, t)[:2]:
            w, n = self.weapon(q), p.hurt_by[q.id][2]
            each = 13 * (ARMS[w]["hurt"] if w else 1) * self.brawn(q) / max(.35, self.brawn(p) ** .5) * (.5 if "armour" in p.arms else 1)
            sharp = w and w != "club"
            left = max(1, math.ceil((p.health - (0 if sharp else FLOOR)) / each))
            many = "One more blow" if left == 1 else f"About {left} more blows"
            back = q.hurt_by.get(p.id, (t,))[0] < p.hurt_by[q.id][0]  # they started it themselves
            out.append(f"{q.name} {'has hit back at' if back else 'has gone for'} you {'once' if n == 1 else f'{n} times'}{f' with {one(w)}' if w else ''} and is still {'close' if n == 1 else 'at it'}. {many} like that and you {'are dead' if sharp else f'lie on the ground, unable to get up or fight back. Then {q.name} can kill you if they want to'}.")
        return out

    def seen_fight(self, p, q, t, what, first=False):
        """Everyone who can see it knows. The first blow makes people stop; after that only those close by keep having to react."""
        seen = getattr(self, "brawl", None)
        fresh = first or not seen or seen[0] != {p.id, q.id} or t - seen[1] > .5
        self.brawl = ({p.id, q.id}, t, 0 if fresh else seen[2] + 1)
        close = sorted((w for w in self.near(p.x, p.y, t, 26, (p.id, q.id)) if not w[0].wild), key=lambda w: math.hypot(w[1] - p.x, w[2] - p.y))
        for n, (w, x, y, _) in enumerate(close):
            d = max(1, round(math.hypot(x - p.x, y - p.y)))
            self.strike(w, t, f"You see {what}, {d} steps away.", n < 8 and (fresh or self.brawl[2] % 3 == 0 and d < 14))

    # ---- what villagers choose ----------------------------------------------------------------------------------
    def close_in(self, p, L, who, why, far=2.7):
        """Run up to them. far: an arm's length and a bit, so that several people fit around somebody."""
        L.quick, p.haste = True, 1.7
        try:
            return (yield from self.walk_up(p, who, far + (BEASTS[who.beast].get("size", 0) if who.beast else 0), why))
        finally:
            p.haste = 1

    def act_hit(self, p, L, c, who, end):
        how = yield from self.close_in(p, L, who, f"Going for {who.name}", 2.6 if self.weapon(p) == "spear" else 1.9)
        if self.captive(p, p.t):
            yield from self.pause(p, .02, "stand", "Being held")
            return f"You tried to get at {who.name}, but you were being held."
        if not how:
            return f"You couldn't get to {who.name}, because the gate is barred." if self.walled_off(p, who, p.t) else f"{who.name} got away from you."
        yield from self.pause(p, .02, "fight", f"Fighting with {who.name}")
        if not who.alive or self.captive(p, p.t):
            return f"You couldn't hit {who.name}."
        said, n = self.blow(p, who, p.t), 1
        while p.t < end and n < (6 if who.wild or who.side else 3) and who in self.enemies(p, p.t) and who.alive and not who.down > p.t and p.health > WORN:  # an enemy is fought until something changes. Anybody else gets one blow for one decision
            yield from self.pause(p, .1, "fight", f"Fighting with {who.name}")
            if self.captive(p, p.t) or p.down > p.t or not who.alive or who.down > p.t:
                break
            x, y, _ = self.at(who, p.t)
            if math.hypot(x - p.x, y - p.y) > 2.9 + (BEASTS[who.beast].get("size", 0) if who.beast else 0) and not (yield from self.close_in(p, L, who, f"Going after {who.name}", 2.6 if self.weapon(p) == "spear" else 1.9)):
                return said + f" Then {who.name} got away."
            said, n = self.blow(p, who, p.t), n + 1
        return said if n == 1 else f"You struck at {who.name} {n} times. The last time: {said}"

    def act_stop(self, p, L, c, who, end):
        if not (yield from self.close_in(p, L, who, f"Going to hold {who.name}")):
            return f"You couldn't get to {who.name}."
        yield from self.pause(p, .02, "fight", f"Grabbing {who.name}")
        if self.captive(p, p.t) or not who.alive:
            return f"You couldn't get hold of {who.name}."
        said, ok = self.grab(p, who, p.t)
        L.quick = False
        if not ok:
            return said
        end = min(end, p.t + (.3 if who.wild or p.t - who.struck < 3 else 1.5))  # in a fight they need to decide soon what comes next
        while p.t < end:
            yield from self.pause(p, .08, "fight", f"Holding {who.name}")
            if not who.alive or p.id not in who.grip or self.captive(p, p.t):
                return f"{who.name} got loose." if who.alive and not self.captive(who, p.t) else f"You don't have hold of {who.name} any more."
            who.grip = {**who.grip, p.id: p.t + GRIP}
        return f"You have hold of {who.name}, who can't hit back as long as you hold on, and {self.tying(who, p.t)}{' or once they are worn down' if self.hands_short(who, p.t) > 0 else ''}."

    def act_tie(self, p, L, c, who, end):
        if not (yield from self.close_in(p, L, who, f"Going to tie up {who.name}")):
            return f"You couldn't get to {who.name}."
        if not self.can_tie(who, p.t) and not who.tied and who.cell is None and not self.captive(p, p.t):  # keep hold until enough others lend a hand
            said, ok = self.grab(p, who, p.t)
            if not ok:
                return said
            self.seen_fight(p, who, p.t, f"{p.name} trying to tie up {who.name}, who {self.tying(who, p.t)}", first=True)
            until = p.t + .8
            while p.t < until and p.id in who.grip and not self.captive(p, p.t) and not self.can_tie(who, p.t):
                yield from self.pause(p, .08, "fight", f"Trying to tie up {who.name}")
                if p.id in who.grip:
                    who.grip = {**who.grip, p.id: p.t + GRIP}
            if p.id not in who.grip:
                return f"{who.name} got loose before you could tie them up."
        if self.can_tie(who, p.t):
            for _ in range(2):  # the others need to hold on for that long, and anybody can still step in
                if p.id in who.grip:
                    who.grip = {**who.grip, p.id: p.t + GRIP}
                yield from self.pause(p, .06, "fight", f"Tying up {who.name}")
        return self.bind(p, who, p.t) if who.alive and not self.captive(p, p.t) else f"You couldn't tie up {who.name}."

    def act_lock(self, p, L, c, who, end):
        b = self.jail()
        if not b:
            yield from self.pause(p, .02, "stand", "Looking around")
            return "There is no jail here. One would have to be built first."
        if who.cell is not None or not who.tied:
            yield from self.pause(p, .02, "stand", "Looking around")
            return f"{who.name} is locked up already." if who.cell is not None else f"{who.name} isn't tied up, and won't let you lead them to the jail."
        if not (yield from self.close_in(p, L, who, f"Going to fetch {who.name}")) or not who.tied or who.led:
            return f"You couldn't take {who.name} with you."
        self.still(who, p.t)
        who.led = p.id
        legs = self.legs[p.id]
        walk, n, there = self.go(p, *self.door_of(b), f"Taking {who.name} to the jail"), len(legs), True
        while True:
            try:
                next(walk)
            except StopIteration as e:
                there = e.value
                break
            for a, z, act, q, _ in legs[n:]:
                if act == "walk":
                    a, z = max(a + .02, who.t), z + .02
                    self.legs[who.id].append([round(a, 3), round(max(z, a), 3), "walk", [round(who.x, 2), round(who.y, 2), *q], f"Being led away by {p.name}"])
                    who.x, who.y, who.t = q[-2], q[-1], max(z, a)
            n = len(legs)
            yield
            if who.led != p.id:
                walk.close()
                return f"You didn't get {who.name} to the jail."
        if not there or not who.alive or not who.tied:
            who.led = None
            self.placed(who)
            if who.wild:
                self.startle(who, p.t)
            return f"You couldn't get {who.name} to the jail."
        return self.shut_in(p, who, p.t)

    def act_free(self, p, L, c, who, end):
        if who.cell is not None:  # the door is barred from outside, so that is where to go
            there = yield from self.go(p, *self.door_of(self.buildings[who.cell]), f"Going to the jail for {who.name}")
        else:
            there = yield from self.close_in(p, L, who, f"Going to help {who.name}")
        if not there:
            return f"You couldn't get to {who.name}."
        yield from self.pause(p, .06, "fight" if self.captive(who, p.t) == "held" else "talk", f"Setting {who.name} free")
        return self.release(p, who, p.t) if who.alive and not self.captive(p, p.t) else f"You couldn't free {who.name}."

    def act_rob(self, p, L, c, who, end):
        if who.wild:
            yield from self.pause(p, .05, "stand", "Looking around")
            return f"{who.name} carries nothing you could take." + ("" if who.beast else " A goblin drops what it has stolen once it is beaten.")
        if not (yield from self.close_in(p, L, who, f"Going up to {who.name}")):
            return f"You couldn't get to {who.name}."
        yield from self.pause(p, .04, "fight", f"Taking things from {who.name}")
        L.quick = False
        x, y, _ = self.at(who, p.t)
        if self.captive(p, p.t) or not who.alive or math.hypot(x - p.x, y - p.y) > 3.5:
            return f"You couldn't get anything from {who.name}."
        return self.take_away(p, who, (c["what"] or "").lower(), p.t)

    def still_has(self, q, who):
        """Whether q still carries what they took from somebody."""
        got = q.loot.get(who, ("",))[0]
        return any("food" in g and any(q.pack.get(k, 0) > .04 for k in FOOD) or "wood" in g and q.pack.get("wood", 0) > .04 or "arrow" in g and q.arrows or any(re.search(rf"\b{k}\b", g) for k in (*q.arms, *([q.bag] if q.bag else []))) for g in got)

    def take_away(self, p, q, words, t):
        """p takes things from somebody who is alive. Whoever can still use their hands holds on to them, and loses one thing at a time at most."""
        had = self.belongings(q)
        theirs = [i for i in q.loot if self.still_has(q, i)]
        whose = [w for i in ([p.id] if p.id in theirs else theirs) if (w := self.by_id(i))]  # taking back what was stolen isn't robbing
        if had == "nothing":
            return f"{q.name} has nothing on them that you could take."
        words = words if any(self.asked_for(q, words)) else "" if words else "everything"
        if not words:
            return f"{q.name} doesn't have that. What {q.name} has: {had}."
        free = not self.captive(q, t)
        self.goes_for(p, q, t)  # hitting back at a robber isn't starting a fight
        if free:
            arms, rest, quiver = self.asked_for(q, words)
            loose = [k for k in arms if k != "armour"]
            words = loose[0] if loose else "food" if any(k in FOOD for k in rest) else next(iter(rest), "arrows" if quiver else "")
            if not words:
                return f"{q.name} is wearing the armour. You can't take it off somebody who can fend you off."
            it = one(words) if words in ARMS else words
            if self.r.random() > max(.1, min(.85, .5 * self.brawn(p) / max(.2, self.brawn(q)))):
                self.strike(q, t, f"{p.name} grabs at what you carry and tries to take {it} from you by force. You hold on to it.")
                if whose:
                    self.deed(p, t, "regain", f"tried to get back what {q.name} had stolen from {self.names(whose)}", q)
                else:
                    self.deed(p, t, "rob", f"tried to rob {q.name}", q)
                self.seen_fight(p, q, t, f"{p.name} try to take {it} from {q.name} by force")
                return f"You tried to take {it} from {q.name}, who held on to it."
        taken, twice, _ = self.strip(p, q, words, t)
        if not taken:
            return f"You have {listed(twice)} already." if twice else "You can't carry any more."
        got = " and ".join(taken)
        self.strike(q, t, f"{p.name} takes {got} from you by force.")
        if whose:
            stolen = f"that {q.name} had stolen from {self.names(whose)}"
            for w in (q, p):
                self.remember(w, t, f"{p.name} took back {got} {stolen}.", 4, about=[p.id if w is q else q.id])
            self.event(t, f"{p.name} takes back {got} {stolen}.", 3, (q.x, q.y), (p.id, q.id))
            self.deed(p, t, "regain", f"took back {got} {stolen}", q)
        else:
            self.remember(q, t, f"{p.name} robbed {q.name} of {got}.", 5, about=[p.id])
            self.remember(p, t, f"{p.name} robbed {q.name} of {got}.", 4, about=[q.id])
            self.event(t, f"{p.name} robs {q.name} of {got}.", 3, (q.x, q.y), (p.id, q.id))
            p.loot = {**p.loot, q.id: ([*p.loot.get(q.id, ([],))[0], got], round(t, 2))}
            self.deed(p, t, "rob", f"took {got} from {q.name} by force", q)
        if whose or self.belongings(q) == "nothing":
            q.loot = {} if self.belongings(q) == "nothing" else {i: l for i, l in q.loot.items() if i not in {w.id for w in whose}}
        self.seen_fight(p, q, t, f"{p.name} take {got} from {q.name} by force", first=True)
        left = self.belongings(q)
        return f"You took {got} from {q.name}. {'Nothing is left on them' if left == 'nothing' else f'Still on them: {left}'}."

    def act_kill(self, p, L, c, who, end):
        if not (yield from self.close_in(p, L, who, f"Going for {who.name}")):
            return f"You couldn't get to {who.name}."
        if not self.helpless(who, p.t):
            yield from self.pause(p, .02, "stand", "Facing " + who.name)
            return f"{who.name} can still defend themselves."
        self.strike(who, p.t, f"{p.name} is about to kill you.")
        self.seen_fight(p, who, p.t, f"{p.name} stand over {who.name}, about to kill them", first=True)
        yield from self.pause(p, .3, "fight", f"Standing over {who.name}")  # a moment in which others can step in
        if self.captive(p, p.t) or not who.alive or not self.helpless(who, p.t):
            return f"You didn't get to kill {who.name}."
        return self.slay(p, who, p.t)

    def act_struggle(self, p, L, c, who, end):
        how = self.captive(p, p.t)
        for _ in range(3 if how == "held" else 1):
            yield from self.pause(p, .06 if how == "held" else .4, "fight", {"held": "Struggling to get free", "tied": "Working at the ropes", "jail": "Working at the door"}.get(how, "Getting up"))
            said = self.wriggle(p, p.t)
            if self.captive(p, p.t) != how:
                break
        return said
