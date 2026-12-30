"""The four peoples: how long they live, what they are called, how they speak, and the families who come to the valley."""
import functools, hashlib, re

# grown = counted as an adult worker, court = old enough to share a life with someone (never under 18),
# last = the age women stop having children, old = slowing down, life = the age at which half of those left die each year.
RACES = {
    "human": {"grown": 13, "court": 18, "last": 44, "old": 60, "life": 76, "fertile": 1.0, "tongue": "vale", "plural": "humans"},
    "elf": {"grown": 16, "court": 24, "last": 140, "old": 180, "life": 230, "fertile": .35, "tongue": "elvish", "plural": "elves"},
    "dwarf": {"grown": 15, "court": 22, "last": 80, "old": 105, "life": 140, "fertile": .65, "tongue": "dwarvish", "plural": "dwarves"},
    "goblin": {"grown": 8, "court": 999, "last": 0, "old": 60, "life": 80, "fertile": 0, "tongue": "vale", "plural": "goblins"},  # see goblins.py
    "beast": {"grown": 1, "court": 999, "last": 0, "old": 60, "life": 80, "fertile": 0, "tongue": "vale", "plural": "beasts"},  # see beasts.py
    "orc": {"grown": 12, "court": 18, "last": 38, "old": 46, "life": 58, "fertile": 1.35, "tongue": "orcish", "plural": "orcs"},
}
NAMES = {
    "human": ("Sorrel Hazel Brida Ada Merrin Elsbeth Tilda Marigold Wenna Isa Cecily Joan Ailith Rosamund Edith Avice Maud Linnet Ysolt Greta Petra Hild Nesta Corin".split(),
              "Ivo Finn Oswin Hal Rafe Tobin Wat Giles Aldous Perrin Joss Martin Hugh Simon Leofric Bertram Ned Colm Harry Piers Warin Emmet Roland Amis".split()),
    "elf": ("Ilaria Naeve Sielle Thaleia Liriel Auneth Caelynn Ysera Melui Faelle Orlaith Sinuviel".split(), "Aerin Caladh Thalion Ithil Faelar Lorien Sylas Elandor Rhovan Taeral Vaelis Olwen".split()),
    "dwarf": ("Hrega Dagna Brynja Torga Vigdis Sunnhild Grimma Asta Ragna Thora Hilda Gudrun".split(), "Borin Hargrim Dolf Skarn Orm Thrain Kettil Brokk Gorm Storri Eitri Runolf".split()),
    "orc": ("Ushka Mazga Rukha Shel Vorga Ghazi Yazga Murn Dura Orsha Zeg Lagra".split(), "Brakk Gorth Urzog Mog Thrag Karg Dush Rok Yarg Grol Snag Hurz".split()),
}

# ---- languages ------------------------------------------------------------------------------------------------
# Every word has one fixed counterpart in each tongue, made from that tongue's own sounds, so words can really be learned.
TONGUES = {
    "vale": {"name": "Vale-speech", "on": "b br d f g h l m n r s st t w wh th".split(), "mid": "a e i o u ee ow ai".split(), "end": ["", "n", "r", "l", "ld", "th", "m", "ck"]},
    "elvish": {"name": "Elvish", "on": ["l", "s", "n", "th", "v", "il", "el", "f", "sh", "m", "y", ""], "mid": "a e i ia ae ue ei o".split(), "end": ["", "l", "n", "r", "s", "th", "", ""]},
    "dwarvish": {"name": "Dwarvish", "on": "k g d t b dr kr br gr th r st".split(), "mid": "u o a ur or ar i".split(), "end": ["m", "n", "k", "d", "rn", "g", "rk", "ld"]},
    "orcish": {"name": "Orcish", "on": "g z gr sh kr m u r b sk zh gh".split(), "mid": "a u o aa uu i".split(), "end": ["k", "g", "sh", "z", "r", "gh", "", "t"]},
}
EASY = set("""i you we they he she it the a an and or but not no yes is are was were be am do did have has had to of in on at for with my your our his her their me us them him this that these those what who where
why how when come go went give take eat food bread water fire wood house home day night sun rain snow cold warm hot good bad friend child mother father brother sister man woman people work help sit stand sleep
hungry sick dead river stone tree field grain meat fish one two three many more small big old new here there now today yesterday tomorrow want need can will see hear speak say word name thank please stop""".split())


def share(*parts):
    """A fixed number from 0 to 1 for these words, the same on every run."""
    return int(hashlib.md5("|".join(map(str, parts)).encode()).hexdigest()[:8], 16) / 0xffffffff


def root(word):
    w = word.lower().replace("’", "'").split("'")[0]
    for end in ("ing", "ed", "es", "s"):
        if w.endswith(end) and len(w) - len(end) >= 3 and not w.endswith("ss"):
            return w[:-len(end)]
    return w


@functools.lru_cache(20000)
def foreign(tongue, w):
    t, n, out = TONGUES[tongue], int(hashlib.md5(f"{tongue}|{w}".encode()).hexdigest(), 16), ""
    for i in range(1 if len(w) < 4 else 2 if len(w) < 8 else 3):
        for part in ("on", "mid", "end"):
            out += t[part][n % len(t[part])]
            n //= len(t[part])
    return out


def hears(speech, tongue, level, names=()):
    """What someone makes of words spoken in a tongue they only partly know. Unknown words stay in that tongue."""
    if level >= .95:
        return speech

    def swap(m):
        w = m.group(0)
        if w in names:
            return w
        r = root(w)
        hard = share(tongue, r) * .45 if w.lower() in EASY or r in EASY else .25 + share(tongue, r) * .7
        if level > hard:
            return w
        f = foreign(tongue, r)
        return f.capitalize() if w[0].isupper() else f
    return re.sub(r"[A-Za-z][A-Za-z'’]*", swap, speech)


def fluency(level):
    return "well" if level >= .85 else "fairly well" if level >= .6 else "a little" if level >= .3 else "only a few words of" if level > .05 else "not at all"


# ---- the families who come to the valley -------------------------------------------------------------------------
# Each: the day they arrive, the side they come from, what the village sees, their shared past, what they already know how to do, and who they are.
# A person: name, sex, age, role, nature, want, fear, secret, own memories, feelings about each other.
FAMILIES = [
    {"race": "dwarf", "day": 5, "from": "north", "text": "Four dwarves arrive from the northern hills with packs on their backs. Nobody can understand them.",
     "past": "You lived in an underground town called Karn Durra until it flooded. You walked south for a whole season. As far as you know, your family are the only ones who got out.",
     "knows": ["charcoal", "smelting"],
     "people": [("Brokka", "f", 58, "smith", "gruff, precise, quietly generous", "a forge of your own again", "deep water", "When the town flooded, she heard people knocking behind the last door and didn't open it.",
                 ["Brokka's forge in Karn Durra used to be her grandmother's.", "Brokka shut the last door against the water."], [("Hroald", 4, "married forty years, and he still hums"), ("Tyra", 4, "her daughter, more talented than she realises"), ("Odd", 3, "a bit too soft")]),
                ("Hroald", "m", 63, "builder", "patient, musical, stubborn", "to build something that lasts", "forgetting the people who died", None,
                 ["Hroald remembers the names of all his old neighbours.", "Hroald carried only his hammer and his mother's cup out of Karn Durra."], [("Brokka", 4, "hasn't slept well since the flood"), ("Odd", 4, "sings the old songs with him")]),
                ("Tyra", "f", 27, "smith", "quick, proud, hungry to learn", "to make something nobody has made before", "living in your mother's shadow", None,
                 ["Tyra found green stones in the hills on the way south."], [("Brokka", 3, "a hard teacher"), ("Odd", 3, "her little brother")]),
                ("Odd", "m", 11, "child", "shy, funny, always hungry", "a friend", "being underground in the dark", None, ["Odd lost his friend Ketil in the flood."], [("Tyra", 4, "his big sister"), ("Hroald", 4, "his father")])]},
    {"race": "elf", "day": 13, "from": "west", "text": "Three elves walk out of the western woods, thin and tired. Nobody can understand their language.",
     "past": "Your people lived in the high woods far to the west until the trees got sick and died. Many of your people died too. You walked east, following a humming sound that none of you like to talk about.",
     "knows": ["willow", "seed"],
     "people": [("Saelith", "f", 131, "forager", "calm, sad, observant, quiet", "to find out why the woods died", "that the sickness is following you", "She thinks the humming they followed here is the same thing that killed the woods.",
                 ["Saelith is old enough to remember people travelling on the old road.", "Saelith heard humming on the wind for a year before the trees died."], [("Ereth", 3, "her sister's son, all she has left"), ("Nimue", 4, "the last child born in the high woods")]),
                ("Ereth", "m", 46, "hunter", "restless, graceful, quick to look down on people", "to go back", "getting used to this place", None,
                 ["Ereth set fire to the sick trees, and it did not help."], [("Saelith", 3, "she decides too slowly"), ("Nimue", 4, "his daughter")]),
                ("Nimue", "f", 9, "child", "fearless, full of questions", "to see everything there is", "being told to be quiet", None, ["Nimue carries a seed from the oldest tree in the high woods."], [("Ereth", 4, "her father"), ("Saelith", 4, "knows all the stories")])]},
    {"race": "orc", "day": 21, "from": "east", "text": "Five orcs come along the old road from the east with an empty sledge. They stop well away from the houses and put their spears on the ground.",
     "past": "Your clan kept herds on the eastern plains. Lords with soldiers in black armour took the land, then the animals, then forced the young people to fight for them. You escaped at night. They hunt anyone who runs.",
     "knows": ["smoking", "sinew"],
     "people": [("Gharzul", "f", 34, "hunter", "blunt, watchful, quick to laugh", "your children to be safe", "soldiers in black armour finding you", "She left her own mother behind because her mother was too slow.",
                 ["Gharzul once killed a soldier in black armour.", "Gharzul saw the soldiers' campfires behind them for nine days, and then lost sight of them."], [("Muzg", 4, "strong and kind"), ("Ashka", 4, "her eldest"), ("Rug", 4, "her son")]),
                ("Muzg", "m", 36, "farmer", "gentle, slow to speak, very strong", "to keep animals again", "your own temper", None,
                 ["Muzg knew every animal in the herd."], [("Gharzul", 5, "she got them out"), ("Ashka", 3, "she wants to fight"), ("Rug", 4, "his boy")]),
                ("Ashka", "f", 18, "fighter", "fierce, loyal, impatient with long talks", "never to run away again", "being thought a monster", None,
                 ["Ashka's friends were taken to fight for the lords."], [("Gharzul", 3, "ran when she should have fought"), ("Rug", 3, "a nuisance")]),
                ("Rug", "m", 7, "child", "cheeky, brave, sticky-fingered", "a dog", "soldiers", None, [], [("Ashka", 5, "the strongest person in the world")]),
                ("Dregga", "f", 47, "elder", "dry-humoured, tired, fond of long stories", "to spend your last years somewhere peaceful", "being a burden", None,
                 ["Dregga remembers the plains before the lords came."], [("Gharzul", 3, "her niece"), ("Muzg", 2, "a good man")])]},
]
NATURES = "quiet stubborn kind quick-tempered dreamy practical curious cautious cheerful proud gentle restless solemn sly generous nervous bold patient".split()
WANTS = ["to be good at something", "to see what is over the hills", "your own home", "to be listened to", "to know how things work", "a big family", "to be left in peace", "to be remembered", "to find out about the ruins", "enough food every winter"]
FEARS = ["being alone", "hunger", "the ruins at night", "disappointing your parents", "deep water", "dying young", "being laughed at", "soldiers", "wolves", "illness"]
