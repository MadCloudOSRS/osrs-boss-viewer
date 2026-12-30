"""Picks the animations that fit a boss, and gives them readable names.

The game server picks the attacks, so the game data does not say which animations belong to a boss. All animations on
its skeleton can be played, and the name of an animation tells whose move it is.
"""
import functools
import re
from collections import Counter

from names import names, npc_name, seq_name, words

# The Moons of Peril are called DJINN_01 to DJINN_03 in the game's data. NPC id -> start of the names of its moves.
MOONS = {13011: "NPC_DJINN_01_", 13013: "NPC_DJINN_03_", 13012: "NPC_DJINN_02_"}
# Bosses in human shape share their skeleton with every player animation, so their moves are picked by name.
HUMAN_SKELETON = 0
HUMAN_MOVES = {
    "Ahrim the Blighted": "BARROWS_QUARTERSTAFF_", "Dharok the Wretched": "BARROW_DHAROK_",
    "Guthan the Infested": "BARROW_GUTHAN_|BARROWS_WAR_SPEAR_", "Karil the Tainted": "BARROWS_REPEATING_CROSSBOW_",
    "Torag the Corrupted": "BARROW_TORAG_", "Arrav": "COA_ARRAV_", "Emissary Enforcer": "VMQ4_ENFORCER_",
    "Ennius Tullus": "VMQ4_ENNIUS_", "Gadderanks": "BURGH_GADDERANKS_", "King Roald": "SUROK_KING_ROALD_",
    "Melzar the Mad": "DRAGON_SLAYER_QIP_MELZAR", "Robert the Strong": "DS2_ROBERT_",
    "Surok Magis": "SUROK_SUROK_SPELL|WGS_SUROK_|WGS_DARK_SQUALL_", "Tarn": "LOTR_TARN_.*HUMAN|MUTANT_PART",
    "Augur Metzli": "VMQ4_(TELEPORT_|TRANSFORM_)?METZLI_", "Count Draynor": "VAMP_|VAMPIRE_",
}
HUMAN_BASICS = "HUMAN_(UNARMEDPUNCH|UNARMEDKICK|UNARMEDBLOCK|DEATH)"
# Words in animation names that say what happens, not who does it.
COMMON = set("""NPC VFX UPDATE BOSS THE AND WITH FROM HUMAN QUEST COMBAT RAIDS NEW OLD PET PHASE STAGE PART BASIC NORMAL
    IDLE READY WALK RUN CRAWL FLY FLYING FLIGHT TURN STAND SIT SLEEP SLEEPING WAKE DEATH DEAD DYING DIE SPAWN SPAWNING
    DESPAWN BIRTH EMERGE ATTACK MELEE MAGIC MAGE RANGED RANGE SPECIAL SPEC CAST CASTING SPELL SUMMON SUMMONING DEFEND
    BLOCK PARRY HIT STUN STUNNED START LOOP END FAST SLOW QUICK LEFT RIGHT FRONT BACK UP DOWN HARD STORY CHALLENGE
    CUTSCENE SMALL LARGE BIG FIRE ICE WATER AIR EARTH BLOOD SHADOW DARK HEAD HAND BODY TAIL FINAL INITIAL WEAK
    TRANSITION ENRAGED CHARGE CHARGING FIGHT FIGHTING WALKING LIVE GREEN BLACK WHITE KING QUEEN DEFENSIVE
    MASTER WILD CAVE GENERAL TOP MIN MAX""".split())
WIDESPREAD = 150  # a word in this many animation names does not point to one monster


@functools.cache
def word_counts():
    return Counter(word for name in names("seq").values() for word in set(words(name)))


def telling(name):
    """The words of a name that point to one monster."""
    return {word for word in words(name) if len(word) > 2 and not word[0].isdigit() and word not in COMMON
            and word_counts()[word] < WIDESPREAD}


def readable(moves, who):
    """Turns NPC_ZEBAK01_ATTACK_ROAR into "Attack roar": drops the words for the monster, and those in most names."""
    split = [[re.sub(r"(?<=[A-Z]{3})0*\d+$", "", word) for word in words(name)] for name in moves]
    counts = Counter(word for parts in split for word in set(parts))
    dull = {"NPC", "UPDATE", "VFX"} | {w for w in counts if len(moves) > 3 and counts[w] > 0.7 * len(moves)}
    labels = []
    for parts in split:
        kept = [word.lstrip("0") or "0" for word in parts if word not in dull and word not in who]
        if kept and kept[-1] == "1":
            kept.pop()
        labels.append(" ".join(kept or parts[-1:]).capitalize())
    return labels


def words_for(look, boss, moves):
    """The words that name this boss in the names of its animations."""
    npc_names = [] if look.get("object") else [npc_name(i) for i in look["ids"]]
    return set().union(*map(telling, [boss, look["page"], *npc_names, *map(seq_name, moves)]))


def add_moves(look, boss, skeletons):
    """Adds the other animations on the look's skeleton: its own, those of others, and the words that name the boss."""
    anims = look["npc"]["anims"]
    if "Idle" in anims:  # the Nightmare's blast form has the walk of her normal form, which does not fit its skeleton
        anims = {name: i for name, i in anims.items() if skeletons.get(i) == skeletons.get(anims["Idle"])}
        look["npc"]["anims"] = anims
    look["own"], look["others"], look["who"] = sorted_moves(look, boss, skeletons)


def sorted_moves(look, boss, skeletons):
    """Returns the look's own moves, those of others, and the words that name the boss."""
    slots = set(look["npc"]["anims"].values())
    known = slots | set(look["more"])
    used = {skeletons[i] for i in known if skeletons.get(i) is not None}
    alike = [i for i, skeleton in skeletons.items() if skeleton in used and i not in slots]
    if moon := MOONS.get(look["ids"][0]):
        return [i for i in alike if seq_name(i).startswith(moon)], [], {"DJINN"}
    if HUMAN_SKELETON in used:
        pattern = re.compile(f"{HUMAN_BASICS}$|{HUMAN_MOVES.get(look['page'], '$^')}")
        return [i for i in alike if i in look["more"] or pattern.match(seq_name(i))], [], {"HUMAN"}
    who = words_for(look, boss, known)
    # GIANT_UPDATE_BASIC_READY has no telling word, but the names that start the same way are moves of the same monster.
    stems = tuple(stem for i in slots if (stem := seq_name(i).rpartition("_")[0]).count("_") > 1)
    own = [i for i in alike if i in look["more"] or who & telling(seq_name(i)) or seq_name(i).startswith(stems)]
    if not own and len(alike) < 10:
        return alike, [], who  # too few to be shared with other monsters
    return own, [i for i in alike if i not in own], who
