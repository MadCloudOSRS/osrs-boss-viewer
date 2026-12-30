"""Finds the NPCs of every boss, and sorts them into the different looks that the page offers."""
import itertools
import json
import re

from bake import Baker
from cache import decode_npc
from names import DATA, npc_name, unique, words

# Pages of the wiki that are shown as one boss. Boss -> pages, in order.
FAMILIES = {
    "Abyssal Sire": ["Abyssal Sire", "Respiratory system", "Tentacle (Abyssal Sire)"],
    "Akkha": ["Akkha", "Akkha's Shadow"],
    "Arzinian Being of Bordanzan": ["Arzinian Avatar of Strength",
                                    "Arzinian Avatar of Ranging", "Arzinian Avatar of Magic"],
    "Black demon": ["Black demon (The Grand Tree)", "Black demon"],
    "Bouncer": ["Bouncer", "Bouncer (ghost)"],
    "Brutus": ["Brutus", "Demonic Brutus"],
    "Grotesque Guardians": ["Dusk", "Dawn"],
    "Hunllef": ["Crystalline Hunllef", "Corrupted Hunllef"],
    "Hespori": ["Hespori", "Hespori (A Night at the Theatre)"],
    "Kasonde": ["Kasonde", "Kasonde the Craven"],
    "Kraken": ["Kraken", "Enormous Tentacle"],
    "Phantom Muspah": ["Phantom Muspah", "Strange Creature"],
    "Royal Titans": ["Branda the Fire Queen", "Eldric the Ice King"],
    "The Nightmare": ["The Nightmare", "Phosani's Nightmare"],
    "TzTok-Jad": ["TzTok-Jad", "JalTok-Jad"],
}
BOSS_OF = {page: boss for boss, pages in FAMILIES.items() for page in pages}
# Bosses that the wiki files under no heading of its list.
SECTIONS = {
    "Abyssal Sire": "Slayer bosses", "Artio": "Wilderness bosses", "Bork": "The Fractured Archive",
    "Brutus": "Instanced bosses", "Callisto": "Wilderness bosses", "Calvar'ion": "Wilderness bosses",
    "Dagon'hai Elder": "The Fractured Archive", "Dagon'hai Monk": "The Fractured Archive", "Galvek": "Quest bosses",
    "Glough": "Quest bosses", "Grotesque Guardians": "Slayer bosses", "Hunllef": "Minigame bosses",
    "Ice demon": "Chambers of Xeric", "Kolodion": "Minigame bosses", "Penance Queen": "Minigame bosses",
    "Royal Titans": "Instanced bosses", "Salarin the twisted": "Other bosses", "Spindel": "Wilderness bosses",
    "Tarn": "Quest bosses", "Tempoross": "Skilling bosses", "The Nightmare": "Instanced bosses",
    "The Smorks": "The Fractured Archive", "Venenatis": "Wilderness bosses", "Vet'ion": "Wilderness bosses",
    "Wintertodt": "Skilling bosses", "Arzinian Being of Bordanzan": "Quest bosses",
}
# Looks that the wiki's NPC list does not give, most of them because they are scenery in the game: the NPCs of Great
# Olm, the Hueycoatl's body and the Sire's lungs are invisible boxes to click on. Models and idle animation come from
# the object.
EXTRA = {
    "Abyssal Sire": [{"name": "Respiratory system", "page": "Respiratory system", "models": [29429], "idle": 7105,
                      "object": 26953}],
    "Great Olm": [{"name": "Head", "models": [32523], "idle": 7336, "object": 29881},
                  {"name": "Left claw", "models": [32526], "idle": 7355, "object": 29884},
                  {"name": "Right claw", "models": [32516], "idle": 7351, "object": 29887}],
    "The Hueycoatl": [{"name": "Hueycoatl body", "models": [54464, 54466, 54465], "idle": 11701, "object": 55206}],
    "Tempoross": [{"name": "Tempoross", "npcs": [10572, 10574, 10575]}],
    "Wintertodt": [{"name": "Wintertodt", "models": [32247], "idle": 7322, "object": 29308}],
}
# NPCs that get their animation from the server: the Moons of Peril, and separate models for a death or a change of
# form, each with an animation of its own. NPC id -> animation id.
IDLES = {13011: 10999, 13013: 11006, 13012: 11016, 8616: 8237, 8617: 8244, 8618: 8251,
         7889: 7809, 9024: 8422, 9038: 8422}
# The wiki's names that do not fit the look they are for.
TITLES = {"Bull": "Brutus", "Mutant tarn": "Tarn", "Tekton (enraged)": "Tekton"}
# NPCs that are not a look of their own: Count Draynor lying in his coffin, without the animation that lays him down,
# Augur Metzli before the fight, and the Dagannoth mother rising out of the water.
SKIPPED = {3482, 14318, 980, 981, 982}
# Words in NPC names for a passing state, which is not what the boss usually looks like.
PASSING = re.compile("SPAWN|SLEEP|DEAD|DEATH|DYING|CUTSCENE|INACTIVE|INITIAL|TRANSITION|NONCOMBAT|PLACEHOLDER|STUN|"
                     "SUBMERGED|WAITING|VANGUARD_WALKING")


def wiki_bosses():
    return json.loads((DATA / "bosses.json").read_text())


# --- Names ---

def title_of(page, monster):
    """The wiki's name for a monster, or its page if that says more: which Hespori, or whose "Whirlpool" it is."""
    name = TITLES.get(monster["name"], monster["name"])
    variant = page.startswith(f"{name} (") and BOSS_OF.get(page) == name
    return page if variant or name == monster["version"] or name.startswith(page) else name


def add_labels(looks):
    """Names each look after what sets it apart: its wiki versions, or else its NPC's name in the game."""
    titles = {}
    for look in looks:
        versions = [v.removesuffix(" (Challenge Mode)") for v in look["versions"] if v and v != look["title"]]
        look["versions"] = list(dict.fromkeys(versions))
        titles.setdefault(look["title"], []).append(look)
    for alike in titles.values():
        common = set.intersection(*(set(look["versions"]) for look in alike))
        groups = {}
        for look in alike:
            parts = tuple(v for v in look.pop("versions") if v not in common)
            groups.setdefault(parts if len(parts) < 4 else (), []).append(look)
        for parts, group in groups.items():
            label_group(group, parts)
    for look, label in zip(looks, unique([look["label"] for look in looks])):
        look["label"] = label


def label_group(looks, parts):
    """Labels looks with the same title and versions, which only the end of their NPC names can tell apart."""
    inner = [words(npc_name(look["ids"][0])) for look in looks]
    shared = len(list(itertools.takewhile(lambda column: len(set(column)) == 1, zip(*inner))))
    known = {part.replace(" ", "").lower() for part in ["", *parts]}
    for look, name in zip(looks, inner):
        own = " ".join(name[shared:]).capitalize() if len(looks) > 1 else ""
        shown = parts if own.isdigit() or own.replace(" ", "").lower() in known else [*parts, own]
        look["label"] = look["title"] + (f" ({', '.join(shown)})" if shown else "")


# --- Looks ---

def is_visible(npc):
    model, _ = Baker().model(npc)
    return any(alpha < 254 for alpha in model.alphas)


def is_passing(npc_id):
    return bool(PASSING.search(npc_name(npc_id)))


def other_moves(npc_ids, npcs):
    return [i for npc_id in npc_ids for i in npcs[npc_id]["anims"].values() if i >= 0]


def group_npcs(pages, wiki, npcs):
    """Returns the NPCs of these pages by what they look like. Those that differ only in behaviour are one look."""
    looks = {}
    for page in pages:
        for version in wiki[page]["versions"] if page in wiki else []:
            for i in version["ids"]:
                npc = npcs.get(i)
                if i in SKIPPED or not npc or not npc["models"]:
                    continue
                key = page, tuple(npc["models"]), tuple(npc["recolor"]), tuple(npc["scale"])
                look = looks.setdefault(key, {"page": page, "title": title_of(page, version), "ids": [],
                                              "versions": []})
                look["versions"].append((version["version"], is_passing(i)))
                if i not in look["ids"]:
                    look["ids"].append(i)
    return list(looks.values())


def complete(look, npcs):
    """Adds the NPC to show, which is the most ordinary one of the look, and the moves of the others."""
    # The page opens with the idle animation of the first.
    look["ids"].sort(key=lambda i: (npcs[i]["anims"].get("Idle", IDLES.get(i, -1)) < 0, is_passing(i), i))
    # Verzik changing from phase 1 to 2 has the look of phase 2, which should not be called phase 1 for that.
    lasting = [version for version, passing in look["versions"] if not passing]
    look["versions"] = lasting or [version for version, _ in look["versions"]]
    first, *others = look["ids"]
    anims = {name: i for name, i in npcs[first]["anims"].items() if i >= 0}
    if first in IDLES:
        anims["Idle"] = IDLES[first]
    look["npc"] = {**npcs[first], "anims": anims}
    look["more"] = other_moves(others, npcs)


def extra_look(boss, extra, npcs):
    look = {"page": extra.get("page", boss), "title": extra["name"], "versions": []}
    if "npcs" in extra:
        first, *others = extra["npcs"]
        return {**look, "ids": extra["npcs"], "npc": {**npcs[first]}, "more": other_moves(others, npcs)}
    npc = {**decode_npc(b"\0"), "models": extra["models"], "anims": {"Idle": extra["idle"]}}
    return {**look, "ids": [extra["object"]], "npc": npc, "more": [], "object": True}


def looks_of(boss, pages, wiki, npcs):
    """Returns the different looks of a boss. Looks that only occur in a cutscene are left out if there are others."""
    looks = group_npcs(pages, wiki, npcs)
    played = [look for look in looks if not all("CUTSCENE" in npc_name(i) for i in look["ids"])]
    looks = played or looks
    for look in looks:
        complete(look, npcs)
    looks = [look for look in looks if is_visible(look["npc"])]
    looks.sort(key=lambda look: (pages.index(look["page"]), min(look["ids"])))  # the game numbers phases in order
    looks += [extra_look(boss, extra, npcs) for extra in EXTRA.get(boss, [])]
    for look in looks:
        look["npc"]["name"] = look["title"]
    add_labels(looks)
    return looks


def all_bosses(npcs):
    """Returns the boss names with their looks, and the bosses that the local game cache does not hold."""
    wiki = wiki_bosses()
    families = {}
    for page in [*wiki, *EXTRA]:
        boss = BOSS_OF.get(page, page)
        families[boss] = FAMILIES.get(boss, [boss])
    found, absent = {}, []
    for boss, pages in sorted(families.items(), key=lambda item: item[0].lower().removeprefix("the ")):
        if looks := looks_of(boss, pages, wiki, npcs):
            found[boss] = looks
        else:
            absent.append(boss)
    return found, absent


def section_of(boss, wiki):
    """The kind of boss: the heading of the wiki's list that it stands under."""
    sections = (wiki[page]["section"] for page in FAMILIES.get(boss, [boss]) if page in wiki)
    return SECTIONS.get(boss) or next(filter(None, sections), "")
