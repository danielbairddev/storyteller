# World simulation, stage 3

Watch the recorded history:

    python3 serve.py

Then open http://localhost:8420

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
- `viewer/` the map, played from the recording
- `recordings/` saved histories. `asks.jsonl` in each one holds every request and answer, so nothing is asked twice
- `sprites/` sprite sheets named by number, such as `01.png`
- `PLAN.md` the plan, `SPRITE_PROMPT.md` the prompt for making sheets

## Your world

Open http://localhost:8420. It opens the same world every time, right where you left it, and you walk in as a new traveller, come back as yourself, or take over a villager.

- Villagers choose everything they do themselves. Each one is told only what they see, hear, feel and remember, picks an action, and the engine carries it out.
- Walk with WASD, the arrow keys or by clicking. Hold Shift to run.
- Press Enter to speak to everyone near, or E for whoever is closest. Pick who you speak to and how loudly: a shout carries across the village. F hits whoever is right beside you.
- People who go along with you keep up with your pace.
- While people close to you are deciding, or you are writing, time slows to a third and a badge by the clock says who it is waiting for. The bar at the bottom shows what Qwen is working on.
- **Debug** lists every action as it is chosen, with the thought, the result, the raw reply and exactly what that person was told.
- Time stands still while the page is closed. The world is saved every midnight, so if the program stops in between, it goes back to the last midnight.
- **Look back** opens the days that have passed as a recording. **Branch off here** starts a new world from any saved day, which then becomes the one that http://localhost:8420 opens. Your old world stays in `recordings/`.

By hand:

```bash
python3 sim/live.py --name myworld-visit1
```

For tests, `--behind` keeps a second world to Qwen's spare slots while somebody plays, and `--port` puts it somewhere else.
