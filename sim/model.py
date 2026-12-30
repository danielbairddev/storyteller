"""Where thoughts come from: Qwen, Haiku as a stand-in, or canned replies for testing. Every answer is saved, so nothing is ever asked twice."""
import queue
import goals, jobs
import concurrent.futures as cf, contextlib, fcntl, hashlib, http.client, json, os, re, socket, subprocess, tempfile, threading, time, urllib.error, urllib.request

def address():
    """Where Qwen answers: QWEN_URL, or the first line of qwen.txt, which stays on this computer."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "qwen.txt")) as f:
            local = f.readline().strip()
    except OSError:
        local = ""
    return os.environ.get("QWEN_URL") or local or "http://localhost:8080/v1"


QWEN = address()


def way():
    """How to use the model: words from QWEN_WAY, or the second line of qwen.txt. Nothing means one big model that writes freely.
    fixed: everyday decisions must follow act_shape, for small models. plans: whatever needs thinking goes to a second model at /plan/v1."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "qwen.txt")) as f:
            local = (f.read().split("\n") + [""])[1]
    except OSError:
        local = ""
    return set((os.environ["QWEN_WAY"] if "QWEN_WAY" in os.environ else local).split())


WAY = way()
PLAN = QWEN.removesuffix("/v1") + "/plan/v1"


class Offline(Exception):
    pass


def trouble(e):
    """What went wrong with the connection, in words for the person looking at the page."""
    if isinstance(e, urllib.error.HTTPError):
        return "it is still starting up" if e.code == 503 else "its computer is on, but the model isn't running" if e.code in (502, 504) else "it has too much to do" if e.code == 429 else f"it reports error {e.code}"
    e = e.reason if isinstance(e, urllib.error.URLError) and isinstance(e.reason, Exception) else e
    if isinstance(e, socket.gaierror):
        return "its computer can't be found on the network"
    if isinstance(e, TimeoutError):
        return "no answer came in time"
    if isinstance(e, ConnectionRefusedError):
        return "its computer is on, but the model isn't running"
    if isinstance(e, (ConnectionError, http.client.HTTPException, ValueError)):
        return "the connection broke off"
    return "its computer can't be reached"


class Enough(Exception):
    """The limit on requests for this run has been reached."""


SEATS = {"n": 0, "at": 0.0, "most": None}


def qwen_slots():
    """How many requests the server can work on side by side. Read again every few minutes, and after any dropped connection."""
    if not SEATS["n"] or time.time() - SEATS["at"] > 300:
        try:
            with urllib.request.urlopen(QWEN.removesuffix("/v1") + "/slots", timeout=6) as r:
                SEATS["n"], SEATS["at"] = max(1, len(json.load(r))), time.time()
        except (OSError, ValueError, TypeError):
            return 1
    return min(SEATS["n"], SEATS["most"] or SEATS["n"])


FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "recordings", ".seats")
URGENT = threading.local()  # .on is set in a thread that asks on behalf of the player


PLAYING = {"here": False, "most": 6, "behind": False}  # here: this program is the live world itself. most: requests its villagers may have open besides the player's


def player_is(what):
    """Called every moment while the player is "around" (has the page open), so that nobody measures how fast Qwen is just then."""
    os.makedirs(FOLDER, exist_ok=True)
    with open(os.path.join(FOLDER, what), "w"):
        pass


def lately(what):
    try:
        return time.time() - os.path.getmtime(os.path.join(FOLDER, what)) < 4
    except OSError:
        return False


QUEUE, TICKETS = [], threading.Lock()  # this program's own requests waiting for a seat


@contextlib.contextmanager
def in_line():
    """First come, first served, except that whatever is close to the player goes ahead. Nobody is left waiting by bad luck."""
    with TICKETS:
        in_line.n += 1
        me = (not getattr(URGENT, "on", False), in_line.n)
        QUEUE.append(me)
    try:
        yield lambda: min(QUEUE, default=me) == me
    finally:
        with TICKETS:
            QUEUE.remove(me)


in_line.n = 0


@contextlib.contextmanager
def seat(spare=0):
    """One lock file per slot, shared by every program of this project, so that together they never ask for more than there are slots.
    spare: only sit down if this many other seats are free too, which lets the storyteller give way to the villagers."""
    folder = FOLDER
    os.makedirs(folder, exist_ok=True)
    with in_line() as my_turn:
        mine = find_seat(folder, spare, my_turn)
    try:
        yield
    finally:
        mine.close()


def find_seat(folder, spare, my_turn):
    while True:
        while not my_turn():
            time.sleep(.05 if PLAYING["here"] else .2)
        jobs.HERE.still_waiting()
        if not getattr(URGENT, "on", False) and jobs.HERE.give_way():
            time.sleep(.2)
            continue
        held = []
        n, seats = qwen_slots(), range(qwen_slots())
        if not getattr(URGENT, "on", False):
            if PLAYING["here"]:
                seats = range(n if jobs.HERE.first() else min(n, PLAYING["most"]))
            else:  # recordings and tests go on while somebody is playing. They start with the seats the live world leaves alone
                seats = range(n - 1, -1, -1)
        for i in seats:
            f = open(os.path.join(folder, str(i)), "w")
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                held.append(f)
            except OSError:
                f.close()
            if len(held) > spare:
                break
        ok = len(held) > min(spare, len(seats) - 1)
        for f in held[1 if ok else 0:]:
            f.close()
        if ok:
            return held[0]
        time.sleep(.1 if not spare else 1.5)


def act_shape(prompt, short=False):
    """The exact form an everyday decision has to take, so that a small model can't answer in any other. Only what this person can do right now is allowed."""
    prompt = prompt.replace(". Everyday things you could also do: ", ", ")
    do = re.search(r"Your choices now: (.*)\.", prompt)
    if not do:
        return None
    text, words = {"type": ["string", "null"]}, {"type": "string"}
    keys = {"thought": words, **goals.SHAPE, "do": {"type": "string", "enum": do[1].split(", ")}, "target": text, "what": text, "words": text, "loud": {"type": "string", "enum": ["quiet", "normal", "shout"]}, "hours": {"type": "number"}, "aim": text, "remember": text,
            "feel": {"anyOf": [{"type": "null"}, {"type": "object", "properties": {"who": words, "by": {"type": "integer", "minimum": -2, "maximum": 2}, "why": words}, "required": ["who", "by", "why"]}]}}
    if short:
        keys = {k: keys[k] for k in ("do", "target", "what", "loud")}
    return {"type": "json_schema", "json_schema": {"name": "act", "schema": {"type": "object", "properties": keys, "required": list(keys)}}}


PLAN_SEATS = {"n": 0, "at": 0.0}
SECOND = {"on": False, "at": 0.0}


@contextlib.contextmanager
def plan_seat():
    """The second model has seats of its own. Recordings use it while somebody is playing too, although it slows the quick one down."""
    folder = os.path.join(FOLDER, "plan")
    os.makedirs(folder, exist_ok=True)
    while True:
        if not PLAN_SEATS["n"] or time.time() - PLAN_SEATS["at"] > 300:
            try:
                with urllib.request.urlopen(PLAN.removesuffix("/v1") + "/slots", timeout=6) as r:
                    PLAN_SEATS.update(n=max(1, len(json.load(r))), at=time.time())
            except (OSError, ValueError, TypeError) as e:
                raise Offline(trouble(e))
        jobs.HERE.still_waiting()
        if jobs.HERE.give_way("large"):
            time.sleep(.2)
            continue
        for i in range(PLAN_SEATS["n"]):
            f = open(os.path.join(folder, str(i)), "w")
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                f.close()
                continue
            try:
                yield
            finally:
                f.close()
            return
        time.sleep(.2)


def qwen_small(system, prompt, effort, spare=0, way=None, limit=300):
    """The same request, put the way small models need it."""
    way = WAY if way is None else way
    body = {"model": "qwen", "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "stream": False, "temperature": .2 if "KIND:order" in prompt[-60:] else .8}  # orders are to be followed, not interpreted
    if effort == "none":
        shape = act_shape(prompt) if "fixed" in way else None
        body.update(max_tokens=limit if shape else 700, chat_template_kwargs={"enable_thinking": False}, **({"response_format": shape} if shape else {}))
        return post(QWEN, body, seat(spare), 60)
    body.update(max_tokens=2200, thinking_budget_tokens=600, chat_template_kwargs={"enable_thinking": True})
    fits = (len(system) + len(prompt)) / 3.5 + 2200 < 8000  # the second model holds 8,192 tokens, its thinking included
    return post(PLAN, body, plan_seat(), 120) if "plans" in way and fits else post(QWEN, body, seat(spare), 120)


def qwen_plan(system, prompt):
    """The larger model at /plan/v1, for work that nobody in the village is waiting for."""
    body = {"model": "qwen", "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "stream": False, "temperature": .3,
            "max_tokens": 1800, "thinking_budget_tokens": 1000, "chat_template_kwargs": {"enable_thinking": True}}
    return post(PLAN, body, plan_seat(), 180)


def deep(effort):
    """Whether this is for the larger model: slow, careful thinking that nobody in the village has to wait for. A world somebody is in keeps to the quick one."""
    return effort in ("deep", "high") and not PLAYING["here"]


def second_model():
    """Whether the larger model is loaded. Looked up again every few minutes."""
    if time.time() - SECOND["at"] > 300:
        try:
            with urllib.request.urlopen(PLAN + "/models", timeout=6) as r:
                SECOND.update(on=bool(json.load(r).get("data")), at=time.time())
        except (OSError, ValueError, AttributeError):
            SECOND.update(on=False, at=time.time())
    return SECOND["on"]


def qwen_deep(system, prompt, effort):
    """Looking back over the last hours is putting things in order and needs no thinking aloud. Taking stock of a whole life does."""
    if (len(system) + len(prompt)) / 3.5 + 2200 > 8000 or not second_model():  # it holds 8,192 tokens
        return None
    think = {"max_tokens": 2200, "thinking_budget_tokens": 900} if effort == "high" else {"max_tokens": 900}
    return post(PLAN, {"model": "qwen", "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}], "stream": False, "temperature": .5,
                       **think, "chat_template_kwargs": {"enable_thinking": effort == "high"}}, plan_seat(), 180)


def qwen(system, prompt, effort, spare=0):
    jobs.HERE.hold()
    if deep(effort) and (got := qwen_deep(system, prompt, effort)):
        return got
    effort = "none" if effort == "deep" else effort
    if WAY:
        return qwen_small(system, prompt, effort, spare)
    body = {"model": "qwen4", "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "reasoning_effort": effort, "max_tokens": 12000 if effort != "low" else 6000, "stream": False}
    if effort == "none":  # everyday decisions: the thought in the answer is all the thinking there is
        body.pop("reasoning_effort")
        body.update(max_tokens=700, chat_template_kwargs={"enable_thinking": False})
    return post(QWEN, body, seat(spare), 600)


def post(host, body, place, timeout):
    req = urllib.request.Request(host + "/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    try:
        stage("line")
        with jobs.HERE.asking("large" if host == PLAN else "quick") as seated, place:
            seated()
            stage("thinking")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                d = json.load(r)
    except urllib.error.HTTPError as e:
        SEATS["at"] = PLAN_SEATS["at"] = 0
        if e.code in (408, 429) or e.code >= 500:
            raise Offline(trouble(e))
        raise RuntimeError(f"Qwen refused the request ({e.code}): {e.read()[:300]!r}")
    except (OSError, ValueError, http.client.HTTPException) as e:  # the last one: it hung up in the middle of an answer
        SEATS["at"] = PLAN_SEATS["at"] = 0
        raise Offline(trouble(e))
    c = d["choices"][0]
    return ("" if c.get("finish_reason") == "length" else c["message"].get("content") or ""), d.get("usage", {}).get("completion_tokens", 0)


def haiku(system, prompt, effort):
    cmd = ["claude", "-p", "--model", "haiku", "--effort", "low", "--system-prompt", system, "--tools", "", "--strict-mcp-config", "--setting-sources", "",
           "--disable-slash-commands", "--no-session-persistence", "--output-format", "json"]
    try:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=120, cwd=tempfile.gettempdir())
        d = json.loads(p.stdout)
    except FileNotFoundError:
        raise RuntimeError("The claude command isn't installed here, so Haiku can't stand in.")
    except (subprocess.TimeoutExpired, ValueError) as e:
        raise Offline(f"Haiku didn't answer ({type(e).__name__})")
    if d.get("is_error"):
        raise Offline(str(d.get("result"))[:200])
    return d.get("result") or "", d.get("usage", {}).get("output_tokens", 0)


def fake(system, prompt, effort):
    """Canned replies that only test the plumbing. Some are broken on purpose."""
    n = int(hashlib.md5(re.sub(r"REF:.*", "", prompt).encode()).hexdigest(), 16)
    if n % 17 == 0:
        return "I cannot answer that {", 5
    kind = prompt.rsplit("KIND:", 1)[-1].split()[0]
    say = ["(canned) The stores worry me.", "(canned) Have you seen the ruins?", "(canned) I remember the pass.", "(canned) Then we'll speak again."][n % 4]
    kind = ("act" if "Your choices now: " in prompt else "line") if kind == "idea" else kind
    if kind == "act":
        do = re.search(r"Your choices now: (.*)\.", prompt)[1].replace(". Everyday things you could also do: ", ", ").split(", ")
        near = re.findall(r"(\w+) \([^)]*\), \d+ steps", prompt)
        k = "say" if n % 3 == 0 and near else do[n // 7 % len(do)]
        k = "eat" if "eat" in do and n % 4 == 1 else k
        rows = {q: l.split(", ") for a, l in re.findall(r"^- ([\w, ]+): (.*)$", prompt.split("TARGETS right now:\n")[-1].split("\nYour choices")[0], re.M) for q in a.split(", ")} if "TARGETS right now:" in prompt else {}
        some = [w for w in rows.get(k, ["null"]) if not re.match("any other|any|or |by ", w)] or ["null"]
        aim = some[n // 5 % len(some)] if n % 11 else "somebody else"  # now and then one that doesn't exist
        return json.dumps({"thought": "(canned) Let's see.", "do": k, "target": None if aim == "null" else aim, "what": "(canned) Come with me to the river." if k in ("say", "court") else "food for wood" if k == "trade" else "food" if k in ("give", "rob", "take", "put") else "a shed" if k == "build" else "river",
                           "loud": ["normal", "normal", "quiet", "shout"][n // 3 % 4], "hours": 1 + n % 3, "aim": None, "remember": "(canned) Something happened." if n % 9 == 0 else None, "feel": {"who": near[0], "by": n % 5 - 2, "why": "(canned)"} if near and n % 6 == 0 else None}), 60
    if kind == "order":
        do = re.search(r"Steps they can use now: (.*)\.", prompt)[1].split(", ")
        steps = [{"do": k, "target": "the village fire" if k == "go" else None, "what": None, "loud": "normal", "hours": .5} for k in ("go", "take", "eat") if k in do]
        return json.dumps({"steps": [] if "DONE SO FAR" in prompt else steps, "more": False, "note": None}), 60
    d = {"think": {"thought": "(canned) I hope nobody asks about the granary."}, "line": {"thought": "(canned) I should be careful.", "say": say, "share": ["glowing relic"] if n % 3 == 0 else [], "end": n % 5 == 0},
         "after": {"remember": "(canned) We spoke, and it mattered.", "feel": n % 5 - 2, "why": "(canned) the way they spoke", "yes": n % 3 > 0, "next": None if n % 2 else {"do": "explore", "days": 2}},
         "name": {"thought": "(canned) It worked!", "name": ["bright-stuff", "old trick", "Edda's way"][n % 3], "share": ["everyone", "family", "nobody"][n % 3], "remember": ""},
         "recap": {"title": "(canned) A quiet stretch", "text": "(canned) People worked, talked and worried about food.", "moments": [0, 1], "threads": [{"id": 1 if n % 2 else None, "title": "(canned) Who knows what", "now": "(canned) Nobody has said it out loud yet.", "people": ["Hanne", "Osric"], "moment": 0, "done": False}]},
         "chapter": {"title": "(canned) The season", "text": "(canned) A lot changed, and a lot didn't."}, "cast": {"now": "(canned) Busy, and a bit worried."},
         "decide": {"thought": "(canned) Something must be done.", "do": ["forage", "talk", "gather", "hoard", "give", "explore", "nothing", "teach", "court", "try", "try"][n % 11], "who": ["Osric", "Edda", "Cob", "Edric", "Sunniva", "Kestrel", "Tyra"][n % 7], "about": "(canned) food", "days": 3, "remember": "(canned) I made up my mind."},
         "digest": {"story": re.findall(r"^- \(.*? ago\) (.*)$", prompt, re.M)[:2], "learned": ["(canned) The river is close."]},
         "design": {"thought": "(canned) Plain and sturdy.", "name": "shed", "shape": "box", "wide": 6, "deep": 5, "walls": "timber", "floor": "planks", "roof": "thatch", "doors": ["south"], "windows": [], "inside": ["bench, north"], "rooms": [], "rails": True, "slant": 0, "crop": "wheat"},
         "year": {"thought": "(canned) The days turn.", "story": "(canned) A life so far.", "want": "(canned) peace", "do": "fish", "days": 4, "remember": "(canned) I looked back."}}[kind]
    return "```json\n" + json.dumps(d) + "\n```", 60


KINDS = {"qwen": (qwen, 1, "Qwen"), "haiku": (haiku, 5, "Haiku, standing in for Qwen"), "fake": (fake, 5, "canned test replies")}


def parse(text):
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b < a:
        return None
    text = text[a:b + 1]
    # Small models sometimes leave out the quotation mark a text begins with, or a comma between two fields
    quoted = re.sub(r'(": )(?!(?:true|false|null)\b)(?=[^\W\d_])', r'\1"', text)
    for t in (text, quoted, *(re.sub(r'(["\d\]}]|\bnull|\btrue|\bfalse)(\s+"\w+"\s*:)', r"\1,\2", t) for t in (text, quoted))):
        d = pieces(t)
        if d:
            return d
    return None


def pieces(text):
    """The answer, also if its fields are spread over several objects in a row. Not if one of them comes twice, because then nobody knows which is meant."""
    out, at, read = {}, 0, json.JSONDecoder(strict=False)
    while at < len(text):
        try:
            d, at = read.raw_decode(text, at)
        except ValueError:
            return None
        if not isinstance(d, dict) or out.keys() & d.keys():
            return None
        out.update(d)
        at += len(text[at:]) - len(text[at:].lstrip(" \n\r\t,"))
    return out


class No(str):
    """Why an answer can't be used. Whoever gave it is told, and answers again."""


HERE = threading.local()  # the request this thread is busy with
WHAT = {"act": "what to do next", "design": "how to build it", "digest": "what stays in their memory", "year": "what they make of their life", "why": "why something went wrong"}


def stage(at):
    """Write down how far this thread's request has got: line, thinking, paused or offline."""
    if row := getattr(HERE, "row", None):
        row.update(at=at, since=time.time())


PAUSED = "it was paused on the start page"  # the reason a recording gives for standing still


class Model:
    def __init__(self, kind, folder, used=0, limit=None, on_wait=None, retry=8, slots=None):
        self.call, self.workers, self.label = KINDS[kind]
        SEATS["most"] = slots
        self.kind, self.path, self.n, self.limit, self.on_wait, self.retry = kind, os.path.join(folder, "asks.jsonl"), used, limit, on_wait, retry
        self.fresh, self.reused, self.bad, self.seconds, self.tokens = 0, 0, 0, 0.0, 0
        self.saved, self.stuck, self.lock = [], 0, threading.Lock()
        self.open, self.blocks = {}, None  # the requests that aren't answered yet, and the one the recording's clock is standing still for
        self.boiling = set()  # whose memories are being boiled down right now
        if os.path.exists(self.path):
            for line in open(self.path):
                try:
                    self.saved.append(json.loads(line))
                except ValueError:
                    break  # the last line was cut off

    def wait(self, by, why=None):
        """Say so once when the first request gets stuck, and once when the last one is through."""
        with self.lock:
            before, self.stuck = self.stuck, self.stuck + by
            if self.on_wait and (before == 0 or self.stuck == 0):
                self.on_wait(why)

    def noted(self, job):
        """Keep a request on the list of what is still open, for the page that shows what a recording is waiting for."""
        who, kind = re.match(r"YOU ARE ([^,\n]+)", job[1]), job[1].rsplit("KIND:", 1)
        row = {"who": who and who[1].strip(), "what": WHAT.get(kind[1].split()[0] if len(kind) > 1 and kind[1].split() else ""), "large": deep(job[2]), "asked": time.time(), "at": "line", "since": time.time(), "go": 1}
        with self.lock:
            self.open[id(row)] = row
        return row

    def forget(self, row):
        with self.lock:
            self.open.pop(id(row), None)

    def waits(self):
        """What is still open right now, those the clock waits for first and the longest wait first."""
        with self.lock:
            rows = [{**r, "holds": self.blocks == "all" or self.blocks == k} for k, r in self.open.items()]
        return sorted(rows, key=lambda r: (not r["holds"], r["asked"]))

    hour = None  # how far the recording is, once somebody follows it

    def follow(self, hour):
        """Write down every second how far the recording is and what it is waiting for, for whoever is watching it."""
        first, self.hour = self.hour is None, hour
        if first:
            threading.Thread(target=self.report, daemon=True).start()

    def report(self):
        path = os.path.join(os.path.dirname(self.path), "waits.json")
        while self.hour is not None:
            jobs.write(path, {"at": round(time.time(), 1), "hour": round(self.hour, 3), "key": jobs.HERE.key, "open": self.waits()})
            time.sleep(1)
        with contextlib.suppress(OSError):
            os.remove(path)

    def unfollow(self):
        """The recording is over, so there is nothing to wait for."""
        self.hour = None
        with contextlib.suppress(OSError):
            os.remove(os.path.join(os.path.dirname(self.path), "waits.json"))

    def one(self, system, prompt, effort, check, row=None):
        HERE.row = row or self.noted((system, prompt, effort))
        try:
            return self.until(system, prompt, effort, check)
        finally:
            self.forget(HERE.row)
            HERE.row = None

    def until(self, system, prompt, effort, check):
        """Ask until the answer is usable, at most three times. Being offline doesn't count as a try."""
        t0, tokens, bad, again, no, held = time.time(), 0, 0, "", [], jobs.HERE.held()
        took = lambda: max(0.0, time.time() - t0 - (jobs.HERE.held() - held))
        for go in range(3):
            waited = False
            if self.kind == "qwen" and jobs.HERE.paused():
                stage("paused")
                self.wait(1, PAUSED)
                jobs.HERE.hold()
                self.wait(-1)
            while True:
                try:
                    text, k = self.call(system, prompt + again, effort)
                    break
                except Offline as e:
                    stage("offline")
                    if not waited:
                        self.wait(1, str(e))
                    waited = True
                    time.sleep(self.retry)
                    t0, held = time.time(), jobs.HERE.held()
            if waited:
                self.wait(-1)
            tokens += k
            got = parse(text)
            got = check(got) if got else None
            if got and not isinstance(got, No):
                return got, took(), tokens, bad, no
            bad += 1
            HERE.row["go"] = go + 2
            again = "\n\n" + (f"Your last answer did nothing. {got} Choose again. Reply with one JSON object only." if got else "Your last answer could not be read. Reply with one JSON object only, with exactly the keys asked for.")
            no.append(str(got) if got else f"It could not be read: {text[:700]}")
        return None, took(), tokens, bad, no

    # One request at a time, answered while the world goes on. Whoever sends it picks up the answer at a fixed moment, so the same
    # season always comes out the same however fast the answers arrive.
    outbox, spare = None, None  # outbox: one line for the quick model and one for the larger one, so that slow thoughts never hold up quick ones

    words = None  # a world that isn't a village says some things differently. See local_words in floors.py

    def worded(self, job):
        return (self.words(job[0]), self.words(job[1]), *job[2:]) if self.words else job

    def start(self, job):
        """Send a request. collect() gives the answer."""
        job = self.worded(job)
        s, p, _, _ = job
        m, q = hashlib.md5((s + p).encode()).hexdigest()[:12], {"job": job, "res": None, "done": threading.Event()}
        q["mark"] = m
        if self.spare is None or self.spare[0] is not self.saved:  # answers left over from a run that was stopped
            self.spare = (self.saved, {})
            for r in self.saved[self.n:]:
                self.spare[1].setdefault(r["mark"], []).append(r)
        old = self.spare[1].get(m)
        if old:
            q["old"] = old.pop(0)
            return q
        if self.limit is not None and self.fresh >= self.limit:
            raise Enough()
        self.fresh += 1
        if self.kind != "qwen":
            q["res"] = self.one(*job)
            return q
        q["row"] = self.noted(job)
        if self.outbox is None:
            self.outbox = queue.Queue(), queue.Queue()
            for box, n in zip(self.outbox, (8, 2)):
                for _ in range(n):
                    threading.Thread(target=self.sender, args=(box,), daemon=True).start()
        self.outbox[deep(job[2])].put(q)
        return q

    def sender(self, box):
        while True:
            q = box.get()
            try:
                q["res"] = self.one(*q["job"], q["row"])
            except Exception as e:
                q["res"] = e
            q["done"].set()

    def collect(self, q):
        row = q.get("old")
        if row:
            self.reused += 1
        else:
            if self.kind == "qwen":
                self.blocks = id(q["row"])
                while not q["done"].wait(.5):  # wake up now and then, so a stop signal is noticed
                    pass
                self.blocks = None
            if isinstance(q["res"], Exception):
                raise q["res"]
            got, sec, tok, bad, no = q["res"]
            row = {"mark": q["mark"], "got": got, "sec": round(sec, 2), "tok": tok, "bad": bad, "prompt": q["job"][1], **({"no": no} if no else {}), **({"deep": True} if deep(q["job"][2]) else {})}
            self.bad, self.seconds, self.tokens = self.bad + bad, self.seconds + sec, self.tokens + tok
        if not (self.n < len(self.saved) and self.saved[self.n]["mark"] == row["mark"]):
            cut = len(self.saved) > self.n
            del self.saved[self.n:]
            self.saved.append(row)
            with open(self.path, "w" if cut else "a") as f:
                for r in self.saved if cut else [row]:
                    f.write(json.dumps(r) + "\n")
        self.n += 1
        return row["got"]

    def ask(self, jobs):
        """jobs: (system, prompt, effort, check). Answers come back in order, and None means every try was unusable."""
        jobs = [self.worded(j) for j in jobs]
        marks = [hashlib.md5((s + p).encode()).hexdigest()[:12] for s, p, _, _ in jobs]
        out, base = [None] * len(jobs), self.n
        todo = []
        for i, m in enumerate(marks):
            if base + i < len(self.saved) and self.saved[base + i]["mark"] == m:
                out[i] = self.saved[base + i]["got"]
                self.reused += 1
            else:
                todo.append(i)
        if todo:
            if self.kind == "qwen":
                self.workers = qwen_slots()
            if self.limit is not None and self.fresh + len(todo) > self.limit:
                raise Enough()
            self.blocks = "all"
            if self.workers > 1 and len(todo) > 1:
                ex = cf.ThreadPoolExecutor(self.workers)
                try:
                    res = list(ex.map(lambda i: self.one(*jobs[i]), todo))
                finally:  # when told to stop, don't wait for replies nobody will use
                    ex.shutdown(wait=False, cancel_futures=True)
            else:
                res = [self.one(*jobs[i]) for i in todo]
            self.blocks = None
            rows = {i: self.saved[base + i] for i in range(len(jobs)) if i not in todo}
            for i, (got, sec, tok, bad, no) in zip(todo, res):
                out[i] = got
                rows[i] = {"mark": marks[i], "got": got, "sec": round(sec, 2), "tok": tok, "bad": bad, "prompt": jobs[i][1], **({"no": no} if no else {}), **({"deep": True} if deep(jobs[i][2]) else {})}
                self.fresh, self.bad, self.seconds, self.tokens = self.fresh + 1, self.bad + bad, self.seconds + sec, self.tokens + tok
            cut = len(self.saved) > base
            self.saved = self.saved[:base] + [rows[i] for i in range(len(jobs))]
            with open(self.path, "w" if cut else "a") as f:
                for r in self.saved if cut else self.saved[base:]:
                    f.write(json.dumps(r) + "\n")
        self.n += len(jobs)
        return out
