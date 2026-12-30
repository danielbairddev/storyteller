"""What people carry with them. How much depends on their build, and a basket or a backpack holds more.
Food is counted in days: 1 feeds a grown-up for a day. Firewood goes by the load, and a load takes as much room as a day of food."""
import re

DAY = 24

FOOD = {"berries": "berries", "fish": "fish", "meat": "meat", "cabbages": "cabbages", "roots": "roots", "grain": "bread"}  # what spoils first is eaten first
from arms import ARROWS, arm_in, arrows, one as arm
from goods import LIGHT, Goods, counted, tool_in

BAGS = {"basket": 4, "backpack": 9}  # how much more they hold
WORDS = {"half": .5, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
HAS_BAG = {"hunter": "backpack", "trader": "backpack", "traveller": "backpack", "god": "backpack", "forager": "basket", "farmer": "basket"}


def amount(what, usual):
    """How much of something somebody means: "3 days of food", "two loads"."""
    m = re.search(r"\d+(\.\d+)?", what)
    return float(m[0]) if m else next((n for w, n in WORDS.items() if re.search(rf"\b{w}\b", what)), usual)


def kinds(what):
    """Which kinds of food somebody names, or all of them."""
    named = [k for k in FOOD if k[:4] in what or FOOD[k] in what or k == "grain" and re.search("wheat|flour", what)]
    return named or list(FOOD)


def is_wood(what):
    return bool(re.search("wood\\b|timber|logs?\\b", what)) and "food" not in what


def is_food(what):
    return bool(re.search(r"\b(food|bread|grain|flour|wheat|meat|fish(?! ?ing)|berr\w+|roots|cabbages?)\b", what))


def days(n):
    return "less than half a day" if n < .4 else "half a day" if n < .8 else "a day" if n < 1.5 else f"{round(n)} days"
ABOUT_FOOD = re.compile(r"\b(eat|ate|eaten|food|hungry|hunger|bread|granary|starv|grain|meal|ration)\w*", re.I)


class Pack(Goods):
    def pack(self, p):
        if p.pack is None:
            p.pack, p.bag = {}, None if p.child else HAS_BAG.get(p.role)
            if p.player:
                p.pack["grain"] = 2.0
            self.packed(p, p.t)
        return p.pack

    def packed(self, p, t):
        """Write down what they carry now, for whoever is watching."""
        p.pack = {k: round(v, 2) for k, v in p.pack.items() if v > .04}
        self.log.append({"k": "pack", "t": round(t, 3), "who": p.id, "has": dict(p.pack), "bag": p.bag, "most": round(self.hold_most(p), 1), **({"arms": list(p.arms)} if self.drive else {}), **({"arrows": p.arrows} if self.drive and p.arrows else {}), **({"side": p.side} if p.side else {})})

    def hold_most(self, p):
        return 1.5 + 4.5 * min(1.6, self.brawn(p)) + BAGS.get(p.bag, 0)

    @staticmethod
    def weigh(things):
        """In days of food. Tools and small things take less room."""
        return sum(n * (1 if k in FOOD or k in BAGS or k in ("wood", "iron") else LIGHT) for k, n in things.items())

    def room(self, p):
        return max(0, self.hold_most(p) - self.weigh(self.pack(p)))

    def slowed(self, p):
        """How fast somebody walks with what they carry: up to about half of what they can carry makes no difference, a full load costs them a third."""
        load = self.weigh(p.pack or {}) + .5 * len(p.arms)
        return 1 - .35 * max(0, min(1, (load / self.hold_most(p) - .55) / .45)) if load else 1

    def fed_for(self, p):
        """How many days the food they carry would feed a grown-up."""
        return sum(v for k, v in self.pack(p).items() if k in FOOD)

    def put_in(self, p, t, things):
        """Stow as much as there is room for. Returns what fitted."""
        left, got = self.room(p), {}
        for k, n in things.items():
            if k in BAGS and not p.bag:
                p.bag = got[k] = k
                left += BAGS[k]
                got[k] = 1
                continue
            if k in FOOD or k == "wood":
                n = min(n, left)
            elif k in BAGS:
                n = n * (left >= 1)
            else:  # whole ones only
                n = min(n, int(left / self.weigh({k: 1}) + .001))
            if n > .04:
                p.pack[k] = p.pack.get(k, 0) + n
                got[k], left = n, left - self.weigh({k: n})
        self.packed(p, t)
        return got

    def take_out(self, p, t, which, n):
        """Take up to n out of the pack, from the kinds in which. Returns what came out."""
        got = {}
        for k in which:
            use = min(self.pack(p).get(k, 0), n - sum(got.values()))
            if use > 0:
                p.pack[k] -= use
                got[k] = use
        self.packed(p, t)
        return got

    def draw(self, n, which=tuple(FOOD)):
        """Take food out of the granary."""
        got = {}
        for k in which:
            use = min(self.food[k], n - sum(got.values()))
            if use > 0:
                self.food[k] -= use
                got[k] = use
        return got

    @staticmethod
    def in_words(things):
        """A few things, the way people would say it."""
        food, out = {k: v for k, v in things.items() if k in FOOD}, []
        if food:
            out.append(f"food for {days(sum(food.values()))} ({', '.join(FOOD[k] for k in food)})")
        if things.get("wood"):
            n = max(1, round(things["wood"]))
            out.append(f"{n} load{'s' if n > 1 else ''} of firewood")
        return " and ".join(out + [counted(k, n) for k, n in things.items() if k not in FOOD and k != "wood" and n > .04]) or "nothing"

    def carrying(self, p, short=False):
        """What they know about their own load. In short, food is only named and not counted, so that it stays an everyday thing."""
        has, room = self.pack(p), self.room(p)
        if short:
            food, rest = [FOOD[k] for k in has if k in FOOD], self.in_words({k: v for k, v in has.items() if k not in FOOD})
            things = [", ".join(food)] * bool(food) + [rest] * (rest != "nothing")
            return f"You carry {' and '.join(things) or 'nothing'}{f', in a {p.bag}' if p.bag and has else f' in your {p.bag}' if p.bag else ''}.{'' if room >= 1 else ' You cannot carry any more.'}{' Your load is heavy, so you walk slowly.' if self.slowed(p) < .87 else ''}"
        return f"You carry {self.in_words(has)}{f', in a {p.bag}' if p.bag and has else f' in your {p.bag}' if p.bag else ''}. {f'There is room for about {round(room)} more days of food.' if room >= 1 else 'You cannot carry any more.'}"

    # ---- what people do with it --------------------------------------------------------------------------------
    def hungry_for(self, p, t):
        """How much somebody eats now: what they would have eaten since their last meal."""
        return (.65 if p.child else 1) * max(.25, min(1.3, (t - (p.fed if p.fed is not None else t - 14)) / 24))

    def everyday_meal(self, p, t0):
        """Whoever hasn't sat down to a meal today has eaten along the way: from their pack, their shelves or the granary. Returns how much they went without, 0 to 1."""
        want = got = .65 if p.child else 1
        got = sum(self.take_out(p, t0 + DAY, FOOD, want).values())
        b = self.buildings[p.home]
        use = min(b["pantry"], want - got)
        b["pantry"] -= use
        got += use
        if got < want - .01:
            p.stores = (round(self.total_food() / max(self.need(), 1)), self.day)
            got += sum(self.draw(want - got).values())
        if got >= want * .5:
            p.fed = max(p.fed, t0 + 12)
        return 1 - got / want

    def nibble(self, p, t):
        """Nobody has to decide to eat. Once it has been a while, they have something from wherever there is food."""
        if p.player or p.infant or t - (p.fed if p.fed is not None else t) < 14 or not (self.fed_for(p) > .3 or self.buildings[p.home]["pantry"] > .5 or self.total_food() > 1):
            return
        fed, short = p.fed, self.everyday_meal(p, t - DAY)
        p.fed = t if short < .5 else fed
        p.hunger = max(0, p.hunger - 40 * (1 - short))

    def chores(self):
        """Hens, gardens, nets and snares that everybody sees to in passing bring in most of what a village needs. Less in winter or a bad year, and hardly any while the stores are full.
        What people set out to gather comes on top of it."""
        hands = sum(p.age >= 13 and not p.ill and p.health >= 35 for p in self.alive())
        need = self.need()
        year = min(1, .5 + .5 * getattr(self, "luck", 1))
        got = need * min(1, hands / max(1, .5 * len(self.alive()))) * (.6 if self.season == 3 else 1.15) * year * (1 if self.total_food() < 10 * need else .4)
        self.food["grain"] += got * .5
        self.food["roots"] += got * .5

    def ease(self):
        """For worlds saved before food moved to the background: fill the stores once, and let go of yesterday's quarrels about it."""
        self.eased = True
        self.food["grain"] += max(0, 14 * self.need() - self.total_food())
        for p in self.alive():
            p.hunger, p.health, p.stores, p.diary, p.news, p.going = 0, max(p.health, 60), None, [], [], None
            p.fed = self.day * DAY - 6.0
            if p.aim and ABOUT_FOOD.search(p.aim):
                p.aim = ""

    def act_eat(self, p, L, c, who, end):
        want, shelves = self.hungry_for(p, p.t), self.buildings[p.home]
        if self.fed_for(p) < want * .7:  # nothing to speak of on them, so off to the closest food there is
            store, near = self.buildings[6], lambda b: abs(b["x"] + b["w"] / 2 - p.x) + abs(b["y"] + b["d"] - p.y)
            open_to = [b for b in (shelves, store) if (b["pantry"] if b is shelves else self.total_food()) >= want]
            got = {}
            for b in sorted(open_to, key=near):
                spot = ("shelf with jars", "wooden chest", "dining table") if b is shelves else ("grain sacks", "barrel", "shelf with jars")
                if (yield from self.go(p, *self.item_spot(b, spot), "Getting something to eat at home" if b is shelves else "Getting something to eat from the granary")):
                    yield from self.pause(p, .1, "fetch", "Packing some food" if b is shelves else "Taking food from the granary")
                    some = min(self.room(p), want + (2 if not p.child else .7))
                    if b is shelves:
                        some = min(some, b["pantry"])
                        b["pantry"] -= some
                        got = {"grain": some}
                    else:
                        p.stores = (round(self.total_food() / max(self.need(), 1)), self.day)
                        got = self.draw(some)
                    self.put_in(p, p.t, got)
                    break
            if not got and self.fed_for(p) < .1:
                yield from self.pause(p, .1, "stand", "Looking for something to eat")
                p.stores = (round(self.total_food() / max(self.need(), 1)), self.day)
                return "You have no food on you, and there is nothing to eat at home or in the granary."
        yield from self.pause(p, .3, "eat", "Eating what they carry")
        return self.bite(p, p.t)

    def bring(self, p, kind, n):
        """Stow food somebody has just gathered. Returns what didn't fit."""
        p.haul = {} if p.haul is None else p.haul
        got = self.put_in(p, p.t, {kind: n}).get(kind, 0) if self.room(p) > .04 else 0
        if got:
            p.haul[kind] = p.haul.get(kind, 0) + got
        return max(0, n - got) if n - got > .04 else 0

    def brought(self, p):
        """What came of a trip, in words."""
        h, p.haul = p.haul or {}, {}
        far = h.pop("dragged", 0)
        return (f" You have {self.in_words(h)} from it with you." if h else "" if far else " You got nothing from it.") + (f" You dragged the rest of a deer to the granary, food for {days(far)}." if far else "")

    def load_up(self, p, t, what, home):
        """Fill the pack from the granary, the woodpile beside it, or the shelves at home. Returns what happened, in words."""
        what, b = (what or "").lower(), self.buildings[p.home if home else 6]
        shelf = b.setdefault("goods", {}) if "goods" in b or home else {}
        named = self.things_named(what, shelf) if not is_food(what) or tool_in(what) else {}
        if named:
            got = self.put_in(p, t, named)
            for k, v in got.items():
                shelf[k] -= v
            b["goods"] = {k: v for k, v in shelf.items() if v > .04}
            return f"You took {self.in_words(got)}, and have it with you." if got else "You can't carry any more than you already do."
        if tool_in(what) or re.search(r"\biron\b", what):
            return f"There is none here. Besides food there is: {self.in_words(shelf)}."
        n = min(amount(what, 4), self.room(p))
        if n < .3:
            return "You can't carry any more than you already do."
        wood = is_wood(what)
        if wood and home:
            return "There is no firewood to spare at home. It is piled up by the granary."
        if wood:
            n = min(n, max(0, self.wood))
            self.wood -= n
            got = {"wood": n}
        elif home:
            n = min(n, b["pantry"])
            b["pantry"] -= n
            got = {"grain": n}
        else:
            p.stores = (round(self.total_food() / max(self.need(), 1)), self.day)
            got = self.draw(n, kinds(what))
        if sum(got.values()) < .1:
            return "There was nothing left to take."
        self.put_in(p, t, got)
        if not home and not wood and sum(got.values()) >= 5 and p.stores[0] < 6:  # while there is plenty nobody minds, but once it runs short people notice
            x, y, _ = self.at(p, t)
            saw = [q for q, *_ in self.near(x, y, t, 18, (p.id,))]
            for q in saw:
                self.remember(q, t, f"{q.name} saw {p.name} carry food for {days(sum(got.values()))} out of the granary.", 4, about=[p.id], key=f"hoard{p.id}{self.day}")
            self.log.append({"k": "deed", "t": round(t, 2), "who": p.id, "do": "hoard", "text": f"{p.name} takes food for {days(sum(got.values()))} from the granary", "seen": [q.id for q in saw]})
        return f"You took {self.in_words(got)}, and have it with you."

    def unload(self, p, t, what, home):
        """Leave things on the shelves at home, in the granary, or on the woodpile."""
        what = (what or "").lower()
        named = self.things_named(what, self.pack(p))
        if named:
            shelf = self.buildings[p.home if home else 6].setdefault("goods", {})
            for k, v in named.items():
                p.pack[k] -= v
                shelf[k] = shelf.get(k, 0) + v
            self.packed(p, t)
            if not is_food(what) and not re.search(r"\b(everything|all)\b", what):
                return f"You left {self.in_words(named)} {'at home' if home else 'in the granary'}."
        elif tool_in(what):
            return "You had none of that with you."
        which = ["wood"] if is_wood(what) else kinds(what) if kinds(what) != list(FOOD) or "food" in what else [*FOOD, "wood"]
        got = self.take_out(p, t, which, amount(what, 99))
        for k, n in got.items():
            if k == "wood":
                self.wood += n
            elif home:
                self.buildings[p.home]["pantry"] += n
            else:
                self.food[k] += n
        return f"You left {self.in_words({**got, **named})} {'at home' if home else 'in the granary'}." if got or named else "You had none of that with you."

    def cannot_give(self, p, what):
        """Why there is nothing to hand over, if so."""
        bag = next((k for k in BAGS if k in (what or "").lower()), None)
        if tool_in(what) and not self.thing_in((what or "").lower(), self.pack(p)):
            return f"You have no {tool_in(what)} to give."
        if bag and not (self.pack(p).get(bag) or p.bag == bag):
            return f"You have no {bag} to give."
        return "" if bag or self.pack(p) else "You carry nothing you could give."

    def hand_over(self, p, who, t, what):
        """Put something into the hands of somebody right beside them. Returns what happened, in words."""
        what = (what or "").lower()
        bag = next((k for k in BAGS if k in what), None)
        self.pack(who)
        named = self.things_named(what, p.pack)
        if named:
            got = self.put_in(who, t, named)
            for k, v in got.items():
                p.pack[k] -= v
            if not got:
                return f"{who.name} can't carry any more."
            if is_food(what):  # and the food that goes with it
                more = self.take_out(p, t, kinds(what), min(self.room(who), amount(what, 1)))
                self.put_in(who, t, more)
                got.update(more)
        elif bag:
            if p.pack.get(bag):
                p.pack[bag] -= 1
            elif self.weigh(p.pack) > self.hold_most(p) - BAGS[bag]:
                return f"You can't carry all this without your {bag}."
            else:
                p.bag = None
            got = self.put_in(who, t, {bag: 1})
            if not got:
                self.put_in(p, t, {bag: 1})
        else:
            which = ["wood"] if is_wood(what) else kinds(what)
            most = min(self.room(who), amount(what, max(1, sum(p.pack.get(k, 0) for k in which) / 2)))
            got = self.take_out(p, t, which, most)
            self.put_in(who, t, got)
            if got and who.id in p.loot:  # what was stolen is back with its owner
                p.loot = {i: l for i, l in p.loot.items() if i != who.id}
        self.packed(p, t)
        if sum(got.values()) < .1:
            return f"{who.name} can't carry any more." if self.room(who) < .3 else f"You had none of that to give to {who.name}."
        words = self.in_words(got)
        self.strike(who, t, f"{p.name} gives you {words}. You have it with you now.")
        if self.drive:
            self.deed(p, t, "gift", f"gave {who.name} {words}", who)
        self.remember(who, t, f"{p.name} gave {who.name} {words}.", 3, about=[p.id], key=f"gift{p.id}{self.day}")
        self.remember(p, t, f"{p.name} gave {who.name} {words}.", 2, about=[who.id], key=f"gift{who.id}{self.day}")
        self.log.append({"k": "deed", "t": round(t, 2), "who": p.id, "do": "give", "text": f"{p.name} gives {who.name} {words}", "seen": []})
        return f"You gave {who.name} {words}."

    def bite(self, p, t):
        """Eat from the pack. Returns what happened, in words."""
        want = self.hungry_for(p, t)
        ate = self.take_out(p, t, FOOD, want)
        if not ate:
            return "You have no food on you."
        if sum(ate.values()) < want * .5:
            return "You ate the little you had, and it wasn't enough."
        p.ate, p.fed = self.day, t
        return f"You ate some {' and '.join(FOOD[k] for k in list(ate)[:2])}."

    def not_to_take(self, p, who, what, home):
        """Why this is nothing to fetch from the granary or from home. Without it, whoever wants a basket from somebody walks off and comes back with fish."""
        rule = "Take from the granary or home only gets what is stored there. For what somebody carries, the target of take is that person, and it is up to them whether they give it."
        if who and not who.alive:
            return f"{who.name} is dead, and you haven't taken anything. What is on a dead body can only be had with search."
        if who and who is not p:
            has = [k for k, o in self.who_holds(p, who, what) if o is who]
            return f"{f'The {has[0]} is' if has else 'What you want is'} with {who.name}, so you haven't taken anything. {rule}"
        store = self.buildings[p.home if home else 6].get("goods", {})
        if not what or is_food(what) or is_wood(what) or tool_in(what) or re.search(r"\biron\b|suppl|provision|ration|\bload\b|days?\b|^(from )?(the |our )?(granary|stores?)$", what) or self.things_named(what, store):
            return ""
        near = next((q for q, *_ in self.near(p.x, p.y, p.t, 12, (p.id,)) if any(o is q for _, o in self.who_holds(p, q, what))), None)
        return f"You found no {re.sub(r"^(the|a|an|my|some) ", "", what[:40])} to take.{self.have_it(p, what)}{f' {near.name} has one.' if near else ''} {rule}"

    def act_take(self, p, L, c, who, end):
        what, ref = (c["what"] or "").lower(), c.get("ref")
        if who and who is not p and who.alive:
            return (yield from self.reach_for(p, L, who, what))
        if ref and ref[0] == "l":  # that very one
            return (yield from self.pick_arm(p, ref[1], tuple(ref[1:])))
        if ARROWS.search(what):
            return (yield from self.pick_arrows(p))
        if (k := arm_in(what)) and not tool_in(what) and (self.lying or not re.search("food|bread|wood", what)):
            return (yield from self.pick_arm(p, k))
        home = "home" in what or "shel" in what
        if no := self.not_to_take(p, who, what, home):
            yield from self.pause(p, .02, "stand", "Looking for it")
            return no
        if self.room(p) >= .3:
            b = self.buildings[p.home if home else 6]
            if is_wood(what):
                going = yield from self.go(p, *self.door_of(b), "Going to fetch firewood")
            else:
                going = yield from self.go(p, *self.item_spot(b, ("shelf with jars", "wooden chest") if home else ("grain sacks", "barrel")), "Fetching food from home" if home else "Going to the granary for food")
            if not going:
                return "You couldn't get there."
            yield from self.pause(p, .15, "fetch", "Loading up")
        else:
            yield from self.pause(p, .05, "stand", "Checking their load")
        return self.load_up(p, p.t, what, home)

    def reach_for(self, p, L, who, what):
        """Put out a hand for something somebody else has. It only changes hands if they give it."""
        if not (yield from self.walk_up(p, who, 3, f"Going to {who.name} for {what[:40] or 'something'}")):
            return f"You couldn't find {who.name}."
        *side, lack = self.bargain_of(who, what)
        if lack or not any(side):
            yield from self.pause(p, .02, "stand", "Looking for it")
            return f"{who.name} doesn't have {' or '.join(lack) or 'that'} with them. What they have: {self.belongings(who)}.{self.have_it(p, what)}"
        if L:
            L.quick = True
        things, M = self.side_words(side), self.lives.get(who.id) if self.lives else None
        if M and M.doing == "give" and M.choice and M.choice["who"] == p.name:  # they are handing it over already
            yield from self.pause(p, .1, "talk", f"Taking something from {who.name}")
            return f"You held out your hand to {who.name}, who was just about to give you something."
        yield from self.pause(p, .03, "talk", f"Holding out a hand to {who.name}")
        self.strike(who, p.t, f"{p.name} holds out a hand to you for {things}, which you have with you.")
        if L and M and self.yours_now(who) and not L.unread:  # they wait for what the other does
            L.listen = {who.id}
            yield
        return f"You held out your hand to {who.name} for {things}. It only becomes yours if {who.name} gives it to you."

    def act_give(self, p, L, c, who, end):
        if ARROWS.search((c["what"] or "").lower()):
            if not self.quiver(p):
                yield from self.pause(p, .05, "stand", "Checking their load")
                return "You have no arrows to give."
            if not (yield from self.walk_up(p, who, 3, f"Bringing {who.name} something")):
                return f"You couldn't find {who.name}."
            yield from self.pause(p, .04, "talk", f"Giving {who.name} something")
            n = int(max(1, min(p.arrows, amount(c["what"].lower(), p.arrows / 2))))
            self.count_arrows(p, p.t, -n)
            self.count_arrows(who, p.t, n)
            self.strike(who, p.t, f"{p.name} gives you {arrows(n)}.")
            return f"You gave {who.name} {arrows(n)}, and have {p.arrows or 'none'} left."
        if (k := arm_in(c["what"])) and k in p.arms and not self.thing_in((c["what"] or "").lower(), self.pack(p)):
            if not (yield from self.walk_up(p, who, 3, f"Bringing {who.name} something")):
                return f"You couldn't find {who.name}."
            yield from self.pause(p, .04, "talk", f"Giving {who.name} something")
            if k in who.arms or k not in p.arms:
                return f"{who.name} has one already."
            self.disarm(p, p.t, k)
            self.arm(who, p.t, k)
            self.strike(who, p.t, f"{p.name} gives you {arm(k)}.")
            return f"You gave {who.name} your {k}."
        no = self.cannot_give(p, c["what"])
        if no:
            yield from self.pause(p, .05, "stand", "Checking their load")
            return no
        if not (yield from self.walk_up(p, who, 3, f"Bringing something to {who.name}")):
            return f"You couldn't find {who.name}."
        yield from self.pause(p, .04, "talk", f"Giving something to {who.name}")
        return self.hand_over(p, who, p.t, c["what"])

    def act_put(self, p, L, c, who, end):
        what = (c["what"] or "").lower()
        home = "home" in what or "shel" in what
        b = self.buildings[p.home if home else 6]
        if not (yield from self.go(p, *self.item_spot(b, ("shelf with jars", "wooden chest") if home else ("grain sacks", "barrel")), "Carrying things home" if home else "Carrying things to the granary")):
            return "You couldn't get there."
        yield from self.pause(p, .1, "fetch", "Unloading")
        return self.unload(p, p.t, what, home)

    def sew(self, p, what, hours):
        """Making a bag, as part of working in the workshop. Returns what came of it."""
        bag = next((k for k in BAGS if k in (what or "").lower()), None)
        if not bag:
            return self.forge_arm(p, what, hours)
        if hours < 1.5:
            return f" The {bag} isn't finished. It takes a good two hours at a stretch."
        self.pack(p)
        better = p.bag and BAGS[p.bag] < BAGS[bag]
        if better:  # wear the bigger one, and keep the old one if it fits
            old, p.bag = p.bag, bag
            self.put_in(p, p.t, {old: 1})
        elif not self.put_in(p, p.t, {bag: 1}):
            return f" You made a {bag}, but had no room for it and left it lying in the workshop."
        self.log.append({"k": "deed", "t": round(p.t, 2), "who": p.id, "do": "craft", "text": f"{p.name} makes a {bag}", "seen": []})
        return f" You made a {bag}, and have it with you."

    def packs_overnight(self, rot):
        """Once a day: food in packs spoils as it does in the granary, and what the dead carried goes to their house."""
        for p in self.people:
            if p.pack and p.alive and any(k in FOOD for k in p.pack):
                p.pack = {k: v * (1 - rot.get(k, 0)) for k, v in p.pack.items()}
            elif p.pack and any(b["id"] == p.id for b in self.remains):  # what the dead have on them stays there, until somebody takes it or it is buried with them
                p.pack = {k: v * (1 - rot.get(k, 0)) for k, v in p.pack.items()}
            elif p.pack and p.died is not None:
                self.buildings[p.home]["pantry"] += sum(v for k, v in p.pack.items() if k in FOOD)
                self.wood += p.pack.get("wood", 0)
                p.pack = {}
