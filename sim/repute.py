"""What people know about each other's deeds. Nobody has a score. Everybody keeps their own list of what somebody did in front of them
and what others told them about it. It travels only by word of mouth, so it can be wrong, one-sided, or never reach somebody."""
import math
import re

KEEP = 6      # things somebody keeps about one person
SHOWN = 3     # of which they are told this many
FOLK = 6      # about this many people at a time
SIGHT = 26    # steps from which a deed can be made out

# Talk that says something about what a person did or is like. "Cob, bring some wood" doesn't.
TELLING = re.compile(r"\b(hit|hurt|attack|beat|punch|fight|fought|kill|murder|stole|steal|thief|rob(s|bed|ber)?\b|took|taking|lie[ds]?\b|liar|lying|cheat|promis|broke|kept (his|her|their) word|trust|coward|brave|kind|cruel|mean\b|unfair|fair\b|help|sav(e|ed)\b|gave|giv(es|en)|gener|greed|selfish|"
                     r"tied|locked|jail|let .* (out|go)|drunk|hid\b|hiding|secret|danger|careful|watch out|stay away|lazy|honest|good (man|woman|person|friend|neighbou?r)|bad (man|woman|person)|threat|blame|sorry|decent|reliable|taught|protect)", re.I)
WEIGHT = {"kill": 6, "rob": 4, "took": 3, "bury": 3, "jail": 4, "hit": 4, "tie": 3, "back": 2, "regain": 2, "free": 3, "gift": 3, "teach": 2, "kept": 3, "trade": 1, "word": 2, "said": 1}


class Repute:
    def hears_of(self, p, about, t, what, key, by=None):
        """p gets to know something about somebody. key: what makes two of them the same thing. by: who told them, or None if they saw it."""
        if about is p or p is None or p.infant or p.wild:
            return
        from drive import alike
        l = [dict(e) for e in p.known.get(about.id, ())]
        old = next((e for e in l if e["key"] == key or by and e["by"] and alike(e["what"], what)), None)
        if old:
            if not by and key.startswith("rob"):  # they got it after all, or more of it
                old["what"] = what if not what.startswith("tried") else old["what"]
            if by:
                if by in old["by"]:
                    return
                old["by"] = [*old["by"], by]
            else:
                old["n"] += 1
            old["t"] = round(t, 2)
        else:
            old = {"key": key, "what": what, "t": round(t, 2), "by": [by] if by else [], "n": 1}
            l.append(old)
        l.sort(key=lambda e: self.matters(e, t), reverse=True)
        p.known = {**p.known, about.id: l[:KEEP]}
        if old in l[:KEEP]:
            self.log.append({"k": "word", "t": round(t, 3), "who": p.id, "about": about.id, **{k: old[k] for k in ("key", "what", "by", "n")}})

    @staticmethod
    def matters(e, t):
        return WEIGHT.get(e["key"].split(" ")[0], 1) + (0 if e["by"] else 1) + .3 * min(3, len(e["by"]) + e["n"] - 1) - min(3, (t - e["t"]) / 24 * .1)

    def deed(self, p, t, kind, what, to=None):
        """Somebody did something, and whoever was there knows it from now on. to: the one it was done to."""
        self.stays_with(p, t, kind, what, to)
        x, y, _ = self.at(p, t) if self.legs.get(p.id) else (p.x, p.y, "")
        saw = [w for w, *_ in self.near(x, y, t, SIGHT, (p.id,))]
        if to and to.alive and to not in saw:
            saw.append(to)
        for w in saw:
            self.hears_of(w, p, t, what, f"{kind} {to.id if to else ''}{'' if kind in ('hit', 'back') else f' {int(t // 24)}'}")

    def goes_for(self, p, q, t):
        """p swings at q. Whether p started this fight, or q did."""
        if q.began.get(p.id, -9) > t - 1.5:
            q.began = {**q.began, p.id: t}
            return False
        p.began = {**{i: s for i, s in p.began.items() if t - s < 24}, q.id: t}
        return True

    def hit_seen(self, p, q, t, began):
        others = [w for i, s in q.began.items() if s > t - 1.5 and i != p.id and (w := self.by_id(i))]
        if not began:
            self.deed(p, t, "back", f"hit {q.name} back", q)
        elif others:
            self.deed(p, t, "back", f"hit {q.name}, who had {'robbed' if all(self.robbed_by(w, q) for w in others) else 'been hitting'} {self.names(others[:2])}", q)
        else:
            self.deed(p, t, "hit", f"hit {q.name}", q)

    @staticmethod
    def robbed_by(w, q):
        """Whether what q did to w was robbing and not hitting."""
        return any(e["key"].startswith("rob ") for e in w.known.get(q.id, ())) and not any(e["key"].startswith("hit ") for e in w.known.get(q.id, ()))

    @staticmethod
    def after_what(q, t):
        return ", who had been hitting people" if t - q.struck < 3 else ", who had robbed somebody" if q.loot else ""

    def said_of(self, words, names):
        """What a line says about people: {name: the sentences about them}. Questions and calls to somebody by name don't count, and a sentence is about whoever it names first."""
        out, last = {}, []
        for s in re.findall(r"[^.!?]+[.!?]*", words):
            s = s.strip()
            if not s:
                continue
            who = [n for n in names if re.search(rf"\b{re.escape(n)}\b", s) and not re.search(rf"(^|[,;:] ?){re.escape(n)}[,!.?]*$|^((hey|oh|no|yes|morning|listen|please),? )?{re.escape(n)}\s*[,!:]", s, re.I)]
            who = sorted(who, key=lambda n: re.search(rf"\b{re.escape(n)}\b", s).start())[:1]
            if s.endswith("?"):
                last = []
            elif who and TELLING.search(s):
                out.setdefault(who[0], []).append(s)
                last = who
            elif not who and last and re.match(r"(he|she|they)\b", s, re.I) and TELLING.search(s):
                out.setdefault(last[0], []).append(s)
            else:
                last = who
        return {n: " ".join(l)[:160] for n, l in out.items()}

    def word_of(self, p, q, words, t, names):
        """q hears p say something about somebody, and keeps it, with who said it."""
        for n, said in self.said_of(words, [k for k in names if k != p.name]).items():
            about = names[n]
            if about is not q:
                self.hears_of(q, about, t, f'"{said}"', f"word {p.id} {said[:60]}", by=p.id)

    def gave_word(self, p, q, words, t, g):
        """p has just taken on something for q and told them so."""
        self.hears_of(q, p, t, f'told you: "{words[:140]}"', f"said {g['id']}")

    def kept_word(self, p, g, t):
        """What p promised is done. Whoever it was for only knows if they are there to see it."""
        q = self.named(g["for"])
        l = q and q.known.get(p.id, ())
        if l and any(e["key"] == f"said {g['id']}" for e in l) and self.legs.get(p.id) and any(w is q for w, *_ in self.near(p.x, p.y, t, SIGHT, (p.id,))):
            was = next(e for e in l if e["key"] == f"said {g['id']}")
            q.known = {**q.known, p.id: [e for e in l if e is not was]}
            self.stays_with(p, t, "kept", f"kept your word to {q.name}")
            self.hears_of(q, p, t, f"did what they said they would: {g['what'][:100]}", f"kept {g['id']}")

    # ---- what they are told -----------------------------------------------------------------------------------
    def known_lines(self, p, t, sees, just):
        """What they know about whoever is in front of them or has just been spoken of."""
        text = " ".join(just)
        named = [q for i in p.known if (q := self.by_id(i)) and re.search(rf"\b{re.escape(q.name)}\b", text)]
        folk = list(dict.fromkeys([q for q, *_ in sees if q.id in p.known] + named))[:FOLK]
        out = []
        for q in folk:
            best = sorted(p.known[q.id], key=lambda e: self.matters(e, t), reverse=True)[:SHOWN]
            out.append(f"- {q.name}: " + "; ".join(self.known_as(e, t, p, q) for e in best))
        return ["What you know about people here, seen or heard:\n" + "\n".join(out)] if out else []

    def known_as(self, e, t, p, about=None):
        when = self.back(t - e["t"])
        if e["by"]:
            return f"{self.names([self.by_id(i) for i in e['by'][:3]])} said {e['what']} ({when})"
        kind = e["key"].split(" ")[0]
        what = re.sub(rf"\b{re.escape(p.name)}\b", "you", e["what"]) if kind not in ("said", "kept") else e["what"]
        if kind == "rob" and about and what.startswith("took") and self.still_has(about, e["key"].split(" ")[1]):
            what += ", and still has it"
        return f"{what} ({'you saw it, ' if ' you' not in what else ''}{f'{e['n']} times, ' if e['n'] > 1 else ''}{when})"
