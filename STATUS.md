# Status

Made from `viewer/tracker.json` by `python3 status.py`, so change the tracker and not this file. "You" means whoever is playing.

## Being worked on (13)

Built or half built, and not proven yet.

- **Qwen in the driver's seat: villagers choose every action themselves** (Minds, #56): Works in live worlds and new seasons: villagers over four choose every action from what they see, hear and remember. The very young, the ill and people on arrival day still follow simple rules. Not yet run for a whole season with Qwen.
- **Fork the timeline: jump into a recording at any moment, hop out, and carry on from there** (Player, #49): Works: jump in from a recording's latest save, leave, and let the season carry on from there. Missing: picking any moment in seasons started before today, and switching timelines in the viewer.
- **Villagers forget what they were just asked** (Minds, #95): Better, not solved. Whoever is stopped on an errand is told why they had set out, and that they haven't passed it on yet. In the last try somebody was found and brought back to the square, but that is one try: before, it worked in 1 of 3.
- **Overpowering, tying up, locking up or killing somebody** (Player, #101): Somebody hurt or outnumbered can be held, tied up, led away and locked in a jail, or killed as a decision of its own. The same rules hold for you, with buttons above the chat, and nobody is stuck for ever. In the last three tries, Qwen's villagers locked up the attacker twice.
- **Villagers see the real land around them** (Minds, #102): They are told what lies in each direction, which buildings, plants and animals they can see and how far away, and which places they know. They can walk to any of it. Try it in your world.
- **Lasting memory: what happened and what they learned** (Minds, #103): When a dozen older things have piled up, Qwen boils them down to a few lines that stay with that person. Click somebody and open Mind to read them. In the test case, all three tries refused bread to somebody who had stolen it two days before.
- **Reputations: what people say about each other** (Minds, #104): Everybody remembers what others did in front of them and what they were told about it, with who said it. In 3 of 4 tries with Qwen, somebody was turned away over something the other had only heard about. People rarely bring it up by themselves: 1 of 4 did when asked for news.
- **A goblin camp that raids the village** (Combat, #132): A small camp in the forest. Every day or two a few goblins sneak out to steal from the granary. They follow simple rules, need as long as the villagers to make up their minds, and are weaker than a grown person. Villagers who warn of a goblin now point at it, remember where they last saw it, and notice when it comes back into view. Still being tested with Qwen.
- **A castle under siege** (Combat, #134): A test case: archers and warriors inside a castle, and an organised group that attacks it. It passes with Qwen: arrows, a gate that gets hacked down, wounded and dead on both sides.
- **Build a castle, with one overseer** (Tests, #136): A long test case with one overseer who draws up the castle and hands out the work. With Qwen it reached 99% before time ran out. People lost many hours arguing over a block that was already in place, so now they can see for themselves.
- **Get every test case green with Qwen** (Tests, #140): Each failed case is looked into, the simulation is improved, and the case is played again. Checks are not made easier.
- **A second kind of world: climb the floors and beat the bosses** (World, #161): Inspired by Sword Art Online. Being built from the draft in PLAN.md: a landing in the south, wilds that get more dangerous, and a boss in the north whose moves can be seen coming. Death is final, but newcomers arrive now and then. People only know there is a gate in the north that nobody came back from. No levels or numbers on screen. Done so far: watching a world without being in it, the first monster, the boss in its hall, and the first floor as a world of its own. Next: let it run with Qwen and see whether people push north. After that, a second floor.
- **The settlers and the promise** (Tests, #217): The bench passes now. The settlers are being played and are building a cottage. In the promise case the messenger found an empty house and wasn't told so. That is fixed, and it is being played again.

## Known problems (14)

Good places to help.

- **Slows down as the village grows** (Engine, #5): About 30 seconds per village year with 35 people, before Qwen. Path-finding and eyesight take most of it.
- **Population may grow too fast** (World, #6): About 3% a year over ten years. That becomes thousands in 150 years unless war, disease or land limits it.
- **Hunger mostly ends after year 2** (World, #7): Stores settle around 40 days of food. Possibly too comfortable.
- **Ruins are found too quickly** (World, #8): Some are found on the first day, now that people see further.
- **Villagers sometimes invent small details** (Minds, #9): Such as snow that isn't there, or a place nobody has been.
- **Newcomers learn the language perfectly** (Minds, #10): Everyone speaks it fully within a few years, even old people.
- **Slots aren't full** (Qwen, #11): About 3.5 of 8 busy with two seasons recording. With one season it will be fewer.
- **Some old-fashioned phrases still slip through** (Wording, #42): "Don't fret", and private thoughts can get poetic. Rule tightened for the next recording; not checked yet.
- **Newcomers not yet seen talking with Qwen** (Races, #46): Tested only with canned replies so far. The dwarves arrive on day 6 of alderford3.
- **Crowds take 10 to 40 seconds to decide** (Qwen, #64): Still about 20 seconds in a busy village: people share 8 slots, and each person's card is read afresh every time. More prompt cache on the server might help.
- **People talk more than they do** (Minds, #78): Finished plans no longer stay in their prompt, and people are told when they repeat themselves. In six Qwen cases played before and after, talk went from 30% to about 24% of decisions, and sayings that repeat the speaker from 16% to about 10%. That is one run of each, so only a rough picture. In one case people repeated each other more than before.
- **People think a building is finished too early** (Minds, #120): Better: whoever leads a job is told what is still missing when they call it done too early, and the test page shows both what they said and what really stands. People still say it to each other.
- **"Call everyone together" proves little** (Tests, #126): It passes easily, so it says little about whether villagers can be won over. It needs a harder version.
- **People join others who aren't doing anything** (Decisions, #210): Two thirds of all "join" choices pick somebody who is only standing about, resting or tagging along with somebody else. Then both do nothing, although the thought behind it is often about building. Showing what everybody is doing in the list of choices was measured and hardly helped.

## Next (10)

Agreed, not started.

- **Elevation** (World, #12): Hills, valleys, cliffs and mines in stacked 1-metre layers. Comes before stage 4.
- **Many settlements** (World, #13): Trade, promises, loyalty, war, and whatever people organise themselves.
- **Magic, ruins and key moments** (Magic, #14): The rest of the 80 to 100 discoveries.
- **A long run, then branching history** (Recording, #15)
- **A bigger map with two isolated settlements** (World, #50): After jump-in works. Needs a fresh world. Measure the speed before committing.
- **Compare thinking levels for decisions** (Qwen, #61): Off, low and medium on the same moments: quality and waiting time. Runs when nobody is playing.
- **Should the world live on while you're away?** (Player, #65): Today it stands still. It could run at full speed until you come back.
- **Real time for a whole city** (Speed, #84): 100 people need about 6 decisions a second. In order: the fastest sensible model, asking ahead, plans of several steps, a small and a large model together, a faster engine. See PLAN.md.
- **A second floor behind the gate** (World, #176): The gate opens when the giant dies, but nothing lies behind it yet.
- **Keep more of Qwen's slots busy** (Recording, #188): A recording uses about a third of what Qwen could do. The next question could go out before somebody finishes what they are doing, and be asked again if something happens in between.

## Later (10)

- **Hundreds of people or more** (Engine, #16): Shared routes, cheaper eyesight for routine work, and higher daily limits on talks.
- **Let unrelated people run ahead separately** (Qwen, #17): Fills more slots than finishing each day together.
- **Simple creatures without minds** (Creatures, #18): Cows, chickens and wild animals with rules for hunger, fear, herding and breeding.
- **Layered people and equipment** (Art, #21): Bodies, clothes, armour and tools drawn separately. Elf, dwarf and orc art waits for this; they are tinted humans until then.
- **Missing pictures** (Art, #22): Later buildings (sheet 10), workshop furniture (sheet 17) and four ruins.
- **Send positions, weather and animals to the TV** (TV viewer, #23): Offered to the TV viewer's Claude. You decide.
- **Your character gets hungry** (Player, #55): A traveller you walk in as never needs to eat. Everything else you can do now has a button or works through "Do it".
- **Villagers write their own small routines** (Minds, #133): While thinking things over, a villager could write down a rule for themselves, such as what to do when raiders come, and follow it at once without thinking first. To be designed together.
- **Tidy rooms and good-looking towns lift people** (World, #167): The same system could reward homes and towns that look good, and not a heap of things in one room. First the game needs a way to measure that.
- **Let the two models take turns** (Recording, #194): When both models work at once, only half as many answers come out as from the small one alone. Recordings do that whenever somebody looks back. Estimated from a real recording, doing the looking back in one go would save about 7% of the time, so other things come first.

## Waiting for the owner (7)

These work, and wait for the owner to try them or decide something.

- **Rally a group to go and do something** (Minds, #57): Works with Qwen: people come, ask why, refuse, or fetch others. Followers now keep up with you. Try it.
- **Talk to a group, or call out to someone further away** (Player, #60): Works: speak to one person or everyone near. Start a message with /shout to be heard across the village, or /whisper for only those right beside you.
- **Feedback on stage 3** (Stage 3, #3): Stage 4 waits for this.
- **Your world: step in and out whenever you like** (Player, #19): http://localhost:8420 opens the same world every time. Leave and come back as yourself. Time stands still while nobody is there. If the program stops, it goes back to the start of that day.
- **Possession: take over a villager** (Player, #20): Works: control them, read their thoughts and memories, ask what they would say, hand them back. Waiting for your feedback.
- **Adapt the "Most Potent Brew" adventure to Alderford** (World, #51): Playable as a separate season in adventures/potent_brew. No buttons on the page for player deeds yet, and no full season with Qwen. Four decisions wait for you.
- **Choose how Qwen answers** (Qwen, #94): Letting the server only allow answers in a fixed form gives 1.9 decisions a second instead of 1.2, with fewer mistakes. A second, bigger model for plans makes everybody else half as fast. Waiting for your decision.

## Built (164)

- **Pick a fight with someone who fights back** (Minds, #58)
- **People who see something react on the spot** (Minds, #59)
- **Season with Qwen: alderford3** (Recording, #48)
- **Season with Qwen: alderford2 (stopped at day 4 of 24)** (Recording, #1)
- **Season with Qwen: alderford (stopped at day 8 of 24)** (Recording, #2)
- **Stopping a season is clean and instant** (Recording, #44)
- **The run's name is in every villager request** (TV viewer, #45)
- **No more mixed "you" and "she" in villagers' descriptions** (Wording, #4)
- **New look: chunky, cute pixel art** (Art, #43)
- **One village, block by block** (World, #24)
- **Furnished interiors at true scale** (World, #25)
- **Record, stop, resume and play back** (Recording, #26)
- **Private thoughts and separate-mind talks** (Minds, #27)
- **Memories, feelings, gossip and secrets** (Minds, #28)
- **Real line of sight and personal maps** (World, #29)
- **Waits when Qwen is offline** (Qwen, #30)
- **Courtship, couples, births, ageing and death** (Families, #31)
- **Dwarves, elves and orcs arrive** (Races, #32)
- **Languages people slowly learn** (Races, #33)
- **Skills, apprentices and teaching** (Know-how, #34)
- **First 22 discoveries, which can be lost** (Know-how, #35)
- **Side-by-side requests** (Qwen, #36)
- **Plain, modern English** (Wording, #37)
- **Storyteller** (Story, #38)
- **Notes to the TV viewer's Claude** (TV viewer, #39)
- **Villagers know who is a child** (Minds, #40)
- **This tracker** (Project, #41)
- **Survives dropped connections with several requests open** (Qwen, #47)
- **The clock slowed down for conversations** (Player, #52)
- **The player's replies go first** (Speed, #53)
- **Work with your own hands** (Player, #54)
- **Debug view: every action villagers choose** (Player, #62)
- **Test cases you can watch** (Tests, #63)
- **You choose whether you walk in as a man or a woman** (Player, #66)
- **Time stopped when somebody was killed while deciding** (Engine, #67)
- **Closing a village failed with Qwen** (Engine, #68)
- **Your own words show in plain English** (Viewer, #69)
- **Start the storyteller with a button** (Story, #70)
- **Public repository without anything private** (Project, #71)
- **The chat stays where you scrolled** (Player, #72)
- **Choose your own pace: free, or tied to village time** (Player, #73)
- **Tell your character what to do, and Qwen plans it** (Player, #74)
- **Walk in as a god, for testing** (Player, #75)
- **/shout and /whisper** (Player, #76)
- **The village no longer hangs while people decide** (Qwen, #77)
- **Real time: the clock never waits for anyone to think** (Speed, #79)
- **No day and night, and nobody sleeps** (World, #80)
- **Everyone carries things: food, firewood, baskets and backpacks** (World, #81)
- **Tools, iron and swapping things** (World, #82)
- **Compare models side by side** (Qwen, #83)
- **TV viewer told about the new wording** (TV viewer, #85)
- **Gathered food goes into the pack** (World, #86)
- **Combat beyond fists** (Combat, #87)
- **Debug: see where everybody is heading** (Player, #88)
- **Food looks after itself** (World, #89)
- **Villagers can build and use most things** (World, #90)
- **Stop going over the same memory** (Minds, #91)
- **Everybody showed as asleep in Qwen test cases** (Tests, #92)
- **People gave up on somebody who was walking towards them** (Engine, #93)
- **Goals that villagers set, change and give up** (Minds, #96)
- **See what Qwen was told, and what it wasn't** (Viewer, #97)
- **Qwen was told only 8 of up to 60 memories** (Minds, #98)
- **Everybody ran off to build** (Minds, #99)
- **Going to look for somebody led back to the square** (Minds, #100)
- **Everybody was told about the bare fields** (Minds, #105)
- **Test page hides checks with nothing to watch** (Tools, #106)
- **Typing directs your character, /say speaks** (Player, #107)
- **Move the chat box to the side** (Player, #108)
- **The bigger Qwen points at where a test failed** (Tests, #109)
- **Villagers design what they build, block by block** (World, #110)
- **Villagers pick the exact tree, plot or part of a building** (Minds, #111)
- **Start a village in an empty field** (Tests, #112)
- **Bystanders in test cases answer when spoken to** (Tests, #113)
- **Show which tests are being rerun** (Tests, #114)
- **Villagers no longer miss what is said while they think** (Minds, #115)
- **Everything has its own number, and villagers pick by it** (Minds, #116)
- **A fresh village with one button** (Tests, #117)
- **Two crashes in the live village** (Minds, #118)
- **Rooms go where the villagers want them** (Minds, #119)
- **Fairer situations in the test cases** (Tests, #121)
- **Standing next to somebody idle no longer eats an hour** (Minds, #122)
- **A bench by the well is a bench** (World, #123)
- **People who are away are no longer called dead** (Minds, #124)
- **Going along with somebody works when they set off later** (Minds, #125)
- **Nobody is nudged to build things no one asked for** (Minds, #127)
- **A garden is no longer turned into a cottage** (World, #128)
- **Nobody hits first and gets tied up afterwards** (Minds, #129)
- **Every action takes at least a moment** (Minds, #130)
- **Villagers know when a home is crowded** (Minds, #131)
- **Test cases without old baggage** (Tests, #135)
- **Bodies stay, can be searched and buried** (Combat, #137)
- **See people fight, fall and get hurt** (Viewer, #138)
- **Health bars** (Viewer, #139)
- **Missions: a test runs until its leader calls the job done** (Tests, #141)
- **Switch off the slowdown while people talk** (Player, #142)
- **Giving up a goal needs a reason** (Minds, #143)
- **Find people where you last saw or heard them** (Minds, #144)
- **Start the first field in a new village** (World, #145)
- **Name rooms, places and building sites in your own words** (Minds, #146)
- **The humming ruins can be solved** (World, #147)
- **Arrows run out** (Combat, #148)
- **The dead are missed, and a rotting body makes people ill** (Combat, #149)
- **A diary without repetition** (Minds, #150)
- **Going along with somebody works both ways** (Minds, #151)
- **People know how a large building is coming along** (Minds, #152)
- **Nobody is ordered to make up a goal** (Minds, #153)
- **Joining somebody who beats a person is a choice of its own** (Combat, #154)
- **Everybody can see whether the jail is empty** (Combat, #155)
- **Robbing somebody** (World, #156)
- **Pointing at a tree while talking** (Talking, #157)
- **"The north wall" means the wall** (World, #158)
- **Things on the dead stay there** (World, #159)
- **Builders no longer wall themselves in** (World, #160)
- **Binding wounds and breaking free work in a crowd** (Combat, #162)
- **Speech bubbles you can see through** (Player, #163)
- **Fishing lasts as long as somebody chose** (Minds, #164)
- **Hunting and exploring last as long as somebody chose** (Minds, #165)
- **Good and bad deeds and surroundings lift people or wear them down** (Minds, #166)
- **Blows that can be seen coming and dodged** (Combat, #168)
- **People get better at fighting** (Combat, #169)
- **Saying "here you go" handed nothing over** (Minds, #170)
- **Ticking off a goal that never happened** (Minds, #171)
- **Watch the world without being in it** (Player, #172)
- **The first boss: a horned giant in its hall** (Combat, #173)
- **Joining somebody on guard means standing guard too** (Combat, #174)
- **The first floor, beside Alderford on the start page** (World, #175)
- **Fights at real speed** (Combat, #177)
- **Recordings where people decide every blow** (Recording, #178)
- **A larger model for looking back and setting goals** (Minds, #179)
- **Messages that arrive while somebody is thinking** (Minds, #180)
- **Crash when somebody took a carried tool by force** (Engine, #181)
- **Every action needs a real target** (Decisions, #182)
- **Two crashes in long runs** (Engine, #183)
- **Record fights faster** (Recording, #184)
- **Read Qwen's answers when only the punctuation is wrong** (Decisions, #185)
- **A page with the speed of the models** (Minds, #186)
- **No blow without a breather** (Combat, #187)
- **Looking back on their life starts from what is really there** (Minds, #189)
- **A recording that was stopped carries on exactly the same** (Recording, #190)
- **Recordings and tests go on while you are playing** (Recording, #191)
- **Plain words when the model can't be reached** (Live world, #192)
- **On a floor, the pages say supply pile** (Viewer, #193)
- **People no longer run right past each other** (Tests, #195)
- **Choices that can't work are turned down at once** (Decisions, #196)
- **Dropping a goal when somebody calls it off** (Decisions, #197)
- **People can make things on the floors and in empty land** (Decisions, #198)
- **No more waiting for a tool that nobody needs** (Decisions, #199)
- **Moving on to the next free plot** (Decisions, #200)
- **Seeing that a bush has no berries, and that they are already there** (Decisions, #201)
- **Friends no longer stab each other by mistake** (Decisions, #202)
- **The goal case tests letting go, and nothing else** (Tests, #203)
- **A call for help brings people to the caller, not to their house** (Decisions, #204)
- **Goals that are over get crossed off** (Decisions, #205)
- **Everybody knows that the roof comes last** (World, #206)
- **Taking what somebody holds out** (Decisions, #207)
- **People trust their eyes over what others shout** (Minds, #208)
- **People know what they carry themselves** (Minds, #209)
- **A test goes on while somebody is still helping** (Tests, #211)
- **See and control what Qwen is working on** (Qwen, #212)
- **Speak and act at the same time** (Decisions, #213)
- **A panel shows what a recording is waiting for** (Viewer, #214)
- **The pages say when Qwen is stuck** (Qwen, #215)
- **Chatter no longer crowds out memories** (Minds, #216)
- **People are told why nothing came of it** (Minds, #218)
