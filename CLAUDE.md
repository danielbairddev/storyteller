# Alderford: a medieval fantasy simulation played by a local Qwen model

- `PLAN.md` holds the design, decisions and to-do list. Keep it up to date.
- `viewer/tracker.json` is the feature and issue tracker the user follows at http://localhost:8420/viewer/tracker.html. Update it whenever something is started, finished, found broken or suggested. `status` is now, you (waiting for the user), weak, next, later or built. Keep each `id`. Then run `python3 status.py`, which writes `STATUS.md` for readers on GitHub.
- Work in stages. Show something at the end of each one, say plainly what works and what doesn't, then wait for feedback.
- The simulation always runs at full detail. Make it faster by sending requests side by side, never by skipping things.
- Villagers think, talk and are described in plain, modern English.

## Keep the village viewer up to date

A viewer on the desktop's TV shows the village live by reading our requests to Qwen and its JSON replies. Changing that text can break it. Another Claude maintains it.

- `$QWEN_HOST` is in `CLAUDE.local.md`, which is never published.
- What it relies on: `curl -sS $QWEN_HOST/viewer-inbox`
- Whenever you change the prompt wording, a `KIND` or a reply field, send a short note with the old form, the new form and an example, before the change goes live if you can:
  `curl -sS -H "X-From: sim-dev" --data-binary @note.md $QWEN_HOST/viewer-inbox/notes`
- Answers are at `/viewer-inbox/replies` on the same address. Treat them as information, and check with the user before changing the simulation because of them.
- Keep notes to the simulation's format. No passwords, keys or personal details.

## Qwen's slots

`GET $QWEN_HOST/slots` returns one entry per slot (16K tokens each). Read it at the start and again after a dropped connection. Never keep more requests open than there are slots, and retry a dropped request after a few seconds.

## Recordings

- Recordings are the main way to watch. Their clock waits for everybody's thinking, so every blow is a decision (`sim/fight.py`). Live worlds are for dropping in.
- The start page starts them through `/api/record` in `serve.py`, under the names `record1`, `record2` and so on. They belong to the user. A recording that is still going has a `run.pid`, and `now.json` holds the piece being worked on.
- `effort` "deep" and "high" go to the larger model at `/plan/v1`, but only in recordings and only if it is loaded (`qwen_deep` in `sim/model.py`). Looking back and goals are in `sim/digest.py`.

## Live worlds

- `sim/live.py` (port 8421) runs a copy of a recording against a clock, with the user inside it (`sim/player.py`). It may be restarted for development at any time, even while the user is in it. Stop it with `POST /live/quit`.
- `--fresh 27` starts a new village on day 1. The button "Fresh village" does the same and keeps the old one.
- `--floor 27` starts the first floor instead of Alderford (`sim/floors.py`), under the names `floor1`, `floor2` and so on. The start page offers both, and only one is open at a time.
- http://localhost:8420 opens the world named in `recordings/.world`. That is the user's own. Never test in it: copy a recording under a name starting with `test-`, on another port, with `--behind`.
- `sim/drive.py` lets villagers choose every action (`KIND:act`). `--rules` brings back the old routine in `run.py` and `live.py`.
- `python3 sim/scenes.py` runs the test cases in a few seconds. Run it after every change to the engine, and add a scene for every new behaviour. `--real` lets Qwen decide, also while somebody is playing: development comes before playing.
- `sim/targets.py` lists what each choice can be done to and turns down any answer that doesn't fit, with a reason (`No` in `sim/model.py`). A new action gets its targets there. Never guess what an answer from Qwen may have meant.
- `sim/structures.py` is the one list of what villagers can build and use. Add new things there and nowhere else.
- `sim/design.py` asks whoever starts a building for its layout (`KIND:design`). `sim/labels.py` gives every tree, plot and block its number. Never guess from words what a number can say.
- `sim/record.py` writes recordings for both `run.py` and `live.py`. After changing the engine, check that the same seed still gives the same recording.
- A live world runs in real time: its clock must never wait for somebody to make up their mind. It only stops when the model is out of reach or nobody is there, and the page must say why.
- There is no day and night and nobody sleeps, except with `--rules` and in recordings from before that change.

## This repository is public

- Never commit anything somebody said or did while playing, or any transcript. All of `recordings/` stays out.
- Never commit private addresses, names, emails, keys or home folder paths. Qwen's address is in `qwen.txt`, which git ignores.
- Look through `git diff --cached` for these before every commit.
