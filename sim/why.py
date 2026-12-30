"""Where a test case went wrong. The larger Qwen model reads what everybody decided and what came of it, and points at one moment. What that person was
thinking and what came of it is then taken from the recording. In a trial on seven failures it mostly found the right moment, but when it was also asked
for the cause it was usually wrong, so it isn't asked for that.

    python3 sim/why.py kitchen,garden      looks at the latest runs of these cases that Qwen played and failed"""
import json, os, re, subprocess, sys
import model
from mind import text

ASK = """You check test scenes of a village simulation. Every villager decides for themselves, in small steps, and only knows what they were told. A scene has failed: some of what should have happened did not.
Read the numbered events in order and find the ONE event where it went wrong: the first decision or result after which what was missing could no longer be expected. Don't pick an event only because it comes last.
Rules:
- Use only what is written below.
- People marked "scripted" only do what the test tells them. What goes wrong is never their choice, so don't pick an event of theirs.
- Look closely at results that don't fit the decision before them, such as somebody who wanted one thing and got another.
Answer with JSON only: {"event": number, "what": "what happened there, one plain sentence"}"""
MOST = 17000  # letters of events that still fit


def events(folder, hours, scripted=()):
    """What happened, one line per event, with who, when and which request to the model it belongs to."""
    with open(os.path.join(folder, "manifest.json")) as f:
        names = {p["id"]: p["name"] + (" (scripted)" if p["name"] in scripted else "") for p in json.load(f)["people"]}
    rows = []
    with open(os.path.join(folder, "minds.json")) as f:
        for r in map(json.loads, f):
            who = names.get(r["who"]) if isinstance(r.get("who"), str) else None
            if not who or r["t"] > hours:
                continue
            if r["k"] == "act":
                a = r["args"]
                what = " ".join(str(w) for w in (r["do"], a.get("who"), f'"{a["what"]}"' if a.get("what") else "") if w)
                rows.append((r["t"], r["who"], r.get("ask"), f"{who} decides: {what}." + (f" Thought: {r['thought']}" if r.get("thought") else "")))
            elif r["k"] == "did" and r["text"] not in ("done", "carried on with what they were doing") and not r["text"].startswith("You said"):
                rows.append((r["t"], r["who"], r.get("ask"), f"What came of it for {who}: {r['text']}"))
            elif r["k"] == "design":
                rows.append((r["t"], r["who"], None, f"{who} designs a {r['kind']}: {r['text']}"))
            elif r["k"] == "goal":
                rows.append((r["t"], r["who"], None, f"{who} {dict(new='sets a goal', update='changes a goal', done='marks a goal done', early='marks a goal done although it is not', kept='keeps a goal after all', drop='drops a goal')[r['change']]}: {r['what']}"))
    return sorted(rows, key=lambda r: r[0])


def shorten(rows):
    """Everything if it fits. Otherwise thoughts are cut first, then the later events."""
    for cut in (260, 170, 110):
        lines = [f"{n}. (hour {t:.2f}) {w[:cut]}" for n, (t, _, _, w) in enumerate(rows, 1)]
        if sum(map(len, lines)) < MOST:
            return lines
    while sum(map(len, lines)) > MOST:
        lines.pop()
    return lines


def asked(system, prompt, good):
    for _ in range(3):
        try:
            d = model.parse(model.qwen_plan(system, prompt)[0])
            if good(d):
                return d
        except (TypeError, ValueError, KeyError):
            continue
    return None


def explain(folder, title, now, should, checks, hours, scripted=()):
    """checks: [{"text", "t"}], with t None for what didn't happen. Returns what the page shows, or None if there is no usable answer."""
    rows = events(folder, hours, scripted)
    if not rows:
        return None
    checks = [c for c in checks if not c.get("shown")]
    did, not_ = ([c["text"] for c in checks if (c["t"] is None) == miss] for miss in (False, True))
    scene = [f"SCENE: {title}. {now}", f"WHAT SHOULD HAPPEN: {should}", "THIS DID HAPPEN: " + ("; ".join(did) or "nothing") + ".", "THIS IS MISSING: " + "; ".join(not_) + "."]
    lines = shorten(rows)
    d = asked(ASK, "\n".join([*scene, f"The scene lasts {hours} hours.", "EVENTS:", *lines, "KIND:why"]), lambda d: 1 <= int(d["event"]) <= len(lines) and text(d.get("what"), 300) and "(scripted)" not in rows[int(d["event"]) - 1][3][:60])
    if not d:
        return None
    n = int(d["event"]) - 1
    t, who, ask, w = rows[n]
    mine = [(i, r[3]) for i, r in enumerate(rows) if r[1] == who]
    thought = next((q[1].split(" Thought: ", 1)[1] for q in reversed(mine) if q[0] <= n and " Thought: " in q[1]), "")
    after = next((q[1].split(": ", 1)[1] for q in mine if q[0] >= n and q[1].startswith("What came of it")), "")
    return {"t": round(t, 3), "who": who, "ask": ask, "event": w, "what": text(d["what"], 400), "name": re.match(r"(?:What came of it for )?(\w+)", w)[1], "thought": text(thought, 300), "after": text(after, 300)}


def later(ids):
    """Look at these in a program of its own, so that nobody waits for it."""
    if ids:
        subprocess.Popen([sys.executable, os.path.abspath(__file__), ",".join(ids)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def look(id):
    import scenes
    s, r = next(s for s in scenes.SCENES if s.id == id), scenes.results().get(id, {}).get("real")
    if not r or r["ok"] or not r.get("run"):
        return
    try:
        got = None if model.lately("around") else explain(os.path.join(scenes.ROOT, r["run"]), s.title, s.now, s.should, r["checks"], s.hours, [n for n in s.cast if n not in s.free])
    except (OSError, RuntimeError, model.Offline):
        got = None
    scenes.keep(id, True, lambda now: {**now, "why": got} if now and now.get("ts") == r["ts"] else None)  # unless it has been run again meanwhile


if __name__ == "__main__":
    for i in sys.argv[1].split(","):
        look(i)
