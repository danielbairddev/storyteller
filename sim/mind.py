"""Memories, feelings, private thoughts and talk. Ordinary news passes by word of mouth without a model; the model is asked only when something matters."""
import math
import re
from founders import give_past
from knowhow import SKILLS, TREE
from peoples import RACES, TONGUES, hears

SEASONS = ["spring", "summer", "autumn", "winter"]
FEEL = {-5: "hates", -4: "can't stand", -3: "distrusts", -2: "is wary of", -1: "is cool towards", 0: "is unsure about", 1: "gets on with", 2: "likes", 3: "is fond of", 4: "loves", 5: "would do anything for"}
JOBS = {"forage": "gather wild food", "fish": "fish in the river", "hunt": "hunt deer", "wood": "cut timber", "build": "work on whatever is being built",
        "farm": "work the fields", "craft": "mend tools in the workshop", "watch": "keep watch round the village", "explore": "walk out past the places you know"}
DEEDS = {"talk": "find one person and speak to them (needs who and about)", "gather": "call everyone to the fire this evening to speak about something (needs about)",
         "hoard": "secretly take extra food from the granary for your own house", "give": "carry some of your own food to someone's house (needs who)", "count": "go to the granary and see for yourself how much food is left",
         "teach": "teach someone a skill or something you know how to make (needs who, and about = what)", "court": "ask someone to share a home and a life with you (needs who)",
         "try": "spend time following up something odd you noticed (needs about)", "nothing": "carry on as usual"}
SYSTEM = """You are the mind of one person in a small village long ago. You know only what is written below, which may be wrong or incomplete. Think, feel and speak as this one person would, with your own faults and interests. People may lie, hide things, joke, sulk, change their mind or say very little.
How to write:
- Use plain, everyday modern English, the way ordinary people talk now. Short, direct sentences. Contractions are fine.
- Nothing old-fashioned or poetic: no "aye", "nay", "'tis", "I'll not", "mind you", "fret", "I take it to be", no proverbs, no comparisons ("like a stranger's"), no metaphors about stones, ash, bones or snow. Say the thing itself. This goes for private thoughts too.
- The words are modern but the world is not: nobody knows of phones, clocks, science or anything invented later. No slang that would only make sense today.
Rules:
- Never invent facts, people, places or past events that are not written below. If you don't know, you don't know.
- Never state in speech something you only know because it is your secret, unless you truly choose to reveal it.
- Only things listed under THE VILLAGE exist here. Never mention keys, locks, carts, walls, mortar, coins, guards or anything else that is not listed.
- People cannot arrange to do something together at a set hour. What someone can really do is limited to the choices you are given, so only promise those.
- Life is more than food and work: people also think about love, grief, grudges, pride, faith, fun, the past and the unknown.
- A private thought is something you would not say aloud. Never use it to repeat what was just said.
- No speeches.
- Reply with one JSON object and nothing else."""


def text(v, n):
    v = " ".join(v.split()) if isinstance(v, str) else ""
    return v if len(v) <= n else v[:n].rsplit(" ", 1)[0].rstrip(",;:") + "..."


def spoken(v):
    """Only what is said aloud. Now and then an answer comes back as a scene, with the speech in quotes and stage directions between."""
    v = " ".join(v.split()) if isinstance(v, str) else ""
    quoted = re.findall(r'["“]([^"“”]+)["”]', v)
    if v[:1] in ('"', "“") and quoted:
        v = " ".join(quoted)
    return " ".join(re.sub(r"\*[^*]+\*", " ", v).split())


def whole(v, lo, hi, d=0):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return d


# Secrets are kept in the third person for whoever is watching. This is how each person tells it to themselves.
OWN_SECRET = {
    "Torvald": "You promised Dunstan two sacks of grain for a plough blade last year and never paid.",
    "Cob": "You were drunk at the river crossing and dropped the seed sacks. You told everyone the current took them.",
    "Isolde": "On calm days you hear a faint humming from across the river. You have told nobody.",
    "Garrick": "You were one of the soldiers who burned Harrow Vale. You deserted that night and joined the survivors.",
    "Osric": "On the pass you heard the slow group calling for help, and kept everyone walking. Joss was among them.",
    "Kestrel": "You saw a scar on Garrick's arm like the brand the soldiers wore, and have told no one.",
    "Brokka": "When the town flooded, you heard people knocking behind the last door and didn't open it.",
    "Saelith": "You think the humming your family followed here is the same thing that killed the woods.",
    "Gharzul": "You left your own mother behind because she was too slow.",
}


class Minds:
    system = SYSTEM

    def setup_minds(self, model=None, talks=2, choices=2):
        self.model, self.talks_a_day, self.choices_a_day = model, talks, choices
        self.log, self.memo, self.talk_count, self.met, self.calls, self.meeting = [], 0, 0, {}, 0, None
        self.today_talks, self.queue, self.run = 0, [], ""
        for p in self.people:
            self.new_mind(p)
        give_past(self)

    def new_mind(self, p):
        p.mem, p.bonds, p.plan, p.urge, p.last_choice, p.last_talk, p.busy, p.talked = [], {}, None, [], -9, -9, -1, [-1, 0]
        p.nature, p.want, p.fear, p.secret, p.story, p.todo, p.gone_to = "", "", "", None, "", [], {}

    def named(self, name):
        if not isinstance(name, str):
            return None
        return next((q for q in self.people if q.name.lower() == name.strip().lower()), None) or self.goblin_called(name) or self.beast_called(name)

    # ---- memory -------------------------------------------------------------
    def remember(self, p, t, what, w, src=None, about=(), key=None, secret=False, old=False):
        """Keep something in mind. src is who told them; None means they lived it."""
        if p.age < 5 or p.wild or key and any(m["key"] == key for m in p.mem):
            return False
        self.memo += 1
        about = set(about) | {q.id for q in self.people if q.name in what}
        m = {"id": self.memo, "t": -1.0 if old else round(t, 2), "text": what, "w": w, "src": src, "about": sorted(a for a in about if a != p.id), "key": key, "secret": secret, "old": old, "told": []}
        p.mem.append(m)
        self.log.append({"k": "mem", "t": max(0, m["t"]), "who": p.id, "id": m["id"], "text": what, "w": w, "src": src, "old": old})
        if w >= 4 and not old and not secret:
            p.urge.append((w, what))
        return True

    def witness(self, e, i):
        """An event becomes a memory for those it happened to, those at home with them, and anyone who saw it."""
        if e["w"] < 2 or e["text"].endswith("begins.") or "first snow" in e["text"]:
            return
        who = [q for q in self.alive() if q.id in e["who"]]
        homes = {q.home for q in self.people if q.id in e["who"]}
        seen = {q.id for q in who} | {q.id for q in self.alive() if q.home in homes and ("ill" in e["text"] or "well" in e["text"] or e["w"] > 2 and "finds" not in e["text"])}
        if not e["who"] and e["w"] >= 3 and "Wolves" not in e["text"]:
            seen |= {q.id for q in self.alive()}  # blight, hunger and harvest are plain to everyone
        elif e["at"]:
            seen |= {q.id for q, *_ in self.near(*e["at"], e["t"], 25)}
        close = {q.id: q for q in self.alive() if q.id in seen}
        for q in close.values():
            kin = any(x in e["who"] for x in ([q.partner] if q.partner else []) + q.parents)
            self.remember(q, e["t"], e["text"], min(5, e["w"] + kin), about=e["who"], key=f"e{i}")

    def fade(self):
        """Small things are forgotten in weeks, great things never, and nobody holds more than about sixty."""
        for p in self.alive():
            keep, lost = [], []
            for m in p.mem:
                age = self.day - m["t"] / 24
                (keep if m["old"] or m["w"] >= 4 or age < {1: 8, 2: 30, 3: 100}.get(m["w"], 999) else lost).append(m)
            if len(keep) > 60:
                keep.sort(key=lambda m: (m["old"], m["w"], m["t"]))
                lost += keep[:len(keep) - 60]
                keep = sorted(keep[len(keep) - 60:], key=lambda m: m["id"])
            p.mem = keep
            for m in lost:
                self.log.append({"k": "fade", "t": round(self.day * 24.0, 2), "who": p.id, "id": m["id"]})

    def warm(self, p, q, by, why, t):
        old = p.bonds.get(q.id, [0, ""])
        p.bonds[q.id] = [max(-5, min(5, old[0] + by)), text(why, 120) or old[1]]
        if p.bonds[q.id] != old:
            self.log.append({"k": "bond", "t": round(t, 2), "who": p.id, "to": q.id, "feel": p.bonds[q.id][0], "why": p.bonds[q.id][1]})

    def gossip(self, a, b, t):
        """Plain news, passed on in passing: the biggest thing b hasn't heard yet."""
        if a.age < 6 or b.age < 6 or self.understands(a, b) < .35:
            return
        if a.stores and (not b.stores or a.stores[1] > b.stores[1]):
            b.stores = a.stores
        have = {m["key"] for m in b.mem}
        for m in sorted(a.mem, key=lambda m: (-m["w"], -m["t"])):
            if m["key"] and not m["old"] and not m["secret"] and m["w"] >= 2 and self.day - m["t"] / 24 < 14 and m["key"] not in have and b.id not in m["told"]:
                m["told"].append(b.id)
                self.remember(b, t, m["text"], m["w"], src=a.id, about=m["about"], key=m["key"])
                if m["key"].startswith("e"):
                    for k in list(a.places):
                        if k in m["text"]:
                            self.tell_place(a, b, k)
                return

    # ---- meeting ----------------------------------------------------------------
    def meet(self, p):
        """p has just arrived somewhere. Swap news with whoever is in earshot, and perhaps really talk."""
        t = p.t
        if p.age < 5:
            return
        if self.drive:  # news and talk are up to them. Only words of a new language and tricks of the trade rub off by themselves
            for q, *_ in self.near(p.x, p.y, t, 3.6, (p.id,)):
                pair = tuple(sorted((p.id, q.id)))
                if self.met.get(pair) != self.day:
                    self.met[pair] = self.day
                    self.chatter(p, q, t)
                    self.pass_on(p, q, t, .012)
                    self.pass_on(q, p, t, .012)
            return
        close = [(q, x, y, act) for q, x, y, act in self.near(p.x, p.y, t, 3.6, (p.id,)) if act != "walk" and q.busy <= t]
        for q, *_ in close:
            pair = tuple(sorted((p.id, q.id)))
            if self.met.get(pair) != self.day:
                self.met[pair] = self.day
                self.chatter(p, q, t)
                self.pass_on(p, q, t, .012)
                self.pass_on(q, p, t, .012)
                self.gossip(p, q, t)
                self.gossip(q, p, t)
        if not self.model or self.meeting:
            return
        best = max(((self.pull(p, q, t), q) for q, *_ in close if q.age >= 6 and not q.ill), key=lambda c: c[0], default=(0, None))
        late = t % 24 > 16
        if self.today_talks > self.talks_a_day:
            return
        if best[0] >= 8 or self.today_talks < self.talks_a_day and best[0] >= (3.5 if late else 5):
            self.talk(p, best[1], t)

    def pull(self, p, q, t):
        """How much p has to say to q right now."""
        if p.gone_to.get(q.id) == self.day or p.talked[0] == self.day and p.talked[1] > 1 or q.talked[0] == self.day and q.talked[1] > 1:
            return 0
        if p.age < 6 or self.day - max(p.last_talk, q.last_talk) < 1 and not (p.plan and p.plan["do"] in ("talk", "court") and p.plan.get("who") == q.id):
            return 0
        s = abs(p.bonds.get(q.id, [0])[0]) * .5 + abs(q.bonds.get(p.id, [0])[0]) * .25 - (2.5 if q.child or p.child else 0)
        if p.plan and p.plan["do"] in ("talk", "court") and p.plan.get("who") == q.id:
            s += 9
        if self.day - p.gone_to.get(q.id, -9) < 4:
            s -= 4
        if RACES[p.race]["tongue"] != RACES[q.race]["tongue"]:  # strangers are interesting at first, but talking is hard work
            s += 1.5 * (p.gone_to.get(q.id) is None) - (1 - self.understands(p, q))
        if p.busy > t or q.busy > t or any(p in c["speakers"] and q in c["speakers"] for c in self.queue):
            return 0
        fresh = [m["w"] for m in p.mem if not m["old"] and self.day - m["t"] / 24 < 5]
        return s + max(fresh, default=0) * .8 + self.r.uniform(0, 1.5)

    # ---- what the model is told ------------------------------------------------------
    def place_name(self, x, y):
        for b in self.buildings:
            if self.within(b, x, y) and (b["kind"] == "bridge" or b["w"] * b["d"] > 12):
                if b["kind"] == "bridge":
                    return "on the bridge"
                who = [q.name for q in self.alive() if q.home == b["id"] and not q.child]
                return f"in the {b['kind']}" + (f" where {' and '.join(who[:2])} live{'s' if len(who) == 1 else ''}" if who else "")
        off = lambda b: math.hypot(max(b["x"] - x, 0, x - b["x"] - b["w"]), max(b["y"] - y, 0, y - b["y"] - b["d"]))
        if self.drive and math.hypot(x - self.fire[0], y - self.fire[1]) > 3:  # at somebody's door, even if the fire isn't far
            b = min((b for b in self.buildings if b["w"] * b["d"] > 12 and b["kind"] != "bridge" and b["p"] >= 1), key=off, default=None)
            if b and off(b) < 2:
                return f"next to {self.name_of(b)}"
        if math.hypot(x - self.fire[0], y - self.fire[1]) < 9:
            return "by the village fire"
        if any(abs(f["x"] - x) < 3 and abs(f["y"] - y) < 3 for f in self.fields):
            return "in the fields"
        if self.drive and self.in_ruins(x, y):
            return "in the old ruins across the river"
        if self.drive:  # right in front of a building isn't "outside the village"
            b = min((b for b in self.buildings if b["w"] * b["d"] > 12 and b["kind"] != "bridge" and b["p"] >= 1), key=off, default=None)
            if b and off(b) < 5:
                return f"next to {self.name_of(b)}"
            if math.hypot(x - self.fire[0], y - self.fire[1]) < 26:
                return "in the village"
        return "by the river" if abs(x - self.world["river"][int(y)]) < 9 else "across the river" if x > self.world["river"][int(y)] else "outside the village"

    def ago(self, m):
        d = self.day - int(m["t"] // 24)
        return "from before" if m["old"] else "today" if d <= 0 else "yesterday" if d == 1 else f"{d} days ago" if d < 24 else f"about {d // 24} season{'s' if d >= 48 else ''} ago"

    def person_card(self, p, t, others=(), topic=""):
        names = {q.id: q.name for q in self.people}
        job = ("child" if p.age < 13 else "young helper") if p.child else p.role
        age = lambda q: f"{q.name}, {q.age}"
        out = [f"YOU ARE {p.name}, {p.age}, {'girl' if p.child and p.sex == 'f' else 'boy' if p.child else 'woman' if p.sex == 'f' else 'man'}, {job}.{'' if p.race == 'human' else f' You are an {p.race}.' if p.race[0] in 'eo' else f' You are a {p.race}.'} {('You are ' + p.nature + '.') if p.nature else ''}"]
        fam = ([f"{names[p.partner]} ({'husband' if p.sex == 'f' else 'wife'})"] if p.partner else []) + [f"{names[i]} (parent)" for i in p.parents] + [f"{age(q)} (your child)" for q in self.alive() if p.id in q.parents]
        house = [q.name for q in self.alive() if q.home == p.home and q is not p]
        out.append("Family: " + (", ".join(fam) or "none living") + f". You share a house with {', '.join(house) or 'nobody'}.")
        kin = [q for q in self.alive() if q is not p]
        if len(kin) > 34:
            kin = [q for q in kin if q.id in {x.id for x in others} or q.id in p.bonds or q.home == p.home]
        out.append("Women and girls here: " + ", ".join(q.name for q in kin if q.sex == "f") + ". Men and boys: " + ", ".join(q.name for q in kin if q.sex != "f") + ".")
        young = [f"{q.name} ({q.age})" for q in kin if q.child]
        if young:
            out.append("Still children, too young for grown-up work: " + ", ".join(young) + ".")
        odd = {}
        for q in self.alive():
            if q.race != "human":
                odd.setdefault(q.race, []).append(q.name)
        if odd:
            out.append("Everyone here is human except: " + "; ".join(f"{', '.join(n[:9])} ({RACES[k]['plural'] if len(n) > 1 else k})" for k, n in odd.items()) + "." + (" Before they came, people here only knew the other races from old stories." if p.race == "human" and p.came is None else ""))
        if len(p.tongues) > 1 or odd:
            out.append(f"You speak: {self.spoken(p)}.")
        if p.due is not None:
            out.append(f"You are expecting a child, due in about {max(1, p.due - self.day)} days.")
        good = sorted((k for k in p.skills if p.skills[k] >= .45), key=lambda k: -p.skills[k])
        if good:
            out.append("You are good at " + ", ".join(SKILLS[k] for k in good[:3]) + ".")
        if p.knows:
            out.append("You know how to: " + "; ".join(f"{TREE[k]['what']} (called {self.lore[k]['name']})" for k in p.knows) + ".")
        news = [self.lore[k]["name"] for k in self.lore if k not in p.knows and self.lore[k]["lost"] is None and self.can(k)]
        if news:
            out.append("Others here know how to do these, but you don't: " + ", ".join(news) + ".")
        if p.clues:
            out.append("Odd things you have noticed and not yet followed up: " + "; ".join(TREE[k]["clue"] for k in p.clues) + ".")
        dead = [q.name for q in self.people if not q.alive and not q.player and any(q.id in m["about"] for m in p.mem)]
        if dead:
            out.append("Dead: " + ", ".join(dead) + ".")
        gone = [q.name for q in self.people if q.left is not None and any(q.id in m["about"] for m in p.mem)]
        if gone:
            out.append("Travellers who have moved on: " + ", ".join(gone) + ".")
        out.append("Your life so far: " + p.story)
        out.append(f"You want {p.want}. You fear {p.fear}." if p.want else "")
        if p.secret:
            out.append("Your secret, known to nobody else as far as you know: " + OWN_SECRET.get(p.name, p.secret))
        ids = {q.id for q in others}
        words = {w for w in topic.lower().split() if len(w) > 4}
        rank = lambda m: m["w"] + (2.5 if set(m["about"]) & ids else 0) + (2 if any(w in m["text"].lower() for w in words) else 0) - min(3, max(0, self.day - m["t"] / 24) * .08) - (1 if m["old"] else 0)
        mem = sorted(sorted(p.mem, key=rank)[-14:], key=lambda m: (not m["old"], m["t"]))
        if mem:
            out.append("What you remember:\n" + "\n".join(f"- ({self.ago(m)}{', told by ' + names[m['src']] if m['src'] else ''}) {m['text']}" for m in mem))
        bonds = [(q, *p.bonds.get(q.id, [0, ""])) for q in self.alive() if q.id in ids or abs(p.bonds.get(q.id, [0])[0]) >= 3]
        if bonds:
            out.append("How you feel:\n" + "\n".join(f"- {q.name} ({q.age}, {'child' if q.child else q.role}): {p.name} {FEEL[f]} {q.name}{'. ' + why if why else ''}" for q, f, why in bonds[:9]))
        if p.places:
            out.append("Places you know of across the river: " + ", ".join(k + (f" (only heard of, from {names[q['by']]})" if q["by"] else "") for k, q in p.places.items()) + ".")
        homes, site = [b for b in self.buildings if b["p"] >= 1 and b["kind"] in ("long hut", "cottage", "stone cottage")], next((b for b in self.buildings if 0 < b["p"] < 1), None)
        sheep = sum(a["alive"] and a["k"] == "sheep" for a in self.animals)
        out.append(self.standing_here() if self.drive else f"THE VILLAGE: {len(homes)} timber, wattle or stone houses, one granary that is never locked and that everyone eats from, a workshop with a forge but no iron ore, a pen with {sheep} sheep, some chickens, a dog, a well, a fire in the middle, fields of wheat, roots and cabbages, woods, and a river with one old bridge."
                   + (f" A {site['kind']} is being built out of timber." if site else " Nothing is being built now."))
        body = "ill" if p.ill else "very hungry" if p.hunger > 45 else "hungry" if p.hunger > 15 else "well fed"
        usual = (18, 14, 24, 14)[self.season]
        st = f"You last heard the granary held about {p.stores[0]} days of food, {max(0, self.day - p.stores[1])} days ago. For this time of year that is {'worryingly little' if p.stores[0] < usual * .45 else 'less than usual, but no cause for alarm yet' if p.stores[0] < usual * .75 else 'normal, since people bring in fresh food every day' if p.stores[0] < usual * 1.4 else 'plenty'}." if p.stores else "You don't know how full the granary is."
        if self.drive:  # food is an everyday thing until it really runs short
            st = f"Food is running short: the granary was down to {p.stores[0]} days of it when you last heard." if p.stores and p.stores[0] < 5 else "There is enough food in the village."
        se, d = self.season, self.day % 24 + 1
        next_season = f"{SEASONS[(se + 1) % 4]} comes in {25 - d} days"
        out.append(f"NOW: day {d} of 24 of {SEASONS[se]}, {next_season}, {'' if self.nightless is not None else 'morning, ' if t % 24 < 11 else 'midday, ' if t % 24 < 14 else 'afternoon, ' if t % 24 < 18 else 'evening, '}{self.weather['sky']}, {self.weather['temp']} degrees. You are {body}. {st}")
        return "\n".join(x for x in out if x)

    def standing_here(self):
        """What there really is around the fire: finished buildings, what is being put up, animals and fields."""
        x, y = self.fire
        near = [b for b in self.buildings if b["kind"] != "nothing" and math.hypot(b["x"] + b["w"] / 2 - x, b["y"] + b["d"] / 2 - y) < 60]
        all_of = lambda l: self.listed({k: l.count(k) for k in l}, 12) if l else ""
        done, begun = (all_of([b["kind"] for b in near if ok(b["p"])]) for ok in (lambda n: n >= 1, lambda n: 0 < n < 1))
        tame = [a["k"] for a in self.animals if a["alive"] and a["k"] in ("sheep", "chicken", "dog")]
        land = f"{len(self.fields)} plots of field" if self.fields else "no fields yet"
        return f"THE VILLAGE: {done or 'no buildings'}, {all_of(tame) + ', ' if tame else ''}{land}, and a fire in the middle." + (f" Being built: {begun}." if begun else " Nothing is being built now.")

    # ---- talk --------------------------------------------------------------------------
    def interrupt(self, p, t0, t1, why):
        """Break off what someone is doing to talk, then let them carry on."""
        L = self.legs[p.id]
        last = L[-1] if L else None
        rest = None
        if last and p.t > t0 + .001 and last[2] != "walk":
            rest = [round(t1, 3), last[1], last[2], last[3], last[4]] if last[1] > t1 else None
            if last[0] >= round(t0, 3):
                L.pop()
            else:
                last[1] = round(t0, 3)
        pos = last[3][-2:] if last else [round(p.x, 2), round(p.y, 2)]
        L.append([round(t0, 3), round(t1, 3), "talk", pos, why])
        if rest:
            L.append(rest)
        p.t, p.busy = max(p.t, t1), t1

    def check_line(self, d):
        say = text(spoken(d.get("say")), 420)
        return {"say": say, "thought": text(d.get("thought"), 420), "share": [k for k in d.get("share") or [] if isinstance(k, str)][:3] if isinstance(d.get("share"), list) else [], "end": d.get("end") is True} if say else None

    def said_to(self, p, lines, tongue):
        """What has been said, as p hears it. Words in a tongue p doesn't know stay foreign."""
        return "\n".join(f'{q.name}: "{l["say"] if q is p else hears(l["say"], l["in"], p.tongues.get(l["in"], 0), self.names_known())}"' for q, l in lines)

    def tongue_note(self, p, others, tongue):
        mine = p.tongues.get(tongue, 0)
        worst = min(others, key=lambda q: q.tongues.get(tongue, 0))
        out = ""
        if mine < .6:
            out += f" You will have to speak {TONGUES[tongue]['name']}, and you know {'only a few words' if mine < .3 else 'just some'} of it. Speak in very short, broken phrases of simple words." if mine >= .3 or len(p.tongues) == 1 else ""
        if tongue == self.own(p) and worst.tongues.get(tongue, 0) < .85:
            out += f" You are speaking {TONGUES[tongue]['name']}. {worst.name} understands {'almost none' if worst.tongues.get(tongue, 0) < .3 else 'only some'} of it, so keep it simple, and pointing and gestures help."
        return out

    def line_job(self, c, p):
        """Ask one speaker for their next line. They hear only what was said aloud, never what was thought."""
        n, others = len(c["lines"]), [q for q in c["speakers"] if q is not p]
        tongue = c["tongues"][p.id]
        said, left = self.said_to(p, c["lines"], tongue), len(c["order"]) - n
        strange = any(q is not p and p.tongues.get(l["in"], 0) < .95 for q, l in c["lines"])
        ask = (c["scene"][p.id] + self.tongue_note(p, others, tongue) + "\n" + (f"What has been said aloud so far:\n{said}\n" + ("(Some words are in a language you don't know, so you can only guess at them. Don't pretend to understand more than you do.)\n" if strange else "") + "Now you answer." if c["lines"] else f"You speak first{', because you came to ' + c['why'] if c['why'] and p is c['speakers'][0] else ', with whatever is most on your mind that you would say to them'}.")
               + ("\nThis should be the last thing you say for now." if left <= 1 else "\nAnswer what was said and move it forward: agree, refuse, ask something new, or change the subject. Never repeat what anyone has already said. If there is nothing more to say, end it." if c["lines"] else "")
               + '\nReply with JSON: {"thought": what you privately think, 1-2 sentences, never heard by anyone; "say": only the words you say aloud, 1-3 short sentences, with no quotation marks and nothing about what you do or think, written in English whatever language you are speaking; "share": names of any known places across the river whose way you explain, else []; "end": true if you want to end the talk here}'
               + self.ref(c) + "\nKIND:line")
        return SYSTEM, c["card"][p.id] + c["since"].get(p.id, "") + "\n\n" + ask, "low", self.check_line

    def ref(self, c=None):
        """For the TV viewer, which follows along by reading the requests: which run this is, and which conversation."""
        return f"\nREF: run {self.run}" + (f", talk {c['n']}" if c else "")

    def begin(self, speakers, order, heard, t, topic, kind, scene, why):
        """A conversation starts now. The people stop and face each other; what they say is worked out this evening, together with the day's other talks."""
        t1 = t + {"gathering": .5}.get(kind, .3)
        a = speakers[0]
        tongues = {}
        for p in speakers:  # each speaks whatever the others understand best
            rest = [q for q in speakers if q is not p]
            tongues[p.id] = max(p.tongues, key=lambda k: (p.tongues[k] >= .3) * min(p.tongues[k], sum(q.tongues.get(k, 0) for q in rest) / len(rest)) + p.tongues[k] * .05)
        names = [q.name for q in speakers]
        for p in speakers:
            p.talked = [self.day, p.talked[1] + 1 if p.talked[0] == self.day else 1]
            self.interrupt(p, t, t1, f"Talking with {' and '.join([n for n in names if n != p.name][:3])}" if kind != "gathering" else "Speaking at the gathering")
        self.begun = getattr(self, "begun", 0) + 1
        self.queue.append({"n": self.begun, "t": t, "t1": t1, "kind": kind, "speakers": speakers, "order": order, "heard": heard, "topic": topic, "why": why, "scene": scene, "tongues": tongues, "lines": [], "since": {}, "at": [round(a.x, 1), round(a.y, 1)], "where": self.place_name(a.x, a.y),
                           "card": {p.id: self.person_card(p, t, [q for q in speakers if q is not p], topic) for p in speakers}})

    def talk(self, a, b, t):
        """Two people talk. Each speaks from their own mind and hears only words, never thoughts."""
        meant = a.plan if a.plan and a.plan["do"] in ("talk", "court") and a.plan.get("who") == b.id else None
        kind = "court" if meant and meant["do"] == "court" and self.suits(a, b) else "talk"
        topic = "" if not meant else f"sharing a home and a life with {b.name}" if kind == "court" else meant["about"]
        why = "" if not meant else f"ask {b.name} to share a home and a life with you" if kind == "court" else "talk about: " + topic
        self.today_talks += 1
        heard = [q for q, *_ in self.near(a.x, a.y, t, 6, (a.id, b.id)) if q.age >= 5]
        by = f" {', '.join(q.name for q in heard[:6])} {'is' if len(heard) == 1 else 'are'} close enough to hear." if heard else " Nobody else is close enough to hear."
        where = self.place_name(a.x, a.y)
        scene = {p.id: f"You are {where}, face to face with {q.name}.{by}" for p, q in ((a, b), (b, a))}
        if meant:
            a.plan = None
        a.last_talk = b.last_talk = a.gone_to[b.id] = b.gone_to[a.id] = self.day
        self.begin([a, b], [a, b, a, b, a, b], heard, t, topic, kind, scene, why)

    def settle_talks(self):
        """Work out the talks that have been waiting. Different conversations are asked about side by side; lines within one take turns."""
        if not self.model or not self.queue:
            return
        while self.queue:
            wave, busy = [], set()  # someone in two conversations finishes the first before the second begins
            for c in self.queue:
                ids = {p.id for p in c["speakers"]}
                if not ids & busy:
                    wave.append(c)
                busy |= ids
            self.queue = [c for c in self.queue if not any(c is w for w in wave)]
            going = list(wave)
            while going:
                turn = [c["order"][len(c["lines"])] for c in going]
                still = []
                for c, p, got in zip(going, turn, self.model.ask([self.line_job(c, p) for c, p in zip(going, turn)])):
                    if not got:
                        self.log.append({"k": "miss", "t": round(c["t"], 2), "who": p.id})
                        continue
                    c["lines"].append((p, {**got, "in": c["tongues"][p.id]}))
                    if len(c["lines"]) < len(c["order"]) and not (got["end"] and len(c["lines"]) > 1 and c["kind"] != "gathering"):
                        still.append(c)
                going = still
            wave = [c for c in wave if c["lines"]]
            jobs = [(c, p, self.after_job(c, p)) for c in wave for p in c["speakers"]]
            answers = self.model.ask([j for *_, j in jobs]) if jobs else []
            for c in wave:
                got = {p.id: g for (d, p, _), g in zip(jobs, answers) if d is c}
                self.close_talk(c, got)
                for p in c["speakers"]:
                    if got.get(p.id):
                        for later in self.queue:
                            if p in later["speakers"]:
                                later["since"][p.id] = later["since"].get(p.id, "") + f"\nEarlier: {got[p.id]['remember']}"

    def after_job(self, c, p):
        other = next(q for q in c["speakers"] if q is not p)
        asked = c["kind"] == "court" and p is c["speakers"][1]
        return (SYSTEM, c["card"][p.id] + c["since"].get(p.id, "") + f"\n\nThese words have just been spoken aloud {c['where']}:\n{self.said_to(p, c['lines'], None)}\nIt is over now, and you are alone with your thoughts."
                + (f"\n{other.name} has asked you to share a home and a life. Decide honestly. You may say no." if asked else "")
                + '\nReply with JSON: {"remember": one plain sentence, in the third person with names, that you will carry from this; "feel": how it changed your feeling about ' + other.name + ', from -2 (much worse) to 2 (much better), 0 if unchanged; "why": a few words on how you see them now; '
                + ('"yes": true or false, whether you accept; ' if asked else "") + '"next": null, or what you now mean to do, as {"do": one of the choices, "who": a name or null, "about": a few words, "days": 1-6}}\n'
                + self.menu(p) + self.ref(c) + "\nKIND:after" + (" yes" if asked else ""), "low", self.check_after)

    def close_talk(self, c, answers):
        """The words, what each took away, and what those within earshot picked up."""
        self.talk_count += 1
        speakers, lines, heard, t, t1 = c["speakers"], c["lines"], c["heard"], c["t"], c["t1"]
        a, long = speakers[0], sum(40 + len(l["say"]) for _, l in lines)
        clock, rows = t, []
        for p, l in lines:
            row = {"t": round(clock, 4), "who": p.id, "say": l["say"], "thought": l["thought"], "in": l["in"]}
            got = {q.id: hears(l["say"], l["in"], q.tongues.get(l["in"], 0), self.names_known()) for q in speakers if q is not p}
            if any(v != l["say"] for v in got.values()):
                row["got"] = {k: v for k, v in got.items() if v != l["say"]}
                row["raw"] = hears(l["say"], l["in"], 0, self.names_known())
            rows.append(row)
            clock += (t1 - t) * (40 + len(l["say"])) / long
            for q in [x for x in speakers + heard if x is not p]:
                if q.tongues.get(l["in"], 0) >= .5:
                    for k in l["share"]:
                        if self.tell_place(p, q, k):
                            self.remember(q, t, f"{p.name} told {q.name} the way to the {k}.", 3, about=[p.id])
                self.pick_up(q, l["in"], .012, t1)
        after = []
        for p in speakers:
            got = answers.get(p.id)
            if not got:
                self.log.append({"k": "miss", "t": round(t1, 2), "who": p.id})
                continue
            other = next(q for q in speakers if q is not p)
            self.remember(p, t1, got["remember"], 3 + (abs(got["feel"]) > 1), about=[q.id for q in speakers])
            self.warm(p, other, got["feel"], got["why"], t1)
            if got["next"] and p.alive:
                self.set_plan(p, got["next"], t1, "after a talk with " + other.name)
            after.append({"who": p.id, "remember": got["remember"], "feel": got["feel"]})
        if c["kind"] == "court" and answers.get(speakers[1].id):
            yes = answers[speakers[1].id]["yes"]
            c["topic"] += ". The answer was " + ("yes" if yes else "no")
            if yes and self.suits(a, speakers[1]):
                self.pair(a, speakers[1], t1)
            elif not yes:
                self.remember(a, t1, f"{a.name} asked {speakers[1].name} to share a life, and {speakers[1].name} said no.", 4, about=[speakers[1].id])
                a.smitten[speakers[1].id] = self.day + 90
        loud = max(lines, key=lambda l: len(l[1]["say"]))
        for q in heard:
            row = lines[0] if c["kind"] == "gathering" else loud
            if q.tongues.get(row[1]["in"], 0) < .3:
                continue
            words = text(hears(row[1]["say"], row[1]["in"], q.tongues.get(row[1]["in"], 0), self.names_known()), 200)
            self.remember(q, t1, f"At the gathering {a.name} said: \"{words}\"" if c["kind"] == "gathering" else f"{q.name} overheard {loud[0].name} say to {next(x.name for x in speakers if x is not loud[0])}: \"{words}\"", 3 if c["kind"] == "gathering" else 2, about=[x.id for x in speakers])
        self.log.append({"k": "talk", "t": round(t, 3), "t1": round(t1, 3), "at": c["at"], "kind": c["kind"], "about": c["topic"], "who": [p.id for p in speakers], "heard": [q.id for q in heard], "lines": rows, "after": after})

    # ---- choices -------------------------------------------------------------------------
    def menu(self, p):
        hide = set()
        if self.fresh_count(p):
            hide.add("count")
        if not p.knows and max(p.skills.values()) < .5:
            hide.add("teach")
        if not p.clues:
            hide.add("try")
        if not self.free_to_court(p) or not any(self.suits(p, q) for q in self.alive() if q is not p):
            hide.add("court")
        return "Choices for \"do\": " + "; ".join(f"{k} = {v}" for k, v in {**JOBS, **DEEDS}.items() if k not in hide) + "."

    def fresh_count(self, p):
        return p.stores and self.day - p.stores[1] < 6

    def check_plan(self, d):
        if not isinstance(d, dict) or d.get("do") not in {**JOBS, **DEEDS}:
            return None
        who = self.named(d.get("who"))
        if d["do"] in ("talk", "give", "teach", "court") and (not who or not who.alive):
            return None
        return {"do": d["do"], "who": who.id if who else None, "about": text(d.get("about"), 160), "days": whole(d.get("days"), 1, 6, 3)}

    def check_after(self, d):
        r = text(d.get("remember"), 300)
        return {"remember": r, "feel": whole(d.get("feel"), -2, 2), "why": text(d.get("why"), 120), "next": self.check_plan(d.get("next")), "yes": d.get("yes") is True} if r else None

    def check_choice(self, d):
        plan, th = self.check_plan(d), text(d.get("thought"), 500)
        return {"thought": th, "plan": plan, "remember": text(d.get("remember"), 300), "story": text(d.get("story"), 900), "want": text(d.get("want"), 140)} if plan and th else None

    def check_life(self, d):
        """Looking back over their life when they decide for themselves what to do anyway (drive.py): nothing has to come of it."""
        th, story = text(d.get("thought"), 500), text(d.get("story"), 900)
        return {"thought": th, "plan": None, "remember": text(d.get("remember"), 300), "story": story, "want": text(d.get("want"), 140)} if th and story else None

    def set_plan(self, p, plan, t, why):
        if plan["do"] == "nothing" or plan["do"] == "count" and self.fresh_count(p) or plan.get("who") == p.id or p.child and plan["do"] not in ("talk", "explore", "forage") or plan["do"] == "try" and not p.clues:
            return
        if plan["do"] == "court" and not self.suits(p, self.by_id(plan["who"])):
            return
        if self.drive:  # a plan is only something they mean to do
            who = self.by_id(plan["who"]).name if plan.get("who") else ""
            p.aim = " ".join(x for x in (plan["do"], who, plan["about"]) if x)
        else:
            p.plan = {**plan, "until": self.day + plan["days"], "tries": 0}
        self.log.append({"k": "plan", "t": round(t, 2), "who": p.id, "do": plan["do"], "with": plan.get("who"), "about": plan["about"], "why": why})

    def morning(self, t0):
        """Before the day starts: who has something weighing on them, and who is due to look back over the season?"""
        self.today_talks, self.meeting, self.met = 0, None, {}
        for p in self.alive():
            if p.plan and p.plan["until"] < self.day:
                p.plan = None
        if not self.model:
            return
        t, grown = t0 + 5.5, [p for p in self.alive() if p.age >= 13 and not p.ill]
        torn = []
        for p in grown:
            w, why = max(p.urge, default=(0, ""), key=lambda u: u[0])
            if p.hunger > 20:
                w, why = max((w, why), (5, "You have been going hungry." if self.nightless is not None else "You went to bed hungry."), key=lambda u: u[0])
            elif p.stores and p.stores[0] < 8 and self.day - p.stores[1] < 4:
                w, why = max((w, why), (4, f"The granary holds only about {p.stores[0]} days of food."), key=lambda u: u[0])
            if w >= 4 and self.day - p.last_choice >= 4:
                torn.append((w + self.r.random(), p, why))
        torn = sorted(torn, key=lambda c: -c[0])[:0 if self.drive else self.choices_a_day]
        often = 6 if self.drive and not self.host else 24  # days between two times they take stock of their life. In a recording nobody has to wait for it
        back = [p for p in grown if (int(p.id[1:]) * 7 + 3) % often == self.day % often and p not in [c[1] for c in torn]]
        jobs, who = [], []
        for _, p, why in torn:
            jobs.append((SYSTEM, self.person_card(p, t, topic=why) + f"\n\nYou wake with this on your mind: {why}\nDecide what to do about it in the coming days. {self.menu(p)}"
                         + '\nReply with JSON: {"thought": your private reasoning, 1-3 sentences; "do": one choice; "who": a name or null; "about": a few words; "days": 1-6; "remember": one sentence, third person with names, about what you decided}' + self.ref() + "\nKIND:decide", "low", self.check_choice))
            who.append((p, "choice", why))
        for p in back:
            if self.drive:
                jobs.append((SYSTEM, self.person_card(p, t) + "\n\nIt is quiet for once, and you look back over the last days."
                             + '\nReply with JSON: {"thought": what is truly on your mind, 1-3 sentences; "story": your life so far retold in 3-5 sentences, third person, keeping what still matters and letting the rest go; "want": what you want most now, as a short phrase that completes "You want ..."; "remember": one sentence, third person, or null}' + self.ref() + "\nKIND:year", "high", self.check_life))
                who.append((p, "looking back", ""))
                continue
            jobs.append((SYSTEM, self.person_card(p, t) + f"\n\nIt is {'quiet for once' if self.nightless is not None else 'early and quiet'}, and you look back over the last {'days' if often < 24 else 'season'}. {self.menu(p)}"
                         + '\nReply with JSON: {"thought": what is truly on your mind, 1-3 sentences; "story": your life so far retold in 3-5 sentences, third person, keeping what still matters and letting the rest go; "want": what you want most now, as a short phrase that completes "You want ..."; "do": one choice for the coming days; "who": a name or null; "about": a few words; "days": 1-6; "remember": one sentence, third person}' + self.ref() + "\nKIND:year", "high", self.check_choice))
            who.append((p, "looking back", ""))
        if jobs:
            self.decide(who, jobs, t)

    def decide(self, who, jobs, t):
        """Ask everyone at once, and let each act on what they made up their mind to do."""
        for (p, kind, why), got in zip(who, self.model.ask(jobs)):
            p.last_choice, p.urge = self.day, [] if kind == "choice" else p.urge
            if not got:
                self.log.append({"k": "miss", "t": round(t, 2), "who": p.id})
                continue
            plan = got["plan"]
            if got["story"]:
                p.story, p.want = got["story"], got["want"] or p.want
                self.log.append({"k": "story", "t": round(t, 2), "who": p.id, "story": p.story, "want": p.want})
            self.log.append({"k": "thought", "t": round(t, 2), "who": p.id, "kind": kind, "cause": why, "thought": got["thought"], "do": plan["do"] if plan else None, "with": plan["who"] if plan else None, "about": plan["about"] if plan else ""})
            if got["remember"]:
                self.remember(p, t, got["remember"], 3, about=[plan["who"]] if plan and plan["who"] else [], secret=True)
            if plan:
                self.set_plan(p, plan, t, why or "looking back")

    # ---- carrying out what someone decided -------------------------------------------------
    def deeds(self, p, end):
        """Things only a decision can bring about. Work choices just make that job far more likely."""
        do, t = p.plan["do"] if p.plan else None, p.t
        if do == "hoard":
            p.plan = None
            store, home = self.buildings[6], self.buildings[p.home]
            if (yield from self.go(p, *self.item_spot(store, ("grain sacks", "barrel")), "Going to the granary")):
                yield from self.stay(p, p.t + .2, "fetch", "Quietly taking extra food")
                want, took = min(9, self.total_food() * .12), 0
                for k in ("grain", "roots", "meat", "fish", "berries", "cabbages"):
                    use = min(self.food[k], want - took)
                    self.food[k] -= use
                    took += use
                home["pantry"] += took
                saw = [q for q, *_ in self.near(p.x, p.y, p.t, 18, (p.id,))]
                self.remember(p, p.t, f"{p.name} secretly took {round(took)} meals from the granary for the house.", 4, secret=True)
                for q in saw:
                    self.remember(q, p.t, f"{q.name} saw {p.name} carrying a heavy sack out of the granary.", 4, about=[p.id], key=f"hoard{p.id}{self.day}")
                self.log.append({"k": "deed", "t": round(p.t, 2), "who": p.id, "do": "hoard", "text": f"{p.name} secretly takes {round(took)} meals from the granary", "seen": [q.id for q in saw]})
                yield from self.go(p, *self.item_spot(home, ("shelf with jars", "wooden chest")), "Carrying a sack home")
        elif do == "count":
            p.plan = None
            if (yield from self.go(p, *self.item_spot(self.buildings[6], ("grain sacks", "barrel")), "Going to count what's in the granary")):
                yield from self.stay(p, p.t + .5, "fetch", "Counting the sacks")
                p.stores = (round(self.total_food() / max(self.need(), 1)), self.day)
                self.remember(p, p.t, f"{p.name} counted the granary and found about {p.stores[0]} days of food for everyone.", 3, key=f"count{self.day}")
        elif do == "give":
            q, home = next(x for x in self.people if x.id == p.plan["who"]), self.buildings[p.home]
            p.plan = None
            n = min(6, home["pantry"])
            if q.alive and n >= 1 and q.home != p.home and (yield from self.go(p, *self.item_spot(home, ("shelf with jars",)), "Fetching food to give away")):
                home["pantry"] -= n
                there = self.buildings[q.home]
                yield from self.go(p, *self.item_spot(there, ("dining table", "shelf with jars")), f"Carrying food to {q.name}")
                there["pantry"] += n
                for x in [x for x in self.alive() if x.home == q.home]:
                    self.remember(x, p.t, f"{p.name} brought {round(n)} meals to {q.name}'s house.", 4, about=[p.id, q.id], key=f"gift{p.id}{self.day}")
                    self.warm(x, p, 1, "", p.t)
                self.remember(p, p.t, f"{p.name} brought {round(n)} meals to {q.name}'s house.", 3, about=[q.id], key=f"gift{p.id}{self.day}")
                self.log.append({"k": "deed", "t": round(p.t, 2), "who": p.id, "do": "give", "text": f"{p.name} brings food to {q.name}'s house", "seen": []})
        elif do == "teach":
            q, about = self.by_id(p.plan["who"]), p.plan["about"].lower()
            x, y, act = self.at(q, t)
            if not q.alive or q.home != p.home and act == "sleep":
                p.plan = None
            elif act not in ("sleep", "walk") and q.busy <= t and (yield from self.go(p, x + (1.1 if self.cost[int(y)][min(175, int(x + 1.1))] else -1.1), y, f"Going to teach {q.name}")):
                x, y, act = self.at(q, p.t)
                if act in ("sleep", "walk") or q.busy > p.t or math.hypot(x - p.x, y - p.y) > 5:
                    return
                p.plan, t0 = None, p.t
                self.interrupt(q, t0, t0 + 1.5, f"Learning from {p.name}")
                yield from self.stay(p, t0 + 1.5, "craft", f"Teaching {q.name}")
                got = self.pass_on(p, q, p.t)
                if not got:
                    k = max(p.skills, key=lambda k: (SKILLS[k].split()[0] in about, p.skills[k]))
                    lead = max(0, p.skills[k] - q.skills[k])
                    self.raise_skill(q, k, .12 * lead * self.understands(p, q), p.t)
                    self.remember(q, p.t, f"{p.name} spent time teaching {q.name} {SKILLS[k]}.", 3, about=[p.id])
                self.warm(q, p, 1, "", p.t)
                what = TREE[got]["what"] if got else SKILLS[k]
                self.log.append({"k": "deed", "t": round(p.t, 2), "who": p.id, "do": "teach", "text": f"{p.name} teaches {q.name}: {what}", "seen": []})
        elif do == "gather" and not self.meeting and t % 24 < 14 and self.weather["sky"] in ("clear", "cloudy"):
            self.meeting = {"by": p.id, "about": p.plan["about"] or "what lies ahead"}
            p.plan = None
            yield from self.go(p, self.fire[0] + 2, self.fire[1] + 1, "Asking everyone to come to the fire tonight")
            yield from self.stay(p, p.t + .5, "watch", "Asking everyone to come to the fire tonight")
        return
        yield

    def seek(self, p, t0):
        """In the evening, go and find the person they mean to talk to: first by sight, then at home."""
        if not (p.plan and p.plan["do"] in ("talk", "court")) or p.gone_to.get(p.plan["who"]) == self.day:
            return
        q = next(x for x in self.people if x.id == p.plan["who"])
        if not q.alive:
            p.plan = None
            return
        for spot in ("sight", "home", "fire"):
            x, y, act = self.at(q, p.t)
            if act != "sleep" and math.hypot(x - p.x, y - p.y) < 30 and self.clear(p.x, p.y, x, y):
                goal = (x + (1.1 if self.cost[int(y)][min(175, int(x + 1.1))] else -1.1), y)
                if self.cost[int(goal[1])][int(goal[0])]:
                    yield from self.go(p, *goal, f"Going over to talk to {q.name}")
            elif spot == "home":
                yield from self.go(p, *self.item_spot(self.buildings[q.home], ("dining table",)), f"Looking for {q.name}")
            elif spot == "fire":
                yield from self.go(p, self.fire[0] - 2, self.fire[1] + 1, f"Looking for {q.name}")
            yield from self.stay(p, p.t + .15, "talk", f"Hoping to talk to {q.name}")
            if not p.plan or p.gone_to.get(q.id) == self.day:
                return
        p.plan["tries"] += 1
        if p.plan["tries"] >= 3:
            self.remember(p, p.t, f"{p.name} meant to talk to {q.name} but never found the moment.", 2, about=[q.id])
            p.plan = None

    def hold_meeting(self, p):
        """The caller speaks at the fire, those who care most answer, and everyone there hears."""
        m, self.meeting, t = self.meeting, None, p.t
        close = [(q, act) for q, _, _, act in self.near(p.x, p.y, t, 8, (p.id,)) if q.age >= 5]
        here = [q for q, _ in close]
        grown = [q for q, act in close if q.age >= 13 and act != "walk" and q.busy <= t]
        if not grown:
            self.remember(p, t, f"{p.name} called everyone to the fire, and nobody came.", 4)
            return
        words = set(m["about"].lower().split())
        stake = lambda q: abs(q.bonds.get(p.id, [0])[0]) + sum(any(w in x["text"].lower() for w in words if len(w) > 4) for x in q.mem) + self.r.random() - 9 * (self.understands(p, q) < .5)
        answer = sorted(grown, key=stake, reverse=True)[:3]
        speak = [p, *answer]
        scene = {q.id: f"Everyone has gathered at the village fire because {p.name if q is not p else 'you'} asked them to, to speak about: {m['about']}. {len(here) + 1} people are listening." + (" Nobody here has the right to give orders; people can only be persuaded." if q is p else "") for q in speak}
        self.event(t, f"{p.name} calls everyone to the fire to speak about {m['about'].rstrip('.')}.", 3, (p.x, p.y), (p.id,))
        self.begin(speak, [p, *answer, p], [q for q in here if q not in speak], t, m["about"], "gathering", scene, "speak about: " + m["about"])
