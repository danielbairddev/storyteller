"""Run the simulation and record it.

python3 sim/run.py --years 4 --seed 19                      simple rules, no thoughts
python3 sim/run.py --days 48 --minds qwen --name alderford  thoughts and talk from Qwen
python3 sim/run.py --days 48 --minds qwen --name alderford --resume
"""
import argparse, signal, os, pickle, sys, time, traceback
sys.path.insert(0, os.path.dirname(__file__))
from model import KINDS, PAUSED, Enough, Model
import jobs
import record
from record import write
from floors import first_floor
from village import Village, YEAR, DAY


def main():
    a = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    a.add_argument("--years", type=float, default=1)
    a.add_argument("--days", type=int, help="use instead of --years; a year has 96 days")
    a.add_argument("--seed", type=int, default=7)
    a.add_argument("--name", default="village")
    a.add_argument("--minds", choices=["none", *KINDS], default="none")
    a.add_argument("--talks", type=int, default=2, help="ordinary conversations a day (urgent ones always happen)")
    a.add_argument("--choices", type=int, default=2, help="big decisions a day")
    a.add_argument("--limit", type=int, help="stop after this many new requests (Haiku stops at 800 unless you say otherwise)")
    a.add_argument("--slots", type=int, help="requests to send Qwen side by side (default: as many as it has slots)")
    a.add_argument("--rules", action="store_true", help="simple rules pick everyday work, and the model only talks and thinks (how it was before drive.py)")
    a.add_argument("--alone", action="store_true", help="no strangers arrive")
    a.add_argument("--floor", action="store_true", help="the first floor instead of Alderford. See floors.py")
    a.add_argument("--retry", type=float, default=8, help="seconds between tries while the model is offline")
    a.add_argument("--resume", action="store_true")
    a = a.parse_args()
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "recordings", a.name)
    os.makedirs(out, exist_ok=True)
    save, manifest = os.path.join(out, "save.pickle"), os.path.join(out, "manifest.json")
    if a.resume:
        with open(save, "rb") as f:
            v, n, used, sizes, chunk = pickle.load(f)
        record.trim(out, sizes)
    else:
        if os.path.isdir(os.path.join(out, "saves")):
            for f in os.listdir(os.path.join(out, "saves")):
                os.remove(os.path.join(out, "saves", f))
        for f in os.listdir(out):
            if f.endswith((".json", ".jsonl", ".pickle")):
                os.remove(os.path.join(out, f))
        n, used, chunk = 0, 0, 8 if a.minds == "none" else 2 if a.rules else 1
        v = Village(a.seed, talks=a.talks, choices=a.choices, strangers=not a.alone and not a.floor, floor=a.floor)
        write(os.path.join(out, "map.json"), record.map_of(v))
    model, state = None, {}

    def tell():
        if "chunks" in state:  # nothing to show until the first piece is saved
            write(manifest, state)

    def waiting(why):
        if why and not state.get("waiting"):
            print(f"{time.strftime('%H:%M')} Waiting for {model.label}: {why}. Nothing is lost, and it carries on by itself.", flush=True)
            state["waiting"] = {"since": time.time(), "for": model.label, **({"paused": True} if why == PAUSED else {})}
            tell()
        elif not why and state.get("waiting"):
            print(f"{time.strftime('%H:%M')} {model.label} is back.", flush=True)
            state.pop("waiting")
            tell()

    if a.minds != "none":
        jobs.i_am("recording", a.name)
        limit = a.limit if a.limit is not None else 800 if a.minds == "haiku" else None
        model = Model(a.minds, out, used, limit, waiting, a.retry, a.slots)
    v.model, v.talks_a_day, v.choices_a_day = model, a.talks, a.choices
    v.run = a.name
    if a.minds != "none" and not a.resume:
        v.drive = not a.rules
        if v.drive:
            v.drop_plots()
        if a.floor:
            first_floor(v)
    if model and v.level:  # also when it is carried on
        model.words = v.local_words
    end = a.days if a.days else int(a.years * YEAR)
    end = -(-end // chunk) * chunk  # whole pieces only, so a later --resume lines up
    began, first = time.time(), v.day
    with open(os.path.join(out, "run.pid"), "w") as f:  # so that the start page can tell whether it is still going, and stop it
        f.write(str(os.getpid()))
    signal.signal(signal.SIGTERM, signal.default_int_handler)  # being told to quit is the same as Ctrl+C, even when started in the background
    signal.signal(signal.SIGINT, signal.default_int_handler)
    for name in record.LOGS:
        open(os.path.join(out, name), "a").close()

    def describe():
        state.update({
            "name": a.name, "seed": v.seed, "chunks": n, "chunkHours": chunk * DAY, "end": n * chunk * DAY, "complete": v.day >= end, "yearDays": YEAR, "minds": model.label if model else getattr(v, "label", None), "goal": end * DAY,
            **record.describe(v)})

    if n:
        describe()
        tell()
    stopped, look = "", 0
    try:
        while v.day < end:
            if not v.piece:
                record.open_piece(v)
            for _ in range(min(chunk - v.day % chunk, end - v.day)):
                for now in v.hours():
                    if model:
                        model.follow(now)
                    if model and time.time() > look:
                        t = time.time()
                        record.glimpse(v, out, n, round(now, 3))
                        describe()
                        state["upto"] = round(now, 3)
                        tell()
                        look = time.time() + max(3, 10 * (time.time() - t))  # never more than a tenth of the work
            v.settle_talks()
            record.close_piece(v, out, n)
            n += 1
            state.pop("upto", None)
            if model:
                v.label = model.label
            describe()
            tell()
            record.save(v, out, n, model.n if model else used, chunk, keep=bool(model))
            if os.path.exists(os.path.join(out, "now.json")):  # it is all in the finished piece
                os.remove(os.path.join(out, "now.json"))
            if model and v.day < end:
                left = (time.time() - began) / (v.day - first) * (end - v.day)
                print(f"day {v.day} of {end}: {v.talk_count} talks, {model.fresh} requests, about {left / 60:.0f} minutes left", flush=True)
    except Enough:
        stopped = f"Stopped after {model.fresh} new requests, the limit for this run."
    except KeyboardInterrupt:
        stopped = "Stopped."
    except Exception:  # a mistake in the program. Say so on the page, instead of looking busy forever
        traceback.print_exc()
        stopped, state["broken"] = "Broke off because of a mistake in the program.", True
    if model:
        model.unfollow()
    if os.path.exists(os.path.join(out, "run.pid")):
        os.remove(os.path.join(out, "run.pid"))
    if stopped:
        if "chunks" in state:
            state.pop("waiting", None)
            state["upto"] = state.get("upto", n * chunk * DAY)
            state["stopped"] = True
            tell()
        print(stopped, f"Saved up to day {n * chunk if v.day % chunk else v.day}. Carry on with --resume.")
    else:
        print(f"Recorded {v.day} days in {n} pieces. {len(v.alive())} people alive.")
    if model and model.fresh:
        print(f"{model.label}: {model.fresh} requests, {model.seconds / model.fresh:.1f} s and {model.tokens / model.fresh:.0f} tokens each, {model.bad} unusable replies, {model.reused} reused from before.")
    if stopped:
        sys.stdout.flush()
        os._exit(1 if state.get("broken") else 0)  # everything is saved, and replies still on their way aren't needed


if __name__ == "__main__":
    main()
