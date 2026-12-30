# Status

Made from `viewer/tracker.json` by `python3 status.py`, so change the tracker and not this file. "You" means whoever is playing.

## Being worked on (12)

Built or half built, and not proven yet.

- **Qwen in the driver's seat: villagers choose every action themselves** (Minds, #56): Works in live worlds and new seasons: villagers over four choose every action from what they see, hear and remember. The very young, the ill and people on arrival day still follow simple rules. Not yet run for a whole season with Qwen.
- **Pick a fight with someone who fights back** (Minds, #58): Works in the scripted test case. In the first tries with Qwen, one villager begged and held the attacker back but never hit back.
- **Fork the timeline: jump into a recording at any moment, hop out, and carry on from there** (Player, #49): Works: jump in from a recording's latest save, leave, and let the season carry on from there. Missing: picking any moment in seasons started before today, and switching timelines in the viewer.
- **Tell your character what to do, and Qwen plans it** (Player, #74): Write "get food from the granary" and press Do it. Steps show as they happen, using only what your character knows. Walking takes back control. Works with canned replies; not yet tried with Qwen, which was offline.
- **Villagers forget what they were just asked** (Minds, #95): Better, not solved. The one sent now nearly always finds the person. Passing on the message mostly works, but they often forget to cross it off. Bringing somebody back to the square worked in only 3 of the last 10 tries. When a hall is asked for, a good part of it got built in all of the last 4 tries, but rarely with three people helping.
- **Goals that villagers set, change and give up** (Minds, #96): Everybody keeps up to four goals and sees them with every decision, so a chat no longer makes them forget an errand. They can finish or drop a goal whenever they like. Starts in your world after a restart.
- **Overpowering, tying up, locking up or killing somebody** (Player, #101): Somebody hurt or outnumbered can be held, tied up, led away and locked in a jail, or killed as a decision of its own. The same rules hold for you, with buttons above the chat, and nobody is stuck for ever. In the last three tries, Qwen's villagers locked up the attacker twice.
- **Villagers see the real land around them** (Minds, #102): They are told what lies in each direction, which buildings, plants and animals they can see and how far away, and which places they know. They can walk to any of it. Try it in your world.
- **Lasting memory: what happened and what they learned** (Minds, #103): When a dozen older things have piled up, Qwen boils them down to a few lines that stay with that person. Click somebody and open Mind to read them. In the test case, all three tries refused bread to somebody who had stolen it two days before.
- **Reputations: what people say about each other** (Minds, #104): Everybody remembers what others did in front of them and what they were told about it, with who said it. In 3 of 4 tries with Qwen, somebody was turned away over something the other had only heard about. People rarely bring it up by themselves: 1 of 4 did when asked for news.
- **Start a village in an empty field** (Tests, #112): Eight people, a fire, a pile of supplies and a leader. Do they build houses and sow a field by themselves?
- **Fairer situations in the test cases** (Tests, #121): Some tests fail because nobody has a reason to do what the test waits for, such as a fight that gets talked down. Each failed one is being looked at.

## Known problems (15)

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
- **You can do little by hand yet** (Player, #54): You can walk, look, talk, shout, lead people, hit, eat, give, load up and unload. Work such as fishing or building only happens through "Do it".
- **Crowds take 10 to 40 seconds to decide** (Qwen, #64): Still about 20 seconds in a busy village: people share 8 slots, and each person's card is read afresh every time. More prompt cache on the server might help.
- **People talk more than they do** (Minds, #78): Still true with Qwen: 54 of 90 decisions in a one-minute test were to say something. When somebody shouts, others pile on and repeat each other.
- **People think a building is finished too early** (Minds, #120): Some say it is done when only the floor is laid.
- **"Call everyone together" proves little** (Tests, #126): It passes easily, so it says little about whether villagers can be won over. It needs a harder version.
- **Villagers aren't told when a home is crowded** (Minds, #131): Houses used to get marked out for couples and full homes without anyone deciding it. That has stopped, but nobody hears about the need yet, so they may not build enough homes.

## Next (11)

Agreed, not started.

- **Elevation** (World, #12): Hills, valleys, cliffs and mines in stacked 1-metre layers. Comes before stage 4.
- **Many settlements** (World, #13): Trade, promises, loyalty, war, and whatever people organise themselves.
- **Magic, ruins and key moments** (Magic, #14): The rest of the 80 to 100 discoveries.
- **A long run, then branching history** (Recording, #15)
- **A bigger map with two isolated settlements** (World, #50): After jump-in works. Needs a fresh world. Measure the speed before committing.
- **Give your character things to do** (Player, #55): Buttons under "What you carry" let you eat, give, load up and unload. "Do it" handles the rest. Still missing: working by hand, and getting hungry.
- **Compare thinking levels for decisions** (Qwen, #61): Off, low and medium on the same moments: quality and waiting time. Runs when nobody is playing.
- **Should the world live on while you're away?** (Player, #65): Today it stands still. It could run at full speed until you come back.
- **More to carry: tools, weapons and trade goods** (World, #82): Also missing: robbing somebody, walking slower under a heavy load, and drawing the bags on people.
- **Real time for a whole city** (Speed, #84): 100 people need about 6 decisions a second. In order: the fastest sensible model, asking ahead, plans of several steps, a small and a large model together, a faster engine. See PLAN.md.
- **Combat beyond fists** (World, #87): Today people can hit, hold each other back and run away. Missing: weapons, armour, blocking, wounds that heal slowly, and fighting side by side. Not yet tried with Qwen.

## Later (8)

- **Hundreds of people or more** (Engine, #16): Shared routes, cheaper eyesight for routine work, and higher daily limits on talks.
- **Let unrelated people run ahead separately** (Qwen, #17): Fills more slots than finishing each day together.
- **Simple creatures without minds** (Creatures, #18): Cows, chickens and wild animals with rules for hunger, fear, herding and breeding.
- **Layered people and equipment** (Art, #21): Bodies, clothes, armour and tools drawn separately. Elf, dwarf and orc art waits for this; they are tinted humans until then.
- **Missing pictures** (Art, #22): Later buildings (sheet 10), workshop furniture (sheet 17) and four ruins.
- **Send positions, weather and animals to the TV** (TV viewer, #23): Offered to the TV viewer's Claude. You decide.
- **Typing directs your character, /say speaks** (Player, #107): By default what you type is what your character should do. /say speaks exact words. An option keeps them from speaking on their own, so you direct the actions and choose the words yourself.
- **Move the chat box to the side** (Player, #108): It sits in the bottom middle of the screen and covers a lot of the world.

## Waiting for the owner (7)

These work, and wait for the owner to try them or decide something.

- **Rally a group to go and do something** (Minds, #57): Works with Qwen: people come, ask why, refuse, or fetch others. Followers now keep up with you. Try it.
- **Talk to a group, or call out to someone further away** (Player, #60): Works: speak to one person or everyone near. Start a message with /shout to be heard across the village, or /whisper for only those right beside you.
- **Feedback on stage 3** (Stage 3, #3): Stage 4 waits for this.
- **Your world: step in and out whenever you like** (Player, #19): http://localhost:8420 opens the same world every time. Leave and come back as yourself. Time stands still while nobody is there. If the program stops, it goes back to the start of that day.
- **Possession: take over a villager** (Player, #20): Works: control them, read their thoughts and memories, ask what they would say, hand them back. Waiting for your feedback.
- **Adapt the "Most Potent Brew" adventure to Alderford** (World, #51): Playable as a separate season in adventures/potent_brew. No buttons on the page for player deeds yet, and no full season with Qwen. Four decisions wait for you.
- **Choose how Qwen answers** (Qwen, #94): Letting the server only allow answers in a fixed form gives 1.9 decisions a second instead of 1.2, with fewer mistakes. A second, bigger model for plans makes everybody else half as fast. Waiting for your decision.

## Built (78)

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
- **Walk in as a god, for testing** (Player, #75)
- **/shout and /whisper** (Player, #76)
- **The village no longer hangs while people decide** (Qwen, #77)
- **Real time: the clock never waits for anyone to think** (Speed, #79)
- **No day and night, and nobody sleeps** (World, #80)
- **Everyone carries things: food, firewood, baskets and backpacks** (World, #81)
- **Compare models side by side** (Qwen, #83)
- **TV viewer told about the new wording** (TV viewer, #85)
- **Gathered food goes into the pack** (World, #86)
- **Debug: see where everybody is heading** (Player, #88)
- **Food looks after itself** (World, #89)
- **Villagers can build and use most things** (World, #90)
- **Stop going over the same memory** (Minds, #91)
- **Everybody showed as asleep in Qwen test cases** (Tests, #92)
- **People gave up on somebody who was walking towards them** (Engine, #93)
- **See what Qwen was told, and what it wasn't** (Viewer, #97)
- **Qwen was told only 8 of up to 60 memories** (Minds, #98)
- **Everybody ran off to build** (Minds, #99)
- **Going to look for somebody led back to the square** (Minds, #100)
- **Everybody was told about the bare fields** (Minds, #105)
- **Test page hides checks with nothing to watch** (Tools, #106)
- **The bigger Qwen points at where a test failed** (Tests, #109)
- **Villagers design what they build, block by block** (World, #110)
- **Villagers pick the exact tree, plot or part of a building** (Minds, #111)
- **Bystanders in test cases answer when spoken to** (Tests, #113)
- **Show which tests are being rerun** (Tests, #114)
- **Villagers no longer miss what is said while they think** (Minds, #115)
- **Everything has its own number, and villagers pick by it** (Minds, #116)
- **A fresh village with one button** (Tests, #117)
- **Two crashes in the live village** (Minds, #118)
- **Rooms go where the villagers want them** (Minds, #119)
- **Standing next to somebody idle no longer eats an hour** (Minds, #122)
- **A bench by the well is a bench** (World, #123)
- **People who are away are no longer called dead** (Minds, #124)
- **Going along with somebody works when they set off later** (Minds, #125)
- **Nobody is nudged to build things no one asked for** (Minds, #127)
- **A garden is no longer turned into a cottage** (World, #128)
- **Nobody hits first and gets tied up afterwards** (Minds, #129)
- **Every action takes at least a moment** (Minds, #130)
