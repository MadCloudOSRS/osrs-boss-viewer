"""Bakes every OSRS boss from RuneLite's local game cache into docs/data, for the page in docs/."""
import os
from multiprocessing import Pool
from pathlib import Path

from bake import Baker, groups_of, open_cache, skeleton_of, write_data
from cache import CONFIGS, NPC_GROUP, decode_npc
from looks import all_bosses, section_of, wiki_bosses
from moves import add_moves, readable
from names import seq_name, unique

DATA = Path(__file__).parent.parent / "docs/data"
WORKERS = max(1, (os.cpu_count() or 1) - 4)
OWN, OTHERS = 1, 2  # groups of moves: the boss's own, and those of other monsters with its skeleton
# Hats the game adds to bosses around Christmas, as separate models after the boss's own.
HATS = {
    **dict.fromkeys([10341, 41444, 41449, 41450, 41455, 41456, 41457, 41466, 41468, 41469, 50069, 50070, 59885, 59887,
                     59888, 63115, 63132, 63133, 63139], "Santa hat"),
    41454: "party hat",
    41464: "Christmas hats",  # the three heads of the King Black Dragon
    63137: "Christmas outfit", 63144: "Christmas outfit",
}
# Vertices that hang on no bone in the game's own models, so they stay behind when their body part moves: one on
# Persten's neck and some around Scorpia's claws. Model id -> {wrong label: label of the vertices around it}.
LABEL_FIXES = {48304: {255: 23}, 28293: {255: 167}}


class BossBaker(Baker):
    hats, label_fixes = HATS, LABEL_FIXES


def bake_looks(looks):
    """Returns the baked looks and the data they use. Looks with the same model share its work through one baker."""
    baker = BossBaker()
    return [bake_look(baker, look) for look in looks], baker.blobs, baker.textures


def bake_look(baker, look):
    skin = baker.skin(look["ids"][0], {**look["npc"], "emotes": look["own"] + look["others"]})
    labels = [*readable([seq_name(i) or "Move" for i in look["own"]], look["who"]),
              *((seq_name(i) or "Move").replace("_", " ").capitalize() for i in look["others"])]
    for anim, label in zip([anim for anim in skin["anims"] if anim.pop("emote", None)], labels, strict=True):
        anim |= {"name": label, "group": OWN if anim["id"] in look["own"] else OTHERS}
    # A move may have the same name as one of the NPC's own animations.
    for anim, label in zip(skin["anims"], unique([anim["name"] for anim in skin["anims"]])):
        anim["name"] = label
    return {**skin, "name": look["label"], "page": look["page"]}


def bake_bosses(bosses, pool):
    """Returns the baked looks by boss and place in its list, and the data they use."""
    jobs = {}
    for boss, looks in bosses.items():
        for at, look in enumerate(looks):
            jobs.setdefault((boss, tuple(look["npc"]["models"])), []).append(((boss, at), look))
    # The longest jobs first keeps every worker busy.
    jobs = sorted(jobs.values(), key=lambda job: -len(job[0][1]["own"] + job[0][1]["others"]))
    skins, blobs, textures = {}, {}, {}
    for job, result in zip(jobs, pool.imap(bake_looks, [[look for _, look in job] for job in jobs])):
        baked, job_blobs, job_textures = result
        skins |= {place: skin for (place, _), skin in zip(job, baked)}
        blobs |= job_blobs
        textures |= job_textures
    return skins, blobs, textures


def dressed(skins, looks):
    """Adds a look with each of the hats that the game gives a boss in December. The skins themselves have no hat."""
    hats = {}
    for skin, look in zip(skins, looks):
        for hat in [model for model in look["npc"]["models"] if model in HATS]:
            bare = {key: value for key, value in skin.items() if key != "body"}
            hats.setdefault(hat, {**bare, "name": f"{skin['name']}, {HATS[hat]}"})
    return skins + list(hats.values())


def data_groups(listed, textures):
    """What the page downloads together. The first look is apart, because the list shows a picture of it."""
    groups = [[texture["px"] for texture in textures.values()]]
    for boss in listed:
        groups += groups_of(boss["skins"][:1]) + groups_of(boss["skins"][1:])
    return groups


def main():
    with Pool(WORKERS) as pool:  # first, so that no worker gets a copy of the cache that this process opens
        cache, seqs = open_cache()
        bosses, absent = all_bosses({i: decode_npc(data) for i, data in cache.files(CONFIGS, NPC_GROUP).items()})
        skeletons = dict(zip(seqs, pool.map(skeleton_of, seqs, chunksize=100)))
        for boss, looks in bosses.items():
            for look in looks:
                add_moves(look, boss, skeletons)
        skins, blobs, textures = bake_bosses(bosses, pool)
    wiki = wiki_bosses()
    listed = [{"name": boss, "section": section_of(boss, wiki),
               "skins": dressed([skins[boss, at] for at in range(len(looks))], looks)}
              for boss, looks in bosses.items()]
    if missing := [boss["name"] for boss in listed if not boss["section"]]:
        raise ValueError(f"Bosses without a kind, add them to SECTIONS in looks.py: {missing}")
    write_data(DATA, {"bosses": listed, "textures": textures}, data_groups(listed, textures), blobs)
    print(f"{len(listed)} bosses, {sum(len(boss['skins']) for boss in listed)} looks, "
          f"{sum(len(data) for data in blobs.values()) / 1e6:.1f} MB")
    print(f"Not in the game cache: {', '.join(absent)}")


if __name__ == "__main__":
    main()
