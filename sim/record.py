"""Writes a world down piece by piece, for playback and for carrying on later. Used by run.py and live.py."""
import gzip, json, os, pickle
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
        "origin": getattr(v, "origin", None),
        "people": [{"id": p.id, "name": p.name, "sex": p.sex, "race": p.race, "dob": round(p.dob, 1), "came": p.came, "left": p.left, "player": p.player, "grown": RACES[p.race]["grown"], "old": RACES[p.race]["old"], "role": p.role, "home": p.home, "partner": p.partner, "parents": p.parents,
                    "bed": p.bed, "born": p.born, "died": p.died, "nature": p.nature, "secret": p.secret} for p in v.people],
        "animals": [{"id": x["id"], "k": x["k"], "died": x["died"], "born": x.get("born")} for x in v.animals],
        "buildings": [{k: b.get(k) for k in ("id", "kind", "x", "y", "w", "d", "door", "from")} for b in v.buildings], "items": v.items, "homes": v.homes, "roles": v.roles, "unions": v.unions,
        "fields": [{k: f.get(k) for k in ("x", "y", "crop", "from")} for f in v.fields], "tongues": {k: t["name"] for k, t in TONGUES.items()}}


def map_of(v):
    return {"w": len(v.terrain[0]), "h": len(v.terrain), "terrain": ["".join(chr(65 + c) for c in row) for row in v.terrain],
            "objects": v.objects, "fields": [{k: f[k] for k in ("x", "y", "crop")} for f in v.fields], "ruins": v.world["ruins"], "village": v.world["village"]}


def open_piece(v):
    """How everything stands as a new piece begins."""
    v.piece = {"t0": v.day * DAY, "start": {"o": dict(v.changed), "f": "".join(str(f["stage"]) for f in v.fields), "seen": v.new_maps(True),
                                            **{k: {f"{x},{y}": m for (x, y), m in getattr(v, k).items()} for k in ("floor", "wall", "roof")}}}


def close_piece(v, out, n):
    """Write the finished piece and its share of the logs, then clear them from memory."""
    write(os.path.join(out, f"chunk_{n:05d}.json"), {**v.piece, "t1": v.day * DAY, "legs": v.legs, "changes": sorted(v.changes, key=lambda c: c[0]), "days": v.frames})
    for name, attr in LOGS.items():
        with open(os.path.join(out, name), "a") as f:
            for e in sorted(getattr(v, attr), key=lambda e: e["t"]):
                f.write(json.dumps(e, separators=(",", ":")) + "\n")
    here = {x.id for x in v.people if x.alive} | {x["id"] for x in v.animals if x["alive"]}
    v.legs = {k: [] for k in v.legs if k in here}
    v.changes, v.events, v.frames, v.log, v.lore_log, v.piece = [], [], [], [], [], None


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
