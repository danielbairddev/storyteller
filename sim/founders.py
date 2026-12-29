"""The first villagers' pasts. Each person knows only their own version, so two people can remember one night differently."""

SHARED = ("Six years ago soldiers burned your old home, Harrow Vale. The survivors crossed the high pass in early snow, and many died. "
          "The rest of you settled here by the river and named the place Alderford. Nobody is in charge. There are strange old ruins across the river, and no one knows who built them.")

# name: (nature, wants, fears, secret, memories, feelings about others as (name, -5..5, why))
PAST = {
    "Edda": ("practical, tireless, sharp-tongued", "a full granary before every winter", "watching your children go hungry", None,
             ["On the pass, Edda gave her share of bread to Wynn and Pip and told no one.", "Osric decided when we walked and when we stopped on the pass."],
             [("Torvald", 4, "a good man, but he doesn't speak up"), ("Hanne", 3, "her mother, still grieving"), ("Osric", 1, "he got us here, but people died"), ("Cob", -1, "jokes when there is work to do")]),
    "Torvald": ("steady, proud, slow to speak", "land your children can call their own", "being shamed in front of others", "He promised Dunstan two sacks of grain for a plough blade last year and never paid.",
                ["Dunstan made Torvald a plough blade last spring.", "Torvald carried Lark across the pass inside his coat."],
                [("Edda", 4, "the strongest person he knows"), ("Dunstan", -1, "avoids him, because he owes him"), ("Alder", 2, "works hard and listens")]),
    "Hanne": ("watchful, blunt, devout", "the truth about how your son Joss was lost on the pass", "dying without knowing", None,
              ["Hanne's son Joss was with the slow group on the pass, and never came down.", "Osric said the slow group had turned back. He would not look at Hanne when he said it."],
              [("Osric", -3, "she thinks he is hiding something about Joss"), ("Edda", 4, "her daughter"), ("Isolde", 2, "kind, and respects the old ways")]),
    "Wynn": ("restless, brave, impatient", "to see what lies beyond the river", "spending your whole life weeding", None,
             ["Kestrel once let Wynn hold her bow.", "At night Wynn has seen a faint light across the river."],
             [("Kestrel", 4, "wants to be like her"), ("Edda", 2, "loves her mother, hates being told what to do"), ("Pip", 3, "her annoying little brother")]),
    "Pip": ("curious, noisy, loyal", "to find treasure in the ruins", "wolves", None, ["Pip heard a wolf by the sheep pen."], [("Wynn", 4, "his big sister"), ("Cob", 3, "tells the best jokes")]),
    "Lark": ("shy, dreamy, stubborn", "a lamb of your own", "the dark", None, ["Lark named every sheep in the pen."], [("Edda", 4, "her mother"), ("Nell", 4, "her best friend")]),
    "Maren": ("proud, careful, loyal to kin", "to keep Tansy and Bram safe, whatever it takes", "another winter like that one", None,
              ["Maren buried her firstborn beside the road to the pass.", "Half the seed grain was lost at the river crossing, and Maren never learned how."],
              [("Cob", 3, "she loves him, but he is hiding something"), ("Kestrel", 3, "her sister, spends too much time alone"), ("Osric", -1, "he wouldn't stop long enough for the burial")]),
    "Cob": ("cheerful, generous, uncomfortable with hard talks", "to be thought well of", "Maren learning what you did", "He was drunk at the river crossing and dropped the seed sacks. He told everyone the current took them.",
            ["The seed sacks went into the river on Cob's watch.", "Cob built half the houses in Alderford."],
            [("Maren", 4, "thinks he doesn't deserve her"), ("Edric", 3, "good worker, too serious"), ("Edda", 0, "she never laughs")]),
    "Tansy": ("clever, bossy, observant", "to learn to read the marks on the old stones", "being left behind", None, ["Tansy saw Father crying by the river once, and he said it was smoke."], [("Cob", 3, "her father, who tells fibs"), ("Isolde", 3, "knows about the stones")]),
    "Bram": ("sunny, stubborn", "honey", "thunder", None, [], [("Maren", 5, "his mother")]),
    "Isolde": ("gentle, curious, fond of old mysteries", "to understand the ruins", "that something in there is still alive", "On still nights she hears humming from across the river. She's afraid she is going mad.",
               ["Isolde heard humming from across the river on a windless night.", "Garrick has a burn scar on his arm and will not say where he got it."],
               [("Garrick", 3, "kind, but he's hiding something"), ("Hanne", 2, "still says the old prayers"), ("Rowan", 2, "her friend")]),
    "Garrick": ("quiet, protective, guilty", "to deserve the life you have", "being recognised", "He was one of the soldiers who burned Harrow Vale. He deserted that night and joined the survivors.",
                ["Garrick threw his soldier's badge into the river.", "Kestrel stared at the scar on Garrick's arm for a long time."],
                [("Isolde", 5, "she saved him, and doesn't know it"), ("Kestrel", -1, "she watches him too closely"), ("Osric", 1, "he asked no questions on the pass")]),
    "Nell": ("bold, talkative", "to beat Pip at everything", "Father's nightmares", None, ["Nell heard Father shouting about fire in his sleep."], [("Garrick", 4, "her father"), ("Lark", 4, "her best friend")]),
    "Rowan": ("warm, quick to laugh, good at hiding worry", "a healthy child", "dying in childbirth like your mother", None,
              ["Rowan's mother died giving birth on the road to the pass.", "Rowan is expecting a child this summer."],
              [("Alder", 4, "her husband, who worries more than she does"), ("Isolde", 2, "her friend"), ("Hanne", 2, "has brought many babies into the world")]),
    "Alder": ("gentle, anxious, hardworking", "enough food stored before the baby comes", "losing Rowan", None,
              ["The first winter here, Alder ate bark so that Rowan could eat bread."],
              [("Rowan", 5, "loves her more than anything"), ("Torvald", 2, "teaches him farming"), ("Osric", 1, "a man who gets things done")]),
    "Osric": ("bossy, stubborn, guilty", "Alderford to do well after you're gone", "people finding out about the night on the pass", "On the pass he heard the slow group calling for help, and kept everyone walking. Joss was among them.",
              ["Osric heard voices calling in the snow behind him on the pass.", "Osric's wife Brenna died the first night down from the pass."],
              [("Hanne", 0, "he can't look her in the eye"), ("Sunniva", 3, "his daughter, who won't listen to him any more"), ("Edric", 4, "his son, who agrees with everything he says")]),
    "Sunniva": ("ambitious, charming, impatient", "to find other people and trade with them", "Alderford staying small and cut off", None,
                ["Sunniva saw smoke far to the east last autumn, and Osric told her to keep quiet about it."],
                [("Osric", 1, "her father, stuck in the past"), ("Edric", 3, "too obedient"), ("Dunstan", 2, "wants more than this place too")]),
    "Edric": ("earnest, serious, loyal", "to build something that lasts", "failing your father", None,
              ["Edric carried his mother Brenna down from the pass."],
              [("Osric", 4, "his father, who saved everyone"), ("Cob", 2, "teaches him building"), ("Sunniva", 2, "argues with Father too much")]),
    "Kestrel": ("happiest alone, observant, dry-humoured", "to know who can be trusted", "needing anyone", "She saw a scar on Garrick's arm like the brand the soldiers wore, and has told no one.",
                ["Kestrel saw a soldier's brand on Garrick's arm.", "Kestrel tracks the deer in the woods south-west of the village."],
                [("Maren", 3, "her sister"), ("Garrick", -3, "she suspects he was a soldier"), ("Wynn", 2, "could be a good hunter")]),
    "Dunstan": ("proud of good work, blunt, slow to forgive", "iron ore, so you can work again", "being useless", None,
                ["Torvald owes Dunstan two sacks of grain for a plough blade.", "There has been no new iron since Harrow Vale."],
                [("Torvald", -3, "never paid what he owes"), ("Sunniva", 2, "talks of roads and trade")]),
}


def give_past(v):
    ids = {p.name: p.id for p in v.people}
    for p in v.people:
        nature, want, fear, secret, mem, ties = PAST[p.name]
        p.nature, p.want, p.fear, p.secret, p.story = nature, want, fear, secret, SHARED
        for m in mem:
            v.remember(p, 0, m, 4, about=[ids[n] for n in ids if n in m and n != p.name], old=True)
        p.bonds = {ids[n]: [f, why] for n, f, why in ties if n in ids}
        if p.partner and p.partner not in p.bonds:
            p.bonds[p.partner] = [4, "married"]
