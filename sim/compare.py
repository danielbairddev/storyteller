"""Puts the same real moments from a recording to whichever model is running, to compare speed and quality.

python3 sim/compare.py --label "14B Q4"            test the model that is running now
python3 sim/compare.py --label "14B Q4 thinking" --think low
python3 sim/compare.py --show                      only the table

The first test picks the moments, and every later one uses the same. --fresh picks new ones and forgets the old results.
Results stay in recordings/.models, because the moments can hold what somebody said while playing."""
import argparse, difflib, fcntl, json, os, random, re, sys, time, urllib.error, urllib.request
import concurrent.futures as cf
import model
from drive import DRIVE, Drive

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "recordings")
FOLDER = os.path.join(ROOT, ".models")
NEEDED = 1.2  # decisions a second in a busy hour of a village of 20 at normal speed, counted in a played world
KINDS = [("spoken to by name", 14, lambda j: " to you: " in j), ("somebody talks to everyone", 10, lambda j: " to everyone: " in j), ("overhears others", 6, lambda j: re.search(r"(says|shouts) to \w+: ", j)),
         ("something happens", 4, bool), ("nothing new", 6, lambda j: not j)]


KNOWN = [("qwen3.5-4b", "/v1"), ("qwen3.5-9b", "/plan/v1"), ("qwen4", "/v1")]  # what the desktop has served so far, for when it doesn't answer
FORMS = {"free": "", "fixed": ", fixed form", "short": ", short replies"}
SEEN = {"at": 0.0, "list": []}


class Busy(Exception):
    """Somebody walked into the village, and they need the model more."""


def available():
    """The models that can be tested now, asked from the desktop itself, with the known ones that aren't loaded after them."""
    if time.time() - SEEN["at"] > 15:
        on = []
        for path in ("/v1", "/plan/v1"):
            try:
                with urllib.request.urlopen(model.address().rstrip("/").removesuffix("/v1") + path + "/models", timeout=2) as r:
                    on += [{"id": str(m["id"]), "path": path, "on": True} for m in json.load(r).get("data", [])]
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                pass
        SEEN.update(at=time.time(), list=on + [{"id": k, "path": p, "on": False} for k, p in KNOWN if k not in [m["id"] for m in on]])
    return SEEN["list"]


def label_of(name, think, form):
    return name + ("" if think == "none" else f", thinking {think}") + FORMS[form]


class Names(Drive):
    """Just enough of a village to check an answer the way the game does."""
    def __init__(self, prompt):
        self.known = {w.lower() for w in re.findall(r"\b[A-Z][a-z]+\b", prompt)}

    def named(self, name):
        return name if isinstance(name, str) and name.strip().lower() in self.known else None


def just_now(prompt):
    m = re.search(r"JUST NOW:\n((?:- .*\n?)*)", prompt)
    return m[1].strip() if m else ""


def modern(prompt):
    """Older recordings still had nights. Leave those out, so the moments fit the rules of today."""
    prompt = re.sub(r"(NOW: day \d+ of 24 of \w+), [^.]*?(?:hours until bedtime|time for bed)", r"\1", re.sub(r"\nREF: run [\w-]+", "", prompt))
    return re.sub(r"(Your choices now: [^.]*?)sleep, ", r"\1", prompt)


def newest():
    """The recording with the most decisions made by Qwen. Canned test replies are no use here."""
    def real(r):
        try:
            return not r.startswith("test-") and "Qwen" in (json.load(open(os.path.join(ROOT, r, "manifest.json"))).get("minds") or "")
        except (OSError, ValueError):
            return False
    found = [(sum("KIND:act" in l for l in open(f)), r) for r in os.listdir(ROOT) if os.path.exists(f := os.path.join(ROOT, r, "asks.jsonl")) and real(r)]
    n, run = max(found, default=(0, ""))
    if n < 40:
        sys.exit("There is no recording with enough decisions yet. Play or record a day with Qwen first.")
    return run


def pick(run):
    prompts = list(dict.fromkeys(json.loads(l)["prompt"] for l in open(os.path.join(ROOT, run, "asks.jsonl")) if "KIND:act" in l))
    random.Random(7).shuffle(prompts)
    out, seen = [], set()
    for kind, n, fits in KINDS:
        rows = [p for p in prompts if p not in seen and fits(just_now(p))][:n]
        seen.update(rows)
        out += [{"kind": kind, "prompt": modern(p)} for p in rows]
    random.Random(8).shuffle(out)
    return {"run": run, "moments": out}


def look(prompt, reply):
    """What the game would make of an answer, and what a reader would mind."""
    do = re.search(r"Your choices now: (.*)\.", prompt)[1].split(", ")
    d = model.parse(reply)
    got = Names(prompt).check_act({**d, "who": d.get("target", d.get("who"))}, do) if d else None
    if not got:
        return {"bad": "not readable" if not d else f"can't be done: {d.get('do')} {d.get('who') or ''}".strip()}
    out, words = {k: got[k] for k in ("do", "who", "what", "thought", "aim") if got[k]}, " ".join(w for w in (got["thought"], got["what"]) if w)
    known = {w.lower() for w in re.findall(r"[A-Za-z]+", prompt + DRIVE)}
    odd = {w for w in re.findall(r"(?<=[a-z,;] )[A-Z][a-z]{2,}", words) if w.lower() not in known}
    if odd:
        out["unknown"] = sorted(odd)
    said = [q.lower() for q in re.findall(r'"([^"]{12,})"', prompt)]
    if got["do"] == "say" and any(difflib.SequenceMatcher(None, got["what"].lower(), q).ratio() > .85 for q in said):
        out["repeats"] = True
    return out


def ask(url, name, think, tag, prompt, form="free"):
    # A new first line for every test, so that a model tested twice doesn't get to reuse what it read the last time
    body = {"model": name, "messages": [{"role": "system", "content": DRIVE}, {"role": "user", "content": f"REF: run compare-{tag}\n{prompt}"}], "stream": False}
    body.update({"max_tokens": 700, "chat_template_kwargs": {"enable_thinking": False}} if think == "none" else {"max_tokens": 6000, "reasoning_effort": think})
    if think != "none" and name != "qwen4":  # the small models are told how long they may think
        del body["reasoning_effort"]
        room = {"low": 600, "medium": 1200, "high": 2400}[think]
        body.update(max_tokens=room + 1200, thinking_budget_tokens=room, chat_template_kwargs={"enable_thinking": True})
    if form != "free":
        body["response_format"] = model.act_shape(prompt, form == "short")
    if form == "short":
        body["messages"][0]["content"] = re.sub(r"Reply with one JSON object and nothing else:.*", 'Reply with one JSON object and nothing else: {"do": one of your choices, "target": what you do it to: one from the list under TARGETS, word for word, or null, "what": see above, or null, "loud": "quiet", "normal" or "shout"}', DRIVE, flags=re.S)
    with model.seat():
        t = time.time()
        with urllib.request.urlopen(urllib.request.Request(url + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=180) as r:
            d = json.load(r)
    use = d.get("usage", {})
    return {"sec": round(time.time() - t, 2), "read": use.get("prompt_tokens", 0), "wrote": use.get("completion_tokens", 0), **look(prompt, d["choices"][0]["message"].get("content") or "")}


def test(a):
    url = a.url.rstrip("/")
    model.QWEN = url
    os.makedirs(FOLDER, exist_ok=True)
    path = os.path.join(FOLDER, "moments.json")
    if a.fresh or not os.path.exists(path):
        for f in os.listdir(FOLDER):
            os.remove(os.path.join(FOLDER, f))
        with open(path, "w") as f:
            json.dump(pick(a.run or newest()), f)
    moments = json.load(open(path))["moments"]
    if model.lately("around"):
        sys.exit("Somebody is playing, so Qwen is shared and the times would be wrong. Close the village first.")
    try:
        with urllib.request.urlopen(url + "/models", timeout=6) as r:
            d = json.load(r)
            serves = str(((d.get("data") if isinstance(d, dict) else None) or [{}])[0].get("id", ""))
    except (OSError, ValueError):
        sys.exit("The model isn't answering. Is the desktop on?")
    for i in range(model.qwen_slots() if url.endswith("/v1") and "/plan/" not in url else 0):
        with open(os.path.join(model.FOLDER, str(i)), "w") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                sys.exit("Something else is using the model right now, such as a test case, so the times would be wrong. Try again when it's done.")
    slots, tag = model.qwen_slots(), time.strftime("%H%M%S")

    def one(m, extra=""):
        if model.lately("around"):
            raise Busy()
        return ask(url, serves or a.model, a.think, tag + extra, m["prompt"], a.form)
    try:
        one(moments[0], "w")  # loads the model and the rules
        alone = [one(m, "a")["sec"] for m in moments[1:4]]
        t = time.time()
        with cf.ThreadPoolExecutor(slots) as ex:
            got = list(ex.map(one, moments))
        took = time.time() - t
    except Busy:
        sys.exit("Somebody walked into the village, so the test stopped. Nothing was saved.")
    except (OSError, ValueError, KeyError) as e:
        sys.exit(f"The model stopped answering halfway: {e}")
    with open(os.path.join(FOLDER, re.sub(r"[^\w.-]+", "_", a.label) + ".result.json"), "w") as f:
        json.dump({"label": a.label, "serves": os.path.basename(serves), "think": a.think, "form": a.form, "slots": slots, "at": time.strftime("%Y-%m-%d %H:%M"), "took": round(took, 1), "alone": sorted(alone)[1], "answers": got}, f)


def results():
    """Every test so far with the numbers worked out, the fastest first."""
    if not os.path.exists(os.path.join(FOLDER, "moments.json")):
        return {"needed": NEEDED, "moments": [], "tests": []}
    out = []
    for name in os.listdir(FOLDER):
        if name.endswith(".result.json"):
            d = json.load(open(os.path.join(FOLDER, name)))
            l, sec = d["answers"], sorted(q["sec"] for q in d["answers"])
            good = [q for q in l if "bad" not in q]
            out.append({**d, "rate": round(len(good) / d["took"], 2), "mid": sec[len(sec) // 2], "slow": sec[int(len(sec) * .9)], "bad": len(l) - len(good), "unknown": sum("unknown" in q for q in l), "repeats": sum("repeats" in q for q in l),
                        "talk": round(100 * sum(q["do"] == "say" for q in good) / max(1, len(good))), "wrote": round(sum(q["wrote"] for q in l) / len(l)), "read": round(sum(q["read"] for q in l) / len(l))})
    moments = [{"kind": m["kind"], "who": re.match(r"YOU ARE (\w+), (\d+)", m["prompt"]).groups(), "now": just_now(m["prompt"])} for m in json.load(open(os.path.join(FOLDER, "moments.json")))["moments"]]
    return {"needed": NEEDED, "moments": moments, "tests": sorted(out, key=lambda d: -d["rate"])}


def main():
    a = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    a.add_argument("--label", help="what to call this model in the table")
    a.add_argument("--url", default=model.QWEN)
    a.add_argument("--model", default="qwen4", help="the model name the server expects")
    a.add_argument("--think", choices=["none", "low", "medium", "high"], default="none")
    a.add_argument("--form", choices=["free", "fixed", "short"], default="free", help="fixed: the server only allows answers in the right form. short: the same, but only what they do and say")
    a.add_argument("--run", help="which recording the moments come from, the first time")
    a.add_argument("--fresh", action="store_true")
    a.add_argument("--show", action="store_true")
    a = a.parse_args()
    if not a.show:
        if not a.label:
            sys.exit("Give it a name, such as --label \"14B Q4\".")
        test(a)
    print(f"{'':24}decisions/s  speed  alone  middle   90%  unusable  unknown names  repeats  talk")
    for d in results()["tests"]:
        print(f"{d['label'][:23]:24}{d['rate']:>11}{d['rate'] / NEEDED:>6.1f}x{d['alone']:>6}s{d['mid']:>7}s{d['slow']:>5}s{d['bad']:>10}{d['unknown']:>15}{d['repeats']:>9}{d['talk']:>5}%")


if __name__ == "__main__":
    main()
