"""What people have set out to do. Everyone keeps a short list of goals of their own. They set, change, finish and drop them as part of
any decision, and are shown the list every time, so that one chat doesn't wipe out what they meant to do."""
import math
import re
from mind import text

MOST = 4      # more than this and the one left alone longest slips their mind
STALE = 8     # village hours after which they are asked whether they still want it
RULE = """- Your goals are what you have decided to get done. You only keep what is on that list, and forget the rest. When you agree to do something for somebody, make it a goal at once. Then choose what to do as the next step towards a goal. Talks and interruptions don't end a goal: go back to it afterwards. When it is done, mark it done. You may change or drop a goal whenever you no longer want it."""
FORM = """"goals": what becomes of every goal on your list, by its number, as in {"1": ...}. Each is "keep", "done" once it has happened, or "drop: " and why, when there is no reason left for it. {} if you have none, "new goal": null, or {"what": something you now decide to get done, in a few words, "for": who asked you to, or null}"""
SHAPE = {"goals": {"type": "object", "additionalProperties": {"type": "string"}}, "new goal": {"anyOf": [{"type": "null"}, {"type": "object", "properties": {"what": {"type": "string"}, "for": {"type": ["string", "null"]}}, "required": ["what", "for"]}]}}


def read(g):
    """What an answer says about their goals, or None."""
    if not isinstance(g, dict) or g.get("change") not in ("new", "update", "done", "drop"):
        return None
    n, what = g.get("number"), re.sub(r"\s*\((for \w+, )?set [^)]*\)?$", "", text(g.get("what"), 140)).rstrip(".")  # some copy the list, brackets and all
    n = int(n) if isinstance(n, int) and not isinstance(n, bool) or isinstance(n, str) and n.isdigit() else None
    if g["change"] == "new" and not what:
        return None
    return {"change": g["change"], "number": n, "what": what, "for": g["for"] if isinstance(g.get("for"), str) else None}


def changes(d, mine=None):
    """All that an answer does to their list, and what can't be read about it, or "". mine: the list as it was when they were asked."""
    if "goals" not in d and "new goal" not in d:  # scripts, and recordings from before every goal had its own word
        c = read(d.get("goal"))
        return [c] if c else [], ""
    out, wrong, l, new = [], "", d.get("goals") or {}, d.get("new goal")
    if not isinstance(l, dict):
        l, wrong = {}, '"goals" needs the number of each goal, and "keep", "done" or "drop: " with the reason.'
    for k, v in l.items():
        n, m = re.search(r"\d+", str(k)), re.match(r"\W*(keep|done|drop)\b\W*(.*)", str(v), re.I | re.S)
        if not n or not m:
            wrong = f'"{v}" says nothing about goal {k}. Each goal is "keep", "done" or "drop: " with the reason.'
            continue
        n, how = int(n[0]), m[1].lower()
        if mine is not None and not 1 <= n <= len(mine):
            wrong = wrong if how == "keep" else f"There is no goal {n} on your list."
            continue
        out.append({"change": how, "number": n, "what": text(m[2], 140), "for": None, **({"id": mine[n - 1]["id"]} if mine is not None else {})})
    if new and str(new).strip().lower() not in ("null", "none"):
        c = read({"change": "new", "number": None, "what": new.get("what"), "for": new.get("for")} if isinstance(new, dict) else {"change": "new", "what": new})
        if c:
            out.append(c)
        else:
            wrong = '"new goal" needs "what": what you want to get done.'
    return out, wrong


def same(a, b):
    a, b = ({w for w in re.findall(r"[a-z]{3,}", q.lower()) if w not in ("the", "and", "for", "with", "them", "her", "him")} for q in (a, b))
    return bool(a and b) and len(a & b) / min(len(a), len(b)) >= .7


def reason(c, old):
    """Whether somebody says why they give a goal up, and doesn't only name it again."""
    words = lambda q: set(re.findall(r"[a-z]{3,}|\d+", q.lower()))
    return bool(words(c["what"]) - words(old["what"]) - {"drop", "goal", "the", "none", "null", "nobody", "reason"})


A = r"\s+(?:(?:a|an|the|my|our|her|his|their|new|another|one|own|iron|good|proper|sturdy|small|simple|second|wooden|stone)\s+)*"  # little words in front of the thing itself
END = r"\s*(?:$|[,.;(]|\b(?:by|near|at|in|on|with|so|before|from|back|of|and|for|to|next|beside)\b)"  # after it. "Build a hall floor" is about the floor, and nothing is said about that


class Goals:
    unfinished = staticmethod(lambda t: "")  # what is still missing from somebody's mission. Only test cases have missions

    def aims_of(self, p, t, asked=()):
        """The list, as they are told it. asked: who has just spoken to them, since that is when most things are taken on, and forgotten."""
        ask = f"\nIf {' or '.join(asked[:3])} just asked you for something and you will do it, add it as a new goal now.{' If what they said means that one of your goals is no longer needed, drop that goal now.' if p.goals else ''}" if asked else ""
        if not p.goals:
            return "YOUR GOALS: none yet." + (ask or " You can set one at any time.")
        out = []
        for n, g in enumerate(p.goals, 1):
            h = t - g["t"]
            when = "just now" if h < .3 else self.back(h) if h < 24 else f"{round(h / 24)} day{'s' if h >= 36 else ''} ago"
            out.append(f"{n}. {g['what']} ({'for ' + g['for'] + ', ' if g['for'] else ''}set {when}{'. Do you still want this?' if t - g['seen'] > STALE else ''})")
        return "YOUR GOALS:\n" + "\n".join(out) + "\nMark a goal done once it has really happened. Until then, keep it. Drop it when there is no reason left for it." + ask

    def set_goal(self, p, c, t):
        """Change the list the way they decided. c: one change or several."""
        if not c:
            return
        if isinstance(c, list):
            for one in c:
                self.set_goal(p, one, t)
            return
        if "id" in c:  # the numbers may have moved since they were asked
            n = next((i for i, g in enumerate(p.goals, 1) if g["id"] == c["id"]), None)
            if not n:
                return
            c = {**c, "number": n}
        if c["change"] == "keep":
            g = p.goals[c["number"] - 1]
            g["seen"] = t if t - g["seen"] > STALE else g["seen"]  # the answer to "Do you still want this?"
            return
        p.goals, how = list(p.goals), c["change"]
        old = next((g for g in p.goals if same(g["what"], c["what"])), None)
        if how != "new":
            old = p.goals[c["number"] - 1] if c["number"] and 1 <= c["number"] <= len(p.goals) else old or (p.goals[0] if len(p.goals) == 1 else None)
            if not old:
                if how != "update" or not c["what"]:
                    return
                how = "new"
        if how == "new":
            if old:  # they have it already, so it is only fresh in their mind again
                old["seen"] = t
                return
            who = self.named(c["for"])
            p.goal_n += 1
            old = {"id": p.goal_n, "what": c["what"], "for": who.name if who and who is not p else None, "t": round(t, 3), "seen": t}
            while len(p.goals) >= MOST:
                lost = min((g for g in p.goals if not g.get("mission")), key=lambda g: g["seen"])
                p.goals.remove(lost)
                self.note_goal(p, lost, "drop", t, "too much else to do")
            p.goals.append(old)
        elif how == "done" and old.get("mission") and (left := self.unfinished(t)):  # what they were sent to do can be looked at. They hear what is still missing, and it stays on their list
            old["seen"] = t
            if L := self.lives.get(p.id):
                self.jot(L, t, f"You thought this was done: {old['what']}. But it isn't yet. {left}")
            self.note_goal(p, old, "early", t, left)
            return
        elif how == "done" and not old.get("doubt") and (left := self.still_open(p, old)):  # told once. Whoever still calls it done after that has it their way
            old["seen"], old["doubt"] = t, True
            if L := (self.lives or {}).get(p.id):
                self.jot(L, t, f"You thought this was done: {old['what']}. {left}")
            self.note_goal(p, old, "early", t, left)
            return
        elif how == "drop" and not reason(c, old) and not c.get("sure"):  # they were asked for a reason first (no_reason), since small models say "drop" when they are only cross about it
            old["seen"] = t
            if L := (self.lives or {}).get(p.id):
                self.jot(L, t, f'You still have this goal, since you gave no reason for dropping it: {old["what"]}.')
            self.note_goal(p, old, "kept", t, "no reason given for dropping it")
            return
        elif how == "update" and old.get("mission") and not same(old["what"], c["what"]):  # the next step towards it, not something else in its place
            return self.set_goal(p, {**c, "change": "new", "number": None}, t) if c["what"] else None
        elif how == "update":
            was, old["what"], old["seen"] = old["what"], old["what"] if old.get("mission") else c["what"] or old["what"], t
            if was == old["what"]:
                return
        else:
            p.goals.remove(old)
        self.note_goal(p, old, how, t, c["what"] if how == "drop" and not same(c["what"], old["what"]) else "")

    def no_reason(self, c, mine):
        """What to tell somebody who drops a goal without saying why. mine: their goals when they were asked."""
        if not c or c["change"] != "drop":
            return ""
        old = mine[c["number"] - 1] if c["number"] and 1 <= c["number"] <= len(mine) else next((g for g in mine if same(g["what"], c["what"])), mine[0] if len(mine) == 1 else None)
        return f"You dropped the goal \"{old['what']}\" without a reason. Write \"drop: \" and then why, or \"keep\"." if old and not reason(c, old) else ""

    def still_open(self, p, g):
        """What anybody in their place could see speaks against it being done, as a plain fact, or "". Only for goals that can be checked for certain: having a thing, handing it over, killing somebody, a building. For everything else their word counts."""
        from arms import ARMS, arm_in
        from goods import TOOLS, tool_in
        from pack import BAGS
        w = g["what"].lower()
        close = lambda q, far=12: math.dist(self.at(q, p.t)[:2], (p.x, p.y)) < far
        has = lambda q, k: (q.pack or {}).get(k, 0) > .04 or k in q.arms or q.bag == k
        thing = "(" + "|".join([o["words"] for o in (*TOOLS.values(), *ARMS.values())] + [rf"\b{b}s?\b" for b in BAGS]) + ")"
        kind = lambda m: tool_in(m) or arm_in(m) or next((b for b in BAGS if b in m), None)
        whom = next((q for q in self.people if q is not p and re.search(rf"\b{re.escape(q.name.lower())}\b", w)), None) or next((q for q in self.people if q is not p and q.name == g["for"]), None)

        if (m := re.match(rf"(?:kill|slay|finish off){A}(.+)", w.replace("kill ", "kill the ", 1))) and whom and whom.name.lower() in m[1] and re.search(rf"^(?:goblin )?{re.escape(whom.name.lower())}\W*$", m[1]):
            return f"{whom.name} is still alive." if whom.alive and close(whom) else ""
        if (m := re.match(rf"(?:make|craft|forge|give|bring|hand|take|deliver|get)\b(?:\s+{re.escape(whom.name.lower())})?{A}{thing}{END}", w)) if whom and whom.alive else None:
            k = kind(m[1])
            if has(whom, k) or not re.search(rf"\bfrom {re.escape(whom.name.lower())}\b", w) is None:
                return ""
            if has(p, k):
                return f"You still have the {k} with you."
            return f"There is no {k} with you or with {whom.name}." if close(whom) and re.match("make|craft|forge", w) else ""
        if not whom and (m := re.match(rf"(?:get|fetch|find|obtain|buy|pick up){A}{thing}\s*(?:$|[,.;(]|\b(?:from|back)\b)", w)):
            return "" if has(p, kind(m[1])) else f"You have no {kind(m[1])} with you."
        off = lambda b: math.hypot(max(b["x"] - p.x, 0, p.x - b["x"] - b["w"]), max(b["y"] - p.y, 0, p.y - b["y"] - b["d"]))
        for k in {b["kind"] for b in self.buildings}:
            if re.match(rf"(?:build|finish|complete|put up|get)(?: building)?{A}{re.escape(k)}(?: \d+)?(?: built| finished| done)?{END}", w):
                mine = [b for b in self.buildings if b["kind"] == k and (b.get("by") == p.id or off(b) < 10)]
                no = re.search(rf"{re.escape(k)} (\d+)", w)
                mine = [b for b in mine if not no or b["id"] == int(no[1])]
                if len(mine) == 1 and mine[0]["p"] < 1:  # with two of them nobody can say which one they meant
                    return f"The {k} is {round(mine[0]['p'] * 100)}% done."
        return ""

    def note_goal(self, p, g, how, t, why=""):
        if how == "done" and g["for"]:
            self.kept_word(p, g, t)
        self.log.append({"k": "goal", "t": round(t, 3), "who": p.id, "id": g["id"], "change": how, "what": g["what"], "for": g["for"], "why": why})
