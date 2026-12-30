"""Everything somebody can act on has a number of its own that never changes: a tree, a bush, a plot, a building site and every block of it.
People are told the numbers together with what they see, and choose by them, so nothing has to be guessed from their words."""
import math, re

TREES = ("oak", "birch", "pine", "dead tree")
BUSHES = ("berry bush", "mushrooms", "leafy bush", "oak")
GONE = ("picked", "tree stump", "gone")
STATE = {0: "bare", 1: "sown", 2: "growing", 3: "ripe", 4: "already harvested", 5: "not cleared yet"}
WANTS = {"plant": (0, 5), "tend": (1, 2), "harvest": (3,), "clear": (5,)}
NEEDS = {0: "plant", 1: "tend", 2: "tend", 3: "harvest", 5: "clear"}


def field_job(words):
    """Which work on a plot somebody names, if any."""
    return next((k for k, q in (("harvest", r"harvest|reap|\bpick"), ("plant", r"\bsow|\bplant|\bseed"), ("tend", r"weed|tend\b|\bwater|\bhoe"), ("clear", r"\bclear|\bdig|break|plough|plow")) if re.search(q, words)), None)


def ranges(nums, most=5):
    """1 to 4, 7, 9 to 12"""
    out = []
    for n in sorted(nums):
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    more = sum(b - a + 1 for a, b in out[most:])
    return ", ".join(str(a) if a == b else f"{a} to {b}" for a, b in out[:most]) + (f" and {more} more" if more else "")


def in_order(nums):
    """The same numbers in the same order, written short: 7, 3 to 5"""
    out = []
    for n in nums:
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(str(a) if a == b else f"{a} to {b}" for a, b in out)


def numbers(words):
    """The numbers somebody chose, in their order. Distances, times and amounts don't count."""
    words = re.sub(r"\d+ ?(?:%|steps?\b|hours?\b|days?\b|metres?\b|meters?\b|of\b|by\b \d+|more\b|times\b|missing\b|(?:wall |floor |roof |timber )?(?:blocks?|pieces?|plots?|trees?)\b)", " ", words.lower())
    out = []
    for a, b in re.findall(r"(\d+)(?:\s*(?:to|through|until|-|–)\s*(\d+))?", words):
        a, b = int(a), int(b or a)
        out += range(a, b + 1) if a <= b < a + 300 else [a]
    return list(dict.fromkeys(out))


class Labels:
    claimed = frozenset()  # plots somebody is at, or has seen to today. Empty until the first day begins
    def right_job(self, do, words):
        """The number somebody names says what they mean to work on, even if they picked the wrong word for the job: "farm, pine 590" is about a tree."""
        m = re.search(r"\b(oak|birch|pine|dead tree|berry bush|mushrooms|plot|iron ore)s? (\d+)", (words or "").lower())
        if not m or do not in ("farm", "wood", "forage", "mine"):
            return do
        if m[1] == "plot":
            return "farm" if 0 < int(m[2]) <= len(self.fields) else do
        n = int(m[2]) - 1
        if not 0 <= n < len(self.objects) or self.objects[n]["k"] != m[1]:
            return do
        if m[1] == "iron ore":
            return "mine"
        return "forage" if m[1] in ("berry bush", "mushrooms") else do if do == "forage" and m[1] == "oak" else "wood"

    # ---- on the ground ---------------------------------------------------------------------------------------------
    def plots_near(self, p):
        """What the fields are like, plot by plot, for somebody who stands there."""
        kinds = {}
        for i, f in enumerate(self.fields):
            if f["stage"] != 4:
                kinds.setdefault(f.get("of", 1), {}).setdefault((f["crop"], f["stage"]), []).append(i + 1)
        return [f"field {k}: " + ", ".join(f"{crop} plot{'s' if len(n) > 1 else ''} {ranges(n, 4)} {STATE[stage]}" for (crop, stage), n in sorted(q.items(), key=lambda q: q[1][0])) for k, q in sorted(kinds.items())]

    def next_field(self):
        return max((f.get("of", 1) for f in self.fields), default=0) + 1

    def pick_things(self, p, job, words):
        """The trees, bushes or plots they named by number. Returns (what is wrong with it, whether they named any)."""
        nums = numbers(words)
        if job == "farm":
            other = re.search(r"\b(ore|rock|stone|tree|oak|pine|birch|bush|mushrooms|cottage|wall|roof)s?\b", words.lower()) and not re.search(r"\bplots?\b", words.lower())
            nums = [] if other else [n - 1 for n in nums if 0 < n <= len(self.fields)]
            if not nums:
                return "", False
            want = field_job(words)
            ok = [i for i in nums if self.fields[i]["stage"] in (WANTS[want] if want else NEEDS) and (self.season == 0 or self.fields[i]["stage"] and want != "plant")]
            if not ok:
                f = self.fields[nums[0]]
                return f"Plot {nums[0] + 1} is {STATE[f['stage']]}, so there is nothing to {dict(plant='sow', tend='weed', harvest='harvest', clear='clear').get(want, 'do')} there now.", True
            p.aimed = {"only": ok, "want": want}
            return "", True
        kinds = {"wood": TREES, "mine": ("iron ore",)}.get(job, BUSHES)
        nums = [n - 1 for n in nums if 0 < n <= len(self.objects) and self.objects[n - 1]["k"] in kinds]
        if not nums:
            return "", False
        ok = [i for i in nums if self.changed.get(i) not in GONE and self.known(p, self.objects[i]["x"], self.objects[i]["y"])]
        name = f"{self.objects[nums[0]]['k']} {nums[0] + 1}"
        if ok and job == "forage" and self.season not in (1, 2):
            ok = [i for i in ok if self.objects[i]["k"] != "berry bush"]
            if not ok:
                return "There are no berries on the bushes at this time of year.", True
        if not ok:
            return f"There is nothing left of {name}: somebody was there before you." if self.changed.get(nums[0]) in GONE else f"You don't know where {name} is.", True
        p.aimed = {"only": ok, "kinds": ()}
        return "", True

    def still_picked(self, p, kinds, n):
        """The next ones of those they chose, in their order. None if they didn't choose by number."""
        only = (p.aimed or {}).get("only")
        if only is None:
            return None
        can = self.reachable()
        ok = lambda i: i not in self.taken and self.changed.get(i) not in GONE and (int((q := self.beside(self.objects[i]))[0]), int(q[1])) in can
        return [i for i in only if ok(i)][:n]

    def plots_left(self, p):
        only = (p.aimed or {}).get("only")
        return None if only is None else [i for i in only if self.fields[i]["stage"] in NEEDS and (self.fields[i]["stage"] or self.season == 0)]

    def plot_done(self, p, i, was):
        """Once the work on a plot is over it is off their list, unless it was cleared to be sown."""
        a = p.aimed or {}
        if i in a.get("only", ()) and not (was == 5 and a["want"] == "plant" and self.fields[i]["stage"] == 0):
            a["only"].remove(i)

    # ---- blocks ----------------------------------------------------------------------------------------------------
    @staticmethod
    def side_of(b, j):
        """Which wall of the building a block belongs to."""
        x, y = (j[1] + .5 - b["x"] - b["w"] / 2) / b["w"], (j[2] + .5 - b["y"] - b["d"] / 2) / b["d"]
        return ("east" if x > 0 else "west") if abs(x) > abs(y) else "south" if y > 0 else "north"

    def block_numbers(self, b):
        """Numbered part by part, and each wall from one end to the other."""
        no = b.setdefault("no", {})
        new = [tuple(j) for j in b["todo"] if tuple(j) not in no]
        if new:
            walls = {"north": 0, "east": 1, "south": 2, "west": 3}
            def order(j):
                if j[0] == "wall":
                    s = self.side_of(b, j)
                    return 1, walls[s], *((j[1], j[2]) if s in ("north", "south") else (j[2], j[1]))
                return {"floor": 0, "item": 2, "roof": 3}[j[0]], 0, *((j[2], j[1]) if j[0] != "item" else (j[3], j[2]))
            for j in sorted(new, key=order):
                no[j] = len(no) + 1
        return no

    def before_roof(self, b):
        """What has to be in place before the roof can go on, None if nothing is missing."""
        left = self.missing(b, "wall")
        return f"The roof can only go on once the walls stand, and these are still missing: {left}." if left else None

    def seen_of(self, sites, lines):
        """What somebody can see for themselves of a building that others talk about, at the end of the latest of these lines. Otherwise "the roof is done" makes its way round people who stand beside bare walls."""
        out = list(lines)
        for i in reversed(range(len(out))):
            m = re.match(r'(?!You )[A-Z]\w+ (?:quietly )?(?:says|shouts) to [^"]*"(.*)"', out[i])
            words = m[1].lower() if m else ""
            about = [b for b in sites if b["kind"] != "bridge" and re.search(rf"\b(?:roof|walls?|{re.escape(b['kind'].split()[-1])})\b", words) and any(j[0] in ("wall", "roof") for j in b["todo"])]
            b = self.site_named(words) if len(about) > 1 else None
            b = b if b in about else about[0] if about else None
            if b:
                parts = []
                for k, some, none in (("wall", "wall blocks", "none of its walls stand yet"), ("roof", "roof blocks", "there is no roof on it yet")):
                    n, left = sum(j[0] == k for j in self.block_numbers(b)), sum(j[0] == k for j in b["todo"])
                    if left:
                        parts.append(none if left == n else f"{left} of its {n} {some} are still missing")
                    elif n:
                        parts.append(f"its {'walls stand' if k == 'wall' else 'roof is on'}")
                out[i] += f" You can see {b['kind']} {b['id']} from here: {', and '.join(parts)}."
                break
        return out

    def missing(self, b, only=None):
        """The blocks that are still missing, by part and number."""
        no, parts = self.block_numbers(b), {}
        for j in b["todo"]:
            j = tuple(j)
            if only and j[0] != only:
                continue
            part = "floor" if j[0] == "floor" else "roof" if j[0] == "roof" else re.split(" seen from| with ", j[1])[0] if j[0] == "item" else "door" if j[3].endswith(":door") else "rail or fence" if j[3].startswith("fence") else f"{self.side_of(b, j)} wall"
            parts.setdefault(part, []).append(no[j])
        wait = " (only once all the walls stand)" if not only and any(j[0] == "wall" for j in b["todo"]) else ""
        return ", ".join(f"{k} {ranges(n, 3)}{wait if k == 'roof' else ''}" for k, n in sorted(parts.items(), key=lambda q: min(q[1])))

    def site_named(self, what):
        """A building site somebody named by its number."""
        return next((b for b in self.buildings if b["p"] < 1 and re.search(rf"\b{re.escape(b['kind'].split()[-1])} {b['id']}\b", what.lower())), None)

    @staticmethod
    def blocks_meant(b, words):
        """The numbers of the blocks somebody named. The number of the building itself isn't one of them."""
        return numbers(re.sub(rf"\b{re.escape(b['kind'].split()[-1])} {b['id']}\b", " ", words.lower()))

    def pick_blocks(self, p, b, words):
        """The blocks they chose. Returns what is wrong with that, if anything."""
        p.only = None
        nums = self.blocks_meant(b, words)
        if not nums:
            part = self.part_of(words)
            if part and b.get("placed") and part[0] != "item" and b["kind"] != "bridge":  # a part they named that is finished
                side = next((k for k in ("north", "east", "south", "west") if re.search(rf"\b{k}\b(?!-)", words.lower())), None) if part[0] == "wall" else None
                left = [j for j in b["todo"] if j[0] == part[0] and (not side or self.side_of(b, j) == side)]
                if not left and any(j[0] == part[0] and (not side or self.side_of(b, j) == side) for j in self.block_numbers(b)):
                    return f"The {side + ' ' if side else ''}{part[0]} is finished already. The {b['kind']} is {round(b['p'] * 100)}% done, {self.how_far(b)}."
            return ""
        no = self.block_numbers(b)
        jobs = {n: j for j, n in no.items()}
        left = {tuple(j) for j in b["todo"]}
        mine = [n for n in nums if n in jobs]
        if not mine:
            return ""
        ok = [n for n in mine if jobs[n] in left]
        if not ok:
            laid = self.being_laid(b)
            busy = [f"{laid[jobs[n]].name} is working on block {n} right now" for n in mine if jobs[n] in laid]
            if busy:
                rest = " The others you chose are in place." if len(busy) < len(mine) else ""
                return f"{' and '.join(busy)}, so there is nothing for you to do there.{rest} The {b['kind']} is {round(b['p'] * 100)}% done, {self.how_far(b)}."
            return f"{self.blocks_named(b, [jobs[n] for n in mine])} of the {b['kind']} {'is' if len(mine) == 1 else 'are'} in place already, so nothing can be put there. If you name no number, you put up whichever missing one comes next. The {b['kind']} is {round(b['p'] * 100)}% done, {self.how_far(b)}."
        if any(j[0] == "wall" for j in left if no[j] not in ok) and all(jobs[n][0] == "roof" for n in ok):
            return self.before_roof(b)
        ok.sort(key=lambda n: jobs[n][0] == "roof")  # a roof can only go on last
        p.only = [jobs[n] for n in ok]
        return ""

    def block_word(self, b, j):
        """What a block is called."""
        if j[0] == "item":
            return re.split(" seen from| with ", j[1])[0]
        if j[0] != "wall":
            return j[0]
        return "door" if str(j[3]).endswith(":door") else ("rail" if b["kind"] == "bridge" else "fence piece") if str(j[3]).startswith("fence") else f"{self.side_of(b, j)} wall block"

    def blocks_named(self, b, jobs):
        """Such as "Rail 70, 71 and 72 and floor 12"."""
        kinds, no = {}, self.block_numbers(b)
        for j in jobs:
            kinds.setdefault(self.block_word(b, j), []).append(str(no[j]))
        words = " and ".join(f"{k} {', '.join(l[:-1]) + ' and ' + l[-1] if len(l) > 1 else l[0]}" for k, l in kinds.items())
        return words[0].upper() + words[1:]

    def being_laid(self, b):
        """The blocks somebody is putting in place at this moment, and who."""
        return {q.laying[1]: q for q in self.people if getattr(q, "laying", None) and q.laying[0] == b["id"]}

    def why_no_block(self, p):
        """Why somebody who came to build found nothing to put up."""
        b = self.buildings[p.site] if p.site is not None and p.site < len(self.buildings) else None
        if not b:
            return ""
        it, laid = f"The {b['kind']}", [q for q in self.being_laid(b).values() if q is not p]
        if b["p"] >= 1:
            return f"{it} is finished, so there was nothing left to build."
        if laid and not b["todo"]:
            return f"{it} isn't finished yet, but {' and '.join(q.name for q in laid)} {'is' if len(laid) == 1 else 'are'} putting up the last of it, so there was nothing left for you to put up."
        if self.wood < 6:
            return f"There isn't enough timber left to go on with the {b['kind']}."
        return ""

    def next_picked(self, p, b):
        """Where the next block they chose is in the list of what is missing, None if they are all in place, or False if they didn't choose any."""
        if not getattr(p, "only", None):
            return False
        at = {tuple(j): i for i, j in enumerate(b["todo"])}
        return next((at[j] for j in p.only if j in at), None)
