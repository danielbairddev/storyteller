"""Writes STATUS.md from viewer/tracker.json, for people reading the repository. Run it after changing the tracker."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
HEADS = [("now", "Being worked on", "Built or half built, and not proven yet."), ("weak", "Known problems", "Good places to help."), ("next", "Next", "Agreed, not started."), ("later", "Later", ""),
         ("you", "Waiting for the owner", "These work, and wait for the owner to try them or decide something."), ("built", "Built", "")]

with open(os.path.join(HERE, "viewer", "tracker.json")) as f:
    items = json.load(f)["items"]
out = ["# Status", "", "Made from `viewer/tracker.json` by `python3 status.py`, so change the tracker and not this file. \"You\" means whoever is playing.", ""]
for key, head, about in HEADS:
    rows = [i for i in items if i["status"] == key]
    out += [f"## {head} ({len(rows)})", ""] + ([about, ""] if about else []) + [f"- **{i['title']}** ({i['area']}, #{i['id']})" + (f": {i['note']}" if i["note"] and key != "built" else "") for i in rows] + [""]
with open(os.path.join(HERE, "STATUS.md"), "w") as f:
    f.write("\n".join(out))
