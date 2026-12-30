"""Writes a world down piece by piece, for playback and for carrying on later. Used by run.py and live.py."""
import gzip, json, math, os, pickle
from peoples import RACES, TONGUES
from village import DAY, YEAR

LOGS = {"events.json": "events", "minds.json": "log", "lore.json": "lore_log"}


def write(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, separators=(",", ":"))
    os.replace(tmp, path)


def describe(v):
    """The people, animals and buildings, as the viewer wants them."""
    return {
        "origin": getattr(v, "origin", None), "nightless": v.nightless, **({"floor": v.level, "cleared": v.cleared} if v.level else {}),
        "people": [{"id": p.id, "name": p.name, "sex": p.sex, "race": p.race, "dob": round(p.dob, 1), "came": p.came, "left": p.left, "player": p.player, "grown": RACES[p.race]["grown"], "old": RACES[p.race]["old"], "role": p.role, "home": p.home, "partner": p.partner, "parents": p.parents,
                    "bed": p.bed, "born": p.born, "died": p.died, "nature": p.nature, "secret": p.secret} for p in v.people],
        "animals": [{"id": x["id"], "k": x["k"], "died": x["died"], "born": x.get("born")} for x in v.animals],
        "buildings": [{**{k: b.get(k) for k in ("id", "kind", "x", "y", "w", "d", "door", "from")}, **({"called": v.local_words(b["kind"])} if v.level and v.local_words(b["kind"]) != b["kind"] else {}), **({"by": b["by"], "text": b["text"], "why": b["plan"]["thought"], "parts": b["parts"], "form": b["plan"]["form"]} if b.get("plan") else {})} for b in v.buildings], "items": v.items, "homes": v.homes, "roles": v.roles, "unions": v.unions,
        "fields": [{k: f.get(k) for k in ("x", "y", "crop", "from")} for f in v.fields], "tongues": {k: t["name"] for k, t in TONGUES.items()}}


def map_of(v):
    return {"w": len(v.terrain[0]), "h": len(v.terrain), "terrain": ["".join(chr(65 + c) for c in row) for row in v.terrain],
            "objects": v.objects, "fields": [{k: f[k] for k in ("x", "y", "crop")} for f in v.fields], "ruins": v.world["ruins"], "village": v.world["village"]}


def worded(v, legs):
    """What everybody is doing, in the words of the place: on a floor there is a supply pile and no granary."""
    return {k: [[*l[:4], v.local_words(l[4]), *l[5:]] if len(l) > 4 and l[4] else l for l in L] for k, L in legs.items()} if v.level else legs


def row(v, e):
    """The same for one line of a log. What somebody said stands in quotes and stays as it is."""
    return {**e, "text": v.local_words(e["text"])} if v.level and isinstance(e.get("text"), str) else e


def leg_at(leg, t):
    """Where somebody is at time t of one leg."""
    q = leg[3]
    if leg[2] != "walk" or len(q) < 4:
        return tuple(q[:2])
    pts = list(zip(q[::2], q[1::2]))
    seg = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    d = (t - leg[0]) / max(1e-6, leg[1] - leg[0]) * sum(seg)
    for (a, b), s in zip(zip(pts, pts[1:]), seg):
        if d <= s and s:
            return round(a[0] + (b[0] - a[0]) * d / s, 2), round(a[1] + (b[1] - a[1]) * d / s, 2)
        d -= s
    return pts[-1]


def open_piece(v):
    """How everything stands as a new piece begins."""
    v.piece = {"t0": v.day * DAY, "start": {"o": dict(v.changed), "f": "".join(str(f["stage"]) for f in v.fields), "seen": v.new_maps(True),
                                            **{k: {f"{x},{y}": m for (x, y), m in getattr(v, k).items()} for k in ("floor", "wall", "roof")}}}


def close_piece(v, out, n):
    """Write the finished piece and its share of the logs, then clear them from memory."""
    end, over = v.day * DAY, {}
    for k, legs in v.legs.items() if v.nightless is not None else ():  # whatever goes on past the end of this piece belongs to the next one too
        late = [l for l in legs if l[1] > end + .001]
        if late:
            over[k] = [v.split(l, end, leg_at(l, end))[1] if l[0] < end else l for l in late]
            v.legs[k] = [l for l in legs if l[1] <= end + .001] + [v.split(l, end, leg_at(l, end))[0] for l in late if l[0] < end]
    write(os.path.join(out, f"chunk_{n:05d}.json"), {**v.piece, "t1": v.day * DAY, "legs": worded(v, v.legs), "changes": sorted(v.changes, key=lambda c: c[0]), "days": v.frames})
    for name, attr in LOGS.items():
        with open(os.path.join(out, name), "a") as f:
            for e in sorted(getattr(v, attr), key=lambda e: e["t"]):
                f.write(json.dumps(row(v, e), separators=(",", ":")) + "\n")
    here = {x.id for x in v.people if x.alive} | {x["id"] for x in v.animals if x["alive"]}
    v.legs = {k: over.get(k, []) for k in v.legs if k in here}
    v.changes, v.events, v.frames, v.log, v.lore_log, v.piece = [], [], [], [], [], None


def glimpse(v, out, n, now):
    """The piece that is still being worked out, up to `now`, so that it can be watched already. One file, so nobody ever reads half of it."""
    write(os.path.join(out, "now.json"), {"n": n, "upto": now, "chunk": {**v.piece, "t1": (v.day + 1) * DAY, "legs": worded(v, v.legs), "changes": sorted(v.changes, key=lambda c: c[0]), "days": [*v.frames, v.frame()]},
                                          "logs": {name[:-5]: [row(v, e) for e in sorted(getattr(v, attr), key=lambda e: e["t"])] for name, attr in LOGS.items()}})


def save(v, out, n, used, chunk, keep=False):
    """Everything needed to carry on from here. keep: also put a copy aside, so a new timeline can start from this moment later."""
    path, model, host = os.path.join(out, "save.pickle"), v.model, v.host
    v.model, v.host, v.views, v.murk = None, None, {}, None
    try:
        data = pickle.dumps((v, n, used, {k: os.path.getsize(os.path.join(out, k)) for k in LOGS}, chunk))
    finally:
        v.model, v.host = model, host
    with open(path + ".tmp", "wb") as f:
        f.write(data)
    os.replace(path + ".tmp", path)
    if keep:
        os.makedirs(os.path.join(out, "saves"), exist_ok=True)
        with gzip.open(os.path.join(out, "saves", f"{n:05d}.pickle.gz"), "wb", 6) as f:
            f.write(data)


def trim(out, sizes):
    """Drop anything written after a save, so nothing is recorded twice."""
    for name, size in sizes.items():
        with open(os.path.join(out, name), "a") as f:
            f.truncate(size)
