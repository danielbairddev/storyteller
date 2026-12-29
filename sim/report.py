"""Print a short summary of a recording: events and food through the year."""
import glob, json, os, sys
d = os.path.join(os.path.dirname(__file__), "..", "recordings", sys.argv[1] if len(sys.argv) > 1 else "village")
for l in open(os.path.join(d, "events.json")):
    e = json.loads(l)
    print(int(e["t"] // 24), e["w"], e["text"])
for c in sorted(glob.glob(os.path.join(d, "chunk*"))):
    for x in json.load(open(c))["days"][::4]:
        print(x["d"], x["sky"], x["temp"], "total", sum(x["food"].values()), x["food"], "wood", x["wood"], "hunger", max([p[0] for p in x["people"].values()] or [0]), "weakest", min([p[1] for p in x["people"].values()] or [0]))
