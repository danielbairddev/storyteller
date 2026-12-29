"""Try several worlds at once and check that hardship comes from real shortage.  python3 sim/balance.py YEARS SEED SEED ..."""
import collections, concurrent.futures as cf, os, sys
sys.path.insert(0, os.path.dirname(__file__))


def one(job):
    years, seed = job
    from village import Village, YEAR
    v, stock, wrong, how = Village(seed), [], 0, collections.Counter()
    people, finds, lost, homes = [], [], [], 0
    for _ in range(years * YEAR):
        v.step()
        # nobody should be starving while the granary holds plenty
        wrong += any(p.hunger > 60 for p in v.alive()) and v.total_food() > 60
        if v.day % YEAR in (92, 28):
            stock.append(round(v.total_food() / v.need()))
        for e in v.events:
            for k in ("starves", "fever", "childbirth", "old age", "at birth", "is born", "a couple now", "grown up", "bed hungry", "Blight", "dry summer"):
                how[k] += k in e["text"]
        finds += [f"{r['what']} y{v.day // YEAR + 1}" for r in v.lore_log if r["k"] == "find" and not r.get("brought")]
        lost += [f"{r['what']} y{v.day // YEAR + 1}" for r in v.lore_log if r["k"] == "lost"]
        if v.day % YEAR == 0:
            people.append(len(v.alive()))
            print(f"  seed {seed} year {v.day // YEAR}: {people[-1]} people", file=sys.stderr, flush=True)
        v.events, v.changes, v.frames, v.log, v.lore_log = [], [], [], [], []
        for k in v.legs:
            v.legs[k] = []
    found, now = len(v.known_ruins), v.alive()
    mix = collections.Counter(p.race for p in now)
    vale = [round(p.tongues.get("vale", 0), 1) for p in now if p.race != "human" and p.came]
    mats = sum(tuple(p.bed) == tuple(q.bed) for i, p in enumerate(now) for q in now[i + 1:])
    return f"""seed {seed}: {found} ruins found, {len(v.alive())} alive, {dict((k, n) for k, n in how.items() if n)}, days of food late spring/winter {stock}, hungry beside a full granary: {wrong} days
   people each year {people}, {dict(mix)}, {sum(p.child for p in now)} children, oldest {max((p.age for p in now), default=0)}, {len(v.buildings)} buildings, {len(v.fields)} field tiles
   found {finds}, lost {lost}, newcomers' Vale-speech {vale}, sharing one bed: {mats}"""


if __name__ == "__main__":
    with cf.ProcessPoolExecutor(6) as ex:
        for line in ex.map(one, [(int(sys.argv[1]), int(s)) for s in sys.argv[2:]]):
            print(line)
