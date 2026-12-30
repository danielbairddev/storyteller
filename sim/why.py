"""Why a test case failed, in a few words from the larger Qwen model. It reads what everybody decided and what came of it, and points at the moment
where things went wrong. The moment is checked against the recording. The explanation is only the model's opinion.

    python3 sim/why.py kitchen,garden      looks at the latest runs of these cases that Qwen played and failed"""
import json, os, subprocess, sys
import model
from mind import text

ASK = """You check test scenes of a village simulation. Every villager decides for themselves, in small steps, and only knows what they were told. A scene has failed: some of what should have happened did not.
Read the numbered events in order and find the ONE event where it went wrong: the first decision or result after which what was missing could no longer be expected. Don't pick an event only because it comes last.
Rules:
- Use only what is written below. If you can't tell, say so.
- Plain, short, modern English.
- kind is one of: "chose something else" (they knew what was wanted and did something different), "misunderstood" (they took the words to mean something else), "could not" (they tried, and the world didn't let them or gave a wrong result), "never heard" (nobody told them), "too slow" (they were on their way, and time ran out), "unclear".
Answer with JSON only: {"event": number, "kind": "...", "what": "what happened there, one sentence", "why": "why this kept the missing part from happening, one or two sentences"}"""
KINDS = ("chose something else", "misunderstood", "could not", "never heard", "too slow", "unclear")
MOST = 17000  # letters of events that still fit


def events(folder, hours):
    """What happened, one line per event, with who, when and which request to the model it belongs to."""
    with open(os.path.join(folder, "manifest.json")) as f:
        names = {p["id"]: p["name"] for p in json.load(f)["people"]}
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


def explain(folder, title, now, should, checks, hours):
    """checks: [{"text", "t"}], with t None for what didn't happen. Returns what the page shows, or None if there is no usable answer."""
    rows = events(folder, hours)
    if not rows:
        return None
    did, not_ = ([c["text"] for c in checks if (c["t"] is None) == miss] for miss in (False, True))
    prompt = "\n".join([f"SCENE: {title}. {now}", f"WHAT SHOULD HAPPEN: {should}", "THIS DID HAPPEN: " + ("; ".join(did) or "nothing") + ".", "THIS IS MISSING: " + "; ".join(not_) + ".",
                        f"The scene lasts {hours} hours.", "EVENTS:", *(lines := shorten(rows)), "KIND:why"])
    for _ in range(3):
        try:
            d = model.parse(model.qwen_plan(ASK, prompt)[0])
            n = int(d["event"])
            if 1 <= n <= len(lines) and d.get("kind") in KINDS and text(d.get("what"), 300) and text(d.get("why"), 400):
                t, who, ask, w = rows[n - 1]
                return {"t": round(t, 3), "who": who, "ask": ask, "event": w, "kind": d["kind"], **{k: text(d.get(k), 400) for k in ("what", "why")}}
        except (TypeError, ValueError, KeyError):
            continue
    return None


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
        got = None if model.lately("around") else explain(os.path.join(scenes.ROOT, r["run"]), s.title, s.now, s.should, r["checks"], s.hours)
    except (OSError, RuntimeError, model.Offline):
        got = None
    scenes.keep(id, True, lambda now: {**now, "why": got} if now and now.get("ts") == r["ts"] else None)  # unless it has been run again meanwhile


if __name__ == "__main__":
    for i in sys.argv[1].split(","):
        look(i)
