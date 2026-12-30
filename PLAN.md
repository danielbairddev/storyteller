# World simulation: draft plan 1

Status: approved. Stages 1 to 3 are built. Stage 3 is waiting for feedback; stage 4 has not been started.

## Decided
- Agents have private thoughts and can speak to each other.
- Separate minds: every speaker gets their own Qwen request and never sees another's thoughts.
- Top-down 2D map.
- Harsh but recoverable world.
- A hidden tree of about 80 to 100 discoveries, including magic.
- No built-in empires. Agents organise themselves and nothing is official.
- A few small bands grow to a few hundred people over about 150 years.
- Humans, elves, dwarves and orcs, each with a simple language of their own.
- The world starts among the ruins of a forgotten empire.
- Knowledge can be lost.
- Fantasy pixel art (changed from storybook atlas). The user approves a sample look before any full set is generated.
- Watch only at first; branching history later.
- Recordings are the main way to watch (changed on 30 December 2026). In them the clock waits for everybody's thinking, so people can decide every single blow, and you play the result back at real speed and go back and forth in it.
- Live worlds stay for dropping in. While you are in one, the clock never slows down or waits for anyone's thinking.
- No day and night, and nobody needs sleep. It locked everyone into the same routine and wasn't good to play. A "day" (24 village hours, eight minutes at normal speed) only counts the weather, the crops, the stores and the saves.
- Everyone carries things, within a limit set by their build. A basket or a backpack holds more.

## The world
- One continuous region with seasons, weather, soil, forests, ore, wild animals and ruins.
- People farm, forage, hunt, build, trade, learn trades, marry, age and die.
- Hunger, winter, disease, childbirth, beasts and war can all kill. A settlement can die out. Nobody is secretly rescued.
- Discoveries have real effects. People don't know what is on the tree; they experiment and name what they find.
- Skills live in people's heads until writing is discovered.
- Beliefs, laws, titles, songs and religions are open-ended and made up by the agents.
- The code tracks only people, promises, property, force and loyalty. The map shades areas by who people actually follow; that is a description, not a rule.

## How agents think and remember
- Ordinary code runs routine life: work, food, travel, health and ageing.
- Qwen is called when something matters: a crisis, an opportunity, a relationship, an ambition, or a yearly look back.
- Each answer holds a private thought, what they say, what they do, and what they will remember.
- Qwen chooses what a person attempts. The code decides whether it works.
- Each person keeps vivid memories, opinions of people they know, beliefs, goals and a life story that is rewritten as they age. Small memories fade.
- Memories record who told them. Stories passed to children and strangers can drift.
- Only people in earshot hear speech. News has to travel.
- People only see what is near them. Walls and corners block their view. Each person builds a mental map by walking around, and can learn of places from others or from drawn maps, which may be wrong or out of date. (Built.)
- How far they see: about 70 metres over open ground by day. Walls block sight, woods let them see roughly 10 to 15 metres in, and tall ruins can be spotted from further off. Rain, snow and storms shorten it. Doors and windows can be seen through.
- Nobody stops, sits or lies down on a spot someone else is using. Walkers can still squeeze past each other, so doorways and the bridge never jam.

## How Qwen is used
- Each request holds only what that person knows. Requests go out side by side, never more than Qwen has slots: a day's conversations are worked out together that evening, with the lines inside each one still taking turns.
- A storyteller reads the recording as it grows and writes recaps and running storylines. It never affects the villagers, and only uses slots they leave free.
- No separate thinking for everyday actions, since the thought is part of the answer. Low for private thoughts, high for turning points. To be compared.
- Two small models can share the work, set on the second line of `qwen.txt`: `fixed` makes the server only allow answers in the right form, `plans` sends slow thinking to a second model at `/plan/v1`. Neither is on by default.
- Measured on 29 December 2026 with 40 moments from a village, 8 at once, where 20 busy people need 1.2 decisions a second:

| Setup | Decisions a second | Middle | Slow (90%) | Unusable |
|---|---|---|---|---|
| 4B, written freely | 1.17 | 3.1 s | 3.7 s | 3 of 40 |
| 4B, fixed form | 1.88 | 3.0 s | 3.7 s | 2 of 40 |
| 4B, fixed and short, no thoughts | 3.12 | 2.1 s | 2.9 s | 0 of 40 |
| 4B, fixed form, while a 9B plans beside it | 0.86 | 7.3 s | 9.9 s | 1 of 40 |

- A plan takes the 9B 30 to 39 seconds and the 4B 10 to 11. Both share one graphics card, so planning on the 9B more than halves the speed of everybody else. One model with the fixed form is the better setup for now.
- Answers are checked. A bad answer is retried, then the person falls back to routine behaviour, and this is logged.
- Answers with a missing comma or quotation mark, or split into several objects, are read anyway (`parse`). Nothing is guessed: if a field comes twice, they are asked again. In a real recording 1% of the answers had such mistakes, and 9 of the 10 can now be read.
- http://localhost:8420/viewer/speed.html shows how long both models take and how many answers a second each way of asking gives (`viewer/speed.json`, numbers only).
- **Both models at once are slow.** With all 8 slots of the 4B and both slots of the 9B busy, 0.67 + 0.27 usable answers a second came out, against 1.86 from the 4B alone (30 December, 45 seconds, 42 answers). One answer from the 9B then costs about as much as four or five decisions. Recordings do this whenever somebody looks back.
- Of the ways to ask, short answers give 2.20 a second, written freely 1.86, the fixed form 1.69, thinking first 0.50. All 59 answers in the fixed form were usable, and 65 of 67 written freely.
- If Qwen is unreachable, the simulation pauses, keeps checking, and carries on from the same moment.

## Watching without being there
- "Or just watch" on the entry form, or `/play?watch=1`. Nothing is created in the world and nothing is told to it, so nobody can see, hear or react to whoever watches. Only the camera moves.
- WASD, arrows or dragging to fly, Shift for faster, scroll to zoom, click somebody to follow them, Esc to let go. Thoughts are shown, and can be hidden with "Secrets".
- The world runs on for an hour without a touch while the page is on screen, since watching means not touching anything. With a body it is four minutes.

## Real time
What a village of 20 needs: about 1.2 decisions a second in a busy hour at normal speed, counted in a played world. More people need more in proportion, so 100 people need about 6.

Built, for villages of today's size:
- The clock never waits. Whoever is making up their mind stands there, and their answer counts from the moment it arrives. Tried with a pretend model that takes 3 seconds: time ran at 1.00 of normal speed, where it used to run at 0.42.
- People carry on while they think. Only being spoken to by name, hit, or seeing a fight stops them first. Words to everyone are thought about on the way, and "on" costs nothing.
- What someone was doing goes on into the next day, so there is no moment when everyone has to decide at once.
- Whoever is close to the player is answered first.
- The page shows how many are thinking and how long that takes. The clock stops only when the model can't be reached, nobody has the page open, or nobody touches it for a few minutes, and the page says which.
- `sim/compare.py` and http://localhost:8420/viewer/models.html put the same 40 real moments to any model and show how many people it could keep up with.

To get to a city, in this order, each measured before the next. **None of these is built, and the user decides on each:**
1. Pick the fastest model that still makes sensible choices, with as many slots as the graphics card can take.
2. Ask ahead: put the next question a few seconds before somebody finishes what they are doing, so they don't stand still in between. Ask again if something happens meanwhile.
3. Longer plans: let one answer hold a few steps ("fetch food, bring it to Edda, then go fishing"), as the player's "Do it" already does. Fewer questions for the same life, and every step is still theirs.
4. A small model for everyday choices and a larger one for turning points and for whoever talks to you.
5. Shared routes and cheaper sight in the engine, which start to matter at a few hundred people.

Every person always keeps their own mind and is never simulated in less detail. If the model can't keep up, people take longer to make up their minds, and the page shows it.

## What people carry
- Food is counted in days, firewood in loads. A grown-up carries about 6, a child about 3, a basket adds 4 and a backpack 9.
- People eat what they carry, wherever they are. With nothing on them they go to the closest shelves and pack enough for a few days.
- They can load up, unload, hand things to each other, and make baskets and backpacks in the workshop. Hunters, traders and travellers start with a backpack, farmers and foragers with a basket.
- What people forage, fish or hunt goes into their pack. The others only get to eat it once it is in the granary or handed over. A deer is too big for a pack, so the rest is dragged to the granary.
- The player has buttons for eating, giving, loading up and unloading, under "What you carry".
- **Work by hand** (`jobs` in `sim/player.py`): under "What you can do here", the player gets a button for each piece of work within reach. Fields, trees, wild food, iron ore, fishing, building sites, ruins, the workshop, and things like wells and benches. The rules are the same as for villagers, and nothing outdoors works in a storm. Walking off stops it.
- Fishing lasts as long as somebody chose, for villagers too. It used to take over six hours whatever they chose. The catch goes into the pack bit by bit, so stopping early keeps it. Exploring and hunting go on for the hours somebody chose too, but a hunt that has begun is finished.
- A heavy load slows people down: from about half a full load on, down to two thirds of their pace with everything they can carry. They are told so.
- **Taking things by force** (`rob`): whoever stands next to somebody can try to take what they name. From somebody who is held, tied or down they get all of it. From somebody on their feet they get one thing at most, and it can fail: strength decides. Armour can't be pulled off anybody who stands. Everyone who sees it remembers, and it counts against the thief's name. They can tell as long as the thief still has it. Taking it back the same way doesn't count as robbing.

## Losing somebody
- Whoever knows that somebody close has died keeps being told who it was to them, when it happened and how they felt about them. Before, the dead vanished from everything a villager was told. A widow only read "Family: none living".
- People at home hear of a death at once, others when they see the body, and everybody else about half a day later.
- After a day a body starts to rot. People who live or stay within 12 steps can fall ill from it until it is buried or only bones are left. Whoever sees such a body is told so.
- What the prompt tells them: only these facts. It doesn't say they should grieve or bury anybody.

## Spirits: good and bad surroundings and deeds
The rules are in `sim/spirits.py`.
- What is around people and what they have done makes them a little stronger or weaker at work and in fights, by 12% at the very most.
- **Wears them down:** a rotting body close to them or their home, somebody dear to them lying unburied, a body in the middle of the village, and having robbed, killed or hit somebody without cause. Goblins, war and defending yourself don't count.
- **Lifts them:** burying somebody, giving something, binding wounds, teaching, keeping a promise, finishing a building. A deed lasts about a day.
- **Not worth chasing:** the same kind of deed counts only once, so handing out bread all day does nothing extra. They hear a feeling and its reason, never a number.
- What the prompt tells them: "You are in low spirits and a little weaker for it, because …". It never says what to do about it.
- With Qwen, a rotting goblin in the square was cleared away in 3 of 3 runs, and afterwards people went back to their work. The smell and the risk of illness are also mentioned, so it isn't known how much of that is due to spirits.
- Later: tidy rooms and good-looking towns. That needs a way to measure them first.

## Tools, iron and swaps
The rules are in `sim/goods.py`.
- **Tools make their own job quicker:** hoe for the fields, hammer for building, pickaxe for ore, axe for wood. A fishing net brings in a bigger catch. Farmers, builders, smiths and foragers start with one.
- **Metal takes iron.** The granary starts with 12 lumps. After that it has to be broken out of ore (`mine`), about an hour a lump without a pickaxe, 8 lumps to a rock. A rock that is used up is gone. Several people can work at the same one.
- **Making things** (`craft`): tools, weapons, or any small thing they can name, such as a flute. What isn't finished can be gone on with later.
- **Swaps** (`trade`, `agree`): somebody names what they give and what they want. Nothing moves until the other agrees, then both sides change hands at once. An offer lasts an hour and a half.
- Tools and things can be stored, given, robbed and taken from the dead. Others can see what somebody carries.
- What the prompt tells them: that these things are possible, what takes iron, and which ore they know of. It doesn't say they should make or trade anything.
- **Words hand nothing over.** "Here is your hoe" used to leave both sides sure that it had changed hands. When somebody names a thing that one of the two carries, both are now told who has it: "The hoe is with Dunstan." This is all they are told, not that somebody should hand it over.
- **`take` fetches only what is there.** Whoever wanted to take a basket from somebody walked to the granary and came back with fish. Now they are told who has it, and that it changes hands by giving, in a trade or by force.
- Not yet: tools wear out, prices, a use for made-up things, and drawing what people hold.

## Food stays in the background
- People eat along the way from their pack, their shelves or the granary, without having to decide it. They only hear about food when the granary is down to a few days, or when they have gone without.
- The village feeds itself through small daily chores that nobody has to decide on. How much comes in depends on how many hands there are, the season and how good the year is. Less comes in once the stores are full.
- A world from before this change gets its stores filled once, so nobody starts out in the middle of a famine.
- Whatever people gather goes 1.6 times as far as with `--rules`, because they spend less of their time on it.
- A real shortage still hurts: with empty stores hunger climbs day by day.
- The granary is shared, so taking food is never called stealing. Others only take note of a big load when food is short.
- The same thing remembered several times over is shown once, so nobody gets stuck on one thought.

## Building
- `sim/structures.py` holds one list of everything villagers can build and use: homes, barn, hall, shrine, watchtower, library, bakery, workshop, sheep pen, bridge, fence, wall, well, campfire, oven, bench, table, market stall, altar, statue, notice board, lantern and loom. A new entry there is offered to villagers, can be placed, built and used, and is tested, without touching anything else.
- Anybody of 13 or older can start one and say where. The closest open ground is used. No more than four may be unfinished at once.
- Whoever builds always brings at least one load of timber and gets to use it, however far the walk.
- Whoever starts something with walls, a floor or a path **designs it themselves** (`sim/design.py`, `KIND:design`). They are asked once, in their own words and with their own memories, for size, shape, materials, doors, windows, furniture, rooms and why. Bridges have width, slant, rails and places to stop on the way; fences and walls have a course; fields have a size and a crop. A room can be joined to a building that stands. Something on no list, such as a maze or a stable, is built under its own name.
- The engine then only makes it stand: every room can be entered, furniture blocks no door, a bridge reaches the far bank, and a fence shuts nobody in. If no usable design comes back, the plain form is used.
- The small model can't draw a floor plan as rows of characters. Both sizes of Qwen failed at that. Describing it in parts takes 1 to 4 seconds and mostly works at the first attempt.
- Timber is brought to the site and stays there. "The roof", "5 of wall" or "the floor of the bridge" means the thing that was begun, not something new.
- Joining somebody who builds means building at the same place, wherever the other is walking just then.
- Nobody gets walled in: builders stand where they still have a way out, and whoever ends up shut in a small gap climbs over the wall. People are told which floors and walls are finished, not only what is missing.
- Not yet: roads, taking something down, storeys.

## Exact targets
- Every action names its target in a field of its own, `target` (`sim/targets.py`). Right before their choices people see the list "TARGETS right now": what each choice can be done to. `what` is only for words, amounts and descriptions.
- What the engine knows can't work is turned down before anybody walks there: a block that is in place or being laid, a bush that was picked today, the place or thing they are standing at, berries in spring, joining somebody who already goes along with them. In a test with nine builders, 29 of 121 finished actions had come to nothing for such reasons. What counts is what was known when they were asked (`Choices`), so that recordings stay repeatable.
- Whoever goes after somebody on the move heads for where their paths meet and looks up every few steps (`paths_meet`, `walk_up` in `sim/drive.py`).
- When somebody has just spoken to them, people are reminded that they can take on a goal and also that they can drop one. Whoever drops one without a reason is asked for it once. If they drop it again, it is gone.
- Things are made at the nearest anvil, workbench or workshop, whoever put it up (`workbench` in `sim/goods.py`). Without one, everything that takes no iron is made by hand on the spot, and iron is turned down with the reason. Before, everybody walked to the first village's workshop, so nothing could be made on a floor or in an empty valley.
- Whoever names many plots goes on to the next one that nobody else is at.
- Everybody who lies on the ground stays in sight. Goblins and animals had the pose of a sleeper there, and sleepers aren't seen, so a beaten goblin vanished from the prompt and "he" became whoever stood next to it.
- Whoever they have on their mind but can't see stands first on the list of where to go, by name. Before, three people who heard Kestrel shout for help ran to Kestrel's cottage, since that was the only "Kestrel" on the list.
- Whoever goes for somebody on their own side while an enemy is close hears the facts and is asked once. If they choose it again, it happens.
- An answer without a target, or with one that doesn't fit, does nothing. They are told why at once ("You can't see Cob from here. To look for them, choose go.") and choose again, up to three times. The debug view shows these as "Turned down".
- Weapons that lie around, unfinished buildings and fields have numbers too ("axe 2", "cottage 10", "field 1"). Starting something new is a target of its own. While that was called "new field", people meant the field they had just started and marked out 21 of them in a few hours, so now it is "start another field".
- With Qwen, first day on a floor: 9 of 120 answers were turned down or unreadable at first and 1 person was left without a decision. In the recording before, with other people and more fighting, it was 107 of 660 and 20.
- The scripts of the test cases and orders to villagers may still name things in words, because nobody can know yet what will be there.
- Every tree, bush, plot, building site and block has a number of its own that never changes (`sim/labels.py`). People are told the numbers with what they see ("oak 900 (14 steps west)", "north wall 36 to 42") and pick by them, in their own order. They get exactly those, nothing else, and choose again when they are done.
- Before, they chose in words and the code guessed which one was meant.
- A side of a building can be walked to: "the north wall" or "block 48" means that part of the building they work on. Before, "north wall" sent them a few steps north of wherever they stood, and castle builders walked back and forth for hours.
- Whoever points at something by number while talking ("cut that one down") shows it to those who listen, so they can act on the same tree.
- A number decides what a job is about: "farm pine 590" cuts the pine down, it doesn't sow a field.
- If a block is in place, a tree is gone or a plot is sown already, they are told so.
- If something has to come first, they are told exactly what ("still missing: door 5"), not just that it does not work.
- A room goes on the side they chose. If it does not fit there it gets smaller, and they are told. Before, it was quietly moved to another side.
- With Qwen, three tries each: 179 of 206 choices to build, cut wood or farm named a number, and the rest mostly started something new. The right tree was cut in 3 of 3, compared to 1 of 3 with words. In 1 of 27 remarks somebody said such a number aloud.
- The instructions hold no examples of things to build any more. Villagers kept building exactly those.
- Afterwards people are told what really happened: "You cut down a pine", "You weeded 5 plots of wheat", "The kitchen is 42% done, still missing: …, about 9 hours of work for one person."

## Being heard
- Words to somebody by name stop them, unless they are speaking at that very moment. Somebody who is on the way to talk to another person can be stopped too.
- If something happens while they think, the answer is thrown away and they are asked again **about both things**. Until 29 December the first of the two was only listed as something from earlier that day, and in a test that keeps interrupting somebody, 3 messages in 10 were lost that way.
- An answer that makes no sense is asked for again, twice at most.
- Villagers stop reacting at once after nine remarks in half a minute, so that nobody chats for ever. This never applies to the player.

## Goals
- Everybody keeps up to four goals of their own (`sim/goals.py`). With any decision they say "keep", "done" or "drop" with a reason for each goal, and can add a new one. The list is in every request, so a chat or an interruption doesn't wipe out what they meant to do.
- Somebody who was just asked for something is reminded to write it down if they mean to do it. Goals older than eight hours come with the question whether they still want them.
- A goal is only dropped with a reason. Without one they are asked for it, once. What can't be read is asked about too, instead of being ignored. Rewording a leader's mission keeps its original text.
- Why each goal has a word of its own: the field used to be null unless something changed, and the small model left it null while thinking "I can drop my goal", or wrote it in a way that the engine threw away without a word. Measured on eight real moments: goals that were over got crossed off in 14 of 50 answers before and in 16 of 25 now. Goals that were still open were given up in 2 of 30 before and in none of 15 now.
- When people talk about an unfinished building close by, whoever listens also reads what they can see of it. Measured on the same 10 moments, 4 times each: 3 of 39 answers believed in a wall or roof that wasn't there, against 10 of 40 before. Wording the list of missing blocks differently made no difference (9 of 39).
- Whoever asks somebody else for a thing they carry themselves is told that they have it. In one test two people came to blows over a basket that its owner was carrying all along.
- **Speaking while acting:** with any choice people can add "words", which they say as they begin. They go to whoever waits for an answer from them, else to the one they are doing it to, else to the one who spoke to them last, else to everyone close by. Only somebody who was waiting for an answer stops for them, unless it is a shout. What the prompt tells them: that they can speak and act at once. It doesn't say they should.
- **What a recording is waiting for:** the recorder writes `waits.json` once a second (`follow` in `sim/model.py`): how far it is, every open request, and which one its clock stands still for. When playback catches up, the page shows this in a panel, with who is thinking, for how long, and whether they are in line for a slot, paused or cut off from the desktop.
- **A stuck Qwen:** on 30 December the desktop still answered and all 8 slots looked busy, but no slot wrote a word for minutes. `Pulse` in `sim/jobs.py` notices this after 30 seconds, and the panel and the start page say so.
- **What people remember of the day:** of what others say to each other, only the last 4 remarks and those that name them stay. Otherwise chatter pushed out what they did themselves (in the settlers' case 9 of 19 lines were other people's talk, and 3 their own deeds). Three other wordings for "words" were measured. One stopped people from answering at all, and the other two made no clear difference, so the wording stayed.
- **Nothing fails without a reason:** whoever walks to somebody's house is told whether they see them there. Whoever finds nothing to build is told that it is finished, who is putting up the last block, or that the timber has run out. Before, a messenger stood at an empty house without knowing it was empty, and gave up.
- **What limits the speed of a recording** (measured on 30 December 2026): not the free slots. In an estimate with made-up answers, letting people run further ahead of whoever is thinking gained nothing, because most of the time one person has several decisions to make in a row. Asking ahead was therefore dropped. Of one decision, reading the request takes about a second at most and writing the answer 3 to 10. Altogether the quick model writes about 196 words a second when the larger model rests and 79 while it works, which was most of the time. By estimate, taking turns wouldn't help a recording, since everybody would stand still for as long as they are slowed down now. What should help: letting nothing else run beside it, answers in a fixed form (waiting for a decision), and not sending people anywhere for nothing.
- **Fields count as one place:** whoever stands among the plots is at the field, so it is no longer offered as somewhere to go. On its first day, mostly with the engine from before 12:27, Recording 1 had 227 walks to a field after which the same person had to decide again at once.
- Everything that uses Qwen shares the same slots on one graphics card. The start page lists who is using them, and can pause a job or put one first (`sim/jobs.py`). Whoever is first gets each slot that comes free, as long as they have a request waiting. A paused job finishes the requests it has begun, and the pause doesn't count as thinking time or towards a test's time limit. The world somebody can walk into can't be paused, since its clock would run on.
- A test with Qwen used to end soon after its main person gave up. Now it goes on while somebody else still has a goal for them. In the smith test the finished hoe was on its way when the test stopped.
- Open: two thirds of all "join" choices (321 of 474) pick somebody who isn't working, so two people stand about. Tried without success: writing what everybody is doing next to their name in the list (8 of 34 answers still joined somebody idle, against 12 of 39).
- Taking something from a person means holding out a hand for it. The owner sees that and gives it or doesn't. Before, only the granary and home could be chosen, so somebody who was told "here it is" walked off to the granary.
- Everybody can read that a roof only goes on once all the walls stand, and whoever tries it earlier is told before they walk there. In one test, two settlers spent an afternoon ordering a third onto the roof of a house without walls.
- When somebody works on a building without naming a part, the part in their own goal counts ("the north wall").
- **Calling something done too early.** The engine compares it with what the villager could see for themselves, and says so once: "You thought this was done: make a hoe for Edda. You still have the hoe with you." It stays on their list, and whoever calls it done again has it their way. This holds for everybody, not only in test cases, and only for what can be told for certain: having a thing, handing it over, killing somebody close by, and a whole building. For everything else their word counts (`still_open` in `sim/goals.py`).
- In the answer the goal comes before the action. When it came at the end, the small model almost never set one.
- Nothing is marked out unless a villager decided it (`drop_plots`, and no automatic houses in `kin.py`). The old cottage and barn plots pulled people away from what they were asked to do.
- In test cases and recordings, people may be worked out up to half an hour ahead of somebody who is still thinking. If one of the two is in a fight, only as far ahead as the time it would take them to reach each other, and at least 0.045 hours, which is less than the time between two blows (`leeway`, `may_go`). Nobody overtakes somebody next to them who has to wait.
- Whoever has no goal is told that they can set one, not that they must. The order to "decide on one now" made people invent building jobs in the middle of something else.
- **A finished plan is forgotten.** "Your next step was going to be ..." used to stay in the prompt after it was done, so people went back and asked the same question again. The answer form now says "or null if there is none", and null clears it.
- **Repeating yourself is pointed out.** Whoever says much the same thing again reads "You have said much the same 2 times before." It is a count, not a request to stop.
- How close a building is counts from its nearest edge. Whoever stands in front of a building site is told how much is done, what is missing and whether the materials are ready.
- People are only told about unfinished buildings that are close by or their own, and about the fields only when they stand next to them. Before, every request named the cottage and the bare plots, and everybody dropped what they were doing for them.

## Overpowering somebody
The rules are in `sim/force.py`, and are the same for the player and for villagers.
- **Held:** a hold lasts only while somebody keeps hold, and the one held can struggle. Against somebody healthy it takes several people.
- **Tied up:** only somebody who is beaten down, badly hurt and held, hurt and held by two, or held by three. No rope is needed yet. Whoever is tied up can be taken along. Whoever starts tying too early keeps hold and waits for others to help.
- **Locked up:** a jail has to be built first (it is in `structures.py`). Anybody can open its door from outside, so letting somebody out is a decision too.
- **Killing:** fists alone only knock somebody down. Killing somebody who is helpless is a decision of its own, and everybody who sees it remembers.
- **Never stuck:** whoever is held can always struggle, talk or leave the character. Ropes and the jail door give way after a number of tries.
- Joining somebody who is holding a person means helping to hold. Joining somebody who is beating a person does nothing by itself: they are told what it would mean, and choose. Enemies in a war and goblins are the exception. The description of joining says that it never holds anybody back.
- Whoever is shaken off when they tried alone is told that two people at about the same time are much harder to shake off.
- Whoever is tied up is described as not in the jail yet, and an empty jail as empty, so that a false rumour doesn't settle it.
- People are told the facts that decide it: that a hold does not last, how many more hands it takes, and that there is a jail. They are not told to use it.

## Goblins
The rules are in `sim/goblins.py`.
- **The camp:** from day 2 on there is a small camp in a forest clearing, 50 to 75 steps from the fire. At most five live there. Lost ones are replaced slowly, and an empty camp stays empty for ten days.
- **Raids:** every 30 to 60 village hours one to three goblins, at most one for every three grown villagers, sneak to the granary. Each carries off up to three days of food for one person. They stay away when the village has less than six days left.
- **No head start:** goblins follow rules instead of asking Qwen, so they have to pause before every blow, and after every blow or grip they take. The pause is as long as the villagers have needed lately to decide. One goblin can never hit twice before the other person could choose something.
- **Same bodies, same rules:** they are smaller and weaker than a grown person, and everything in `force.py` works on them. They leave children alone and never kill. When hurt, outnumbered or loaded they run, and whoever stops one gets the food back.
- **What villagers are told:** who they see coming, how far away and where, who else can't see it but would hear a shout, and one line on what goblins are, only while one is in sight. They are not told what to do.
- They are left out of everything that counts villagers.

## Eyes and ears
The rules are in `sim/eyes.py`. They only add facts that anybody standing there could tell.
- **Where somebody was last:** everybody remembers where they last saw or heard the others. When they look for a person, they go where they were told first, then to that spot, then to the person's home and the fire, and they stop as soon as they see them.
- **Pointing:** whoever speaks of a goblin they can see points at it, and the others learn the direction.
- **Watching** somebody, a goblin or a place lasts as long as they chose. It ends early if a goblin comes close or gets out of sight. Without a target it is a walk round the village.
- **Blocks:** when people talk about a numbered block and stand beside the building, they are told whether it is in place. Before, a village argued for days about a block that was there.
- Whoever loses sight of a goblin notices when it comes back into view.
- **No repetition:** what happened several times in the same words is told once, with how often. How far a building was hours ago is left out, since the current state is told anyway. Twenty copies of "that block is in place" once hid everything else.
- **Going along with somebody** lasts as long as they chose. Two people who follow each other are told so at once, and "You see" says who is going along with whom.

## Weapons, wounds and castles
A rough first version. The rules are in `sim/arms.py`, the castle layout in `sim/castle.py`.
- **Weapons:** sword, axe, spear, club, bow, shield and armour. Each has its own damage. They can be made in the workshop, given, taken and picked up from the ground. In a new village only the hunter has a bow and the fighter a spear and shield.
- **Wounds:** blades and arrows make people bleed for hours unless somebody binds the wound (`tend`). People can bleed to death.
- **Interrupted in a fight:** whoever chooses the same thing again (binding, struggling, tying, freeing, locking up) goes on with it instead of starting over (`AGAIN` in `sim/drive.py`).
- **Bows** reach 23 steps and need a clear view. Whoever stands behind an arrow slit or wall is hard to hit.
- **Arrows are counted.** A full quiver holds 24. Every shot uses one, and about two in three misses lie on the ground, where anybody can pick them up. The workshop makes 20 an hour, and a new bow comes with 10. Archers are told how many they have left.
- **Gates** can be barred, opened and hacked down. More people with axes are faster.
- **Who does what in a fight** (`sim/fight.py`): Qwen decides whether somebody fights, whom, and how: careful, steady or all out. The engine does what takes less than a second: stepping aside from a blow they see coming, and waiting for an opening. Before, somebody was asked for every single dodge, and a boar had to stand still for 11 seconds to give them time.
- Holding somebody is called `grab`. It used to be `stop`, and people who wanted to stop a wolf took hold of their friends.
- What the prompt tells them about it: what each of the three ways of fighting means. It doesn't say which one to pick or that they should fight.
- **Fighting goes on:** in a live world, hitting or shooting an enemy continues until somebody is down, gone or hurt, while they think about the next move. In a recording every blow is a decision of its own. `guard` means standing ready at a gate, a slit or any spot, and striking or shooting whoever comes close. Blows at anybody who isn't an enemy stay one decision each.
- **A shorter card in danger:** whoever has enemies close by is told who is on their side, who isn't, what they carry and what can be reached, and nothing about fields, trees or furniture. All everyday choices are still there, but listed last. Nobody is told what to do.
- **A castle** is drawn up by one person: size, material, towers, gate and keep. Others lay the blocks.
- **Being attacked** is told plainly: who struck, how often, how badly hurt they are, and that like anybody they want to stay alive. What they do about it is up to them.
- **People get better by fighting.** Every blow or shot against somebody who can fight back teaches a little, more against a better fighter, and less the better they already are. Practice makes blows land more often and hit up to 30% harder. Goblins never learn. A fighter can also give lessons (`teach`).
- What the prompt tells them about it: "You are good at fighting." or "You have some practice in fighting." There are no numbers and no advice to go and practise.
- **What the viewer shows:** the simulation writes a `body` line whenever somebody's health, wounds or bonds change. `viewer/moves.js` turns that into poses, bruises, blood, bandages, ropes and health bars.
- Missing: couples on two sides of a war are a strange mix.

## The dead
The rules are in `sim/remains.py`, and are the same for the player and for villagers.
- **A body stays** where somebody died. What they held falls to the ground; armour, pack and food stay on them until somebody takes them. It smells after a day, and after ten days only bones are left. Nothing takes it away except people.
- **Search:** look through it first, or take what you name. Whoever sees it knows who took what from whom.
- **Carry:** pick it up and lay it down at any place. Whoever carries walks slowly, and lays it down where they are when they are called away.
- **Bury:** a grave takes one person two hours, and less with helpers. New graves go beside the old ones unless a place is named. The dead lie in them for good, with a marker.
- Whoever is close is told who lies there, for how long, what can be seen on them, and that these three things can be done. Nobody is told to do them.
- With enemies around, only searching is offered, for a weapon.
- The recording keeps a `remains` line with where every body is, so the viewer draws it lying, on a shoulder, or as a grave.
- Missing: a body doesn't change anybody's mood by itself, and nobody falls ill from one.

## The ruins
The rules are in `sim/ruins.py`. Villagers used to wonder about the humming for ever, because there was nothing to find and "the ruins" led only to the river bank.
- Each of the 14 ruins now holds something to find out with `search`, once. The glowing relic is what hums, and it leads on to the discovery of cold light.
- What somebody found stays on their card in a few words, and passes to others when they are told about the place.
- A wish or secret about the ruins counts as settled once they know the answer. Isolde's card no longer says that she fears going mad.

## What people see of the land
- `sim/lay.py` describes the land from where each person stands: the ground in eight directions, buildings, things worth noticing and animals with direction and distance, and the way to places out of sight that they know. It only uses what they can really see or have seen before.
- They can walk to any of it: "the forest to the north", "30 steps east", "the berry bush", "Cob's cottage". There is no fixed list of places, so this carries over to a bigger map.

## Lasting memory
- The last 14 things that happened to somebody are told word for word. Older ones wait until there are 12, and are then boiled down by Qwen into two short lists: what has happened to them, and what they have learned (`sim/digest.py`). Each list has at most five lines, and every new round rewrites them, so they stay short however long somebody lives.
- **Three speeds of thinking.** Every action is decided by the small, fast model. Every dozen things that have happened, and preferably not in the middle of a fight, people look back: memories are condensed, and goals are kept, changed or dropped. Every six days or so they take stock of who they have become, whom they trust and what they want. In recordings the last two go to the larger model (9B). In live worlds looking back stays on the small one and leaves goals alone, because both models share one graphics card and the larger one slows everybody down.
- What the prompt tells them when looking back: to leave out goals that are settled, can't be done any more or no longer matter, and to add one only if it follows from what happened. Goals that are a mission always stay.
- Looking back runs beside everything else, so nobody stops for it. Until it is done, the older things are still told word for word.
- A long fight doesn't put looking back off for ever: it starts anyway after two dozen things, so that the oldest aren't lost.
- **Taking stock of their life** (every few days in a recording, `KIND:year`) only retells their life and says what they want most. It used to ask for a plan for the coming days as well, although they choose every action themselves by then, and it described a village with sheep, a workshop and a bridge even where there was none. Now they are told what really stands around the fire, what is being built, and which animals and fields there are (`standing_here` in `sim/mind.py`).
- Measured, one request at a time (middle value): a decision takes the 4B 1.2 s and the 9B 1.9 s, condensing memories 1.4 s and 2.0 s, planning with thinking 6.3 s and 10.6 s. With all 8 slots busy the 4B makes 2.25 decisions a second.
- While somebody decides in a fight, only those close enough to matter wait for them. Before, everybody within 40 steps did. With canned answers on a pretend clock, four recordings got between 15 and 50% more decisions a second, and Qwen's slots are now busy a third of the time instead of a quarter. Not measured in a real recording yet. A fight still takes much longer to record than to watch.
- Every blow is followed by a breather, also when the person is interrupted or the other one is lying on the ground. Before, somebody could get in four blows in under two seconds.
- Separate from this, people still keep single memories with a weight, and are told those that fit the moment.

## Reputations
- Nobody has a score. Everybody keeps their own short list of what others did (`sim/repute.py`): deeds they saw (hitting, tying up, freeing, killing, giving, teaching), what somebody told them they would do, and what they heard from others, word for word and with who said it.
- It travels only by word of mouth, so it can be one-sided, wrong, or never reach somebody. Starting a fight and hitting back are kept apart.
- When somebody is in front of them or is being spoken of, they are told the three things about that person that matter most. Nothing tells them what to think of it, or to pass it on.
- In the viewer, a person's **Mind** shows what they know about others, and **Life** shows what people know about them.

## Looking inside a villager
- In the test cases, **Debug** (on by default) puts this beside the scene: click anybody.
- Click somebody, then **What Qwen sees**: their latest decision, the goals, memories and feelings they had stored, which of those Qwen was told, and the whole request and reply. **Earlier** and **Later** step through their decisions. Test cases link to it.
- **Debug** lists everybody's decisions and draws where they are heading.

## Test cases
- `sim/scenes.py` holds short scenes: a few villagers in a place, what happens, and what should follow. `python3 sim/scenes.py` runs them all in a few seconds and fails if one does. `--only rally,fight` picks some.
- With `--real`, Qwen decides for everybody except whoever sets the scene going. Those results vary from run to run, so they show how villagers tend to behave and are not a pass mark for the code.
- The page keeps a line of tests (`sim/testline.py`): two with Qwen and three scripted ones at a time. Each shows whether it is being played or waiting and in which place. Running one that is being played starts it over. Tests with Qwen and recordings go on while somebody is in the village: development comes before playing. The live world uses at most six of the eight slots, and everything else starts with the other two and takes whatever is free. Only measurements (`sim/compare.py`) still need quiet.
- When a case that Qwen played fails, the larger model picks the moment it went wrong, and the page shows what that person was thinking and what came of it (`sim/why.py`). In a trial on seven failures the moment was mostly right and the cause mostly wrong, so it isn't asked for a cause.
- A case may give villagers facts and a shared past, such as a debt or an earlier beating. It never tells them what to do. If a test only passes when they are told, it proves nothing.
- People in a case keep their character, family and trade, but not the debts, secrets and memories of their village, unless the case gives them a past. Before, their old stories got in the way of the moment, and one check on hunger passed only because of somebody's backstory.
- Some things are only shown, not required, when Qwen decides: hitting back with fists when holding somebody would do as well, or marking a goal as done.
- The page shows how many of a case's last five runs passed, because one run says little.
- http://localhost:8420/viewer/tests.html plays the same scenes. Opening one starts it. Qwen decides unless scripted is picked, and the scene is shown while it is being decided. The latest run of each case is kept in `recordings/`. Qwen's scenes wait while somebody is in the village, because both need the same model.

### Missions
- A case can give its leader a mission (`mission=(who, what)`). It is the first goal on that person's list. With Qwen the case runs until they mark it done or give up, and only then is it checked. The page shows both what they said and what really stands.
- What the leader believes and what is true are kept apart: whoever calls it done too early is told what is missing, and the job stays on their list.
- **Tests may not carry the solution.** A test holds facts, history and one mission. If a case fails, the fix goes into the engine, where it works for everybody.
- `limit` caps it in village hours, and 45 minutes of real time cap it in any case. Scripted runs keep their fixed length.
- Used by the castle, the new village, the hall, the kitchen, the bridge, the garden, the humming and the smith.

## Style B: the look of the village
Approved from `samples/style-b.html`, and used by the viewer since 29 December. `viewer/pixel.js` draws everything in code, and no sheets are used any more.
- The world is painted small, at 16 pixels to a tile, then blown up by a whole number. Zoom therefore goes in steps, and every pixel on screen has the same size.
- Children take their skin and hair from their parents. A bag or a load of wood shows when somebody really carries one.
- Trees are drawn smaller than life, so they hide less.
- In debug mode, dotted lines on the ground show where everybody is heading and what they mean to do there.
- Chunky pixels: 16 to a tile, and never two pixel sizes in one picture. Today's sheets have about four times as many.
- People are about two and a half heads tall, with big heads, simple eyes and a dark outline round the whole figure.
- Few, strong colours. Every surface has a base, a light and a dark tone, lit from the top left.
- Calm ground: one flat colour, soft patches, and a tuft or flower here and there. No texture.
- Magic and fire are the brightest things on screen.
- People are drawn in layers: body, clothes, hair, armour, bag, things in their hands. What somebody carries or wears can then be shown, and every race and trade comes from the same parts.
- The reference is a commercial collection (craftpix.net). Its files may not be passed on, so none can go in this public repository, and its licence forbids using them to develop or train AI, so never upload them to Gemini or any other model. We only follow the general look and draw everything ourselves.
- Still to draw: fighting and being hurt, monsters, the ox cart, and buildings that aren't put together from walls and roofs, such as a watermill.

## Recording and playback
- Everything that happens is saved as it happens, with regular full saves for stopping and resuming.
- The viewer runs in a browser on the Mac, reads only the recording, and never needs Qwen.
- Pause, speed control, timeline, jump to key moments, and follow a person. It can slow down for conversations.
- It can play what has been recorded so far while the simulation is still running. The page picks up what is new every few seconds, down to the current hour.
- **Record a world** on the start page (http://localhost:8420) starts one: Alderford or the first floor, from one to eight days. It can be stopped, and carried on from its last finished day. Only one runs at a time.
- 1× is real speed, 20 seconds to the hour, as in a live world. It used to be three times as fast. Fights are red on the timeline, and **Next fight** jumps to the next one.
- A written chronicle and a page for every person, with thoughts, conversations and family.

## Art
- Everything is drawn in code, see Style B. Anything without a drawing gets a simple stand-in, so art never holds up the build. The sheets made with Gemini and SPRITE_PROMPT.md belong to the earlier look and are no longer used.

- Direction to revisit: the current pictures are too detailed for a world made of blocks, like an HD texture pack in Minecraft. Move to something simpler and more stylized. Settle this before drawing elves, dwarves, orcs and layered equipment.

## Run times
Measured on Qwen with real villager prompts: about 5.5 seconds a request (5 to say a line, 4 to reflect after a talk, 6 for a daily decision, 11 for the look back at their life).

**Detailed days, as recorded now** (about 22 requests a day for the whole village, set by `--talks` and `--choices`): about 2 minutes a day, so roughly 50 minutes a season and 3 to 3.5 hours a year. Too slow for a long history: 100 years would take about two weeks non-stop.

**Long runs** stay at full detail too. Going faster means getting more out of Qwen, by filling its slots, or giving it more to run on.

## Stages
0. Measure Qwen's real speed and the quality of its answers. (Done.)
1. One village: about 20 people, no Qwen, block-built houses, recorded and playable on the map. (Built. Stop and resume came along early.)
2. Minds: thoughts, separate-mind conversations, memories, limited sight and personal maps, and waiting out Qwen being offline. (Built.)
3. Generations: families, ageing, the four races, languages, teaching, first discoveries, and the storyteller. (Built.) The other races arrive in Alderford as families in the first season; settlements of their own come in stage 4.
   - Next, before elevation: a first jump-in mode and possession mode, in a separate live world at normal speed, so the user can play while the rest is built.
   - Jump-in and recordings are one thing: jumping in copies a recording and starts a new timeline from there, and after hopping out the season can carry on from it. The original is never changed. Still to come: picking any moment (recordings now keep a save for every piece), and switching between timelines in the viewer.
   - **Qwen in the driver's seat (built, `sim/drive.py`).** Villagers over four choose every action, all day. Each gets only their own view, picks one action with who, what, how loud and how long, and the engine does the footsteps and tells them what came of it.
     - Speech is an action like any other. Whoever is spoken to, hit, or sees a fight breaks off and decides what to do. Group talk, rallying and fights all come from that. No rule picks an action for them.
     - The ill, children under five and people on the day they arrive still follow the simple rules.
     - In seasons, others may go on for half an hour of village time while somebody thinks. In live worlds nothing waits: see Real time.
     - Measured: about 270 decisions a day for 20 people, 2 to 3 at once on average, 10 to 40 s each when a crowd reacts together. A person's card is read afresh each time; only the shared rules are reused.
     - **The user's baseline tests:** rally a group (works with Qwen); ask people to fetch others and bring them back (people go, the full round trip still has to be checked); pick a fight with someone who fights back, and onlookers who react (built, not yet tried with Qwen).
     - **Telling your character what to do (built, `KIND:order` in `sim/player.py`).** The player writes what they want done. Qwen answers with up to six of the same actions villagers use, from what the character knows. If a step fails, it plans again with what went wrong, at most three times. Any movement by the player stops it. This is the first piece of "How playing would work" below. Typing an order is the default; `/say` or Shift Enter speaks exact words. With speaking switched off the character has no step for it, and the page says what is left to say. Not yet: reordering steps, or time running fast meanwhile.
     - **Errands.** Whoever breaks something off, or reaches the person they set out to find, is shown what they thought when they set out (`reason`, `meant`).
     - **Crowded homes.** `cramped` in `sim/kin.py` states how many live under one roof while no house is empty. It gives no advice.
     - Next: compare thinking levels (off, low, medium) on the same moments, for quality and waiting time.
   - **One ongoing world is the front door.** You step in and out of it. Recordings are for looking back and branching off.
   - After jump-in works: a bigger map with two isolated settlements, if it doesn't slow the simulation much. Measure first.
   - Before stage 4: elevation. The world becomes stacked 1-metre layers, as in Dwarf Fortress, with ramps and stairs between them, giving mountains, valleys, cliffs and dug-out mines. Easier to read than theirs: shaded slopes, cliff faces and see-through upper layers instead of flat slices. Hills block sight and slow walking. It touches the map, pathfinding, eyesight and drawing, so it comes before the world grows.
4. Many settlements: trade, promises, loyalty, war, and whatever they organise.
5. Magic, ruins, the chronicle and key moments.
6. A long run, then branching.

## Added while building
- Block world, in the spirit of Dwarf Fortress: a grid of 1-metre tiles. Walls, floors, doors, roofs and furniture are placed piece by piece from real materials.
- Interiors are part of the simulation. People walk in through doors, lie in beds when they are ill, cook at hearths, eat at tables and fetch food from real stores. Roofs lift away so you can see inside.
- True scale: an adult is the measuring stick for every building, tree, animal and piece of furniture.
- Pixel art Style A approved. Single pictures only for things like wells, tents and ruins; houses are assembled from wall, floor, door and roof pieces.

## To do
Everything built, in progress, planned or known to be weak is in the tracker: `viewer/tracker.json`, shown at http://localhost:8420/viewer/tracker.html

Design goal for every stage:
- Hundreds of people or more. Keep this in mind in every stage:
  - Path-finding and line of sight take most of the engine's time (about 30 seconds per village year with 35 people). They need shared routes and cheaper sight for people doing routine work.
  - Talks and big decisions are capped per day for the whole village. With more people the caps must grow, and Qwen's speed then sets how fast a year goes.
  - Anything that compares every pair of people (meetings, courtship) has to look only at people nearby.

## Long-term goal
- Join the world as a character: talk to the other agents, work with them, and do anything they can do. To keep this possible, everyone acts through the same set of actions and speech, so a person can take the place of Qwen for one character. The world keeps running while others think of a reply.
- How playing would work: you walk around and chat freely yourself. For anything complicated you say what you want ("build a shed by the river, then trade for iron") and Qwen turns it into a queue of the same actions the agents use, which you can see, reorder or cancel. That avoids needing a button for every possible action.
- Pace while you're in the world: normal speed whenever you are talking or something is happening near you. When your character is working through the orders you queued, time runs fast, and drops back to normal by itself if someone comes to speak to you, danger turns up, or an order goes wrong. People far from you think less often during the fast parts, so Qwen can keep up.
- Step into anyone: take over a specific person's body, read their thoughts and memories, steer them or control them fully, then hand them back to Qwen. Open question: do they remember it as their own choice, or feel that something strange came over them?
- Composable people and equipment: a plain body for each race, with clothes, armour and tools drawn on top as layers, matching what each person actually owns and wears. Hold off on the elf, dwarf and orc people sheets until then, since they would be redone as layers.

## The world of floors and bosses: draft of the first floor
Inspired by Sword Art Online. Being built. Finished so far: steps 1 to 3 below, and watching a world without being in it.

**The idea.** A second kind of world on the same engine, beside Alderford. Everybody arrives on the same day at the southern edge with little in their hands. In the far north stands a gate, and behind it waits the boss. When it dies, the way to the next floor opens. The map between the two only becomes safe and useful because people make it so.

**The first floor, from south to north**
- **The landing:** open meadow, a stream, trees and berries. 12 people, all thought for by Qwen, with food for ten days and a few tools and weapons. No houses.
- **The near wilds:** more timber, better soil, boars and wolves. One person can handle one of them.
- **The far wilds:** iron and old ruins, a goblin camp that raids. Somebody who goes there alone probably won't come back.
- **The gate and the hall:** the boss. No single person can beat it. A prepared group can.

**Why they build outward.** It is too far to walk from the landing to the gate, fight and walk back hurt. An outpost with a fire, beds and food halfway makes the difference. Monsters stay away from lit fires and from places where people live, so every outpost pushes the wilds back. That is a rule of the world, and people find it out by living in it. The prompt doesn't tell them to build.

**Three kinds of enemies**
- **Simple:** boars and wolves follow short rules, as the goblins do now. They cost no thinking time.
- **With set moves:** the boss follows rules too, but each of its moves is announced by something everybody can see, and has an answer. It draws back its arm: get away. It lowers its head to charge: step aside, and it runs into the pillar. It roars: goblins come. Below half its health it changes its habits. Whoever has seen a move knows it from then on and can tell others, so a group that lost once can win the next time.
- **Thinking:** a goblin chief that Qwen thinks for, who picks from the same kind of moves. Later, once the first two are fun.

**What fighting still lacks**
1. Blows are luck. Nobody can see one coming and step out of the way, and that is what a boss fight lives on. Comes first.
2. Nobody gets better at fighting by fighting.
3. All monsters share one body, that of a small goblin. They need a size, speed, health, hide and moves of their own, kept in one list, as with buildings.
4. Nobody can keep others together in a fight: hold the line, fall back, now all at once. Today it only works by shouting.
5. Pictures and movements for the monsters and the boss.

**Speed.** Qwen needs one to two seconds for a decision, so moves have to be announced long enough ahead. The boss waits as long as the thinkers need, as the goblins do now. The player gets the same time, which may feel slow. It has to be tried.

**The order of building**, with something to look at after each step:
1. Done. A test case: one boar, two people, moves that can be seen coming and dodged (`sim/beasts.py`). With Qwen it gets dodged in about half of the fights.
2. Done with scripted people, not with Qwen yet. A test case: the boss in its hall against six armed people. Two always lose, four win only if they step out of the way, six win with few losses. `sim/floors.py` builds the hall, the rule check "boss" holds the balance.
3. Done with canned minds, not with Qwen yet. The first floor as a world of its own, opened from the start page next to Alderford (`live.py --floor 27`, or `run.py --floor` without the clock). The rule check "floor" holds the rules below.
   - Monsters keep 13 steps away from a fire and 8 from a finished building. Nobody is told. Whoever stands there sees the animal stop at the edge of the firelight.
   - The wilds fill up again by one animal of a kind a day, but only far from fires and out of sight. Where people settle, the wilds draw back.
   - Two newcomers every four days, or every day while fewer than six are left, up to 24 people.
   - When the boss dies, a gate opens in the north wall of its hall and everybody hears a horn. There is no second floor behind it yet.
   - The engine's sentences about the village and the granary are put into other words on a floor (`local_words`). What somebody said is never changed. Labels on the screen can still say "granary".
4. Let it run for a few days and see whether they push north by themselves.

**Decided** (as suggested to the user, who wanted it built)
- Death is final, as in the rest of the game. New people arrive at the landing now and then so that the floor can't die out.
- People know there is a gate in the north and that nobody has come back from it, and nothing more.
- No levels or numbers on the screen. People get better by doing, and by what they carry.

