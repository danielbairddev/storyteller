# Alderford

A medieval fantasy village where every villager is a separate mind. A local Qwen model decides what each of them does, one action at a time, from what that person sees, hears and remembers. You can watch the recorded history, or walk in, talk to people and take somebody over. The long-term goal is many settlements, and watching empires rise and fall.

It is an early, one-village version. [STATUS.md](STATUS.md) says what works, what is half tested and what is open. [PLAN.md](PLAN.md) has the design and the reasons behind it.

## Try it

You need Python 3.14 (the version it is built with) and `pip install numpy`. No recordings come with the repository, so make one first. This one needs no model; people say canned lines:

    python3 sim/run.py --days 4 --minds fake --name myworld
    python3 serve.py

Then open http://localhost:8420/?run=myworld to watch it. To walk into it:

    python3 sim/live.py --copy myworld --minds fake

Then open http://localhost:8421/play

## Helping out

- Pick something from **Known problems** or **Next** in [STATUS.md](STATUS.md), and open an issue saying what you're taking.
- The simulation always runs at full detail. Make it faster by sending requests side by side, never by skipping things.
- Villagers think, talk and are described in plain, modern English.
- Run `python3 sim/scenes.py` before you send a change. It plays short test cases with scripted villagers, and needs no model. Watch them at http://localhost:8420/viewer/tests.html.
- After changing the engine, record the same seed before and after. The recordings should be identical unless you meant to change them.
- Never commit `recordings/`: they hold what people typed while playing. Your model's address goes in `qwen.txt`, which git ignores.
- Update `viewer/tracker.json`, then run `python3 status.py`.

## Recording

Record a new history (a different seed gives a different world and different luck):

    python3 sim/run.py --years 4 --seed 19

That uses simple rules only. For private thoughts and real conversations, choose who does the thinking:

    python3 sim/run.py --days 96 --minds qwen --name myworld --seed 19
    python3 sim/run.py --days 24 --minds haiku --name test --seed 19

A year has 96 days. Put the address of your model server in a file called `qwen.txt`, such as `http://localhost:8080/v1`. Any server that speaks the OpenAI chat format can be tried; it was built with Qwen on llama.cpp. If it goes offline the run waits, tries again every 8 seconds, and carries on without losing anything. Haiku uses your Claude account and stops after 800 requests unless you give `--limit`. Fewer talks make a faster run: `--talks 1 --choices 1`. Requests go out side by side, as many as Qwen has slots. Use `--slots 4` to leave some free for other things.

You can watch while it records. Press Ctrl+C to stop, and carry on from the last saved piece with:

    python3 sim/run.py --days 96 --minds qwen --name myworld --resume

For recaps and running storylines, open a recording's Story tab and press **Write the story**. The storyteller only uses slots the villagers leave free.

Recording again without --resume or a new --name replaces the "village" recording.

- `sim/` the world and its rules: `village.py` bodies, work and weather, `sight.py` eyesight and personal maps, `mind.py` memories, thoughts and talk, `kin.py` families, ageing, homes and newcomers, `knowhow.py` skills, teaching, discoveries and language learning, `peoples.py` the four races and their languages, `founders.py` the first villagers' pasts, `story.py` the storyteller, `balance.py` survival checks over several worlds, `model.py` Qwen and its stand-ins
- `viewer/` the map, played from the recording. `pixel.js` draws the people, houses, nature and ground
- `recordings/` saved histories. `asks.jsonl` in each one holds every request and answer, so nothing is asked twice
- `sprites/` and `SPRITE_PROMPT.md` sheets from an earlier look, no longer used
- `PLAN.md` the plan

## Your world

Open http://localhost:8420 and choose a world: Alderford, a village, or the first floor, a land with monsters and a boss. Each opens right where you left it, and you walk in as a new traveller, come back as yourself, or take over a villager.

- Villagers choose everything they do themselves. Each one is told only what they see, hear, feel and remember, picks an action, and the engine carries it out.
- Walk with WASD, the arrow keys or by clicking. Hold Shift to run.
- Press Enter and write what your character should do, such as "get food from the granary". Qwen works out the steps from what they know, and they carry them out. Walk anywhere to take over again.
- Start with `/say` to speak exact words (or press Shift Enter), `/shout` to be heard across the village, or `/whisper` for only those right beside you. E picks whoever is closest. F hits whoever is right beside you.
- Untick **May speak on their own while doing it** to direct the actions and keep the words to yourself.
- **My pace** ties your walking and actions to the village's clock when you speed it up, or keeps you at a normal pace.
- Walk in as a stranger, as someone they trust, or, for testing, as a god.
- People who go along with you keep up with your pace.
- The village runs in real time and never waits for anybody to think. The bar at the bottom shows how many are making up their mind and how long that takes. If the model can't be reached, time stops and a badge by the clock says so.
- There is no day and night. A "day" is eight minutes and only counts the weather, the crops and the saves.
- To see how well another model would do, load it and open http://localhost:8420/viewer/models.html.
- **Debug** lists every action as it is chosen, with the thought, the result, the raw reply and exactly what that person was told.
- Time stands still while the page is closed. The world is saved at the start of every day, so if the program stops in between, it goes back to that.
- **Look back** opens the days that have passed as a recording. **Branch off here** starts a new world from any saved day, which then becomes the one that http://localhost:8420 opens. Your old world stays in `recordings/`.

By hand:

```bash
python3 sim/live.py --name myworld-visit1
```

For tests, `--behind` keeps a second world to Qwen's spare slots while somebody plays, and `--port` puts it somewhere else.
