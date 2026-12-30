"""The model in the driver's seat. Everyone over four decides everything they do, one action at a time, all day long.

Each person is told only what they can see, hear, feel and remember, and picks one action. The engine does the footsteps and the work,
tells them how it went, and asks again. Speech is an action like any other: whoever is spoken to breaks off what they were doing and
decides how to answer. Group talk, rallying people and fights all come out of that. No rule here ever picks an action for anybody.

Everyone lives through the day together. Whoever is furthest behind moves next, and people who have to make up their mind at about the
same time are asked side by side.

There is no day and night, and nobody needs sleep. A "day" only counts for the weather, the crops, the stores and the saves. In a live world the clock never waits for anybody: whoever is thinking stands there, or
carries on with what they were doing, until their answer arrives."""
import hashlib
import heapq
import math
import re
import time
import goals
from goals import Goals
from model import No
from goblins import ABOUT, Goblins
from remains import Remains
from ruins import HUM, Ruins
from knowhow import SKILLS, TREE
from design import Design
from digest import MANY, Digest
from eyes import Eyes
from arms import RANGE, Arms, listed
from fight import HOW, Fight
from floors import Floors
from beasts import BEASTS, Beasts, capital
from force import FORCE, GRIPS, Force, RULES as FORCE_RULES
from labels import NEEDS, Labels, in_order
from lay import DIRECTION, WAYS, Lay, way
from mind import FEEL, OWN_SECRET, SEASONS, spoken, text
from pack import ABOUT_FOOD
from targets import Targets, bare
from structures import NAMES, STRUCTURES, form_of
from repute import Repute
from peoples import RACES, TONGUES, hears

PATIENCE = .9  # village hours somebody waits for the player to answer
HEAD = .045  # hours somebody in a fight may be ahead of whoever is still thinking next to them. Less than the time between two blows, so nobody gets a second one in
REACH = {"quiet": 2.2, "normal": 8, "shout": 32}
HOW_FAR = re.compile(r" The [^.]{1,40} is \d+% done, [^.]*\.")
WORK = {"farm": "working the fields", "forage": "gathering wild food", "fish": "fishing", "hunt": "hunting", "wood": "cutting wood", "build": "building", "craft": "working in the workshop", "mine": "breaking ore", "watch": "keeping watch", "explore": "exploring", "try": "trying something out"}
AGAIN = {"struggle", "tend", "tie", "free", "lock"}  # choosing one of these again goes on with it instead of starting over, since news comes faster in a fight than any of them takes
LASTING = {*WORK, "rest", "join", "play"}  # what people go on with when a new day begins
LOW = 5  # days of food in the granary below which people start to worry
CALLED = {"stop": "grab"}  # what villagers read. As "stop" it was picked to stop the wolves, and they took hold of their friends in the middle of a fight
MEANT = {v: k for k, v in CALLED.items()}
NEEDS_WHO = {"join", "give", "teach", "court", "hit", "stop", "run", "tie", "lock", "free", "kill", "shoot", "rob", "trade"}


COMMON = set("about after again also another anyone around back been before being came close come could down each else even ever every everyone from give going good have having hear help here him his just know like little long look made make many more much must need never next none only other over people said says same shall should some somebody something soon still such take tell than that their them then there these they thing this those time today told took very want went were what when where which while will with without would your yours yourself village".split())


def telling(text):
    """The words in a text that say what it is about."""
    return {w[:6] for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in COMMON}


def alike(a, b):
    """Whether two sentences say the same thing in nearly the same words."""
    a, b = ({w for w in re.findall(r"[a-z]{3,}", q.lower()) if w not in ("the", "and", "that", "while", "today", "was", "him", "her", "for", "with")} for q in (a, b))
    return bool(a and b) and len(a & b) / min(len(a), len(b)) >= .7 and max(len(a), len(b)) < 2.2 * min(len(a), len(b))


SAID = re.compile(r'(\w+)[^"]*? to ([^":]+): "(.+?)"')


OVERHEARD = 4  # this many remarks between others stay in somebody's mind


def said_before(lines):
    """The same lines, where whoever says much the same to somebody once more has that pointed out. Exact repeats are counted elsewhere."""
    out, told = [], {}
    for w in lines:
        if m := SAID.match(w):
            mine = told.setdefault((m[1], m[2]), [])
            n = sum(q != m[3] and alike(q, m[3]) for q in mine)
            mine.append(m[3])
            if n:
                w += f" {'You have' if m[1] == 'You' else m[1] + ' has'} said much the same {'once' if n == 1 else f'{n} times'} before."
        out.append(w)
    return out


DRIVE = """You are one person in a small village long ago, living your life. You decide everything you do. You know only what is written below, which may be wrong or incomplete. Act as this one person would, with your own faults, moods and interests. People may help, lie, joke, sulk, fall in love, start trouble, change their mind or do nothing at all.
Rules:
- Plain, everyday modern English, short and direct, in thoughts too. Nothing old-fashioned or poetic. The words are modern but the world is not: nobody knows of anything invented later.
- Never invent facts, people, places or past events that are not written below.
- React to what has just happened before anything else. If somebody spoke to you, you may answer, ignore them, do what they ask or refuse. Don't agree to things this person wouldn't want.
- You can speak and act at once: with any choice, "words" is what you say as you begin.
- Saying or thinking that you will do something does nothing. Only what you choose for "do" and "target" happens, so it has to match your thought. To go with someone, choose join. To do a job, choose the job.
- Under TARGETS you see what each choice can be done to right now. Copy the target word for word. If it isn't on the list, nothing happens, and you are told why.
- If somebody asks you a question, answer that question. If you didn't understand them, say so.
@GOALS@
- Never repeat what has already been said, by you or anyone else. When a talk has run its course, do something else.
- There is no night here, and nobody needs sleep.
- Life is more than work and meals: there is also love, grudges, grief, pride, fun, curiosity, and things you want to build, learn or find out.
- Food is an everyday chore here, like fetching water. People eat from what they carry or from the stores without giving it a thought. It is not worth worrying or talking about, unless you are told below that it is running short. The granary belongs to everyone, so nobody who lives here can steal from it.
What the choices for "do" mean:
- say: speak aloud. The target is one name, or everyone for all in earshot. "what" is only the exact words, 1-2 short sentences. "loud" is quiet (only right beside you), normal, or shout (heard across the village)
- join: stay with the target and do what they are doing at that moment, on their side. It never holds them back: that is grab. If they only stand about, so will you, and nothing gets done. To do a job that somebody asks for, choose the job itself. If you want them to come with you instead, say so to them
- go: walk to the target: a place, a thing or a person, also one you have to look for, or a direction with the number of steps
- farm, forage, fish, hunt (animals), wood, craft, watch, explore: do that work. Nobody needs a tool for any of it: bare hands are enough, and a tool only makes it quicker. Every tree, bush, plot and piece of ore has its own number. The target is the one you work on, by kind and number, or several in your order. For a plot, "what" says what to do there or what to grow. The food you forage, fish or hunt goes into what you carry, and the others only get to eat it if you put it in the granary or give it to them. With craft, "what" is what you make: a basket or a backpack, which lets you carry more; a weapon (club, spear, bow, arrows, shield, axe, sword or armour); a tool, which makes its owner quicker at one job (hoe: field work, hammer: building, axe: felling trees, pickaxe: breaking ore, fishing net: a bigger catch); or any other small thing that can be carried, by the name you give it. Axe, sword, armour, hoe, hammer and pickaxe take iron, which you have with you or which lies in the granary, and an anvil or a workbench, as there is in a workshop. Everything else can be made by hand, anywhere. What you don't finish you can go on with later. watch: keep an eye on "who", or on the place in "what"; with neither, walk round the village. try: follow up something odd you noticed
- build: work on the target, something that is being built, or start something new. For something new, "what" says what it is and where it goes. It can be anything made of walls, floors and furniture, a room added to a building that stands, or one of these: @BUILD@. Whoever starts it decides its size, shape and materials, and is asked about that next. Every missing block of something half done has a number too: "what" names the ones you want to put up, in your order, by part and number, or is null for whatever comes next. Nobody says such numbers aloud. Anyone may start one, for any reason. Big ones need many hands, so get others to join
- use: do something with the target, a thing close to you. To write something down for others to read, use a notice board, with the words in "what"
- eat: sit down to a proper meal, for the company or because you are hungry. rest: sit or lie down where you are. play: have fun
- give: hand the target something you carry. take: pick up a thing that lies around, load up from the granary to carry with you, or hold out your hand for something the target has, who then gives it to you or doesn't. put: leave what you carry in the granary. Tools, iron and other things can lie there too. For these "what" says what and how much, and the target where: the granary, or home for your own shelves. count: see how full the granary is. teach: show the target something you are good at, which you name in "what"
- court: ask the target to share a home and a life with you, in the words of "what". accept: say yes to somebody who asked you that
@FORCE@
- on: carry on with what you were in the middle of
Reply with one JSON object and nothing else:
{"thought": what goes through your mind, 1 short sentence, @GOAL@, "do": one of your choices, "target": what you do it to: one from the list under TARGETS, word for word, or null if that choice has none, "what": see above, or null, "words": what you say out loud while you do it, for example to answer somebody, 1 short sentence, or null if you say nothing or chose say, "loud": "quiet", "normal" or "shout", "hours": how long, 0.25 to 4, "aim": your next step after this, or null if there is none, "remember": null, or one plain sentence in the third person with names if something happened that you will still think about in days, "feel": null, or {"who": name, "by": -2 to 2, "why": a few words} if your feeling about somebody just changed}""".replace("@BUILD@", NAMES).replace("@GOALS@", goals.RULE).replace("@GOAL@", goals.FORM).replace("@FORCE@", FORCE_RULES)


class Life:
    """What somebody is in the middle of today."""
    past = ()  # what is about to be boiled down
    just = again = ()  # what the last question was about, and what has to be put to them once more because that answer came to nothing
    swap = None  # the swap somebody has offered them
    heard = None  # who spoke to them last, and when
    shaken = -1.0  # until when a goblin is still taking in what was done to it
    unread, missed = False, 0  # something was said to them that they haven't thought about yet; answers in a row that made no sense
    def __init__(self, auto):
        self.auto = auto          # too small, too ill or too new here to decide for themselves
        self.gen = None           # the action being carried out
        self.held = None          # the action that was broken off when something happened
        self.mull = False         # making up their mind
        self.late = False         # something happened after they were asked, and when
        self.asked = None         # the question that is out
        self.mark = self.act = None  # which request to the model that was, and the one behind what they are doing now
        self.manner = self.fights = self.shape = None  # how they fight at the moment, whom, and what state they were in when they last thought about it
        self.thought = 0.0        # when that was
        self.back = None          # in a recording: looking back over the last hours, while they go on with their day
        self.redo = False         # they have been asked again already because something came in between
        self.quick = False        # in the middle of speaking or fighting, which nothing interrupts
        self.urgent = False       # something needs an answer
        self.listen = None        # waiting for these people to answer
        self.done = False         # nothing more to do today
        self.token = 0            # older turns in the line no longer count
        self.job = self.doing = ""
        self.news, self.diary, self.spoken, self.offer = [], [], [], None
        self.gone = False         # they died today, and nobody waits for them any more
        self.aside = False        # thinking about something while they carry on with what they were doing
        self.asks = 0             # how often they were asked, so that an answer to an older question is left alone
        self.choice, self.until = None, 0.0  # what they chose to do, and until when


EVERYDAY = ". Everyday things you could also do: "
REPLY = DRIVE[DRIVE.index("Reply with one JSON object"):]
DANGER = """You are one person in a village long ago, and right now there are enemies close by who are out to rob, hurt or kill. You decide everything you do. You know only what is written below, which may be wrong or incomplete. Act as this one person would, with your own courage, fears and faults. People may fight, shout, help, hide, run, give up or change sides. Like anybody, you want to stay alive.
Rules:
- Plain, everyday modern English, short and direct, in thoughts too.
- Never invent facts, people, places or past events that are not written below.
- This is happening right now, and every moment counts. React to what has just happened.
- Saying or thinking that you will do something does nothing. Only what you choose for "do" and "target" happens, so it has to match your thought.
- Under TARGETS you see who or what each choice can be done to right now. Copy the target word for word. If it isn't on the list, nothing happens, and you are told why.
- What an enemy shouts is meant for the enemy's people, not for you.
- Never repeat what has already been said, by you or anyone else.
- Your goals are what you have decided to get done. You only keep what is on that list.
What the choices for "do" mean:
- say: speak aloud. The target is one name, or everyone for all in earshot. "what" is only the exact words, 1-2 short sentences. "loud" is quiet, normal, or shout (heard far away). It takes a moment in which you do nothing else
- hit: attack the target with your weapon, or with your fists if you have none. You run up to them first. @HOW@
- grab: get hold of the target and hold on to them, so that they can't fight or leave. While you hold somebody you can also hit them or tie them up
- tie: tie up the target. free: let go of the target, untie them or pull others off them. lock: take the target, who is tied up, to the jail. kill: end the life of the target, who can't defend themselves. struggle: try to get loose
- rob: take something away from the target by force. "what" is what you want, such as "the axe" or "food". Somebody who is held, tied up or beaten can't stop you. Anybody else holds on to it and may keep it
- run: get away from the target
- join: go to the target and do what they are doing at that moment, such as fighting the same enemy. It never holds them back: that is grab. If they only stand about, so will you
- go: walk to the target: a person, a place, or a direction with the number of steps
- take: pick up the target, something that lies on the ground. give: hand the target something you have, which you name in "what"
- on: carry on with what you were in the middle of
""".replace("@HOW@", HOW) + REPLY


ATTACKED = DANGER.replace("right now there are enemies close by who are out to rob, hurt or kill", "right now somebody is attacking you").replace("- What an enemy shouts is meant for the enemy's people, not for you.\n", "")
ANIMAL = ATTACKED.replace("right now somebody is attacking you", "right now there is a dangerous animal close by")


class Drive(Targets, Goals, Eyes, Goblins, Beasts, Fight, Floors, Remains, Ruins, Arms, Force, Lay, Digest, Repute, Design, Labels):
    drive, lives, line, convs = False, None, None, None
    drawing = {}  # who is working out a design now: what, and since when
    window = .5  # village hours the others may run ahead of someone who is still making up their mind

    # ---- the day --------------------------------------------------------------------------------------------
    def swarm(self, t0, sky):
        before = self.lives if self.host and self.lives else {}  # in a live world people simply go on with what they were doing
        if not before:
            self.line, self.convs, self.order = [], [], 0
        self.lives, self.sunrise = {}, t0
        for p in self.alive():
            p.t = max(p.t, t0)
            new = not self.level and p.came is not None and p.came // 24 == self.day
            auto, old = p.age < 5 or bool(p.ill) or p.health < 25 or new, before.get(p.id)
            if old and not old.gone and not auto and not old.auto:
                self.lives[p.id] = old
                continue
            L = self.lives[p.id] = Life(auto)
            if old:
                L.token = old.token
                self.drop(old)
                if old.gen:
                    old.gen.close()
            self.pack(p)
            L.gen = self.tended(p, t0) if auto else self.go_on(p, L, t0)
            self.turn_at(p, L)
        for p in [*self.goblins(), *self.beasts()]:
            p.t, old = max(p.t, t0), before.get(p.id)
            L = self.lives[p.id] = Life(True)
            if old:
                L.token, L.shaken = old.token, old.shaken
                if old.gen:
                    old.gen.close()
            L.gen = self.prowl(p, L)
            self.turn_at(p, L)
        for i, L in before.items():  # the player's own traveller isn't one of the village's people
            if i not in self.lives and self.by_id(i).alive:
                self.lives[i] = L
        while True:
            while self.line and (self.line[0][2] not in self.lives or self.line[0][3] != self.lives[self.line[0][2]].token):  # whoever died before midnight may still be in there
                heapq.heappop(self.line)
            if not self.tooled:
                self.first_tools(self.host.now if self.host else self.line[0][0] if self.line else 0)
            if not self.equipped:
                self.first_arms(self.host.now if self.host else self.line[0][0] if self.line else 0)
            if any(q.bleed for q in self.people) and (self.host or self.line):
                self.bleeding(self.host.now if self.host else self.line[0][0])
            self.let_dead_go()
            if self.host:
                soon = min(self.host.now + self.host.ahead, t0 + 23.999)
                if not self.line or self.line[0][0] > soon:
                    self.close_talks(self.host.now)
                    if self.host.now >= t0 + 24:
                        break
                    yield min(t0 + 24, soon + .002)  # look again in a moment: an answer may have come in
                    continue
            mulling = [] if self.host else [i for i, L in self.lives.items() if L.mull]
            for i in mulling:
                if self.lives[i].asked is None:
                    self.lives[i].asked = self.model.start(self.question(self.by_id(i), self.lives[i]))
            step = self.may_go(mulling)
            if mulling and not step:
                self.make_up_mind(min(map(self.by_id, mulling), key=lambda p: (p.t, p.id)))
                continue
            if not self.line:
                waiting = [i for i, L in self.lives.items() if L.listen]
                if not waiting:
                    break
                for i in waiting:
                    self.wake(self.by_id(i), self.lives[i], self.by_id(i).t)
                continue
            when, _, pid, token = step
            if not self.host:
                yield self.line[0][0]
            if step not in self.line:
                continue
            if step == self.line[0]:
                heapq.heappop(self.line)
            else:  # it is some other people's turn, who are far enough from whoever is still thinking
                self.line.remove(step)
                heapq.heapify(self.line)
            p, L = self.by_id(pid), self.lives.get(pid)
            if not L or L.token != token or not p.alive:
                continue
            self.close_talks(when)
            if L.listen and self.answering(L):  # they can see the player is about to say something
                heapq.heappush(self.line, (when + .02, self.count(), pid, token))
                continue
            if L.listen:  # nobody waits for an answer for ever
                self.wake(p, L, max(when, p.t))
                continue
            if self.driven(p):  # the player decides for them
                L.token += 1
                heapq.heappush(self.line, (when + .25, self.count(), pid, L.token)) if when < t0 + 24 or self.host else None
            elif p.t > when + 1e-6:
                self.turn_at(p, L)
            elif q := self.led_by(p, L):  # they go wherever the other one goes, so that has to be settled first
                heapq.heappush(self.line, (when, self.count(), pid, token))
                self.make_up_mind(q)
            else:
                self.turn(p, L)
            self.show_bodies(when)
        for i, L in self.lives.items():
            if L.back:
                self.reflected(self.by_id(i), L, self.sunrise + 23.98)
            self.put_by(self.by_id(i), L)
        if not self.host:
            self.digest_day(self.sunrise + 23.99)
            self.close_talks(1e9)
            self.lives = self.line = self.convs = None

    # ---- from one day to the next ------------------------------------------------
    def put_by(self, p, L):
        """What somebody takes along into the next day, also when the world is saved and opened again."""
        p.diary, p.news, p.past = list(L.diary), list(L.news), list(L.past)
        if L.choice and L.until - max(p.t if not self.host else 0, self.sunrise + 24) > .25 and L.choice["do"] in LASTING:
            p.going = (L.choice, round(L.until - self.sunrise - 24, 2))
        else:
            p.going = None

    def go_on(self, p, L, t0):
        """Pick up where they left off. The very first time everyone is still in bed, and they get up one after another."""
        n = int(p.id[1:])
        L.diary, L.news, L.past, going, p.going = list(p.diary), list(p.news), list(p.past), p.going, None
        if p.fed is None:
            p.fed = t0 - n * 5 % 12
            if self.level:
                yield from self.pause(p, .02 + n * 11 % 16 / 40, "stand", "Looking around")
                return "You are standing in the grass near the fire, with the others around you."
            yield from self.pause(p, max(.02, n * 11 % 16 / 10), "sleep", "Asleep at home")
            return "You woke up at home."
        if going and not L.news:
            c, left = going
            return (yield from self.set_out(p, L, {**c, "hours": left}))
        return ""

    def set_out(self, p, L, c):
        L.choice, L.until, L.doing = c, p.t + c["hours"], c["do"]
        return (yield from self.carry_out(p, L, c))

    def tended(self, p, t0):
        """The day of somebody too small or too ill to decide for themselves, or who has only just arrived."""
        end = t0 + 24
        if p.came is not None and p.came // 24 == self.day and p.age >= 5:
            yield from self.arrival_day(p, t0)
            p.fed = p.t
            return "You came to a village of strangers, and put up a shelter."
        if p.infant or p.ill or p.health < 35:
            yield from self.go(p, *p.bed, "Going to bed")
            yield from self.pause(p, end - p.t, "sleep", "Too young to leave home" if p.infant else "Ill and resting in bed" if p.ill else "Too weak to work")
            return ""
        while p.t < end - .2:
            yield from self.act_play(p, None, None, None, min(end, p.t + 2))
        return ""

    def let_dead_go(self):
        """Whoever died while deciding or listening has nothing left to decide, and nobody waits for their answer."""
        for i, L in list((self.lives or {}).items()):
            q = self.by_id(i)
            if q.alive or L.gone:
                continue
            L.gone = L.done = True
            if L.asked is not None:  # take the answer, so that a stopped season still picks up in the same order
                self.model.collect(L.asked)
            L.asked, L.listen, L.mull, L.urgent, L.late = None, None, False, False, False
            L.token += 1
            self.answered(q, q.died if q.died is not None else q.t)

    def driven(self, p):
        return False

    def led(self, p):
        """The player's own character, carrying out something the player told them to do."""
        return False

    def answering(self, L):
        return False

    def count(self):
        self.order += 1
        return self.order

    def turn_at(self, p, L):
        L.token += 1
        heapq.heappush(self.line, (p.t, self.count(), p.id, L.token))

    def turn(self, p, L):
        """The next step of whatever they are doing."""
        if L.gen is None:  # somebody took them away in the meantime
            return
        try:
            next(L.gen)
            if L.listen is None:
                self.turn_at(p, L)
                self.catch_up(p, L)
            elif any(self.yours_now(self.by_id(i)) for i in L.listen):  # the player answers when they like, or not at all
                L.token += 1
                heapq.heappush(self.line, (p.t + PATIENCE, self.count(), p.id, L.token))
        except StopIteration as e:
            self.finish(p, L, e.value)

    def may_go(self, mulling):
        """The earliest step that doesn't depend on what those who are still thinking will decide, or None if everybody has to wait for them."""
        if not self.line:
            return None
        minds = [self.by_id(i) for i in mulling]
        if not minds or self.line[0][0] <= min(p.t for p in minds) + .01:
            return self.line[0]
        behind = [(p, p.t) for p in minds]
        for step in sorted(self.line):
            t, _, i, token = step
            if t > min(p.t for p in minds) + self.window:
                return None
            if i not in self.lives or self.lives[i].token != token:
                continue
            q = self.by_id(i)
            if all(t <= at + self.leeway(p, q) for p, at in behind):
                return step
            behind.append((q, t))  # nobody next to them may overtake them either
        return None

    def leeway(self, p, q):
        """How far q may run ahead of p, who is thinking. If one of them is in a fight, only for as long as they couldn't get at each other
        anyway: whoever is about to be stopped or tied up mustn't get their next blows in first. A fight elsewhere holds nobody up."""
        if not (self.fighting(p, p, p.t) or self.fighting(q, p, p.t)):
            return self.window
        far = math.hypot(q.x - p.x, q.y - p.y) - 4 - (RANGE if any("bow" in w.arms and w.arrows for w in (p, q)) else 0)
        return min(self.window, max(HEAD, far / (110 if q.wild else 75)))  # steps an hour: a charging animal, and somebody running

    def fighting(self, q, p, t):
        """Whether q is in the middle of a fight, or held, as far as p is concerned."""
        L = self.lives.get(q.id)
        return bool(abs(t - q.struck) < 1 or abs(t - q.struck_at) < 1 or q.tied and q.cell is None or q.grip or L and L.manner or q.wild and (self.bothers(p, q, t) if q.beast else q.mood))

    @staticmethod
    def lasted(h):
        return "a short while" if h < .3 else "half an hour" if h < .75 else f"about {round(h)} hour{'s' if round(h) > 1 else ''}"

    def led_by(self, p, L):
        """Whoever they are with and going along with, if that person is still making up their mind. In a live world the clock takes care of it."""
        q = None if self.host or L.doing != "join" or not L.choice else self.named(L.choice["who"])
        M = q and q is not p and self.lives.get(q.id)
        return q if M and M.mull and M.asked is not None and q.t <= p.t and math.hypot(q.x - p.x, q.y - p.y) < 6 else None

    def finish(self, p, L, how):
        L.gen, L.quick, L.job, L.manner = None, False, "", None
        if how:
            how = capital(how)
            self.jot(L, p.t, how)
        self.came_of(p, L, p.t, how or "done")
        if L.auto and p.age >= 5 and not p.ill and p.health >= 25 and not p.wild:  # they have arrived, and are on their own now
            L.auto = False
        if L.auto or not self.host and p.t >= self.sunrise + 23.75:
            L.done = True
        elif L.aside:  # they are done before they have made up their mind, so now they stand there thinking
            L.aside = False
        elif L.held and not L.urgent and not L.unread:
            self.resume(p, L)
        else:
            self.mull(p, L)

    def jot(self, L, t, what):
        L.diary.append((t, what))
        L.past = [*L.past, *L.diary[:-14]][-3 * MANY:]  # if nobody answers for long, the oldest is lost
        L.diary = L.diary[-14:]

    @staticmethod
    def fade_talk(p, L):
        """What others said to each other is the first thing people forget, or it pushes out what they did themselves. The last few remarks stay, and those about them."""
        idle = [i for i, (_, w) in enumerate(L.diary) if (m := SAID.match(w)) and m[1] != "You" and m[2] not in ("you", "everyone") and not re.search(rf"\b{re.escape(p.name)}\b", m[3])]
        gone = set(idle[:-OVERHEARD])
        L.diary = [w for i, w in enumerate(L.diary) if i not in gone]

    def once_each(self, old, t):
        """What happened, oldest first. What happened several times in the same words is told once, where it happened last.
        How far a building was hours ago is left out: they are told how far it is now, and two lists of what is missing contradict each other."""
        old = [(a, HOW_FAR.sub("", w) if t - a > .5 and '"' not in w else w) for a, w in old]
        old = list(zip([a for a, _ in old], said_before([w for _, w in old])))
        times, last = {}, {}
        for i, (a, w) in enumerate(old):
            times[w], last[w] = times.get(w, 0) + 1, i
        return [f"- ({self.back(t - a)}{f', {times[w]} times now' if times[w] > 1 else ''}) {w}" for i, (a, w) in enumerate(old) if last[w] == i]

    def mull(self, p, L):
        L.mull, L.aside, L.token = True, False, L.token + 1
        self.digest_due(p, L)
        if self.host:
            self.wonder_what(p, L)

    def wonder_what(self, p, L):
        L.asks += 1
        self.host.spawn(self.ask_one, p, L, L.asks)

    @staticmethod
    def passing(c):
        """Whether this is only a word or a grip in between, after which they go on with what they had in mind."""
        return c["do"] in ("say", "on", *FORCE)

    def at_once(self, p, c):
        """Whether what they chose is over in a moment, so that whatever else has happened can wait for it."""
        if not c or c["do"] not in ("say", *FORCE):
            return False
        who, t = self.named(c["who"]), self.host.now if self.host else p.t
        return c["do"] != "say" or not who or math.dist(self.at(who, t)[:2], self.at(p, t)[:2]) < REACH["normal"]

    def catch_up(self, p, L):
        """Something was said or happened that they haven't thought about yet. In a live world they do so while they go on with what they have begun."""
        if self.host and L.unread and L.gen is not None and not (L.quick or L.mull or L.auto or L.listen or p.wild or p.led or self.driven(p)):
            L.mull = L.aside = True
            self.wonder_what(p, L)

    def ask_again(self, p, L):
        """Their answer is no use, so they are asked once more: about the same things, and about whatever has happened since."""
        L.again, L.asked, L.late = L.just, None, None
        if self.host:
            self.wonder_what(p, L)

    def make_up_mind(self, p):
        """The world has gone as far as it can without p's answer. The others who are still thinking were asked in the meantime."""
        L = self.lives[p.id]
        got = self.model.collect(L.asked)
        if L.late and not self.at_once(p, got):  # something else happened while they were thinking
            if L.late > p.t + .005:
                self.legs[p.id].append([round(p.t, 3), round(L.late, 3), "stand", [round(p.x, 2), round(p.y, 2)], "Making up their mind"])
                p.t = L.late
            self.ask_again(p, L)
            return
        self.apply(p, L, got)
        self.catch_up(p, L)

    def question(self, p, L):
        job = self.act_job(p, L)
        sent = self.model.worded(job)
        L.mark = hashlib.md5((sent[0] + sent[1]).encode()).hexdigest()[:12]
        return job

    def question_aside(self, p, L):
        """The same question for somebody who is still busy: from where they are now, with what they are doing as something to go on with."""
        was, now, held = (p.t, p.x, p.y), self.host.now, L.held
        leg = next((l for l in reversed(self.legs[p.id]) if l[0] <= now), None)
        p.x, p.y, _ = self.at(p, now)
        p.t, L.held = now, {"why": leg[4] if leg and leg[4] else "standing about"}
        try:
            return self.question(p, L)
        finally:
            (p.t, p.x, p.y), L.held = was, held

    def came_of(self, p, L, t, what):
        """For the debug view: what became of the action they chose."""
        if L.act:
            self.log.append({"k": "did", "t": round(t, 3), "who": p.id, "ask": L.act, "text": what})
            L.act = None

    def ask_one(self, p, L, n):
        if self.lives is None or not L.mull or n != L.asks or self.driven(p):
            return
        near_player = self.player is not None and math.hypot(p.x - self.player.x, p.y - self.player.y) < 14
        aside, asked = L.aside, time.time()
        got = self.model.ask([self.question_aside(p, L) if aside else self.question(p, L)], urgent=near_player)[0]
        if not self.host or self.lives is None or self.lives.get(p.id) is not L or not L.mull or n != L.asks or not p.alive or self.driven(p):
            return
        self.host.took(time.time() - asked)
        if L.aside:
            self.apply_aside(p, L, got)
            return self.catch_up(p, L)
        over = aside and got and got["do"] == "on" and not L.held  # what they wanted to go on with is finished by now
        if self.host.now > p.t + .005:
            self.legs[p.id].append([round(p.t, 3), round(self.host.now, 3), "stand", [round(p.x, 2), round(p.y, 2)], "Making up their mind"])
            p.t = self.host.now
        if over or L.late and not L.redo and not self.at_once(p, got):  # something else happened in the meantime. The second time they do what they have chosen, and think about the rest on the way: otherwise nobody gets anywhere while others talk
            L.redo = True
            self.ask_again(p, L)
            return
        self.apply(p, L, got)

    def apply_aside(self, p, L, c):
        """They made up their mind while they were busy. Either they carry on, or they break off now."""
        if self.nonsense(L, c):
            self.ask_again(p, L)
            return
        if c and c["do"] != "on" and not self.new_manner(L, c):
            L.quick = False
            self.hold(p, L, self.host.now)
            return self.apply(p, L, c)
        L.mull = L.urgent = L.late = L.aside = L.redo = False
        self.answered(p, self.host.now)
        if not c:
            self.log.append({"k": "miss", "t": round(self.host.now, 2), "who": p.id})
            return
        self.settle(p, L, c, self.host.now)
        self.aloud(p, L, c, self.host.now)
        self.log.append({"k": "did", "t": round(self.host.now, 3), "who": p.id, "ask": L.mark, "text": "carried on with what they were doing"})

    def settle(self, p, L, c, t):
        """Whatever they decide, what went through their mind stays with them."""
        who = self.named(c["who"])
        self.log.append({"k": "act", "t": round(t, 3), "who": p.id, "ask": L.mark, "do": c["do"], "thought": c["thought"], "args": {k: c[k] for k in ("who", "what", "words", "loud", "hours", "aim", "goal", "remember", "feel") if c.get(k)}})
        if c["thought"]:
            self.log.append({"k": "thought", "t": round(t, 3), "who": p.id, "kind": "act", "cause": "", "thought": c["thought"], "do": c["do"], "with": who.id if who else None, "about": c["what"]})
        if c["aim"]:
            p.aim = c["aim"].rstrip(".")
        elif p.aim and (not self.passing(c) or c["who"] and re.search(rf"\b{re.escape(c['who'])}\b", p.aim)):
            p.aim = ""  # they have moved on. Left standing, it sends them back to ask what has long been answered
        self.set_goal(p, c.get("goal"), t)
        if c["remember"] and not any(alike(c["remember"], m["text"]) for m in p.mem[-12:]):
            self.remember(p, t, c["remember"], 3)
        f = c["feel"]
        if f and self.named(f["who"]) and self.named(f["who"]) is not p and f["by"]:
            self.warm(p, self.named(f["who"]), f["by"], f["why"], t)

    @staticmethod
    def nonsense(L, c):
        """No usable answer to something that has just happened. It is put to them again, but not for ever."""
        L.missed = 0 if c else L.missed + 1
        return bool(L.just) and 0 < L.missed < 3

    def apply(self, p, L, c):
        """They have made up their mind."""
        if self.nonsense(L, c):
            return self.ask_again(p, L)
        L.asked = None
        L.mull = L.urgent = L.late = L.aside = L.redo = False
        if not c:
            self.log.append({"k": "miss", "t": round(p.t, 2), "who": p.id})
            c = {"do": "on" if L.held else "rest", "hours": .5, "who": None, "what": "", "loud": "normal", "thought": "", "aim": "", "remember": "", "feel": None}
        again = self.same_again(p, L, c)
        if (c["do"] == "on" or again) and L.held:
            self.came_of(p, L, p.t, "carried on with what they were doing")
        elif L.held and c["do"] != "say":
            self.came_of(p, L, p.t, "left it unfinished")
        self.settle(p, L, c, p.t)
        L.act = L.mark
        self.aloud(p, L, c, p.t)
        if c["do"] not in GRIPS:
            self.loosen_grip(p, p.t, self.named(c["who"]) if c["do"] == "free" else None)
        if (c["do"] == "on" or again) and L.held:
            self.answered(p, p.t)
            self.resume(p, L, again)
            return
        to = self.named(c["who"]) if c["do"] == "say" else None
        if to and not ((M := self.lives.get(to.id)) and M.listen and p.id in M.listen):  # they are off to talk to somebody else, so whoever spoke to them needn't stand waiting
            self.answered(p, p.t)
        if c["do"] != "say":
            self.answered(p, p.t)
            if L.held:
                self.jot(L, p.t, f"You left off {self.short(L.held['why'])} before it was done.{self.reason(L.held)}")
                self.drop(L)
        if not self.host and c["do"] in LASTING and self.sunrise + 24 - p.t < .5:  # it is nearly a new day, and they start on it then
            L.choice, L.until, L.done = c, self.sunrise + 24 + c["hours"], True
            return
        L.doing, L.gen = c["do"], self.set_out(p, L, c)
        self.turn_at(p, L)

    def aloud(self, p, L, c, t):
        """What somebody says as they set to work. It goes to whoever waits for their answer, else to the one they are doing it to, else to the one who spoke to them last."""
        if not c.get("words"):
            return
        x, y = self.at(p, t)[:2]
        near = lambda q: q and q is not p and q.alive and not q.wild and math.dist(self.at(q, t)[:2], (x, y)) < REACH[c["loud"]]
        waits = next((q for i, M in self.lives.items() if M.listen and p.id in M.listen and near(q := self.by_id(i))), None)
        to, last = self.named(c["who"]), L.heard and t - L.heard[1] < .5 and self.by_id(L.heard[0])
        who = waits or (to if near(to) else None) or (last if near(last) else None)
        holds = self.both_see(p, who, c["words"], t)
        self.deliver(p, who, c["words"], c["loud"], "", passing=t)
        self.jot(L, t, f'You said to {who.name if who else "everyone in earshot"}: "{c["words"]}"{self.with_whom(holds, p)}')

    def same_again(self, p, L, c):
        """Whether they chose the very thing they were just doing, to the same person, and nothing has moved them since."""
        h = L.held
        was = h and h.get("choice")
        if not was or c["do"] not in AGAIN or was["do"] != c["do"] or (c["do"] != "struggle" and self.named(was["who"]) is not self.named(c["who"])):
            return False
        return bool(self.captive(p, p.t)) == (c["do"] == "struggle") and math.hypot(p.x - h["from"][0], p.y - h["from"][1]) <= 1.2

    @staticmethod
    def reason(h):
        """Why they had set out on what was broken off, in their own thoughts. Without it an errand is soon only a walk to somewhere."""
        c = h.get("choice")
        return f" What you thought when you set out: \"{c['thought']}\"" if c and c.get("thought") and c["do"] not in ("rest", "play") else ""

    def drop(self, L):
        if L.held:
            L.held["gen"].close()
            L.held = None

    # ---- things happening to people ---------------------------------------------------------------------------
    def strike(self, p, t, what, urgent=True, line=None, stop=True):
        """p notices something. If it can't wait, they decide what to do about it. stop: they break off what they are doing at once.
        Otherwise, in a live world, they go on with it while they think."""
        if p.wild:
            self.startle(p, t)
            return
        what = capital(what)
        L = self.lives.get(p.id) if self.lives else None
        if self.driven(p) or p.player or self.led(p):
            self.told(p, t, what, line, urgent)
            return
        if p.led and L:  # they notice, but there is nothing they can do until they get there
            L.news.append(what)
            return
        if not L or L.auto and p.age < 5:
            return
        L.news.append(what)
        if not urgent or L.auto or not p.alive:
            return
        L.urgent = L.unread = True
        if L.mull and L.aside and L.quick:  # they are fighting on while they think
            pass
        elif L.mull:
            if self.host or L.asked is not None:
                L.late = max(L.late or 0, t)
            if L.aside and stop:
                self.hold(p, L, t)
                L.aside, L.token = False, L.token + 1
        elif L.listen is not None:
            self.wake(p, L, t)
        elif self.host and not stop and L.gen is not None and not L.quick and not L.held:
            L.mull = L.aside = True
            self.wonder_what(p, L)
        elif not L.quick:
            self.hold(p, L, t)
            L.done = False
            self.mull(p, L)

    def told(self, p, t, what, line, urgent):
        """Something the player notices. The live world shows it."""

    def wake(self, p, L, t):
        """Their waiting is over."""
        L.listen = None
        if t > p.t + .001:
            self.legs[p.id].append([round(p.t, 3), round(t, 3), "talk", [round(p.x, 2), round(p.y, 2)], "Listening"])
            p.t = t
        self.turn_at(p, L)

    def answered(self, q, t):
        """q has spoken or gone on with something else, so nobody has to wait for them any longer."""
        for i, L in self.lives.items():
            if L.listen and q.id in L.listen:
                L.listen.discard(q.id)
                if not L.listen:
                    self.wake(self.by_id(i), L, max(t, self.by_id(i).t))

    @staticmethod
    def split(leg, t, spot):
        """Cut a leg in two at time t."""
        first, rest = [leg[0], round(t, 3), leg[2], leg[3], leg[4]], [round(t, 3), leg[1], leg[2], leg[3], leg[4]]
        q = leg[3]
        if leg[2] == "walk" and len(q) >= 4:
            pts = list(zip(q[::2], q[1::2]))
            seg = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
            d, k = (t - leg[0]) / max(1e-6, leg[1] - leg[0]) * sum(seg), 0
            while k < len(seg) - 1 and d > seg[k]:
                d -= seg[k]
                k += 1
            first[3], rest[3] = [c for w in [*pts[:k + 1], spot] for c in w], [c for w in [spot, *pts[k + 1:]] for c in w]
        return first, rest

    def hold(self, p, L, t):
        """Stop where they are, even halfway along a path, and keep the rest in case they carry on."""
        legs, (x, y, _) = self.legs[p.id], self.at(p, t)
        i = next((n for n in range(len(legs) - 1, -1, -1) if legs[n][0] <= t + 1e-6), None)
        i = -1 if i is None else i
        rest, legs[i + 1:] = legs[i + 1:], []  # what they were only just setting out to do goes too
        if i >= 0 and legs[i][1] > t + .002:
            first, later = self.split(legs[i], t, (round(x, 2), round(y, 2)))
            rest.insert(0, later)
            legs[i:] = [first] if t > first[0] + .001 else []
        if L.gen is not None and not L.held:
            why = rest[0][4] if rest else legs[-1][4] if legs else "standing about"
            L.held = {"gen": L.gen, "rest": rest, "to": (p.x, p.y), "from": (x, y), "why": why, "job": L.job, "doing": L.doing, "choice": L.choice, "until": L.until, "how": (L.manner, L.fights)}
            L.manner = L.fights = None
        if p.t > t:
            p.x, p.y, p.t = x, y, t
        L.gen, L.job = None, ""

    def resume(self, p, L, again=False):
        """Go on with what was broken off, unless they have moved away from it."""
        h, L.held = L.held, None
        if self.captive(p, p.t) and not again or math.hypot(p.x - h["from"][0], p.y - h["from"][1]) > 1.2:
            h["gen"].close()
            self.mull(p, L)
            return
        for l in h["rest"]:
            l = list(l)
            l[0], l[1] = round(p.t, 3), round(p.t + l[1] - l[0], 3) if l[2] == "walk" or again else round(max(p.t + .05, l[1]), 3)
            self.legs[p.id].append(l)
            p.t = l[1]
        p.x, p.y = h["to"]
        L.gen, L.job, L.doing, L.choice, L.until = h["gen"], h["job"], h["doing"], h["choice"], h["until"]
        L.manner, L.fights = h["how"]
        self.turn_at(p, L)
        self.catch_up(p, L)

    # ---- what they are told -------------------------------------------------------------------------------------
    @staticmethod
    def short(why):
        why = why.split(", because")[0].split(", so the")[0]
        return why[:1].lower() + why[1:]

    @staticmethod
    def back(h):
        """How long ago, the way people say it."""
        return "just now" if h < .3 else "half an hour ago" if h < .8 else "an hour ago" if h < 1.6 else f"{round(h)} hours ago" if h < 36 else f"{round(h / 24)} days ago"

    @staticmethod
    def last_meal(p, t):
        """Only worth a word once it has been far too long: people eat without thinking about it."""
        ate = t - (p.fed if p.fed is not None else t)
        return "" if ate < 40 else f" You haven't eaten for {round(ate / 24)} days."

    def look_of(self, p):
        return "badly hurt" if p.health < 30 else "hurt" if p.health < 55 else "a bit weak" if p.health < 75 else "well"

    def brief(self, p, t, close, now=""):
        """Who they are, in as few words as will do, since reading is most of the work for the model."""
        names = {q.id: q.name for q in self.people}
        job = ("child" if p.age < 13 else "young helper") if p.child else p.role
        out = [f"YOU ARE {p.name}, {p.age}, {'girl' if p.child and p.sex == 'f' else 'boy' if p.child else 'woman' if p.sex == 'f' else 'man'}, {job}.{'' if p.race == 'human' else f' You are an {p.race}.' if p.race[0] in 'eo' else f' You are a {p.race}.'}{f' You are {p.nature}.' if p.nature else ''}"]
        fam = ([f"{names[p.partner]} ({'husband' if self.by_id(p.partner).sex == 'm' else 'wife'})"] if p.partner else []) + [f"{names[i]} (parent)" for i in p.parents if self.by_id(i).alive] + [f"{q.name} (your child, {q.age})" for q in self.alive() if p.id in q.parents]
        house = [q.name for q in self.alive() if q.home == p.home and q is not p]
        out.append(f"Family: {', '.join(fam) or 'none living'}. " + ("You have no house yet." if self.level and p.home == 6 else f"You live with {', '.join(house) or 'nobody'}.{self.cramped(p)}" if not p.side else ""))
        if p.story:
            out.append(f"Your life: {p.story}")
        if p.want:
            out.append(self.wish(p, OWN_SECRET.get(p.name, p.secret) if p.secret else ""))
        good = [k for k in ("fighting", "shooting with a bow") if self.fights(p, k) >= .45] + [SKILLS[k] for k in sorted((k for k in p.skills if p.skills[k] >= .45), key=lambda k: -p.skills[k])[:3]]
        if good:
            out.append("You are good at " + ", ".join(good) + ".")
        if some := [k for k in p.trained if .15 <= self.fights(p, k) < .45]:
            out.append("You have some practice in " + " and ".join(some) + ".")
        if p.knows:
            out.append("You know how to: " + "; ".join(TREE[k]["what"] for k in p.knows) + ".")
        if p.clues:
            out.append("Odd things you noticed: " + "; ".join(TREE[k]["clue"] for k in p.clues) + ".")
        if len(p.tongues) > 1 or p.race != "human":
            out.append(f"You speak: {self.spoken(p)}.")
        if p.places:
            out.append(self.known_places(p))
        kin = [q for q in self.alive() if q is not p]
        folk = lambda sex: ", ".join(f"{q.name}{'' if q.race == 'human' else f' ({q.race})'}" for q in kin[:60] if q.age > 2 and q.sex == sex)
        out.append(f"Others here: men and boys {folk('m') or 'none'}; women and girls {folk('f') or 'none'}.")
        ids = {q.id for q in close}
        now = telling(now + " " + " ".join(g["what"] for g in p.goals) + " " + (p.aim or ""))
        rank = lambda m: m["w"] + min(2.4, .8 * len(now & telling(m["text"]))) + (2.5 if set(m["about"]) & ids else 0) - min(3, max(0, self.day - m["t"] / 24) * .08) - (1 if m["old"] else 0)
        mem = []
        worry, meals = p.stores and p.stores[0] < LOW, 0
        for m in sorted(p.mem, key=rank, reverse=True):  # the same thing remembered five times over would fill their whole mind
            if not worry and ABOUT_FOOD.search(m["text"]):  # old worries about food stay in the back of their mind while there is enough
                meals += 1
                if meals > 1:
                    continue
            if len(mem) < (6 if p.digest else 8) and not any(alike(m["text"], q["text"]) for q in mem):
                mem.append(m)
        mem.sort(key=lambda m: (not m["old"], m["t"]))
        out += self.lasting(p) + self.loss_line(p, t)
        if mem:
            out.append("You remember:\n" + "\n".join(f"- ({self.ago(m)}) {m['text']}" for m in mem))
        bonds = sorted(((q, *p.bonds[q.id]) for q in kin if q.id in p.bonds and (q.id in ids or abs(p.bonds[q.id][0]) >= 3)), key=lambda b: (b[0].id not in ids, -abs(b[1])))[:7]
        if bonds:
            out.append("How you feel: " + "; ".join(f"you {self.you(FEEL[f])} {q.name}{' (' + why + ')' if why else ''}" for q, f, why in bonds) + ".")
        return "\n".join(out)

    @staticmethod
    def you(feel):
        return {"hates": "hate", "distrusts": "distrust", "is wary of": "are wary of", "is cool towards": "are cool towards", "is unsure about": "are unsure about", "gets on with": "get on with", "likes": "like", "is fond of": "are fond of", "loves": "love"}.get(feel, feel)

    @staticmethod
    def sort_of(q):
        return q.beast or "goblin" if q.wild else "god" if q.role == "god" else ("boy" if q.sex == "m" else "girl") if q.child else "man" if q.sex == "m" else "woman"

    def choices(self, p, L, t, sees):
        """Everything that is really possible for them now."""
        how = self.captive(p, t)
        if how:
            return ["say", "rest"] + (["struggle"] if how != "down" else []) + (["eat"] if self.fed_for(p) and how != "down" else [])
        s, stages, sky = self.season, [f["stage"] for f in self.fields], self.weather["sky"]
        do = ["say", "go", "rest"]
        if p.hunger > 15 or t - (p.fed if p.fed is not None else t) > 10:
            do.insert(2, "eat")
        if L.held:
            do.insert(0, "on")
        if self.close_by(p, 16, 1):
            do.append("use")
        if sees:
            do += ["join", "hit", "run"] if any(not q.wild for q, *_ in sees) else ["hit", "run"]
            brawl = getattr(self, "brawl", None)
            if brawl and t - brawl[1] < 1.5 and any(q.id in brawl[0] for q, *_ in sees):
                do.append("stop")
            elif any(q.wild and not q.beast or self.captive(q, t) in ("held", "down") for q, *_ in sees):
                do.append("stop")
            if self.pack(p) or p.bag:
                do.append("give")
        do += self.force_choices(p, t, sees) + self.war_choices(p, t, sees) + self.goods_choices(p, t, sees)
        if p.age < 13 or p.child:
            do.append("play")
        if p.age >= 8:
            if 3 in stages or s == 0 and 0 in stages or s < 3 and (1 in stages or 2 in stages) or 5 in stages or not self.fields and p.age >= 13:
                do.append("farm")
            do += ["forage", "fish", "wood", "take"]
            if self.pack(p):
                do.append("put")
            if (self.wood > 6 or any(b.get("stock", 0) > 3 for b in self.buildings if b["p"] < 1)) and (self.site() or p.age >= 13):
                do.append("build")
        if p.age >= 13:
            do += ["hunt", "craft", "watch", "explore", "count"]
            if p.clues:
                do.append("try")
        if p.age >= 8 and any(not p.places[k].get("searched") for _, k in self.ruins_here(p)):
            do.append("search")
        do += [k for k in self.dead_choices(p) if k not in do]
        if p.age >= 13:
            if p.knows or max(p.skills.values()) >= .5 or self.fights(p) >= .45:
                do.append("teach")
            if self.free_to_court(p) and any(self.suits(p, q) for q, *_ in sees):
                do.append("court")
            if L.offer and self.by_id(L.offer).alive:
                do.append("accept")
        if sky in ("storm", "blizzard"):
            do = [k for k in do if k not in ("farm", "forage", "fish", "hunt", "wood", "build", "explore", "carry", "bury", "mine")]
        return do

    def danger_job(self, p, L, t, sees, foes, just, do):
        """What somebody with enemies close by is asked. It holds what matters now, and leaves out the fields, the trees and the furniture."""
        def line(q, x, y):
            doing = self.short(next((l[4] for l in reversed(self.legs[q.id]) if l[0] <= t), "standing about")) if self.legs.get(q.id) else "standing about"
            state = [w for w in (self.look_of(q) if q.health < 75 else "", self.bloody(q), self.plight_seen(q, t), "behind the barred gate, out of reach for blows" if q in foes and self.walled_off(p, q, t) else "") if w]
            return f"{q.name} ({', '.join([self.sort_of(q) if q.wild or not q.side else '', *(['with ' + listed(q.arms)] if q.arms else [] if q.beast else ['no weapon']), *state]).lstrip(', ')}), {max(1, round(math.hypot(x - p.x, y - p.y)))} steps {way(x - p.x, y - p.y)}, {doing if not q.wild else re.sub(rf'\b{p.name}\b', 'you', doing)}"
        self.note_folk(p, t, sees)
        out = [self.brief(p, t, [q for q, *_ in sees[:9]], " ".join(just)), ""]
        out.append("NOW: " + ("" if p.side and self.gate_near(p) else f"You are {self.place_name(p.x, p.y)}{self.whereabouts(p)}. ") + f"You feel {self.look_of(p)}.{self.spirits_line(p, t)} {self.carrying(p, True)}" + (f" Your next step was going to be: {p.aim}." if p.aim else ""))
        mine, theirs, rest = ([line(q, x, y) for q, x, y, _ in sees if f(q)] for f in (lambda q: p.side and q.side == p.side, lambda q: q in foes, lambda q: q not in foes and not (p.side and q.side == p.side)))
        if mine:
            out.append("On your side, where you can see them: " + "; ".join(mine) + ".")
        hidden = [q.name for q in foes if not any(q is o for o, *_ in sees)]
        out.append(("Your enemies" if p.side else "Dangerous animals" if all(q.beast for q in foes) else "Enemies and dangerous animals" if any(q.beast for q in foes) else "Goblins" if all(q.wild for q in foes) else "Attacking you" if not any(q.wild for q in foes) else "Goblins and whoever attacks you") + ": " + ("; ".join(theirs) if theirs else "none that you can see from here") + (f". Close by, but out of your sight: {', '.join(hidden)}" if hidden else "") + ".")
        if rest:
            out.append("Others you see: " + "; ".join(rest[:9]) + ".")
        away = self.out_of_sight(p, t, sees, just)
        out += self.unseen_lines(p, t, sees, away)
        if any(q.wild and not q.beast for q in foes):
            out.append(ABOUT)
        out += [BEASTS[k]["about"] for k in dict.fromkeys(q.beast for q in foes if q.beast)]
        if not p.side:
            out += self.known_lines(p, t, sees, just)
        old, new = [], list(just)
        for a, w in reversed(L.diary):
            if w in new:
                new.remove(w)
            else:
                old.insert(0, (a, w))
        old = [*L.past[-MANY:], *old]
        if old:
            out.append("TODAY SO FAR:\n" + "\n".join(self.once_each(old, t)))
        if just:
            out.append("JUST NOW:\n" + "\n".join(f"- {w}" for w in said_before([w for _, w in old] + just)[len(old):]))
        if L.held:
            out.append(f"You were in the middle of {self.short(L.held['why'])}.{self.reason(L.held)}")
        if p.goals:  # nobody makes plans for the week with an enemy in front of them
            out.append(self.aims_of(p, t, []))
        out += self.beast_news(p, t, sees) + self.force_news(p, t) + self.war_news(p, t, do) + self.dead_news(p, t, do)
        first = [k for k in ("say", "go", "join", "on", *FORCE, "take", "give") if k in do]
        can = self.targets(p, t, sees, do, [q for q, _ in away])
        out.append(self.target_lines(can, first, CALLED))
        out.append("Your choices now: " + ", ".join(CALLED.get(k, k) for k in first) + EVERYDAY + ", ".join(CALLED.get(k, k) for k in do if k not in first) + "." + self.ref() + "\nKIND:act")
        return ANIMAL if all(q.beast for q in foes) else DANGER if p.side or any(q.wild for q in foes) else ATTACKED, "\n".join(out), "none", self.checker(p, sees, can, do)

    def act_job(self, p, L):
        t = p.t
        self.nibble(p, t)
        sees = sorted(self.near(p.x, p.y, t, 24, (p.id,)), key=lambda q: math.hypot(q[1] - p.x, q[2] - p.y))
        for n in L.news:
            self.jot(L, t, n)
        self.fade_talk(p, L)
        just = L.just = [*L.again, *L.news]
        L.news, L.again, L.unread = [], (), False
        self.look(p, p.x, p.y, t)  # whatever they are told they can see, they know
        do = self.choices(p, L, t, sees)
        foes = self.enemies(p, t)
        if foes and p.age >= 13 and not self.captive(p, t):
            return self.danger_job(p, L, t, sees, foes, just, do)
        se, d, stages = self.season, self.day % 24 + 1, [f["stage"] for f in self.fields]
        doing = lambda q: re.sub(rf"\b(with|for|to|join) {re.escape(p.name)}\b(?!')", r"\1 you", self.short(next((l[4] for l in reversed(self.legs[q.id]) if l[0] <= t), "standing about"))) if self.legs.get(q.id) else "standing about"
        out = [self.brief(p, t, [q for q, *_ in sees[:9]], " ".join(just)), ""]
        land = [w for ok, w in ((3 in stages, f"{stages.count(3)} ripe plots to harvest"), (se == 0 and 0 in stages, f"{stages.count(0)} bare plots to sow"), (1 in stages or 2 in stages, "crops growing"), (5 in stages, f"{stages.count(5)} plots of stubble to clear")) if ok]
        # Only the work right in front of them, or it reads like an order and everybody drops what they are doing for it
        off = lambda b: math.hypot(max(b["x"] - p.x, 0, p.x - b["x"] - b["w"]), max(b["y"] - p.y, 0, p.y - b["y"] - b["d"]))  # to its closest edge, since a castle is large
        sites = [b for b in self.buildings if b["p"] < 1 and (b["id"] == p.site or off(b) < 10)]
        if all(math.hypot(f["x"] - p.x, f["y"] - p.y) > 14 for f in self.fields):
            land = [] if self.fields or p.age < 13 else ["none yet. Anybody can mark one out on open ground (farm)"]
        elif self.fields:
            land = self.plots_near(p)
        building = "Being built: " + "; ".join(f"{b['kind']} {b['id']}{' (designed by ' + ('you' if b['by'] == p.id else self.by_id(b['by']).name) + ')' if b.get('plan') else ''}, {round(b['p'] * 100)}% done, {self.how_far(b)}, {self.timber_for(b)}, {max(1, round(off(b)))} steps from you" for b in sites) + "." if sites else ""
        out.append(f"NOW: day {d} of 24 of {SEASONS[se]}. {self.weather['sky'].capitalize()}, {self.weather['temp']} degrees. {'The fields: ' + '; '.join(land) + '. ' if land else ''}Firewood and timber: {'almost none' if self.wood < 12 else 'some' if self.wood < 50 else 'plenty'}. {building}"
                   + (f" Food is running short: the granary was down to {p.stores[0]} days of it when you last heard." if p.stores and p.stores[0] < LOW else ""))
        fed = self.last_meal(p, t)
        out.append(f"You are {self.place_name(p.x, p.y)}{self.whereabouts(p)}. You feel {'ill' if p.ill else self.look_of(p)}{', and very hungry' if p.hunger > 45 else ', and hungry' if p.hunger > 15 else ''}.{fed}{self.spirits_line(p, t)} {self.carrying(p, True)}" + (f" Your next step was going to be: {p.aim}." if p.aim else ""))
        out.append("You see: " + ("; ".join(f"{q.name} ({self.sort_of(q)}{'' if q.wild else f', {q.age}'}{', ' + self.look_of(q) if q.health < 55 else ''}{', ' + w if (w := self.plight_seen(q, t)) else ''}{self.in_arms(q)}), {max(1, round(math.hypot(x - p.x, y - p.y)))} steps {way(x - p.x, y - p.y)}, {doing(q)}" for q, x, y, _ in sees[:9]) + (f"; and {len(sees) - 9} more people" if len(sees) > 9 else "") if sees else "nobody") + ".")
        self.note_folk(p, t, sees)
        away = self.out_of_sight(p, t, sees, just)
        out += self.unseen_lines(p, t, sees, away)
        if any(q.wild for q, *_ in sees) or "oblin" in " ".join(just):
            out.append(ABOUT)
        out += self.known_lines(p, t, sees, just)
        out += self.force_news(p, t) + self.war_news(p, t, do) + self.dead_news(p, t, do) + self.ruin_news(p, t, do) + self.goods_news(p, t, do)
        out += self.around(p, t)
        out += self.block_lines(p, sites, [w for w in [*(w for _, w in L.diary[-6:]), *just] if '"' in w])
        near = self.close_by(p)
        if near:
            out.append("Close to you: " + "; ".join(f"{k} ({v})" for k, v in near.items()) + ".")
        old, new = [], list(just)
        for a, w in reversed(L.diary):
            if w in new:
                new.remove(w)
            else:
                old.insert(0, (a, w))
        old = [*L.past[-MANY:], *old]
        if old:
            out.append("TODAY SO FAR:\n" + "\n".join(self.once_each(old, t)))
        if just:
            out.append("JUST NOW:\n" + "\n".join(f"- {w}" for w in self.seen_of(sites, said_before([w for _, w in old] + just)[len(old):])))
        if L.held:
            out.append(f"You were in the middle of {self.short(L.held['why'])}.{self.reason(L.held)}")
        if L.offer:
            out.append(f"{self.by_id(L.offer).name} has asked you to share a home and a life, and is waiting for an answer.")
        out.append(self.aims_of(p, t, list(dict.fromkeys(m[1] for w in just if (m := re.match(r"(\w+) (?:quietly )?(?:says|shouts) to (?:you|everyone):", w))))))
        can = self.targets(p, t, sees, do, [q for q, _ in away])
        out.append(self.target_lines(can, do, CALLED))
        out.append("Your choices now: " + ", ".join(CALLED.get(k, k) for k in do) + "." + self.ref() + "\nKIND:act")
        return DRIVE, "\n".join(out), "none", self.checker(p, sees, can, do)

    def checker(self, p, sees, can, do):
        """Looks at what they chose. Whatever can't be done is turned down with the reason. The scripts of the test cases name things the way people do."""
        mine, tries, asked = [dict(g) for g in p.goals], [], set()

        def sure(what):
            """Whether they have been asked about this before. Everybody is asked once, and never when it could cost them their turn."""
            if what in asked or len(tries) > 2:
                return True
            asked.add(what)
            return False
        def check(d):
            if d.get("script"):
                return self.check_act(self.goblin_meant(d, sees, p), do)
            got = self.read_target(p, d, can, do, CALLED)
            tries.append(1)
            got = got if isinstance(got, No) else self.check_act(got, do)
            if got and not isinstance(got, No) and can.foes and got["do"] in ("hit", "shoot", "kill") and got["who"] in can.friends and not sure(got["who"]):  # small models name the friend they want to help
                return No(f"{got['who']} is not attacking you. You are up against {" and ".join(can.foes[:4])}. If you want to help {got['who']}, the target is the one you want to stop. If you really want to attack {got['who']}, choose it again.")
            if got and not isinstance(got, No):
                got["goal"], no = goals.changes(d, mine)
                no = no or next((w for c in got["goal"] if (w := self.no_reason(c, mine))), "")
                if no and not can.foes:  # in a fight nobody is asked about their plans
                    if not sure("goal"):
                        return No(no)
                    got["goal"] = [{**c, "sure": True} for c in got["goal"]]
            return got
        return check

    def check_act(self, d, do):
        if d.get("do") in MEANT:
            d = {**d, "do": MEANT[d["do"]]}
        if d.get("do") not in do:
            return None
        try:
            hours = max(.25, min(4, float(d.get("hours"))))
        except (TypeError, ValueError):
            hours = 1.0
        f, what = d.get("feel"), text(d.get("what"), 400)
        if d["do"] in ("say", "court"):
            what = text(spoken(d.get("what")), 400)
            if not what:
                return None
        words = text(spoken(d.get("words")), 200) if d.get("words") and d["do"] not in ("say", "court") else ""
        who = d["who"] if isinstance(d.get("who"), str) else None
        if d["do"] in NEEDS_WHO and not self.named(who):
            return None
        try:
            feel = {"who": f["who"], "by": max(-2, min(2, int(f["by"]))), "why": text(f.get("why"), 120)} if isinstance(f, dict) and isinstance(f.get("who"), str) else None
        except (TypeError, ValueError, KeyError):
            feel = None
        return {"do": d["do"], "who": who, "what": what, "loud": d.get("loud") if d.get("loud") in REACH else "normal", "hours": hours, "thought": text(d.get("thought"), 300),
                "aim": text(d.get("aim"), 120), "goal": goals.changes(d)[0], "remember": text(d.get("remember"), 240), "feel": feel, **({"words": words} if words else {}), **({"target": d["target"]} if d.get("target") else {}), **({"ref": d["ref"]} if d.get("ref") else {})}

    # ---- carrying it out ------------------------------------------------------------------------------------------
    def pause(self, p, hours, act, why):
        """Stay put for a while."""
        if hours > 0:
            self.legs[p.id].append([round(p.t, 3), round(p.t + hours, 3), act, [round(p.x, 2), round(p.y, 2)], why])
            p.t += hours
            yield

    def beside_person(self, x, y):
        for dx, dy in ((1.1, 0), (-1.1, 0), (0, 1.1), (0, -1.1)):
            if self.cost[int(y + dy)][max(0, min(len(self.cost[0]) - 1, int(x + dx)))]:
                return x + dx, y + dy
        return x, y

    def paths_meet(self, p, q, far):
        """Where to head for so as to reach q soonest: the first point on q's way that p can be at in time, or else where q is going."""
        pace, t = self.speed_of(p), p.t
        while True:
            x, y, act = self.at(q, t)
            if act != "walk" or t >= q.t or math.hypot(x - p.x, y - p.y) - far <= pace * (t - p.t):
                return x, y
            t += .02

    def walk_up(self, p, q, far, why):
        """Walk until q is close enough. They are looked for by sight, then at home, then at the fire."""
        looked, p.looked, hint = [], [], p.__dict__.pop("hint", None)
        while self.yours_now(q):  # the player moves about freely, so keep heading for wherever they are now
            x, y, act = self.at(q, p.t)
            if not q.alive or p.t > self.sunrise + 23.5 and not self.host:
                return None
            if math.hypot(x - p.x, y - p.y) <= far and self.clear(p.x, p.y, x, y):
                return act
            if not (yield from self.trot(p, q, far, why)):
                return None
        spots = None if q.wild else self.where_to_look(p, q, hint)
        for _ in range(40):
            x, y, act = self.at(q, p.t)
            d = math.hypot(x - p.x, y - p.y)
            if d <= far and self.clear(p.x, p.y, x, y):
                return act
            if d < 40 and self.clear(p.x, p.y, x, y) or d < 3:
                if q.wild:
                    p.last_seen, looked = {**p.last_seen, q.id: (x, y, p.t)}, []
                if act == "walk" and not self.yours_now(q):
                    x, y = self.paths_meet(p, q, far)
                if not (yield from self.steps(p, self.beside_person(x, y), p.haste, why)):  # a few steps, then look where they are now
                    return None
            elif q.wild:  # nobody knows where it would be, only where they saw it last
                spot = p.last_seen.get(q.id)
                if looked or not spot or p.t - spot[2] > 1 or not (yield from self.look_there(p, q, spot[:2], f"Looking for {q.name}")):
                    return None
                looked.append(1)
            elif spots:  # where they were told, where they saw or heard them last, at home, by the fire
                spot, where = spots.pop(0)
                p.looked = [*p.looked, where]
                if math.dist(spot, (p.x, p.y)) < 24 and self.clear(p.x, p.y, *spot):  # one look is enough
                    continue
                yield from self.look_there(p, q, spot, f"Looking for {q.name}")
            elif not looked:  # they know roughly where everybody works, so that is where they look last
                looked.append(1)
                p.looked = [*p.looked, "around where they usually work"]
                a, m = self.r.uniform(0, math.tau), self.r.uniform(3, 9)
                can = self.reachable()
                spot = next((s for k in range(8) if (int((s := (x + math.cos(a + k) * m, y + math.sin(a + k) * m))[0]), int(s[1])) in can), None)
                if not spot:
                    return None
                yield from self.look_there(p, q, spot, f"Looking for {q.name}")
            else:
                return None
        return None

    def beat(self):
        """About a second for whoever is watching, in village hours."""
        return .04

    def trot(self, p, q, gap, why):
        """Follow the player for about a second, at the player's own pace."""
        x, y, _ = self.at(q, p.t)
        d, beat, t = math.hypot(x - p.x, y - p.y), self.beat(), p.t
        if d <= gap and self.clear(p.x, p.y, x, y):
            yield from self.pause(p, beat, "stand", f"With {q.name}")
            return True
        legs, old = self.legs[p.id], p.haste
        n, p.haste = len(legs), max(1, (4.6 if d > 8 else 3) * .9 / (30 * beat)) / self.hurry(p)
        walk = self.go(p, *self.beside_person(x, y), why)
        try:
            next(walk)
        except StopIteration as e:  # already there, or no way to get there
            if e.value:
                yield from self.pause(p, beat, "stand", f"With {q.name}")
            return e.value
        finally:
            p.haste = old
        end = t + beat * (3 if d > 25 else 1)
        if p.t > end + .002 and len(legs) > n:
            x, y, _ = self.at(p, end)
            legs[n:] = [self.split(legs[n], end, (round(x, 2), round(y, 2)))[0]]
            p.x, p.y, p.t = x, y, end
            walk.close()
            yield
        else:
            yield
            yield from walk
        return True

    def yours_now(self, q):
        return q.player or self.driven(q)

    def carry_out(self, p, L, c):
        do, who, end = c["do"], self.named(c["who"]), p.t + c["hours"] if self.host else min(p.t + c["hours"], self.sunrise + 24)
        if do in NEEDS_WHO and (not who or who is p or not who.alive):
            yield from self.pause(p, .05, "stand", "Looking around")
            return f"{who.name if who and who is not p else 'That person'} isn't there."
        if self.captive(p, p.t) and do not in ("say", "rest", "struggle", "eat"):
            yield from self.pause(p, .05, "stand", "Not able to move")
            return f"You couldn't do that: you are {self.plight(p, p.t)}."
        if do == "farm" and p.age >= 13 and (c.get("ref") == ["new"] if c.get("target") else not self.fields or re.search(r"\bmark(ing)?( \w+)?( out)?\b|\b(new|another) field\b", (c["what"] or "").lower())):  # a field begins with marking it out
            spot = re.search(r"\b(beside|next to|near|by|at|in|on|around|behind|across)\b.+|\b\d+ steps.+", (c["what"] or "").lower())
            return (yield from self.labour(p, L, "build", end, "a new field" + (f" {'' if spot[1] else 'at '}{spot[0]}" if spot else "")))
        if do in WORK and do != "watch":
            p.anew = do == "build" and c.get("ref") == ["new"]  # they said themselves that it is to be a new one
            return (yield from self.labour(p, L, self.right_job(do, c["what"]), end, c["what"]))
        t = p.t
        how = yield from getattr(self, "act_" + do)(p, L, c, who, end)
        if p.t <= t:  # nothing is over before it began, or they would be asked again and again in the same instant
            yield from self.pause(p, .05, "stand", "Looking around")
        return how

    def timber_for(self, b):
        """Whether anybody has to cut wood for it. Builders fetch from the woodpile by themselves."""
        need = sum({"wall": 1.0, "floor": .4, "roof": .5, "item": 3.0}[j[0]] for j in b["todo"])
        have = self.wood + b.get("stock", 0)
        both = "timber and stone" if (b.get("plan") or {}).get("form") == "castle" else "timber cut"
        return f"with enough {both} already for all of it, which the builders carry over as they go" if have >= need * 1.2 + 6 else f"with timber cut already for about {int(have / need * 100)}% of what is missing" if have > 8 else "with no timber left for it"

    def labour(self, p, L, job, end, why):
        """Work until the time is up or there is nothing left to do."""
        L.job, t, n, p.haul = job, p.t, 0, {}
        if job == "mine" and self.room(p) < 1:
            L.job = ""
            yield from self.pause(p, .05, "stand", "Checking their load")
            return "You can't carry any more, so you would have to leave the iron behind."
        if job in ("forage", "fish") and self.room(p) < .3:
            L.job = ""
            yield from self.pause(p, .05, "stand", "Checking their load")
            return "You can't carry any more, so there is no point in gathering food. Put some of it in the granary, eat it or give it away first."
        words, laid, p.did_what, p.part, p.only = (why or "").lower(), "", [], None, None
        if job == "explore":  # somewhere they have only heard of
            p.aimed = {"place": next((k for k, q in p.places.items() if q["by"] and k.lower() in words), None)}
        no = self.aim_at(p, job, words) if job in ("farm", "forage", "fish", "wood", "hunt", "mine") and not words.startswith("helping ") else self.no_metal(p, words) if job == "craft" else ""
        if job == "build" and not words.startswith("helping "):
            no, new = self.plan_site(p, words)
            old = None if no or new else self.buildings[p.site]
            if new:
                other = next((q for i, (k, t0) in self.drawing.items() if k == new["kind"] and new["form"] == "castle" and i != p.id and p.t - t0 < 3 and (q := self.by_id(i)).alive), None)
                if other:  # one castle is drawn up by one person
                    L.job = ""
                    yield from self.pause(p, .1, "stand", "Waiting for the plan")
                    return f"{other.name} is working out what the {new['kind']} should be like right now. It isn't marked out yet, so nobody can work on it."
                self.drawing = {**self.drawing, p.id: (new["kind"], p.t)}
                drawn = yield from self.draw_up(p, L, new["kind"], why, new["at"], new["form"])
                self.drawing = {i: q for i, q in self.drawing.items() if i != p.id}
                no = self.start_site(p, new, drawn)
                if not no and new["form"] != "field" and (changed := self.buildings[p.site].pop("changed", "")):
                    laid = changed + " "
                if not no and new["form"] == "field":  # what comes next is clearing it
                    job, laid = "farm", f"You marked out a new field, {p.laid}. "
                    L.job, p.aimed = job, {"at": (self.fields[-1]["x"], self.fields[-1]["y"]), "do": "clear"}
            elif old:
                if not old.get("by") and form_of(old["kind"]) == "house" and not old.get("placed") and p.age >= 13:  # it was only talked about so far, so the first builder decides what it will be like
                    self.redraw(p, old, (yield from self.draw_up(p, L, old["kind"], why, None, "house")))
                b = self.buildings[p.site]
                p.part, no = self.part_of(words), self.pick_blocks(p, b, words)
                if not no and not p.part and not p.only:  # they named no part now, but their own goal for this building does
                    aims = [self.part_of(g["what"].lower()) for g in reversed(p.goals) if b["kind"].split()[-1] in g["what"].lower() and not re.search(r"\bfinish|\bwhole\b|\ball of\b", g["what"].lower())]
                    p.part = next((a for a in aims if a and any(j[0] == a[0] for j in b["todo"])), None)
        if no:
            L.job = ""
            yield from self.pause(p, .05, "stand", "Thinking about where to build" if job == "build" else "Looking around")
            return no
        end, t = max(end, p.t + 1) if job == "build" or laid else end, p.t
        mine = getattr(p, "only", None) if job == "build" else (p.aimed or {}).get("only")
        if mine:  # whatever they chose by number gets done, as long as it isn't more than half a day's work
            end = max(end, p.t + min(6, .8 + len(mine) * {"build": .4, "wood": 3}.get(job, 1.2)))
            if job in ("wood", "forage", "mine"):  # the way there comes on top
                o = self.objects[mine[0]]
                end += min(6, 2.2 * math.hypot(o["x"] - p.x, o["y"] - p.y) / self.speed_of(p))
        low = "that's what they decided on"
        while p.t < end - .2:
            stages = [f["stage"] for i, f in enumerate(self.fields) if i not in self.claimed]  # what others are at isn't free
            kind = ("harvest" if 3 in stages else "plant" if self.season == 0 and 0 in stages else "clear" if self.season == 0 and 5 in stages else "tend" if (1 in stages or 2 in stages) and self.season < 3 else "clear") if job == "farm" else job
            if job == "farm" and (p.aimed or {}).get("do"):
                kind = p.aimed["do"]
            if job == "farm" and (plots := self.plots_left(p)) is not None:
                plots = [i for i in plots if i not in self.claimed]
                if not plots:
                    break
                kind = NEEDS[self.fields[plots[0]]["stage"]]
            before = p.t
            if kind == "try" and p.plan is None:
                p.plan = {"do": "try", "who": None, "about": why or "", "until": self.day, "tries": 0}
            if not (yield from getattr(self, "do_" + kind)(p, max(end, p.t + (6.2 if job == "hunt" else 1 if job == "explore" else .6 if words.startswith("helping ") else .25 if job in ("craft", "mine", "fish") else 1.5)) if not n else end, low)):
                break
            self.practise(p, kind, p.t)
            n += 1
            if p.t <= before or job in ("fish", "try", "mine") or "dragged" in (p.haul or {}):
                break
        if job == "try":
            p.plan = None
        only = list((p.aimed or {}).get("only") or ())
        L.job, p.aimed, did = "", None, self.what_was_done(p)
        doing = "making things by hand" if job == "craft" and not self.workbench(p) else WORK[job]
        some = " ".join("You " + how + " " + self.listed(q) + "." for how, q in did.items())
        if job == "build" and p.site is not None and p.site < len(self.buildings):
            b = self.buildings[p.site]
            some += f" The {b['kind']} is " + ("finished." if b["p"] >= 1 else f"{round(b['p'] * 100)}% done, {self.how_far(b)}.") + (f" {self.before_roof(b)}" if (p.part or [0])[0] == "roof" and self.before_roof(b) else "")
        p.part = p.only = None
        if n:
            return laid + f"You spent {self.lasted(p.t - t)} {doing}." + (" " + some.strip() if some else "") + (self.make(p, why, p.t - t) if job == "craft" else self.brought(p) if job in ("forage", "fish", "hunt", "mine") else "")
        if p.t < t + .05:
            yield from self.pause(p, .1, "stand", "Looking for something to do")
        if job == "build" and self.wood < 8:
            return "There is no timber left to build with. Somebody has to cut wood first."
        return laid + (job == "wood" and self.why_not(only) or job == "farm" and self.why_no_plot(only) or job == "build" and self.why_no_block(p) or f"You tried {doing}, but there was nothing you could do.")

    def arrived(self, p, name):
        """Where they are after a walk. A thing on the land or a building site isn't named by the place around it, so it is said that they reached it."""
        at = self.place_name(p.x, p.y)
        return f"You are standing at it now, {at}." if re.search(r"[a-z] \d+$", name) and bare(name) not in at else f"You are now {at}."

    def why_no_plot(self, only):
        """What was wrong with the plots somebody named, or with all of them if they named none."""
        if not self.fields:
            return "There is no field yet. Somebody has to start one first."
        named = [i for i in (only or range(len(self.fields))) if self.fields[i]["stage"] in NEEDS and (self.fields[i]["stage"] or self.season == 0)]
        if not named:
            return "No plot needs any work at the moment."
        if all(i in self.claimed for i in named):
            return (f"Plot {in_order([i + 1 for i in named])}" if only else "Every plot that needs work") + (" is being worked on by somebody else, or was" if len(named) == 1 or not only else " are being worked on by others, or were") + " seen to today."
        return ""

    def why_not(self, only):
        """What was wrong with the trees somebody named."""
        out = []
        for i in only[:3]:
            tree = f"{self.objects[i]['k']} {i + 1}"  # the number they know it by
            out.append(f"{tree[0].upper()}{tree[1:]} has been felled already." if self.changed.get(i) in ("tree stump", "gone") else f"Somebody else is already cutting {tree}." if i in self.taken else f"You found no way to get to {tree}.")
        return " ".join(out)

    @staticmethod
    def listed(q, most=4):
        """2 oaks and a birch"""
        def some(k, n):
            if n == 1:
                return f"{'an' if k[0] in 'aeio' else 'a'} {k}"
            head, of, rest = k.partition(" of ")
            if head in ("sheep", "deer", "fish"):
                return f"{n} {k}"
            return f"{n} {head[:-1] + 'ie' if head.endswith('rry') else head}{'es' if head.endswith(('sh', 'ch')) else 's'}{of}{rest}"
        w = [some(k, n) for k, n in sorted(q.items(), key=lambda q: -q[1])[:most]]
        return " and ".join(([", ".join(w[:-1])] if w[:-1] else []) + w[-1:])

    def act_on(self, p, L, c, who, end):
        yield from self.pause(p, .1, "stand", "Standing about")

    @staticmethod
    def gone(who):
        return f"{who.name} is dead." if who.left is None else f"{who.name} isn't in the village at the moment."

    def act_say(self, p, L, c, who, end):
        loud, far = c["loud"], REACH[c["loud"]]
        if who is p:
            who = None
        if who and not who.alive:
            yield from self.pause(p, .02, "stand", "Standing about")
            return self.gone(who)
        if who and self.captive(p, p.t):  # they can't walk over, but they can raise their voice
            x, y, _ = self.at(who, p.t)
            loud = loud if math.hypot(x - p.x, y - p.y) < far - .3 and self.clear(p.x, p.y, x, y) else "shout"
        elif who:
            how = yield from self.walk_up(p, who, min(4.0, far - .2) if loud != "shout" else 28, f"Going over to talk to {who.name}")
            if not how:
                return f"You wanted to talk to {who.name} but couldn't find them.{self.not_found(p, who)}"
            if how == "sleep" and loud != "shout":
                return f"{who.name} is asleep."
        L.quick = True  # nothing interrupts them while they speak, only on the way there
        long, how = .015 + .0004 * len(c["what"]), ("Shouting to " if loud == "shout" else "Talking with " if who else "Speaking to ") + (who.name if who else "everyone in earshot")
        now = min(long, self.beat() * .3) if self.host else long  # with somebody watching, the words are heard as soon as they start speaking
        yield from self.pause(p, now, "talk", how)
        holds = self.both_see(p, who, c["what"], p.t)
        asked = self.deliver(p, who, c["what"], loud, c["thought"])
        g = p.goals[-1] if p.goals and any(x["change"] == "new" for x in c.get("goal") or ()) else None
        if g and g["for"] and (q := self.named(g["for"])) in asked and not c["what"].endswith("?"):
            self.gave_word(p, q, c["what"], p.t, g)
        yield from self.pause(p, min(long - now, self.beat() * 4) if self.host else 0, "talk", how)
        waiting = {q.id for q in asked if self.yours_now(q) and (q is who or len(asked) == 1) or (M := self.lives.get(q.id)) and (M.mull or M.urgent)}
        if waiting and not L.unread:  # there may be something waiting for them already
            L.listen = waiting
            yield
        return f'You said to {who.name if who else "everyone in earshot"}: "{c["what"]}"{f" {who.name} doesn't understand you." if who and who.wild else ""}{self.with_whom(holds, p)}{f" You pointed at {thing[0]}." if (thing := self.points_out(p, c["what"])) else ""}'

    def both_see(self, p, who, words, t):
        """Who has the thing they talk about, if they are close enough to see it on each other."""
        return self.who_holds(p, who, words) if who and not who.wild and math.dist(self.at(who, t)[:2], (p.x, p.y)) < 12 else []

    @staticmethod
    def with_whom(holds, me):
        """The sentence that says so, for one of the two."""
        return "".join(f" The {k} is with {'you' if o is me else o.name}." for k, o in holds)

    def deliver(self, p, who, words, loud, thought="", passing=None):
        """The words reach whoever is close enough. Those they are meant for break off and decide what to do.
        passing: the moment, if they are said while doing something else. Nobody leaves their work for those, unless they were waiting for an answer or it is a shout."""
        t, x, y = p.t, p.x, p.y
        if passing is not None:
            t, (x, y) = passing, self.at(p, passing)[:2]
        halts = lambda q: passing is None or loud == "shout" or self.yours_now(q) or (M := self.lives.get(q.id)) and bool(M.listen) and p.id in M.listen
        far, holds = REACH[loud], self.both_see(p, who, words, t)
        if loud == "shout":
            heard = [q for q in self.alive() if q is not p and not q.infant and math.hypot((a := self.at(q, t))[0] - x, a[1] - y) < (far if a[2] != "sleep" else 12)]
        else:
            heard = [q for q, *_ in self.near(x, y, t, far, (p.id,))]
        heard = [q for q in heard if q.age >= 4 and not q.wild]
        aim = [who] if who else heard
        rest = [q for q in aim if q is not p] or heard
        tongue = max(p.tongues, key=lambda k: (p.tongues[k] >= .3) * min(p.tongues[k], sum(q.tongues.get(k, 0) for q in rest) / len(rest)) + p.tongues[k] * .05) if rest else self.own(p)
        dist = lambda q: math.hypot((a := self.at(q, t))[0] - x, a[1] - y)
        asked = [who] if who in heard else [] if who else sorted((q for q in heard if self.yours_now(q) or (M := self.lives.get(q.id)) and not M.auto), key=dist)[:12 if self.yours_now(p) else 6]
        c = self.conversation(p, who, asked, t)
        row = {"t": round(max(c["t"], t - .015 - .0004 * len(words)), 4), "who": p.id, "say": words, "thought": thought, "in": tongue}
        got, names, spot = {}, {q.name: q for q in self.people}, self.points_at(p, words, t)
        thing = self.points_out(p, words)
        for q in heard:
            self.heard_from(q, p, t)
            if finger := self.follow_finger(p, q, spot, t):
                self.strike(q, t, finger, False)
            if thing and self.can_follow(p, q, thing, t):
                self.strike(q, t, f"{p.name} points at {thing[0]}.", False)
            level = q.tongues.get(tongue, 0)
            got[q.id] = hears(words, tongue, level, self.names_known())
            verb = {"quiet": "quietly says", "normal": "says", "shout": "shouts"}[loud]
            L = self.lives.get(q.id)
            tired = False
            if L and q is who:
                L.heard = p.id, t
            if L and q in asked:
                L.spoken = [s for s in L.spoken if t - s < 1.5] + ([] if self.yours_now(p) else [t])
                tired = len(L.spoken) > 9 and not self.yours_now(p)  # nobody talks for ever, but the player is always heard
            self.strike(q, t, f'{p.name} {verb} to {"you" if q is who else who.name if who else "everyone"}: "{got[q.id]}"' + (self.with_whom(holds, q) if q is who and got[q.id] == words else ""), q in asked and not tired and halts(q), {"who": p.id, "to": who.id if who else None, "say": got[q.id], "loud": loud, "thought": thought, "in": tongue if got[q.id] != words else None}, stop=q is who)
            self.pick_up(q, tongue, .012, t)
            if level >= .7:
                self.word_of(p, q, got[q.id], t, names)
            if level >= .5:
                for k in list(p.places):
                    if k in words.lower() or k == HUM and re.search(r"\bhum", words.lower()) and self.knows_hum(p):
                        self.tell_place(p, q, k)
        if any(v != words for v in got.values()):
            row["got"], row["raw"] = {k: v for k, v in got.items() if v != words}, hears(words, tongue, 0, self.names_known())
        c["lines"].append(row)
        c["t1"] = t + .03
        c["heard"] |= {q.id for q in heard}
        c["who"] += [q.id for q in [p, *asked] if q.id not in c["who"]]
        self.answered(p, t)
        return asked

    def conversation(self, p, who, asked, t):
        """Words spoken close together, in one place, by people who are talking to each other, make one conversation."""
        for c in self.convs:
            if t - c["t1"] < .6 and math.hypot(c["at"][0] - p.x, c["at"][1] - p.y) < 14 and (p.id in c["who"] or who and who.id in c["who"]):
                return c
        self.begun = getattr(self, "begun", 0) + 1
        c = {"n": self.begun, "t": max(self.piece["t0"] if self.piece else self.sunrise, t - .1), "t1": t, "at": [round(p.x, 1), round(p.y, 1)], "who": [p.id], "heard": set(), "lines": []}
        self.convs.append(c)
        return c

    def close_talks(self, now):
        for c in [c for c in self.convs if now - c["t1"] > .6]:
            self.convs.remove(c)
            self.talk_count += 1
            self.log.append({"k": "talk", "t": round(c["lines"][0]["t"], 3), "t1": round(c["t1"], 3), "at": c["at"], "kind": "gathering" if len(c["who"]) > 3 else "talk", "about": "", "who": c["who"], "heard": sorted(c["heard"] - set(c["who"])), "lines": c["lines"], "after": []})

    def act_join(self, p, L, c, who, end):
        M, long = self.lives.get(who.id), end - p.t
        if self.goes_with(who, p):  # two people who follow each other get nowhere
            yield from self.pause(p, .05, "stand", f"Standing with {who.name}")
            return f"{who.name} is going along with you already: they go where you go and help with what you do. Neither of you has begun anything yet."
        if M and M.job == "build" and who.site is not None and self.buildings[who.site]["p"] < 1 and p.age >= 8 and not any(q.grip for q in self.alive()):  # straight to the site, since builders walk to and fro
            p.site, b = who.site, self.buildings[who.site]
            L.job = "build"
            got = yield from self.labour(p, L, "build", p.t + max(long, 1), f"helping {who.name}")
            L.job = ""
            if not got.startswith("You spent"):  # there was nothing to lend a hand with
                return got
            return f"You helped {who.name} build the {b['kind']}. " + got.replace("You spent", "It took you", 1).replace(" building.", ".", 1)
        if not (yield from self.walk_up(p, who, 5, f"Going over to join {who.name}")):
            return f"You couldn't find {who.name}.{self.not_found(p, who)}"
        held = next((q for q in self.bodies() if q is not p and p.id not in q.grip and q.grip.get(who.id, 0) > p.t), None)
        if held and not self.captive(p, p.t):  # joining somebody who has hold of a person means lending a hand
            return (yield from self.act_stop(p, L, c, held, end))
        does = M.choice if M and M.choice and M.doing == M.choice["do"] else None
        if does and not self.captive(p, p.t):  # the same goes for a fight
            mark = self.named(does["who"]) if does.get("who") else None
            if does["do"] == "break" and "break" in self.war_choices(p, p.t, []):
                return (yield from self.act_break(p, L, c, None, end))
            if does["do"] in ("hit", "shoot") and mark and mark is not p and mark.alive and mark not in self.enemies(p, p.t):  # taking part in a beating is nothing to decide for them
                yield from self.pause(p, .05, "stand", f"Standing by {who.name}")
                return f"{who.name} is attacking {mark.name}, so going along with {who.name} would mean attacking {mark.name} too. You haven't done anything yet. To attack {mark.name}, choose hit. To get hold of {who.name}, choose stop."
            if does["do"] in ("hit", "shoot") and mark and mark is not p and mark.alive:
                return (yield from (self.act_shoot if does["do"] == "shoot" and "bow" in p.arms else self.act_hit)(p, L, c, mark, end))
            if does["do"] == "guard" and p.age >= 13 and self.enemies(p, p.t):  # they stand guard side by side, and fight whoever comes
                return (yield from self.act_guard(p, L, {**c, "what": ""}, None, end))
            if does["do"] == "bury" and self.corpse(p, does["who"]):
                return (yield from self.act_bury(p, L, {**c, "who": does["who"], "what": does["what"]}, None, end))
        if p.age >= 13 and not self.captive(p, p.t) and not self.yours_now(who) and any(q.wild or q.side for q in self.enemies(who, p.t)) and self.enemies(p, p.t):  # they are being attacked: whoever is with them stands by them
            return (yield from self.act_guard(p, L, {**c, "what": ""}, None, end))
        t, helped, end, start, walked, idle = p.t, [], max(end, p.t + min(1, long)), (p.x, p.y), False, 0  # the way there doesn't count
        while p.t < end and who.alive:
            if self.yours_now(who):
                if not (yield from self.trot(p, who, 3.4, f"Going with {who.name}")):
                    yield from self.pause(p, self.beat() * 2, "stand", f"Waiting for {who.name}")
                continue
            x, y, act = self.at(who, p.t)
            M = self.lives.get(who.id)
            job = M.job if M else ""
            if act == "sleep":
                break
            tx, ty = (who.x, who.y) if act == "walk" and not self.yours_now(who) else (x, y)
            if math.hypot(tx - p.x, ty - p.y) > 3.2:
                if not (yield from self.go(p, *self.beside_person(tx, ty), f"Going with {who.name}")):
                    yield from self.pause(p, .1, "stand", f"Waiting for {who.name}")
            elif job in WORK and job not in ("explore", "hunt", "try") and (p.age >= 8):
                L.job, p.site = job, who.site
                if (yield from self.labour(p, L, job, min(end, p.t + 1), f"helping {who.name}")).startswith("You spent") and WORK[job] not in helped:
                    helped.append(WORK[job])
                L.job = ""
            else:
                yield from self.pause(p, .08, "stand", f"Going along with {who.name}")
                idle += .08
                if idle > .45 and not walked and not helped and not (M and M.mull):  # nothing is going on here, and they notice
                    break
            walked = walked or math.dist((p.x, p.y), start) > 8
        M = self.lives.get(who.id)
        both = M and M.doing == "join" and M.choice and M.choice["who"] == p.name
        idle = f". {who.name} had come along with you as well, so neither of you began anything" if both and not self.yours_now(who) else f". {who.name} wasn't working on anything" if M and not M.job and not walked and not self.yours_now(who) else ""
        return f"You went along with {who.name} for {self.lasted(p.t - t)}{', helping with ' + ' and '.join(helped) if helped else idle}. You are now {self.place_name(p.x, p.y)}."

    def find_place(self, p, name):
        """A place somebody names, as somewhere to walk to."""
        n = self.plain_place(name.lower())
        if (spot := self.wall_spot(p, n)):
            return spot
        if (post := self.post(p, n)):
            return post
        exact = re.search(r"\d+ ?(steps?|m\b|met)", n) or any(m[1] or m[2] for m in DIRECTION.finditer(n)) or re.search(r"berr|mushroom|\bore\b|crystal|\blog\b|boulder|reeds|dead tree|\boak|\bpine|birch", n)
        if exact and not any(k in n for k in p.places) and not re.search(r"\b(cottage|home|house|granary|workshop|fire|square|hall|well|bench)\b", n):
            if spot := self.find_in_land(p, n):
                return spot
        owner = next((q for q in self.alive() if re.search(rf"\b{q.name.lower()}'s\b", n)), None)
        mine = owner and next((b for b in self.buildings if b["id"] == owner.home), None)
        if mine and re.search(r"cottage|home|house|hut|shelter", n):
            return self.door_of(mine)
        for k, (x, y) in self.ruin_xy.items():  # a ruin in plain sight
            if k in n and p.places.get(k, {"by": 1})["by"] and p.seen >> (y * len(self.cost[0]) + x) & 1 and (spot := self.by_ruin(p, x, y)):
                return spot
        for k, q in p.places.items():
            if k in n:
                spot = next(((x + .5, y + .6) for r in range(6) for x in range(int(q["x"]) - r, int(q["x"]) + r + 1) for y in range(int(q["y"]) - r, int(q["y"]) + r + 1) if 0 < x < len(self.cost[0]) and 0 < y < len(self.cost) and self.cost[y][x]), None)
                return spot
        who = next((q for q in self.alive() if q is not p and q.name.lower() in n), None) or next((q for q in self.goblins() if q.name.lower() in n), None)
        if who and not who.wild and "'s" in n:
            return self.seat(self.buildings[who.home])
        if who:
            return who
        river = lambda y: self.world["river"][int(y)]
        for b in reversed(self.buildings):  # something that is being built, or one of the newer buildings
            if (b["p"] < 1 or b["kind"] not in self.HOMES and b["id"] > 9) and re.search("cottage|building site|frame" if b["kind"] in self.HOMES else STRUCTURES[b["kind"]]["words"] if b["kind"] in STRUCTURES else b["kind"], n):
                return self.door_of(b)
        if "home" in n or "house" in n or "bed" in n:
            return self.seat(self.buildings[p.home])
        if "granary" in n or "store" in n:
            return self.door_of(self.buildings[6])
        if ("workshop" in n or "forge" in n or "smith" in n) and (at := self.workbench(p)):
            return self.door_of(at[1]) if at[1] else at[0]
        if self.fields and ("field" in n or "crop" in n or "plot" in n):  # a new village has none yet
            f = self.fields[len(self.fields) // 2]
            return f["x"] + .5, f["y"] + .95
        if "well" in n:
            w = next((o for o in self.items if o["k"] == "stone well"), None)
            return (w["x"] + 1, w["y"] + 2.4) if w else (self.fire[0] + 4, self.fire[1] + 3)
        if re.search(r"\bruins?\b|\bhumm?(ing)?\b", n) and (spot := self.to_ruins(p, "hum" in n)):
            return spot
        if any(k in n for k in ("across", "ruin", "far side", "other side", "over the river", "bridge")):
            y = min((y for y in range(4, len(self.cost) - 4) if self.cost[y][int(river(y))]), key=lambda y: abs(y - self.fire[1]), default=None)
            if y is not None:
                over = 0 if "bridge" in n else 11
                spot = next(((x + .5, y + .6) for x in range(int(river(y)) + over, int(river(y)) + over + 9) if x < len(self.cost[0]) and self.cost[y][x]), None)
                return spot
        if "river" in n or "water" in n or "bank" in n:
            y = int(self.fire[1] + 4)
            x = next((x for x in range(int(river(y)), 2, -1) if self.cost[y][x]), None)
            return (x - .5, y + .6) if x else None
        if "wood" in n or "forest" in n or "tree" in n:
            from village import FOREST
            return self.spot(FOREST, self.fire, 45)
        if any(k in n for k in ("fire", "village", "middle", "center", "centre", "square", "gathering")):
            return self.fire[0] + self.r.uniform(-2.4, 2.4), self.fire[1] + self.r.choice((-1.9, 1.9))
        if re.search(r"\btimber|\bstone|\bpile|suppl|\bplanks?\b", n):
            return self.pile()
        going = [b for b in self.buildings if b["p"] < 1 and b["todo"]]
        if going and re.search(r"\bsite|\bmark(ed|ings?)\b|\blines?\b|foundation|\bblocks?\b|\bwalls?\b|\bfloor|\broof|\bdoor", n):  # where something is being built: theirs, or else the closest
            return self.door_of(min(going, key=lambda b: (b["id"] != p.site, self.how_near(p, b))))
        return None

    def wall_meant(self, p, n):
        """"The north wall" or "block 48": (the building they work on or name, the side, the number)."""
        m = re.search(r"\b(north|south|east|west)(?:ern)?(?:\w*)? (?:wall|side)\b", n)
        no = re.search(r"\b(?:block|wall|floor|roof)s? (\d+)\b", n)
        if not m and not no or re.search(r"\d+ ?steps?|slit|window|\bgate\b", n):
            return None
        named = [b for b in self.buildings if re.search(rf"\b{re.escape(b['kind'].split()[-1])}\b", re.sub(r"\b(north|south|east|west)\w* wall\b", "", n))]
        if not named and m and m[0].endswith("side"):  # "the west side of the village"
            return None
        b = min((b for b in named or self.buildings if b["p"] < 1 or named), key=lambda b: (b["p"] >= 1, b["id"] != p.site, self.how_near(p, b)), default=None)
        if not b or not named and b["id"] != p.site and self.how_near(p, b) > 40:
            return None
        return b, m and m[1], no and int(no[1])

    def wall_spot(self, p, n):
        """Beside that part of the building, and not north of wherever they happen to stand."""
        if not (got := self.wall_meant(p, n)):
            return None
        b, side, no = got
        x, y = b["x"] + b["w"] / 2, b["y"] + b["d"] / 2
        if no and b.get("todo") and (j := next((j for j, k in self.block_numbers(b).items() if k == no), None)):
            x, y = (j[2], j[3]) if j[0] == "item" else (j[1], j[2])
        elif side:
            x, y = {"north": (x, b["y"] - 1), "south": (x, b["y"] + b["d"]), "west": (b["x"] - 1, y), "east": (b["x"] + b["w"], y)}[side]
        else:
            return None
        can, x, y = self.reachable(), int(x), int(y)
        spot = min(((i, j) for i in range(x - 4, x + 5) for j in range(y - 4, y + 5) if (i, j) in can and (i, j) not in self.wall), key=lambda q: math.dist(q, (x, y)), default=None)
        return spot and (spot[0] + .5, spot[1] + .6)

    def could_go(self, p):
        """What somebody can name to walk to, for whoever named something that can't be found."""
        sites = [f"{b['kind']} {b['id']}" for b in self.buildings if b["p"] < 1][:4]
        return "You can only walk to a person, a place you know or a number of steps in a direction. Places here: " + ", ".join(["the fire", "the pile of timber", *sites, *(["the fields"] if self.fields else [])]) + "."

    def meant(self, p, c, to):
        """What they came for, since a small model forgets it on the way."""
        why = next((g["what"] for g in reversed(p.goals) if to.name in g["what"]), "") or c["aim"]
        why = f" You came because you meant to: {why.rstrip('.')}." if why and len(why) > 6 else ""
        return why + (f" What you thought when you set out: \"{c['thought']}\" You haven't said anything to {to.name} yet." if c.get("thought") else "")

    def act_go(self, p, L, c, who, end):
        name = re.sub(r"^(to|at|by|in) (?=\w)", "", c["what"] or c["who"] or "home")
        exact = self.spot_of(p, c.get("ref"))
        errand = who and who is not p and who.alive  # "go to Torvald, bring him back to the fire": the person is what matters
        if errand:  # whoever names somebody wants that person, unless they are standing together already and are off to a place
            x, y, _ = self.at(who, p.t)
            errand = math.hypot(x - p.x, y - p.y) > 7 or not c["what"] or re.search(r"\b(bring|fetch|find|get|look for|call|ask|tell|him|her|them)\b", name.lower())
        place = re.sub(r"^(to|at|by|in) (?=\w)", "", c["who"]) if c["who"] and c["what"] and not who else None  # "the castle, 6 steps north": the place counts, the rest only says where it is
        to = self.find_place(p, place) if place else None
        name = place if to else name
        to = who if errand else exact or to or self.find_place(p, name) or who
        to = None if to is p or to is not None and hasattr(to, "alive") and not to.alive else to
        if to is None:
            yield from self.pause(p, .05, "stand", "Looking around")
            return self.gone(who) if who and not who.alive else f"You don't know where that is: {name}. {self.could_go(p)}"
        if hasattr(to, "name"):
            hint = self.find_place(p, c["what"]) if errand and c["what"] else None  # "Torvald, 31 steps east": that is where to look first
            p.hint = hint if isinstance(hint, tuple) else None
            how = yield from self.walk_up(p, to, 3, f"Going to {to.name}")
            return f"You went to {to.name}. You are standing next to each other now.{self.meant(p, c, to)}" if how else f"You couldn't find {to.name}.{self.not_found(p, to)}"
        label = name[4:] if name.lower().startswith("the ") else name
        if not (yield from self.go(p, *to, f"Walking to {('the ' + label) if label.islower() and label not in ('home',) and chr(39) not in label else label}")):
            yield from self.pause(p, .05, "stand", "Looking around")
            return f"You found no way to get to {name}."
        yield from self.pause(p, .05, "stand", "Looking around")
        for k, q in p.places.items():
            if k in name.lower() and q["by"]:
                return f"You went where the {k} should be, but it isn't there."
        behind = ""
        if who and who is not p and who.alive and not errand:  # they set off with somebody in mind, who may not have come
            x, y, _ = self.at(who, p.t)
            behind = f" {who.name} didn't come along." if math.hypot(x - p.x, y - p.y) > 9 else f" {who.name} is here too."
        if (at := self.wall_meant(p, name.lower())) and at[0]["p"] < 1:  # what there is to do here
            b, side, no = at
            return f"You are at {f'the {side} wall' if side else f'block {no}'} of the {b['kind']} now. The {b['kind']} is {round(b['p'] * 100)}% done, {self.how_far(b)}.{behind}"
        return f"You walked {'' if name[0].isdigit() or name.split()[0].lower() in WAYS else 'to '}{name}. {self.arrived(p, name)}{behind or self.owner_in(p, name)}"

    def act_rest(self, p, L, c, who, end):
        yield from self.stay(p, end if not self.captive(p, p.t) else min(end, p.t + 1), "rest", "Sitting down for a rest" if not self.captive(p, p.t) else "Waiting, " + self.plight(p, p.t))
        return "You rested for a while."

    def act_play(self, p, L, c, who, end):
        from village import EARTH, GRASS
        while p.t < end - .1:
            q = self.spot(self.r.choice([EARTH, EARTH, GRASS]), self.fire, 14)
            if q:
                yield from self.go(p, *q, "Playing")
            yield from self.stay(p, min(p.t + self.r.uniform(.3, .9), max(end, p.t + .1)), "play", "Playing")
        return "You played for a while."

    def errand(self, p, plan, end, done, failed):
        p.plan = {"until": self.day, "tries": 0, "about": "", "who": None, **plan}
        t = p.t
        yield from self.deeds(p, end)
        ok, p.plan = p.plan is None and p.t > t, None
        if p.t <= t:
            yield from self.pause(p, .1, "stand", "Looking around")
        return done if ok else failed

    def act_count(self, p, L, c, who, end):
        how = yield from self.errand(p, {"do": "count"}, end, "", "You couldn't get to the granary.")
        return how or f"You counted the granary. It holds about {p.stores[0]} days of food for everyone." + (f" Besides food there is: {self.in_words(g)}." if (g := self.buildings[6].get("goods")) else "")

    def act_teach(self, p, L, c, who, end):
        how = yield from self.walk_up(p, who, 3.5, f"Going to teach {who.name}")
        if not how or how == "sleep":
            return f"You couldn't get hold of {who.name}."
        M = self.lives.get(who.id)
        if self.yours_now(who) or not M or M.quick or M.auto or p.home != who.home and p.bonds.get(who.id, [0])[0] < -2:
            return f"{who.name} was too busy to learn anything."
        # the pupil gives up the time, as with any talk that holds them where they are
        self.strike(who, p.t, f"{p.name} starts showing you how to do something: {c['what'] or 'their work'}. It takes an hour or so if you stay, by choosing join.", True)
        x, t = p.t, p.t
        yield from self.pause(p, .3, "craft", f"Teaching {who.name}")
        while p.t < t + 1.2 and who.alive and math.hypot(self.at(who, p.t)[0] - p.x, self.at(who, p.t)[1] - p.y) < 4.5:
            yield from self.pause(p, .2, "craft", f"Teaching {who.name}")
        if p.t < t + 1:
            return f"{who.name} didn't stay to learn."
        about = (c["what"] or "").lower()
        how = "shooting with a bow" if re.search(r"\b(bow|archery|arrows?|shoot\w*)\b", about) else "fighting" if re.search(r"\b(fight\w*|defend\w*|swords?|spears?|clubs?|shields?|weapons?|combat)\b", about) else ""
        lead = self.fights(p, how) - self.fights(who, how) if how else 0
        if lead > 0:  # it is the lesson that was asked for, so nothing else is taught instead
            who.trained = {**who.trained, how: round(self.fights(who, how) + .25 * lead * self.understands(p, who), 4)}
        got = None if lead > 0 else self.pass_on(p, who, p.t)
        if lead > 0:
            k = None
        elif not got:
            k = max(p.skills, key=lambda k: (SKILLS[k].split()[0] in about, p.skills[k]))
            self.raise_skill(who, k, .12 * max(0, p.skills[k] - who.skills[k]) * self.understands(p, who), p.t)
        what = how if lead > 0 else TREE[got]["what"] if got else SKILLS[k]
        self.remember(who, p.t, f"{p.name} spent time teaching {who.name}: {what}.", 3, about=[p.id])
        self.deed(p, p.t, "teach", f"taught {who.name} {what}", who)
        self.log.append({"k": "deed", "t": round(p.t, 2), "who": p.id, "do": "teach", "text": f"{p.name} teaches {who.name}: {what}", "seen": []})
        return f"You taught {who.name} {what}."

    def act_court(self, p, L, c, who, end):
        L.quick = True
        how = yield from self.walk_up(p, who, 3, f"Going over to talk to {who.name}")
        if not how or how == "sleep" or not self.suits(p, who):
            return f"The moment with {who.name} wasn't right."
        M = self.lives.get(who.id)
        if M:
            M.offer = p.id
        return (yield from self.act_say(p, L, {**c, "loud": "quiet"}, who, end))

    def act_accept(self, p, L, c, who, end):
        q, L.offer = self.by_id(L.offer) if L.offer else None, None
        yield from self.pause(p, .05, "talk", "Saying yes")
        if not q or not self.suits(p, q):
            return "It was too late to say yes."
        self.pair(p, q, p.t)
        self.event(p.t, f"{q.name} asked {p.name} to share a home and a life, and {p.name} said yes.", 3, (p.x, p.y), (p.id, q.id))
        self.strike(q, p.t, f"{p.name} says yes. You will share a home and a life.")
        return f"You said yes to {q.name}."

    # ---- fists ------------------------------------------------------------------------------------------------------
    def act_run(self, p, L, c, who, end):
        L.quick, p.haste = True, 1.75
        x, y, _ = self.at(who, p.t)
        a = math.atan2(p.y - y, p.x - x)
        best = None
        for turn in (0, .5, -.5, 1, -1, 1.6, -1.6):
            i, j = p.x + math.cos(a + turn) * 20, p.y + math.sin(a + turn) * 20
            if 2 < i < len(self.cost[0]) - 2 and 2 < j < len(self.cost) - 2 and self.cost[int(j)][int(i)]:
                best = (i, j)
                break
        yield from self.go(p, *(best or self.seat(self.buildings[p.home])), f"Running away from {who.name}")
        p.haste = 1
        yield from self.pause(p, .05, "stand", "Catching their breath")
        return f"You ran from {who.name}. You are now {self.place_name(p.x, p.y)}."
