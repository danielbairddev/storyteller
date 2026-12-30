"""The storyteller: reads a recording as it grows and writes what's going on, for people rather than for the villagers.

python3 sim/story.py --name alderford            keeps up with a recording, and stops when the recording is complete
python3 sim/story.py --name alderford --once     writes up what is there now, then stops

It never changes the recording. It only uses Qwen slots the villagers aren't using.
"""
import argparse, concurrent.futures as cf, json, os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
from model import KINDS, Offline, parse
from mind import text
from run import write

DAY, SEASONS = 24.0, ["spring", "summer", "autumn", "winter"]
SYSTEM = """You write short, clear updates about life in a simulated village, for someone who is following along like a TV series.
- Plain modern English. Short sentences. No poetic or old-fashioned wording, no metaphors, no moralising, no teasers.
- Say who did what and why it matters. Use names. If someone may be forgotten, add who they are in a few words.
- Use only what is in the notes. Never invent events, motives or feelings. If something is only one person's belief, say so.
- You may mention private thoughts and secrets: the reader is allowed to know them.
- Reply with one JSON object and nothing else."""


def rows(path):
    out = []
    if os.path.exists(path):
        for line in open(path):
            try:
                out.append(json.loads(line))
            except ValueError:
                break
    return out


def when(t):
    d = int(t // DAY)
    return f"day {d % 24 + 1} of {SEASONS[d % 96 // 24]}, year {d // 96 + 1}"


class Teller:
    def __init__(self, name, kind, gap):
        self.dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "recordings", name)
        self.path, self.kind, self.call, self.gap = os.path.join(self.dir, "story.json"), kind, KINDS[kind][0], gap
        self.s = None

    def load(self):
        self.m = json.load(open(os.path.join(self.dir, "manifest.json")))
        if self.s is None:
            try:
                self.s = json.load(open(self.path))
            except (OSError, ValueError):
                self.s = None
        if self.s is None or self.s["upto"] > self.m["end"] or self.s["seed"] != self.m["seed"]:
            self.s = {"seed": self.m["seed"], "upto": 0, "by": KINDS[self.kind][2], "recaps": [], "threads": [], "cast": {}}
        self.name = {p["id"]: p["name"] for p in self.m["people"]}

    def ask(self, prompt, check):
        for go in range(3):
            while True:
                try:  # while villagers are still thinking, always leave them a free slot
                    out, _ = self.call(SYSTEM, prompt, "low", *([0 if self.m["complete"] else 1] if self.kind == "qwen" else []))
                    break
                except Offline:
                    time.sleep(8)
            got = parse(out)
            got = check(got) if got else None
            if got:
                return got
        return None

    # ---- one stretch of days ----------------------------------------------------------------------------------
    def notes(self, a, b):
        """Everything worth telling between two moments, numbered so the write-up can point at it."""
        out, nm = [], lambda i: self.name.get(i, "someone")
        for e in rows(os.path.join(self.dir, "events.json")):
            if a <= e["t"] < b and e["w"] > 1:
                out.append((e["t"], 2 + e["w"], e["text"], e["at"]))
        for r in rows(os.path.join(self.dir, "minds.json")):
            if not a <= r["t"] < b:
                continue
            if r["k"] == "talk":
                said = " / ".join(f"{nm(l['who'])}: {text(l['say'], 170)}" for l in r["lines"])
                felt = " ".join(f"({nm(q['who'])} will remember: {text(q['remember'], 150)})" for q in r["after"])
                out.append((r["t"], 7 if r["kind"] != "talk" else 6, f"{' and '.join(nm(i) for i in r['who'])} talk{' about ' + text(r['about'], 80) if r['about'] else ''}. {said} {felt}", r["at"]))
            elif r["k"] == "thought" and r["kind"] == "looking back" and not r["do"]:
                out.append((r["t"], 5, f"{nm(r['who'])} looks back: {text(r['thought'], 300)}", None))
            elif r["k"] == "thought" and r["do"]:
                out.append((r["t"], 5, f"{nm(r['who'])} thinks: {text(r['thought'], 220)} Decides to {r['do']}{' ' + nm(r['with']) if r['with'] else ''}{': ' + text(r['about'], 80) if r['about'] else ''}.", None))
            elif r["k"] == "deed":
                out.append((r["t"], 6, r["text"], None))
        keep, size = [], 0
        for n in sorted(out, key=lambda n: -n[1]):  # the biggest things first, until the page is full
            size += len(n[2]) + 30
            if size > 26000:
                break
            keep.append(n)
        return sorted(keep, key=lambda n: n[0])

    def recap(self, a, b):
        notes = self.notes(a, b)
        if not notes:
            return None
        open_ = [h for h in self.s["threads"] if not h["done"]][-12:]
        last = self.s["recaps"][-1]["text"] if self.s["recaps"] else "This is the beginning. About twenty people live in Alderford, a village by a river. They fled here six years ago after soldiers burned their old home, Harrow Vale."
        prompt = (f"THE STORY JUST BEFORE THIS:\n{last}\n\nSTORYLINES BEING FOLLOWED:\n" + ("\n".join(f"{h['id']}. {h['title']}: {h['now']}" for h in open_) or "none yet")
                  + f"\n\nNOTES, {when(a)} to {when(b - 1)}:\n" + "\n".join(f"[{i}] {when(t)}: {w}" for i, (t, _, w, _) in enumerate(notes))
                  + '\n\nReply with JSON: {"title": 2-6 words; "text": what happened, 3-6 short sentences, the most important first; "moments": up to 4 note numbers worth watching; '
                  '"threads": storylines that moved on or began here, at most 5, as {"id": the number of an existing storyline or null for a new one, "title": 2-6 words such as "Hanne wants the truth about Joss", "now": where it stands, 1-2 sentences, "people": names, "moment": the note number that matters most, "done": true only if it is settled}}\nKIND:recap')

        def check(d):
            t = text(d.get("text"), 1200)
            return {**d, "text": t} if t and isinstance(d.get("title"), str) else None
        got = self.ask(prompt, check)
        if not got:
            return None
        pick = lambda n: notes[n] if isinstance(n, int) and 0 <= n < len(notes) else None
        rec = {"kind": "days", "t0": a, "t1": b, "title": text(got["title"], 60), "text": got["text"], "moments": [{"t": n[0], "at": n[3], "text": text(n[2], 90)} for n in map(pick, (got.get("moments") if isinstance(got.get("moments"), list) else [])[:4]) if n]}
        for h in (got.get("threads") if isinstance(got.get("threads"), list) else [])[:5]:
            if not isinstance(h, dict) or not text(h.get("now"), 300) or not text(h.get("title"), 60):
                continue
            old = next((x for x in self.s["threads"] if x["id"] == h.get("id")), None) or next((x for x in open_ if x["title"].lower() == h["title"].lower()), None)
            if not old:
                old = {"id": len(self.s["threads"]) + 1, "title": text(h["title"], 60), "people": [], "steps": [], "done": False}
                self.s["threads"].append(old)
            n = pick(h.get("moment"))
            old["now"], old["done"] = text(h["now"], 300), h.get("done") is True
            old["people"] = sorted(set(old["people"]) | {i for i, x in self.name.items() if isinstance(h.get("people"), list) and x in h["people"]})
            old["steps"].append({"t": n[0] if n else b - 1, "at": n[3] if n else None, "text": old["now"]})
        return rec

    def cast(self, b):
        """One line on where each busy person stands, asked about side by side."""
        after = {}
        for r in rows(os.path.join(self.dir, "minds.json")):
            who = r["who"] if isinstance(r["who"], list) else [r["who"]]
            line = {"thought": lambda: "Thought: " + text(r["thought"], 200), "plan": lambda: f"Means to {r['do']}: {r['about']}", "mem": lambda: r["text"] if r["w"] >= 3 else None, "bond": lambda: f"Feels {r['feel']} of 5 about {self.name.get(r['to'])}: {r['why']}"}.get(r["k"], lambda: None)()
            if line and r["t"] < b:
                for i in who:
                    after.setdefault(i, []).append((r["t"], line))
        todo = [i for i, l in after.items() if len([1 for t, _ in l if t >= self.s["cast"].get(i, {"t": -1})["t"]]) >= 6]
        todo = sorted(todo, key=lambda i: self.s["cast"].get(i, {"t": -1})["t"])[:8]
        by = {p["id"]: p for p in self.m["people"]}

        def one(i):
            p = by[i]
            got = self.ask(f"{p['name']}, {p.get('race', 'human')}, {p['role']}. Nature: {p['nature']}. {'Secret: ' + p['secret'] if p['secret'] else ''}\nWhat has been on their mind lately, oldest first:\n" + "\n".join("- " + l for _, l in after[i][-26:])
                           + '\n\nReply with JSON: {"now": who they are and what they are caught up in at the moment, in at most two short sentences}\nKIND:cast', lambda d: {"now": text(d.get("now"), 260)} if text(d.get("now"), 260) else None)
            return i, got
        if todo:
            with cf.ThreadPoolExecutor(4) as ex:
                for i, got in ex.map(one, todo):
                    if got:
                        self.s["cast"][i] = {"t": b, "now": got["now"]}

    def chapter(self, a, b):
        """At the end of each season the recaps are drawn together."""
        parts = [r for r in self.s["recaps"] if r["kind"] == "days" and a <= r["t0"] < b]
        if len(parts) < 2:
            return
        got = self.ask("These are updates in order:\n" + "\n".join(f"- {when(r['t0'])}: {r['text']}" for r in parts) + '\n\nSum up the whole stretch. Reply with JSON: {"title": 2-6 words; "text": the big picture, 4-7 short sentences: what changed for the village, who rose or fell, what is still unsettled}\nKIND:chapter',
                       lambda d: {"title": text(d.get("title"), 60), "text": text(d.get("text"), 1400)} if text(d.get("text"), 1400) else None)
        if got:
            self.s["recaps"].append({"kind": "chapter", "t0": a, "t1": b, "moments": [], **got})

    def catch_up(self):
        """Write up every whole stretch that has been recorded but not told yet."""
        self.load()
        gap = (self.gap or 4) * DAY
        big = 24 * DAY
        done = False
        while self.s["upto"] + gap <= self.m["end"] or self.m["complete"] and self.s["upto"] < self.m["end"]:
            a, b = self.s["upto"], min(self.s["upto"] + gap, self.m["end"])
            rec = self.recap(a, b)
            if rec:
                self.s["recaps"].append(rec)
            self.s["upto"] = b
            write(self.path, self.s)  # show the recap straight away; the lines about each person follow
            self.cast(b)
            if b % big == 0:
                self.chapter(b - big, b)
            write(self.path, self.s)
            print(f"Told up to {when(b - 1)}: {rec['title'] if rec else 'nothing much happened'}", flush=True)
            self.load()
            done = True
        return done


def main():
    a = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    a.add_argument("--name", default="alderford")
    a.add_argument("--minds", choices=list(KINDS), default="qwen", help="who does the writing")
    a.add_argument("--gap", type=int, help="days in each recap (default 4)")
    a.add_argument("--once", action="store_true")
    a = a.parse_args()
    t = Teller(a.name, a.minds, a.gap)
    while True:
        try:
            t.catch_up()
            if a.once or t.m["complete"]:
                return
        except FileNotFoundError:  # the recording hasn't saved its first piece yet
            if a.once:
                sys.exit("This recording has nothing to tell yet.")
        time.sleep(10)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
