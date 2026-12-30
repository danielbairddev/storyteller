"""Every action is done to something, and people have to say to what, by a name or a number that is on the list they are given with every decision.
Nothing is guessed from their words. A choice that doesn't fit isn't carried out: they are told why at once, and choose again."""
import math, re
from arms import arm_in
from goods import IRON, PLAY, tool_in
from labels import BUSHES, GONE, NEEDS, STATE, TREES, WANTS, field_job, in_order, ranges
from lay import WAYS
from model import No

FOLK = {"say", "join", "give", "teach", "court", "hit", "stop", "run", "tie", "lock", "free", "kill", "shoot", "rob", "trade", "tend"}  # done to people or animals
BODY = {"search", "carry", "bury"}
FIRST = "start a field"
IN_PLACE = "it is in place already"
MAYBE = {"explore", "watch", "hunt", "put", "guard"}  # these also work without a target
THINGS = {"go", "farm", "wood", "forage", "mine", "build", "use", "take"}
NEW, FIELD, ALL, SELF = "something new", "start another field", "everyone", "yourself"
WHAT = {"give": "what you hand over", "rob": "what you want to take", "craft": "what you make", "say": "the exact words", "court": "the exact words"}  # nothing happens without it
NUMBERED = re.compile(r"\b(oak|birch|pine|dead tree|berry bush|berry bushe|mushroom|leafy bush|iron ore|plot)s?\b((?:[ ,#]|and\b|to\b|-|\d+)*\d+)")
TAIL = {"farm": "single plots, by their numbers", "wood": "any other tree you know, by kind and number", "forage": "any other bush or mushrooms you know, by kind and number", "mine": "any other ore you know, by its number",
        "go": "anybody or anything else that has a name or a number here, or a number of steps in a direction", "watch": "any place you know", "say": "anybody else you know, by name"}
JOB = {**{k: "wood" for k in TREES}, **{k: "forage" for k in BUSHES[:3]}, "iron ore": "mine", "plot": "farm"}


def bare(w):
    """The name on its own: without "the", without what stands in brackets behind it."""
    w = re.sub(r"\s*\(.*", "", str(w)).strip().strip("\"'.").lower()
    return re.sub(r"^(the|a|an) (?=\w)", "", w)


class Choices(dict):
    """The targets of every choice, together with what was already known not to work when they were asked."""
    at = frozenset()       # places they are standing at
    along = frozenset()    # people who are going along with them
    stood = None           # where they stood
    bare = False           # no berries on the bushes at this time of year
    foes = ()              # goblins, animals and the other side in a battle, when they are close
    friends = frozenset()  # everybody else around who hasn't attacked them
    metal = {}             # why something made of iron can't be made
    picked = frozenset()   # bushes, trees and ore somebody is at, or has seen to today
    sites = {}             # for each building site its blocks: {number: None if it is missing, or why nothing can be put there}


class Targets:
    tags = None  # the number of every weapon that lies around
    taken = frozenset()  # what somebody is working on already

    def tag(self, it):
        """A weapon keeps its number for as long as it lies where it is."""
        self.tags = {} if self.tags is None else self.tags
        if it not in self.tags:
            self.tags[it] = sum(k[0] == it[0] for k in self.tags) + 1
        return f"{it[0]} {self.tags[it]}"

    def building_id(self, b):
        name = self.name_of(b)
        return f"{b['kind']} {b['id']}" if b["p"] < 1 or sum(self.name_of(o) == name for o in self.buildings) > 1 else name

    def lying_near(self, p, far=16):
        return [(d, it) for d, it in sorted((math.hypot(it[1] - p.x, it[2] - p.y), it) for it in self.lying) if d < far and self.clear(p.x, p.y, it[1], it[2])]

    def closest_things(self, p, kinds, n=4):
        old, p.aimed = p.aimed, None
        got = self.closest(p, kinds, n)
        p.aimed = old
        return [f"{self.objects[i]['k']} {i + 1}" for i in got]

    # ---- what there is to choose from -----------------------------------------------------------------------------------
    def targets(self, p, t, sees, do, away=()):
        """For each choice: what it can be done to right now, as {name: what is meant}. away: people they have on their mind but can't see."""
        near = [q for q, *_ in sees] + [q for q in (self.enemies(p, t) if p.age >= 13 else []) if not any(q is o for o, *_ in sees)]
        folk = [q for q in near if not q.wild]
        names = lambda l: {q.name: ("p", q.id) for q in l}
        fits = {"say": lambda q: not q.wild, "join": lambda q: not q.wild, "give": lambda q: not q.wild, "teach": lambda q: not q.wild, "court": lambda q: not q.wild and self.suits(p, q), "trade": lambda q: not q.wild and q.age >= 8 and not self.captive(q, t),
                "tie": lambda q: self.can_tie(q, t) or self.captive(q, t) == "held", "lock": lambda q: q.tied and q.cell is None, "free": lambda q: self.captive(q, t) in ("held", "tied"), "kill": lambda q: self.helpless(q, t),
                "rob": lambda q: not q.wild and self.belongings(q) != "nothing", "tend": lambda q: q.bleed}
        can = Choices({k: names([q for q in near if fits.get(k, lambda q: True)(q)]) for k in do if k in FOLK})
        if "join" in can:
            can.along = frozenset(w for w in can["join"] if self.goes_with(self.named(w), p))
            can["join"] = {w: r for w, r in can["join"].items() if w not in can.along}
        against = self.enemies(p, t) if p.age >= 13 else []
        can.foes = tuple(q.name for q in against if q.wild or q.side and p.side)
        can.friends = frozenset(q.name for q in folk if q not in against)
        can.picked, can.stood, can.bare = frozenset(self.taken), (p.x, p.y), self.season not in (1, 2)
        if "craft" in do:
            can.metal = {q: w for q in IRON if (w := self.no_metal(p, q))}
        can.sites = {b["id"]: self.block_state(b) for b in self.buildings if b["p"] < 1} if "build" in do else {}
        if "say" in can:
            can["say"] = {ALL: ("all",), **can["say"]}
        if "tend" in can and p.bleed:
            can["tend"] = {SELF: ("p", p.id), **can["tend"]}
        if "free" in can:
            can["free"].update(names([q for q in self.bodies() if q.cell is not None]))
        places = self.go_places(p)
        for k in do:
            if k in BODY:
                can[k] = {b["name"]: ("p", b["id"]) for _, b in self.dead_here(p)} if self.remains else {}
                if k == "search":
                    can[k].update({r: ("w", r) for _, r in self.ruins_here(p) if not p.places[r].get("searched")})
            elif k == "go":
                can.at = frozenset(w for w, r in places.items() if self.right_at(p, r))
                can[k] = {**names([q for q in away if q.alive]), **{w: r for w, r in places.items() if w not in can.at}}  # by name, or "Kestrel's cottage" is the closest thing to Kestrel on the list
            elif k == "watch":
                can[k] = names(near)
            elif k == "explore":
                can[k] = {w: ("w", w) for w, q in p.places.items() if q["by"]}
            elif k in ("wood", "mine"):
                can[k] = {w: ("o",) for w in (self.closest_things(p, TREES) if k == "wood" else [f"iron ore {i + 1}" for _, i in self.ore_known(p)[:4]])}
            elif k == "forage":
                can[k] = {w: ("o",) for w in self.closest_things(p, [q for q in BUSHES[:2] if q != "berry bush" or self.season in (1, 2)])}
            elif k == "farm":
                own = {}
                for i, f in enumerate(self.fields):
                    if f["stage"] in NEEDS and (f["stage"] or self.season == 0):
                        own.setdefault(f.get("of", 1), []).append(i + 1)
                can[k] = {**{f"field {of}": ("field", n) for of, n in sorted(own.items())}, **({FIELD if self.fields else FIRST: ("new",)} if p.age >= 13 else {})}
            elif k == "build":
                can[k] = {**{self.building_id(b): ("b", b["id"]) for b in self.buildings if b["p"] < 1}, **({NEW: ("new",)} if p.age >= 13 else {})}
            elif k == "use":
                can[k] = {w: ("w", w) for w in self.close_by(p, 16)}
            elif k in ("take", "put"):
                can[k] = {"granary": ("store",), **({"home": ("home",)} if p.home != 6 else {})}
                if k == "take":
                    can[k] = {**names([q for q in folk if q not in against and self.belongings(q) != "nothing"]), **can[k]}  # it is theirs to give: see reach_for in pack.py
                    loose = self.lying_near(p)
                    can[k] = {**{self.tag(it): ("l", *it) for _, it in loose if it[0] != "arrow"}, **({"arrows": ("arrows",)} if any(it[0] == "arrow" for _, it in loose) else {}), **can[k]}
            elif k == "guard":
                can[k] = {"here": ("w", "here"), **({"gate": ("w", "the gate"), "arrow slit": ("w", "an arrow slit")} if self.gate_near(p) else {})}
        return can

    def go_places(self, p):
        """Everywhere somebody could name to walk to."""
        fire = lambda x, y: self.known(p, x, y)
        out = {"the village fire": ("w", "the village fire")} if fire(*self.fire) else {}
        out["granary"] = ("b", 6)
        if p.home != 6:
            out["home"] = ("w", "home")
        for b in self.buildings:
            if b["id"] != 6 and b["id"] != p.home and any(self.known(p, x, y) for x, y in ((b["x"], b["y"] + b["d"] - 1), (b["x"] + b["w"] - 1, b["y"] + b["d"] - 1), (b["x"], b["y"]))):
                out[self.building_id(b)] = ("b", b["id"])
        if self.fields:
            out.update({f"field {n}": ("f", next(i for i, f in enumerate(self.fields) if f.get("of", 1) == n)) for n in sorted({f.get("of", 1) for f in self.fields})})
        if any(i["k"] == "stone well" for i in self.items):
            out["well"] = ("w", "the well")
        out.update({k: ("w", k) for k in p.places})
        out.update({f"land to the {k}": ("w", f"40 steps {k}") for k in WAYS[::2]})
        return out

    def target_lines(self, can, do, called, only=None):
        """The list they choose from. Choices with the same targets stand together."""
        rows, none = {}, []
        for k in do:
            if k not in can:
                none.append(called.get(k, k))
            elif not only or k in only:
                l = [*can[k]][:20 if k == "go" else 16]
                more = [TAIL[k]] if k in TAIL and (k != "say" or len(l) < 9) and FIRST not in l else []
                rows.setdefault((*l, *more, *(["null"] if k in MAYBE or not l else [])), []).append(called.get(k, k))
        return "TARGETS right now:\n" + "\n".join(f"- {', '.join(ks)}: {', '.join(l)}" for l, ks in rows.items()) + (f"\n- {', '.join(none)}: null" if none and not only else "")

    # ---- what they chose -------------------------------------------------------------------------------------------------
    def read_target(self, p, d, can, do, called):
        """Puts a choice into the engine's own words, or says why it can't be done. Works on the list they were given, so that it doesn't matter what has happened since."""
        k = {v: a for a, v in called.items()}.get(d.get("do"), d.get("do"))
        word = called.get(k, k)
        if k not in do:
            return No(f"\"{word}\" isn't one of your choices right now. They are: {', '.join(called.get(q, q) for q in do)}.")
        what, say = d.get("what"), self.words_here
        what = what.strip() if isinstance(what, str) and what.strip().lower() not in ("null", "none") else ""
        if k in WHAT and not what:
            return No(f"\"{word}\" needs \"what\": {WHAT[k]}.")
        if k == "trade" and not re.search(r"\w for \w", what):
            return No('"trade" needs "what": what you give, then the word "for", then what you want.')
        raw = d["target"] if "target" in d else d.get("who")
        raw = ", ".join(map(str, raw)) if isinstance(raw, list) else raw if isinstance(raw, str) else ""
        named = bare(raw)
        named = "" if named in ("null", "none", "nobody", "nothing") else named
        out = {**d, "do": k, "who": None, "what": what or None, "target": raw if named else None, "ref": None}
        if k == "hunt" and (m := NUMBERED.search(named)):
            return No(f"You can't hunt {raw.strip()}. For that, choose {JOB.get(m[1].replace('bushe', 'bush').replace('mushroom', 'mushrooms'), 'forage')}.")
        if k == "craft" and not PLAY.search(what.lower()) and (no := can.metal.get(tool_in(what.lower()) or arm_in(what.lower()))):
            return No(f"{no} Without iron, people can make a basket, a backpack, a club, a spear, a bow, arrows, a shield, a fishing net or any small thing.")
        if k not in can:  # it needs none, and whatever they named makes no difference
            return out
        have = can[k]
        opts = [say(w) for w in have][:12] + ([TAIL[k]] if k in TAIL and (k != "farm" or FIRST not in have) else [])
        list_ = f" What you can choose for \"{word}\": {', '.join(opts)}." if opts else f" There is nothing here to {word}."
        if not named:
            if k in MAYBE or not have and k in THINGS:
                return out
            return No(f"\"{word}\" needs a target.{list_}")
        ref = next((r for w, r in have.items() if named in (bare(w), bare(say(w)))), None)
        if not ref and k == "tend" and named in ("me", "myself", "self", "you", p.name.lower()):
            ref = have.get(SELF)
        if not ref and k == "go" and (at := next((w for w in can.at if named in (bare(w), bare(say(w)))), None)):
            return No(f"You are there already: {'you are at home' if at == 'home' else 'you are standing at ' + say(at if at.startswith('the ') or at[0].isupper() else 'the ' + at)}. Going there changes nothing.{list_}")
        if not ref and k == "join" and (at := next((w for w in can.along if named == bare(w)), None)):
            return No(f"{at} is going along with you already and helps with whatever you do, so choose the work itself.{list_}")
        if k == "build" and ref and ref[0] == "b" and (no := self.blocks_no(can.sites.get(ref[1]), self.buildings[ref[1]], what)):
            return No(no)
        if ref and ref[0] != "o":
            return self.told_as(p, k, out, ref, next(w for w, r in have.items() if r == ref), what)
        nums = [(q[1].replace("bushe", "bush").replace("mushroom", "mushrooms"), q[2]) for q in NUMBERED.finditer(named)]
        if nums and k in ("wood", "forage", "mine", "farm", "go"):
            return self.by_number(p, k, word, out, nums, what, list_, can)
        if k == "go":
            way = re.fullmatch(rf"(?:(\d+) ?(?:steps?)?,? ?(?:to the )?)?({'|'.join(sorted(WAYS, key=len, reverse=True))})(?:,? (\d+)(?: ?steps?)?)?", named)
            if way:
                return {**out, "what": f"{way[1] or way[3] or 20} steps {way[2]}"}
            it = next((it for it, n in (self.tags or {}).items() if named == f"{it[0]} {n}" and it in self.lying), None)
            if it:
                return {**out, "what": named, "ref": ["l", *it]}
        q = next((q for q in self.people if bare(q.name) == named), None)
        if q is p:
            return No(f"That is you, so you can't {word} there.{list_}" if k != "tend" else f"You aren't bleeding.{list_}")
        if q and not q.alive and k not in BODY:
            return No(f"{q.name} is dead.{list_}")
        if q and k in ("go", "say", "join") and (not q.wild or k == "go"):
            return {**out, "who": q.name}
        if q and k == "hunt":
            return No(f"To attack {q.name}, choose hit. \"hunt\" is only for deer and other game.")
        if q and k in FOLK | {"watch"}:
            seen = any(q.name in l for a, l in can.items() if a in ("hit", "say", "watch"))
            return No((f"You can't {word} {q.name} as things are." if seen else f"You can't see {q.name} from here. To look for them, choose go.") + list_)
        if k == "build" and NEW in have:
            return No(f"There is no \"{raw.strip()}\" here yet. To start one, the target is \"{NEW}\", and \"what\" says what it is and where it goes.{list_}")
        return No(f"\"{raw.strip()}\" isn't something you can choose for \"{word}\" right now.{list_}")

    def told_as(self, p, k, out, ref, name, what):
        """The same choice in the words the engine works with."""
        kind = ref[0]
        if kind == "p":
            q = self.by_id(ref[1])
            if k == "take" and not what:
                return No(f'"take" from {q.name} needs "what": what you would like to have. What they have: {self.belongings(q)}.')
            return {**out, "who": None if q is p else q.name}
        if kind == "all":
            return {**out, "who": ALL}
        if kind == "new" and k == "build":
            return {**out, "ref": ["new"]} if what else No('"build" something new needs "what": what it is, and where it goes.')
        if kind == "new":
            return {**out, "ref": ["new"]}
        if kind == "field":  # all of it, unless they say which plots
            return {**out, "what": f"plot {in_order(ref[1])}" + (f": {what}" if what else "")} if not re.search(r"\bplots? \d", what) else self.by_number(p, k, k, out, [("plot", " ".join(re.findall(r"\bplots? ((?:[ ,]|and\b|to\b|-|\d+)*\d+)", what)))], what, "")
        if kind == "f":
            return {**out, "what": name, "ref": [*ref]}
        if k == "build":
            b = self.buildings[ref[1]]
            return {**out, "what": f"{b['kind']} {b['id']}" + (f", {what}" if what else "")}
        if k in ("take", "put") and kind in ("store", "home"):
            return {**out, "what": " ".join(w for w in (what or ("food" if k == "take" else ""), "at home" if kind == "home" else "") if w) or None}
        if kind in ("l", "arrows"):
            return {**out, "what": ref[1] if kind == "l" else "arrows", "ref": [*ref] if kind == "l" else None}
        if k == "use":
            return {**out, "what": f"{name}: {what}" if what else name}
        if kind == "b":
            return {**out, "what": name if name[0].isupper() or name[-1].isdigit() else name if name.startswith("the ") else "the " + name, "ref": [*ref]}
        return {**out, "what": ref[1]}

    def right_at(self, p, ref):
        """Whether they are standing where "go" would take them."""
        if ref == ("w", "home"):
            return self.within(self.buildings[p.home], p.x, p.y)
        if ref == ("w", "the village fire"):
            return math.dist(self.fire, (p.x, p.y)) < 3.2
        if ref[0] == "f":  # anywhere in the field, since the plots are where the work is
            n = self.fields[ref[1]].get("of", 1)
            return any(f.get("of", 1) == n and math.hypot(f["x"] + .5 - p.x, f["y"] + .5 - p.y) < 1.8 for f in self.fields)
        return ref[0] == "b" and math.dist(self.spot_of(p, ref), (p.x, p.y)) < 1.5

    def goes_with(self, q, p):
        """Whether q has chosen to go along with p and is doing so."""
        M = self.lives.get(q.id) if q else None
        return bool(M and M.doing == "join" and M.choice and self.named(M.choice["who"]) is p and M.gen and not M.held and not self.yours_now(q))

    def block_state(self, b):
        """Every block of a building site by its number: None if it is still missing, otherwise why nothing can be put there."""
        left, laid = {tuple(j) for j in b["todo"]}, self.being_laid(b)
        return {n: f"{laid[j].name} is putting it in place right now" if j in laid else None if j in left else IN_PLACE for j, n in self.block_numbers(b).items()}

    def blocks_no(self, state, b, what):
        """Why none of the blocks they named can be put in place, or None."""
        state, words = state or {}, what or ""
        mine = [n for n in self.blocks_meant(b, words) if n in state]
        kinds = {n: j[0] for j, n in self.block_numbers(b).items()}
        free = [n for n in mine if state[n] is None]
        if all(kinds[n] == "roof" for n in free) if free else not mine and re.search(r"\broof", words.lower()) and not re.search(r"\b(walls?|floors?|doors?|everything|rest|remaining|missing)\b", words.lower()):
            then = {**b, "todo": [j for j, n in self.block_numbers(b).items() if state.get(n) != IN_PLACE]}  # as it was when they were asked
            if no := self.before_roof(then):
                return no
        if not mine or any(state[n] is None for n in mine):
            return None
        why = {}
        for n in mine:
            why.setdefault(state[n], []).append(n)
        left = [n for n, w in state.items() if w is None]
        return f"Nothing can be put there. {' '.join(f'Block {ranges(l, 6)}: {w}.' for w, l in why.items())} " + (f"These blocks of the {b['kind']} are free to work on: {ranges(sorted(left), 8)}." if left else f"Somebody is at work on every block the {b['kind']} still needs.")

    def by_number(self, p, k, word, out, nums, what, list_, can=None):
        """Trees, bushes, ore and plots. Each number has to belong to what they call it, and to fit the job."""
        picked, can = [], can or Choices()
        for kind, said in nums:
            for a, b in re.findall(r"(\d+)(?:\s*(?:to|-)\s*(\d+))?", said):
                for n in range(int(a), min(int(b or a), int(a) + 300) + 1):
                    o = None if kind == "plot" else self.objects[n - 1] if 0 < n <= len(self.objects) else None
                    if kind == "plot" and not 0 < n <= len(self.fields) or kind != "plot" and (not o or o["k"] != kind):
                        return No(f"There is no {kind} {n}.{list_}")
                    if k != "go" and JOB[kind] != k and not (k == "forage" and kind == "oak"):
                        return No(f"You can't {word} {kind} {n}. For that, choose {JOB[kind]}.")
                    if o and not self.known(p, o["x"], o["y"]):
                        return No(f"You don't know where {kind} {n} is.{list_}")
                    if o and self.changed.get(n - 1) in GONE:
                        return No(f"There is nothing left of {kind} {n}.{list_}")
                    picked.append((kind, n))
        if k in ("forage", "wood") and picked and all(n - 1 in can.picked for _, n in picked):
            return No(f"{' and '.join(f'{a} {n}' for a, n in picked[:3]).capitalize()} {'has' if len(picked) == 1 else 'have'} been seen to by somebody today, so there is nothing to get there now.{list_}")
        if not picked:
            return No(f"Name it by its number.{list_}")
        if k == "forage" and can.bare and all(a == "berry bush" for a, _ in picked):
            return No(f"There are no berries on the bushes at this time of year, only in summer and autumn.{list_}")
        if k == "go":
            kind, n = picked[0]
            x, y = (self.fields if kind == "plot" else self.objects)[n - 1]["x"], (self.fields if kind == "plot" else self.objects)[n - 1]["y"]
            if can.stood and math.dist(can.stood, (x, y)) < 2:
                return No(f"You are there already: you are standing at {kind} {n}. Going there changes nothing. If you want to do something with it, choose that.")
            return {**out, "what": f"{kind} {n}", "ref": ["f", n - 1] if kind == "plot" else ["o", n - 1]}
        if k == "farm":
            ok = [n for _, n in picked if (s := self.fields[n - 1]["stage"]) in NEEDS and (s or self.season == 0)]
            if not ok:
                return No(f"Plot {picked[0][1]} is {STATE[self.fields[picked[0][1] - 1]['stage']]}, so there is nothing to do there now.{list_}")
            want, stage = field_job(what.lower()), self.fields[ok[0] - 1]["stage"]
            if want and not any(self.fields[n - 1]["stage"] in WANTS[want] for n in ok):
                return No(f"Plot {ok[0]} is {STATE[stage]}, so you can't {dict(plant='sow').get(want, want)} it now. What it needs is: {dict(plant='sow it', tend='weed it', harvest='harvest it', clear='clear it')[NEEDS[stage]]}.{list_}")
        rest = re.sub(r"\d+", "", what).strip() if k == "farm" else ""  # which plots it is stands in the target
        return {**out, "what": (f"plot {in_order([n for _, n in picked])}" if k == "farm" else ", ".join(f"{a} {n}" for a, n in picked)) + (f": {rest}" if rest else "")}

    @staticmethod
    def step_words(d):
        """A step in a plan for later, where nobody can tell yet what will be there. It is looked up when they get to it."""
        k, aim, what = {"grab": "stop"}.get(d.get("do"), d.get("do")), d.get("target"), d.get("what")
        aim = ", ".join(map(str, aim)) if isinstance(aim, list) else aim if isinstance(aim, str) else None
        if k in FOLK | BODY:
            return {**d, "who": aim}
        return {**d, "who": None, "what": ", ".join(w for w in (aim, what) if isinstance(w, str) and w.strip() and w != NEW) or None}

    def words_here(self, w):
        """A name the way people in this world hear it."""
        return self.local_words(w) if self.level else w

    def spot_of(self, p, ref):
        """Where exactly that is."""
        if not ref:
            return None
        if ref[0] == "b":
            return self.door_of(self.buildings[ref[1]])
        if ref[0] == "o":
            return self.beside(self.objects[ref[1]])
        if ref[0] == "f":
            f = self.fields[ref[1]]
            return f["x"] + .5, f["y"] + .95
        return self.beside_person(ref[2], ref[3]) if ref[0] == "l" else None
