"""Lasting memory. People know the last things that happened word for word. What slips out of that is boiled down, over and over,
into two short lists: what has happened to them, and what they have learned. That way it stays short however long they live."""
from goals import text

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
        if self.host and self.model and len(L.past) >= MANY and p.id not in self.model.boiling and p.alive and p.age >= 5 and not p.player:
            self.model.boiling.add(p.id)
            self.host.spawn(self.digest_now, p, L)

    def digest_day(self, t):
        """In a season that isn't watched, everybody does it at the end of the day, side by side."""
        due = [p for p in self.alive() if p.age >= 5 and len(p.past) >= MANY and not p.player] if self.model else []
        for p, got in zip(due, self.model.ask([self.digest_job(p, p.past, t) for p in due]) if due else ()):
            self.digested(p, t, p.past, got)
            p.past = [] if got else p.past

    @staticmethod
    def lasting(p):
        """The lines for what they are told."""
        d = p.digest
        return [f"{head}:\n" + "\n".join(f"- {w}" for w in d[k]) for k, head in (("story", "What has happened to you"), ("learned", "What you have learned")) if d[k]] if d else []
