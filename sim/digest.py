"""Lasting memory. People know the last things that happened word for word. What slips out of that is boiled down, over and over,
into two short lists: what has happened to them, and what they have learned. That way it stays short however long they live."""
from goals import MOST, text

PICKED_UP = .75  # village hours until a thought begun alongside is done. Always the same, so that a recording doesn't depend on how fast the answers come
MANY = 12  # this many things have slipped away before they are boiled down
LINES = 5  # how long each list may get

SYSTEM = f"""You keep the long-term memory of one person in a small village long ago. You get what they remember so far and what happened since. Write the new memory, which replaces the old one.
Rules:
- Plain, everyday modern English. Short sentences that speak to the person as "you". Always use names.
- Only what is written below. Never invent, guess or explain.
- story: what happened to them that will still matter in some days, oldest first, at most {LINES} lines. Who did what to whom, promises, fights, love, deaths, things built or found. Leave out meals, resting, washing, walking, everyday work, the weather and small talk. Join older lines together to make room.
- learned: what they now know that helps them act better, at most {LINES} lines. What somebody is like and can be trusted with, where something is, what works and what doesn't. Keep what is still true, correct what has turned out wrong. No general wisdom.
- Nothing belongs in both lists. What is written behind THIS PERSON is kept elsewhere: use it to understand the rest, and never repeat it.
- Anything done to them by somebody else, good or bad, stays. The new memory has to be shorter than everything it replaces, so keep each line under 15 words.
Reply with one JSON object and nothing else: {{"story": [lines], "learned": [lines]}}"""


# In a recording the larger model does this, and thinks about what they set out to do as well
AIMS = """- goals: what they want to get done from here on, most important first, at most 4. Give the number of a goal they already have, with its words as they are or improved, or null for a new one. Leave out what is settled, what can no longer be done and what no longer matters to them. Something new belongs here only if it follows from what happened. No list is fine too."""
DEEP = SYSTEM.replace("Reply with one JSON object", AIMS + "\nReply with one JSON object").replace('"learned": [lines]}', '"learned": [lines], "goals": [{"number": the number of a goal they have, or null, "what": the goal in a few words, "for": who asked them to, or null}]}')


def read_deep(d):
    out = read(d)
    if out and isinstance(d.get("goals"), list):
        out["goals"] = [{"number": g["number"] if isinstance(g.get("number"), int) else None, "what": text(g.get("what"), 140).rstrip("."), "for": g["for"] if isinstance(g.get("for"), str) else None}
                        for g in d["goals"] if isinstance(g, dict) and text(g.get("what"), 140)][:MOST]
    return out


def read(d):
    """The two lists, tidied up, or None if the answer is no use."""
    if not isinstance(d, dict) or not all(isinstance(d.get(k), list) for k in ("story", "learned")):
        return None
    out = {k: [w for q in d[k] if (w := text(q, 220))][:LINES] for k in ("story", "learned")}
    return out if out["story"] or out["learned"] else None


class Digest:
    def digest_job(self, p, past, t):
        old = p.digest or {"story": [], "learned": []}
        lines = lambda l: "\n".join(f"- {w}" for w in l) or "- nothing yet"
        out = [f"THIS PERSON: {p.name}, {p.age}, {p.role}." + (f" {p.story}" if p.story else ""), f"STORY SO FAR:\n{lines(old['story'])}", f"LEARNED SO FAR:\n{lines(old['learned'])}",
               "SINCE THEN, oldest first:\n" + "\n".join(f"- ({self.back(t - a)}) {w}" for a, w in past)]
        return SYSTEM, "\n".join(out) + self.ref() + "\nKIND:digest", "none", read

    def reflect_job(self, p, past, t):
        """The same with their goals, for the larger model."""
        _, prompt, _, _ = self.digest_job(p, past, t)
        aims = "THEIR GOALS:\n" + ("\n".join(f"{n}. {g['what']}" + (f" (for {g['for']})" if g["for"] else "") for n, g in enumerate(p.goals, 1)) or "- none")
        return DEEP, prompt.replace("SINCE THEN, oldest first:", aims + "\nSINCE THEN, oldest first:", 1), "deep", read_deep

    def rethink(self, p, L, t, had, goals):
        """The goals they have after thinking it over. had: the list they were thinking about, which may have changed since."""
        kept = {g["number"] for g in goals}
        for n, g in enumerate(had, 1):
            if g not in p.goals or g.get("mission"):
                continue
            new = next((q for q in goals if q["number"] == n), None)
            if n not in kept:
                p.goals = [q for q in p.goals if q is not g]
                self.note_goal(p, g, "drop", t, "thought it over")
            elif new["what"] != g["what"]:
                g["what"], g["seen"] = new["what"], t
                self.note_goal(p, g, "update", t)
            else:
                g["seen"] = t
        for g in goals:
            if g["number"] is None or not 1 <= g["number"] <= len(had):
                if len(p.goals) < MOST:
                    self.set_goal(p, {"change": "new", "number": None, "what": g["what"], "for": g["for"]}, t)

    def reflect(self, p, L):
        """In a recording: begin to look back while the village goes on, as soon as enough has happened and nobody is after them."""
        if L.back is None and len(L.past) >= MANY and p.alive and p.age >= 5 and not p.player and (len(L.past) >= 2 * MANY or not self.enemies(p, p.t)):  # sooner in peace, but a long fight mustn't push the oldest things out for good
            past = L.past[:]
            L.back = {"asked": self.model.start(self.reflect_job(p, past, p.t)), "past": past, "goals": list(p.goals), "t": p.t + PICKED_UP}

    def reflected(self, p, L, t):
        """They are done looking back."""
        b, L.back = L.back, None
        got = self.model.collect(b["asked"])
        if got and p.alive:
            L.past = [w for w in L.past if w not in b["past"]]
            self.digested(p, t, b["past"], {k: got[k] for k in ("story", "learned")})
            if "goals" in got:
                self.rethink(p, L, t, b["goals"], got["goals"])

    def digested(self, p, t, past, got):
        """The new memory takes the place of the old one, and of what went into it."""
        if not got:
            return
        p.digest = {**got, "t": round(t, 2)}
        self.log.append({"k": "digest", "t": round(t, 3), "who": p.id, "of": len(past), **got})

    def digest_now(self, p, L):
        """While they go on with their day, which may turn into the next one meanwhile."""
        past, model = L.past[:], self.model
        try:
            got = model.ask([self.digest_job(p, past, self.host.now)])[0]
        finally:
            model.boiling.discard(p.id)
        if got:
            for q in [p] + [M for M in [(self.lives or {}).get(p.id)] if M]:
                q.past = [w for w in q.past if w not in past]
            self.digested(p, self.host.now if self.host else p.t, past, got)

    def digest_due(self, p, L):
        if not self.host and self.model:
            if L.back and p.t >= L.back["t"]:
                self.reflected(p, L, p.t)
            self.reflect(p, L)
        if self.host and self.model and len(L.past) >= MANY and p.id not in self.model.boiling and p.alive and p.age >= 5 and not p.player:
            self.model.boiling.add(p.id)
            self.host.spawn(self.digest_now, p, L)

    def digest_day(self, t):
        """In a season that isn't watched, everybody does it at the end of the day, side by side."""
        due = [p for p in self.alive() if p.age >= 5 and len(p.past) >= MANY and not p.player] if self.model else []
        for p, got in zip(due, self.model.ask([(*self.digest_job(p, p.past, t)[:2], "deep", read) for p in due]) if due else ()):
            self.digested(p, t, p.past, got)
            p.past = [] if got else p.past

    @staticmethod
    def lasting(p):
        """The lines for what they are told."""
        d = p.digest
        return [f"{head}:\n" + "\n".join(f"- {w}" for w in d[k]) for k, head in (("story", "What has happened to you"), ("learned", "What you have learned")) if d[k]] if d else []
