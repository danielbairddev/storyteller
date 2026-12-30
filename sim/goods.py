"""Tools, iron, things people make up themselves, and swapping.

Tools:    whoever has the right one with them is quicker at that job. Without one the work gets done all the same.
Iron:     has to be broken out of the ore in the rocks. The village starts with some in the granary. Everything made of metal takes it.
Things:   anything small that somebody wants to make. It goes by the name they give it, and what it is worth is up to them.
Swaps:    one side names what they give and what they want. Both change hands at once, when the other agrees.
Whatever isn't finished stays theirs to finish, and nothing needs to be done in one go."""
import math
import re

from arms import ARMS, ARROWS, arm_in, arrows, listed

TOOLS = {  # job: what it helps with. pace: how much of the usual time is left (for the net: how much more is caught). iron: lumps it takes. work: hours to make it
    "hoe": dict(words=r"\bhoes?\b", job="farm", pace=.75, iron=1, work=1.5, what="field work"),
    "hammer": dict(words=r"\bhammers?\b|\bmallets?\b", job="build", pace=.8, iron=1, work=1.5, what="building"),
    "pickaxe": dict(words=r"\bpick[- ]?axes?\b", job="mine", pace=.5, iron=1, work=1.5, what="breaking ore"),
    "fishing net": dict(words=r"\bnets?\b", job="fish", pace=1.5, iron=0, work=2, what="fishing")}
FIRST = {"farmer": "hoe", "builder": "hammer", "smith": "hammer", "forager": "fishing net"}  # what people have from their trade
IRON = {"sword": 1, "axe": 1, "armour": 3, **{k: q["iron"] for k, q in TOOLS.items()}}
STOCK, ORE, DIG = 12, 8, 1.0  # lumps in the granary to begin with, lumps in one piece of ore, and hours to break one out
BENCHES = ("anvil", "workbench with tools")
LIGHT = .5  # how much room a tool or a small thing takes, next to a day of food
PLAY = re.compile(r"\b(toy|carv\w+|model|doll|figure|picture|painting|necklace|ring|pendant|charm)\b")
EVERY = re.compile(r"\b(everything|all|anything|whatever|things|belongings|stuff)\b")
MEALS = re.compile(r"\b(food|bread|grain|flour|wheat|meat|fish|berr\w+|roots|cabbages?|meals?|days?)\b")
VAGUE = re.compile(r"\b(tools?|things?|something|anything|stuff|goods|items?|mend\w*|repair\w*|workshop|work|weapons?)$")
ABOUT = {
    "mine": f'mine: break iron out of a piece of ore, about {DIG:.0f} hour for a lump. The target is the ore with its number. The lumps go into what you carry',
    "trade": 'trade: offer the target a swap. "what" is what you give, then the word "for", then what you want. It can be anything the two of you have with you. They can agree or not, and nothing changes hands before they do',
    "agree": "agree: accept the swap that somebody has offered you. Both sides get their things at that moment. Saying yes out loud doesn't move anything, and you can also say no"}


def tool_in(words):
    """The tool somebody means, going by the first one they name."""
    words = (words or "").lower()
    found = [(m.start(), k) for k, q in TOOLS.items() if (m := re.search(q["words"], words))]
    return min(found)[1] if found and not PLAY.search(words) else None


def is_iron(words):
    return bool(re.search(r"\biron\b|\blumps?\b|\bore\b", words))


def counted(k, n=1):
    """a hoe, 3 lumps of iron, wooden shoes"""
    if k == "iron":
        n = max(1, round(n))
        return "a lump of iron" if n == 1 else f"{n} lumps of iron"
    n = max(1, round(n))
    if n > 1:
        return f"{n} {k}" if k.endswith("s") else f"{n} {k}{'es' if k.endswith(('sh', 'ch', 'x')) else 's'}"
    return k if k.endswith("s") and not k.endswith("ss") else f"{'an' if k[0] in 'aeiou' else 'a'} {k}"


def pieces(words):
    return [w.strip() for w in re.split(r"[,;+]|\band\b|\bplus\b", (words or "").lower()) if w.strip()]


def thing_called(words):
    """What somebody wants to make, by the name they give it: (name, how many). Empty if they name nothing in particular."""
    from pack import WORDS
    w = re.sub(r"[\"“”]", "", (words or "").lower()).strip()
    w = re.sub(r"^(?:(?:i|we|you|will|i'll|want|need|to|let's|try|start|finish|keep|go|on|working|work|make|making|craft|crafting|carve|carving|sew|sewing|weave|weaving|knit|knitting|forge|forging|build|building|shape|shaping|cut|cutting)\b[ :]*)+", "", w)
    w = re.split(r"\s+(?:for|because|so|to|out|from|made|with|using|in|at|that|which|while|as|by|when|if)\b|[.,:;(!?]| - |\band\b", w)[0].strip()
    m = re.match(r"(\d+|" + "|".join(k for k in WORDS if k != "half") + r")\s+", w)
    n = 1
    if m:
        n, w = max(1, min(6, int(m[1]) if m[1].isdigit() else WORDS[m[1]])), w[m.end():]
    w = re.sub(r"^(?:(?:a|an|the|some|my|our|his|her|their|another|new|few|pair of|set of)\s+)+", "", w)
    w = re.sub(r"[^a-z' -]", "", w).strip(" -'")
    if not w or len(w) > 34 or len(w.split()) > 4 or VAGUE.search(w) or MEALS.search(w) and not PLAY.search(w):
        return "", 0
    return (w[:-1] if n > 1 and w.endswith("s") and not w.endswith("ss") else w), n


def same(a, b):
    """Whether two sides of a swap come to the same."""
    return {k: round(v, 1) for k, v in a[0].items()} == {k: round(v, 1) for k, v in b[0].items()} and sorted(a[1]) == sorted(b[1]) and a[2] == b[2]


class Goods:
    tooled = False  # whether people have been given what belongs to their trade
    dug = {}        # how many lumps have come out of each piece of ore

    def first_tools(self, t):
        self.tooled = True
        store = self.buildings[6]
        if "goods" not in store:
            store["goods"] = {"iron": float(STOCK)}
        for p in self.alive():
            k = FIRST.get(p.role)
            if k and p.age >= 13 and not p.player and not any(q in self.pack(p) for q in TOOLS):
                self.put_in(p, t, {k: 1})

    def handy(self, p, job):
        """What the tool they have with them does for this job. 1 without one."""
        if not self.drive or not p.pack:
            return 1
        if job == "wood":
            return .75 if "axe" in p.arms else 1
        return next((q["pace"] for k, q in TOOLS.items() if q["job"] == job and p.pack.get(k)), 1)

    # ---- which things are meant ----------------------------------------------------------------------------------
    def thing_in(self, words, has):
        """Which tool, small thing or iron out of has somebody names. None if it is something else, such as food or a weapon."""
        from pack import BAGS, FOOD
        k = tool_in(words)
        if k:
            return k if k in has else None
        for k in sorted((k for k in has if k not in FOOD and k not in BAGS and k not in TOOLS and k not in ("wood", "iron")), key=len, reverse=True):
            if k in words or re.search(rf"\b{re.escape(k.split()[-1])}s?\b", words):
                return k
        return "iron" if "iron" in has and is_iron(words) and not arm_in(words) else None

    def things_named(self, words, has):
        """{which: how many} of the tools, small things and iron out of has that somebody names."""
        from pack import BAGS, FOOD, amount
        out = {}
        for w in pieces(words):
            if EVERY.search(w) and not MEALS.search(w):
                out.update({k: n for k, n in has.items() if k not in FOOD and k not in BAGS and k != "wood"})
            elif k := self.thing_in(w, has):
                out[k] = min(has[k], max(1, round(amount(w, has[k] if k == "iron" else 1))))
        return out

    def have_it(self, p, words):
        """Said to whoever looks for something with others that they carry themselves."""
        *side, lack = self.bargain_of(p, words)
        return f" You have {self.side_words(side)} with you yourself." if any(side) and not lack else ""

    def bargain_of(self, q, words):
        """What somebody's side of a swap is: (what is in their pack, weapons, arrows, the words for whatever they haven't got)."""
        from pack import BAGS, FOOD, amount, is_wood, kinds
        has, bags = dict(self.pack(q)), {k: self.pack(q).get(k, 0) + (q.bag == k) for k in BAGS}
        pack, arms, n, lacks = {}, [], 0, []
        for w in pieces(words):
            k, bag = self.thing_in(w, has), next((b for b in BAGS if b in w), None)
            if k:
                want = max(1, round(amount(w, 1)))
                pack[k] = want
                if want > has[k]:
                    lacks.append(counted(k, want))
            elif bag:
                pack[bag] = 1
                if not bags[bag]:
                    lacks.append(f"a {bag}")
            elif ARROWS.search(w):
                n = max(1, round(amount(w, 6)))
                if n > self.quiver(q):
                    lacks.append(arrows(n))
            elif (a := arm_in(w)) and not PLAY.search(w):
                arms.append(a)
                if a not in q.arms:
                    lacks.append(listed([a]))
            elif is_wood(w) and not tool_in(w):
                pack["wood"] = max(1, round(amount(w, 1)))
                if pack["wood"] > has.get("wood", 0) + .1:
                    lacks.append(f"{pack['wood']} load{'s' if pack['wood'] > 1 else ''} of firewood")
            elif MEALS.search(w) and not tool_in(w):
                want = amount(w, 1)
                for f in kinds(w):
                    use = min(want, has.get(f, 0))
                    if use > .04:
                        pack[f], want = pack.get(f, 0) + use, want - use
                if want > .15:
                    lacks.append("that much food")
            else:
                lacks.append(re.sub(r"^(?:my|your|some|the|a|an|his|her|their)\s+", "", w))
        return pack, arms, n, lacks

    def side_words(self, side):
        pack, arms, n = side
        return " and ".join(w for w in ([self.in_words(pack)] if pack else []) + ([listed(arms)] if arms else []) + ([arrows(n)] if n else []))

    def who_holds(self, p, q, words):
        """A thing two people talk about, and which of them has it: [(thing, who)]. "Here is your hoe" hands nothing over, and both of them should know that."""
        from pack import BAGS
        w, out = words.lower(), []

        def named(o):
            has = {**{k: n for k, n in (o.pack or {}).items() if n > .04}, **({o.bag: 1} if o.bag else {})}
            return {*([k] if (k := self.thing_in(w, has)) else []), *(b for b in BAGS if b in has and re.search(rf"\b{b}\b", w)), *([a] if (a := arm_in(w)) and a in o.arms and not tool_in(w) else [])}
        mine, theirs = named(p), named(q)
        return [(k, p) for k in sorted(mine - theirs)] + [(k, q) for k in sorted(theirs - mine)]

    def in_sight(self, q):
        """The tools and other things anybody can see on them."""
        from pack import BAGS, FOOD
        return [counted(k, n) for k, n in (q.pack or {}).items() if k not in FOOD and k not in BAGS and k != "wood" and n > .04][:3]

    def not_there(self, p, words):
        """Somebody wants to use a tool or a small thing: whether they have it at all, and who does."""
        w = (words or "").lower()
        k = tool_in(w)
        mine = self.thing_in(w, self.pack(p))
        if mine:
            return f"You have {counted(mine)} with you." + (f" It helps you with {TOOLS[mine]['what']} when you do that work." if mine in TOOLS else "")
        near = [(q, x) for q, *_ in self.near(p.x, p.y, p.t, 12, (p.id,)) if q.pack and (x := self.thing_in(w, q.pack))]
        if not k and not near:
            return ""
        return f"You have no {k or near[0][1]}." + (f" {near[0][0].name} has one." if near else "")

    # ---- making them ---------------------------------------------------------------------------------------------
    def metal_for(self, p, words):
        """What they want to make takes this much iron, and this much there is, on them and in the granary."""
        w = (words or "").lower()
        k = tool_in(w) or (None if PLAY.search(w) else arm_in(w))
        need = IRON.get(k, 0)
        if not need or (p.half or {}).get(k):  # the iron went into it when it was begun
            return k, 0, 0
        return k, need, self.pack(p).get("iron", 0) + (self.buildings[6].get("goods") or {}).get("iron", 0)

    def workbench(self, p):
        """The closest place with the tools to make things: (where to stand, the building it is in or None). None if there is none anywhere."""
        inside = lambda i: next((b for b in self.buildings if b["x"] < i["x"] < b["x"] + b["w"] and b["y"] < i["y"] < b["y"] + b["d"]), None)
        got = [(math.hypot(i["x"] - p.x, i["y"] - p.y), i["x"], i["y"] + i["d"] + .5, inside(i)) for i in self.items if i["k"] in BENCHES]
        got += [(math.hypot(b["front"][0] - p.x, b["front"][1] - p.y) if b.get("front") else math.hypot(b["x"] - p.x, b["y"] - p.y), *self.door_of(b), b) for b in self.buildings if "workshop" in b["kind"] and b["p"] >= 1 and not any(q[3] is b for q in got)]
        if not got:
            return None
        _, x, y, b = min(got, key=lambda q: q[:3])
        return (x + .5, y) if b is None else None, b

    def bench_spot(self, p):
        """Where to stand to make something, or None if it has to be done by hand."""
        got = self.workbench(p)
        return got and (got[0] or self.item_spot(got[1], BENCHES))

    def no_metal(self, p, words):
        """Why it can't be made, if there is no iron for it or no place to work it."""
        k = tool_in((words or "").lower()) or (None if PLAY.search((words or "").lower()) else arm_in((words or "").lower()))
        if IRON.get(k) and not self.workbench(p):
            return f"{counted(k)[0].upper()}{counted(k)[1:]} is made of iron, and iron can only be worked at an anvil or a workbench. There is none here yet. A workshop has them, and anybody can build one."
        k, need, have = self.metal_for(p, words)
        if need <= have + .01:
            return ""
        return f"{counted(k)[0].upper()}{counted(k)[1:]} takes {counted('iron', need)}, and there is {counted('iron', have) + ' in all' if have >= 1 else 'none left'}, on you or in the granary. It has to be broken out of iron ore{self.where_ore(p)}"

    def use_metal(self, p, k):
        need = IRON.get(k, 0)
        mine = min(need, self.pack(p).get("iron", 0))
        if mine:
            p.pack["iron"] -= mine
        store = self.buildings[6].setdefault("goods", {})
        store["iron"] = max(0, store.get("iron", 0) - (need - mine))

    def so_far(self, p, k, hours, need):
        """Add these hours to what they have put into something already. Returns how many are still missing."""
        done = (p.half or {}).get(k, 0) + hours
        rest = {w: h for w, h in (p.half or {}).items() if w != k}
        p.half = rest if done >= need - .3 else {**rest, k: round(done, 2)}
        return max(0, need - done) if done < need - .3 else 0

    def make(self, p, words, hours):
        """What comes of a stretch of work in the workshop. Returns it in words."""
        from pack import BAGS
        w = (words or "").lower()
        tool, bag = tool_in(w), next((k for k in BAGS if k in w), None)
        if not tool and (bag or not PLAY.search(w) and (arm_in(w) or ARROWS.search(w))):
            return self.sew(p, words, hours)
        k, n = (tool, 1) if tool else thing_called(w)
        if not k:
            return ""
        from structures import STRUCTURES
        if not tool and (k in STRUCTURES or k.split()[-1] in STRUCTURES):
            return f" But nothing came of the {k}: that is something to build, not something to carry."
        need = TOOLS[k]["work"] if tool else 1 + .5 * (n - 1)
        if tool and not (p.half or {}).get(k):
            if no := self.no_metal(p, w):
                return " " + no
            self.use_metal(p, k)
        left = self.so_far(p, k, hours, need)
        name = counted(k, n)
        if left:
            return f" You began {name}. It takes about {max(.5, round(left * 2) / 2):g} more hours."
        self.log.append({"k": "deed", "t": round(p.t, 2), "who": p.id, "do": "craft", "text": f"{p.name} makes {name}", "seen": []})
        got = self.put_in(p, p.t, {k: n}).get(k, 0)
        if got < n:
            store = self.buildings[6].setdefault("goods", {})
            store[k] = store.get(k, 0) + n - got
            return f" You made {name}, but couldn't carry {'it' if n == 1 else 'all of it'}, so {'it is' if n == 1 else 'the rest is'} in the granary."
        it = "It is" if n == 1 and not k.endswith("s") else "They are"
        return f" You made {name}. {it} with you, and nobody else has {'it' if it == 'It is' else 'them'} until you give {'it' if it == 'It is' else 'them'} away."

    # ---- iron ----------------------------------------------------------------------------------------------------
    def ore_known(self, p):
        """The closest pieces of iron ore they know of that still have something in them."""
        if getattr(self, "irons", None) is None:
            self.irons = [i for i, o in enumerate(self.objects) if o["k"] == "iron ore"]
        got = [(math.hypot(self.objects[i]["x"] - p.x, self.objects[i]["y"] - p.y), i) for i in self.irons if self.changed.get(i) != "gone" and self.known(p, self.objects[i]["x"], self.objects[i]["y"])]
        return sorted(got)

    def where_ore(self, p):
        from lay import way
        got = self.ore_known(p)[:1]
        if not got:
            return ", and you don't know of any. It is found among the rocks."
        d, i = got[0]
        return f". The closest you know of is iron ore {i + 1}, {max(1, round(d))} steps {way(self.objects[i]['x'] - p.x, self.objects[i]['y'] - p.y)}."

    def do_mine(self, p, end, low):
        why = "Breaking iron out of the rock"
        for i in self.near_objects(p, ("iron ore",), 1):
            if not (yield from self.go(p, *self.beside(self.objects[i]), why)):  # there is room for more than one at the same rock
                return False
            n = 0
            while self.dug.get(i, 0) < ORE and self.room(p) >= 1 and (not n or p.t < end - .2):
                yield from self.stay(p, p.t + DIG * self.handy(p, "mine") / self.eff(p, "craft"), "chop", why)
                if self.dug.get(i, 0) >= ORE:  # the others got the last of it
                    break
                self.dug = {**self.dug, i: self.dug.get(i, 0) + 1}
                n += 1
                self.bring(p, "iron", 1)
                if self.dug[i] >= ORE:
                    self.change(p.t, "o", i, "gone")
                    self.worked(p, "got the last iron out of", "piece of ore")
            return n > 0
        return False

    # ---- swapping ------------------------------------------------------------------------------------------------
    def offered(self, p, t):
        """The swap somebody has offered them, as long as that person is still about."""
        L = self.lives.get(p.id) if self.lives else None
        o = getattr(L, "swap", None)
        if not o:
            return None
        q = self.by_id(o["from"])
        if t - o["t"] > 1.5 or not q.alive or self.captive(q, t):
            L.swap = None
            return None
        x, y, _ = self.at(q, t)
        return o if math.hypot(x - p.x, y - p.y) < 24 else None

    def goods_choices(self, p, t, sees):
        out = []
        if p.age >= 8 and any(not q.wild and q.age >= 8 and not self.captive(q, t) for q, *_ in sees):
            out.append("trade")
        if self.offered(p, t):
            out.append("agree")
        if p.age >= 13 and self.ore_known(p):
            out.append("mine")
        return out

    def goods_news(self, p, t, do):
        """What only matters while it is possible."""
        from lay import way
        out, o = [], self.offered(p, t)
        if o:
            out.append(f"{self.by_id(o['from']).name} has offered you a swap: you would get {o['gives']}, and give {o['wants']}, which you have with you. They are waiting for an answer.")
        if "mine" in do:
            near = [f"iron ore {i + 1} ({max(1, round(d))} steps {way(self.objects[i]['x'] - p.x, self.objects[i]['y'] - p.y)})" for d, i in self.ore_known(p)[:2]]
            out.append("Iron ore you know of: " + ", ".join(near) + ".")
        also = [ABOUT[k] for k in ABOUT if k in do]
        if also:
            out.append("You can also choose:\n" + "\n".join("- " + w for w in also))
        return out

    def act_trade(self, p, L, c, who, end):
        m = re.match(r"\s*(?:to )?(?:swap|trade|offer|give|exchange)?\s*(.+?)\s+(?:for|in exchange for|in return for|against)\s+(.+)", (c["what"] or "").strip(), re.I | re.S)
        if not m:
            yield from self.pause(p, .05, "stand", "Thinking about a swap")
            return "You didn't offer anything yet, because you didn't say both what you give and what you want for it."
        L.quick = True
        *mine, lack = self.bargain_of(p, re.sub(r"\s+in (?:exchange|return)$", "", m[1]))
        if lack or not any(mine):
            yield from self.pause(p, .05, "stand", "Checking their load")
            return f"You can't offer that: you don't have {' or '.join(lack) or 'it'} with you."
        if not (yield from self.walk_up(p, who, 3, f"Going to offer {who.name} a swap")):
            return f"You couldn't find {who.name}."
        yield from self.pause(p, .06, "talk", f"Offering {who.name} a swap")
        *theirs, lack = self.bargain_of(who, m[2])
        M = self.lives.get(who.id)
        if lack or not any(theirs):
            has = self.belongings(who)
            self.strike(who, p.t, f"{p.name} asks whether you would swap {m[2].strip(' .')} for {self.side_words(mine)}, but you don't have that with you.")
            return f"{who.name} doesn't have {' or '.join(lack) or 'that'} with them. What they have: {has}.{self.have_it(p, m[2])}"
        if not M or self.captive(who, p.t):
            return f"{who.name} is in no state to answer."
        o = self.offered(p, p.t)
        if o and o["from"] == who.id and all(same(a, b) for a, b in ((mine, o["theirs"]), (theirs, o["mine"]))):  # both have named the very same swap, so they agree
            return self.swap(p, who, o, p.t)
        M.swap = {"from": p.id, "mine": mine, "theirs": theirs, "gives": self.side_words(mine), "wants": self.side_words(theirs), "t": p.t}
        self.log.append({"k": "deed", "t": round(p.t, 2), "who": p.id, "do": "trade", "text": f"{p.name} offers {who.name} {M.swap['gives']} for {M.swap['wants']}", "seen": []})
        self.strike(who, p.t, f"{p.name} offers you a swap: {p.name} would give you {M.swap['gives']}, and you would give {p.name} {M.swap['wants']}.")
        return f"You offered {who.name} {M.swap['gives']} for {M.swap['wants']}. They haven't answered yet."

    def act_agree(self, p, L, c, who, end):
        o = self.offered(p, p.t)
        if not o:
            yield from self.pause(p, .05, "stand", "Looking around")
            return "The offer doesn't stand any more."
        q = self.by_id(o["from"])
        if not (yield from self.walk_up(p, q, 3, f"Going to swap with {q.name}")):
            return f"You couldn't get to {q.name}."
        yield from self.pause(p, .05, "talk", f"Swapping with {q.name}")
        return self.swap(p, q, o, p.t)

    def swap(self, p, q, o, t):
        """p says yes to what q offered. Either both sides change hands, or nothing does."""
        L = self.lives.get(p.id)
        if L:
            L.swap = None
        no = self.cant_part(q, p, o["mine"]) or self.cant_part(p, q, o["theirs"]) or self.cant_hold(p, o["mine"], o["theirs"]) or self.cant_hold(q, o["theirs"], o["mine"])
        if no:
            self.strike(q, t, f"{p.name} agrees to your swap, but it comes to nothing: {no}")
            return f"You agreed, but the swap came to nothing: {no}"
        for a, b, side in ((q, p, o["mine"]), (p, q, o["theirs"])):
            self.hands_out(a, t, side)
        for b, side in ((p, o["mine"]), (q, o["theirs"])):
            self.gets_in(b, t, side)
        self.strike(q, t, f"{p.name} agrees to the swap. You have {o['wants']} now, and {p.name} has {o['gives']}.")
        self.deed(q, t, "trade", f"swapped {o['gives']} for {o['wants']} with {p.name}", p)
        self.deed(p, t, "trade", f"swapped {o['wants']} for {o['gives']} with {q.name}", q)
        for a, b in ((p, q), (q, p)):
            self.remember(a, t, f"{q.name} swapped {o['gives']} for {p.name}'s {re.sub(r'^an? ', '', o['wants'])}.", 3, about=[b.id], key=f"swap{b.id}{int(t)}")
        self.event(t, f"{q.name} and {p.name} swap {o['gives']} for {o['wants']}.", 1, (p.x, p.y), (q.id, p.id))
        self.log.append({"k": "deed", "t": round(t, 2), "who": p.id, "do": "trade", "text": f"{p.name} agrees: {q.name} gets {o['wants']}, and {p.name} gets {o['gives']}", "seen": []})
        return f"You agreed to the swap. You have {o['gives']} now, and {q.name} has {o['wants']}."

    def cant_part(self, a, b, side):
        from pack import BAGS
        pack, arms, n = side
        if any(self.pack(a).get(k, 0) + (k in BAGS and a.bag == k) < v - .06 for k, v in pack.items()) or any(k not in a.arms for k in arms) or n > self.quiver(a):
            return f"{a.name} doesn't have all of it any more."
        twice = [k for k in arms if k in b.arms]
        return f"{b.name} has {listed(twice)} already." if twice else ""

    def cant_hold(self, b, gets, gives):
        """Whether everything still fits, bags included."""
        from pack import BAGS
        after = dict(self.pack(b))
        for k, v in gives[0].items():
            after[k] = after.get(k, 0) - v
        for k, v in gets[0].items():
            after[k] = after.get(k, 0) + v
        bag = b.bag
        for k in BAGS:
            if after.get(k, 0) < 0:  # the one they wear goes
                after[k], bag = 0, None
        for k in BAGS:
            if not bag and after.get(k, 0) >= 1:
                after[k], bag = after[k] - 1, k
        worn = b.bag
        b.bag = bag
        most = self.hold_most(b)
        b.bag = worn
        return f"{b.name} can't carry all that." if self.weigh(after) > most + .1 else ""

    def hands_out(self, a, t, side):
        pack, arms, n = side
        from pack import BAGS
        for k, v in pack.items():
            if k in BAGS and not a.pack.get(k):
                a.bag = None
            else:
                a.pack[k] = a.pack.get(k, 0) - v
        a.arrows = self.quiver(a) - n
        self.disarm(a, t, *arms)

    def gets_in(self, b, t, side):
        pack, arms, n = side
        for k in sorted(pack, key=lambda k: k not in ("basket", "backpack")):  # the bag first, for the rest to go in
            if k in ("basket", "backpack") and not b.bag:
                b.bag = k
            else:
                b.pack[k] = b.pack.get(k, 0) + pack[k]
        b.arrows = self.quiver(b) + n
        self.arm(b, t, *arms)
