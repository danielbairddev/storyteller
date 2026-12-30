"""What people have set out to do. Everyone keeps a short list of goals of their own. They set, change, finish and drop them as part of
any decision, and are shown the list every time, so that one chat doesn't wipe out what they meant to do."""
import re
from mind import text

MOST = 4      # more than this and the one left alone longest slips their mind
STALE = 8     # village hours after which they are asked whether they still want it
RULE = """- Your goals are what you have decided to get done. You only keep what you write in "goal", and forget the rest. When you agree to do something for somebody, make it a goal at once. Then choose what to do as the next step towards a goal. Talks and interruptions don't end a goal: go back to it afterwards. When it is done, mark it done. You may change or drop a goal whenever you no longer want it."""
FORM = """"goal": null if your list of goals is right as it is, or {"change": "new", "update", "done" or "drop", "number": which goal, or null for a new one, "what": the goal in a few words, or why you drop it, "for": who asked you to, or null}"""
SHAPE = {"anyOf": [{"type": "null"}, {"type": "object", "properties": {"change": {"type": "string", "enum": ["new", "update", "done", "drop"]}, "number": {"type": ["integer", "null"]}, "what": {"type": ["string", "null"]}, "for": {"type": ["string", "null"]}},
                                      "required": ["change", "number", "what", "for"]}]}


def read(g):
    """What an answer says about their goals, or None."""
    if not isinstance(g, dict) or g.get("change") not in ("new", "update", "done", "drop"):
        return None
    n, what = g.get("number"), re.sub(r"\s*\((for \w+, )?set [^)]*\)?$", "", text(g.get("what"), 140)).rstrip(".")  # some copy the list, brackets and all
    n = int(n) if isinstance(n, int) and not isinstance(n, bool) or isinstance(n, str) and n.isdigit() else None
    if g["change"] == "new" and not what:
        return None
    return {"change": g["change"], "number": n, "what": what, "for": g["for"] if isinstance(g.get("for"), str) else None}


def same(a, b):
    a, b = ({w for w in re.findall(r"[a-z]{3,}", q.lower()) if w not in ("the", "and", "for", "with", "them", "her", "him")} for q in (a, b))
    return bool(a and b) and len(a & b) / min(len(a), len(b)) >= .7


def reason(c, old):
    """Whether somebody says why they give a goal up, and doesn't only name it again."""
    words = lambda q: set(re.findall(r"[a-z]{3,}|\d+", q.lower()))
    return bool(words(c["what"]) - words(old["what"]) - {"drop", "goal", "the", "none", "null", "nobody", "reason"})


class Goals:
    unfinished = staticmethod(lambda t: "")  # what is still missing from somebody's mission. Only test cases have missions

    def aims_of(self, p, t, asked=()):
        """The list, as they are told it. asked: who has just spoken to them, since that is when most things are taken on, and forgotten."""
        ask = f"\nIf {' or '.join(asked[:3])} just asked you for something and you will do it, add it as a new goal now." if asked else ""
        if not p.goals:
            return "YOUR GOALS: none yet." + (ask or " You can set one at any time.")
        out = []
        for n, g in enumerate(p.goals, 1):
            h = t - g["t"]
            when = "just now" if h < .3 else self.back(h) if h < 24 else f"{round(h / 24)} day{'s' if h >= 36 else ''} ago"
            out.append(f"{n}. {g['what']} ({'for ' + g['for'] + ', ' if g['for'] else ''}set {when}{'. Do you still want this?' if t - g['seen'] > STALE else ''})")
        return "YOUR GOALS:\n" + "\n".join(out) + "\nMark a goal done once it has really happened. Until then, keep it. Drop it when there is no reason left for it." + ask

    def set_goal(self, p, c, t):
        """Change the list the way they decided."""
        if not c:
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
        elif how == "drop" and not reason(c, old):  # nobody gives something up without a reason. Small models say "drop" when they are only cross about it
            old["seen"] = t
            if L := (self.lives or {}).get(p.id):
                self.jot(L, t, f'You still have this goal, since you gave no reason in its "what" for dropping it: {old["what"]}.')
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

    def note_goal(self, p, g, how, t, why=""):
        if how == "done" and g["for"]:
            self.kept_word(p, g, t)
        self.log.append({"k": "goal", "t": round(t, 3), "who": p.id, "id": g["id"], "change": how, "what": g["what"], "for": g["for"], "why": why})
