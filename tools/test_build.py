"""Checks that the lists in the tools still fit the game and the wiki, and that docs/ holds what the page asks for."""
import json
import math
import re
import unittest

from bake import groups_of, open_cache, skeleton_of
from build import DATA, HATS, LABEL_FIXES, OTHERS, BossBaker, bake_look, dressed
from cache import CACHE_DIR, CONFIGS, NPC_GROUP, decode_npc
from looks import EXTRA, FAMILIES, SECTIONS, TITLES, all_bosses, wiki_bosses
from moves import HUMAN_MOVES, readable
from names import DATA as NAMES
from names import unique
from update_data import boss_sections

# Bosses that were only in the game during an event years ago.
ABSENT = {"Colossal Chocco Chicken", "Durial321", "General Danknuck", "King Snagwort"}
# Hiscore entries that are not the name of one boss.
GROUPS = {
    "Barrows Chests": ["Ahrim the Blighted", "Dharok the Wretched", "Guthan the Infested", "Karil the Tainted",
                       "Torag the Corrupted", "Verac the Defiled"],
    "Chambers of Xeric": ["Tekton", "Ice demon", "Vanguard", "Vespula", "Vasa Nistirio", "Muttadile", "Great Olm"],
    "Theatre of Blood": ["The Maiden of Sugadinti", "Pestilent Bloat", "Nylocas Vasilias", "Sotetseg", "Xarpus",
                         "Verzik Vitur"],
    "Tombs of Amascut": ["Akkha", "Ba-Ba", "Kephri", "Zebak", "Tumeken's Warden", "Elidinis' Warden"],
    "Lunar Chests": ["Blood Moon", "Blue Moon", "Eclipse Moon"],
    "The Gauntlet": ["Crystalline Hunllef"], "The Corrupted Gauntlet": ["Corrupted Hunllef"],
    "The Royal Titans": ["Branda the Fire Queen", "Eldric the Ice King"],
    "The Fractured Archive": ["Archive Guardian", "Bork", "Dreadnoth the Jellied", "Ezekiel", "Moia", "Ocellus",
                              "Dagon'hai Elder", "Xarth"],
    "Mimic": ["The Mimic"], "Nightmare": ["The Nightmare"],
}


class NamesTest(unittest.TestCase):
    def test_moves_get_readable_names_without_the_boss(self):
        names = ["NPC_ZEBAK01_ATTACK_ROAR", "NPC_ZEBAK01_DEATH_01"]
        self.assertEqual(readable(names, {"ZEBAK"}), ["Attack roar", "Death"])

    def test_numbered_names_stay_different(self):
        self.assertEqual(unique(["Walk", "Walk 2", "Walk", "Walk"]), ["Walk", "Walk 2", "Walk 3", "Walk 4"])

    def test_a_boss_gets_the_heading_above_its_table(self):
        text = "== Quest bosses ==\n|[[Elvarg]]\n|a|| [[Not a boss]] text\n=== Raids ===\n|[[Great Olm|Olm]]"
        self.assertEqual(boss_sections(text), {"Elvarg": "Quest bosses", "Great Olm": "Raids"})

    def test_the_lists_name_what_the_wiki_has(self):
        wiki = wiki_bosses()
        pages = {page for family in FAMILIES.values() for page in family} | HUMAN_MOVES.keys()
        self.assertEqual((pages | SECTIONS.keys()) - wiki.keys() - FAMILIES.keys() - EXTRA.keys(), set())
        monsters = {version["name"] for boss in wiki.values() for version in boss["versions"]}
        self.assertEqual(TITLES.keys() - monsters, set())


@unittest.skipUnless(CACHE_DIR.exists(), "needs RuneLite's game cache")
class CacheTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        npcs = open_cache()[0].files(CONFIGS, NPC_GROUP)
        bosses, cls.absent = all_bosses({i: decode_npc(data) for i, data in npcs.items()})
        cls.looks = [look for looks in bosses.values() for look in looks]

    def test_only_bosses_from_past_events_are_missing(self):
        self.assertEqual(set(self.absent), ABSENT)

    def test_hats_and_label_fixes_are_for_models_of_bosses(self):
        models = {model for look in self.looks for model in look["npc"]["models"]}
        self.assertEqual((HATS.keys() | LABEL_FIXES.keys()) - models, set())

    def test_a_hat_makes_a_look_of_its_own(self):
        look = next(look for look in self.looks if HATS.keys() & set(look["npc"]["models"]))
        skin = bake_look(BossBaker(), {**look, "own": [], "others": [], "who": set()})
        bare, festive = dressed([skin], [look])
        self.assertIn("body", bare)
        self.assertNotIn("body", festive)
        self.assertTrue(festive["name"].startswith(bare["name"] + ", "))

    def test_scorpias_claws_stay_whole_while_she_moves(self):
        look = next(look for look in self.looks if 28293 in look["npc"]["models"])
        baker = BossBaker()
        model, _ = baker.model(look["npc"])
        edges = [pair for face in model.faces for pair in zip(face, face[1:])]
        longest = max(math.dist(model.verts[a], model.verts[b]) for a, b in edges)
        for seq_id in look["npc"]["anims"].values():
            for verts, _ in baker.frames(model, seq_id)[1]:
                self.assertLess(max(math.dist(verts[a], verts[b]) for a, b in edges), 1.5 * longest)


class SiteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = json.loads((DATA / "index.json").read_text())
        cls.looks = [look for boss in cls.index["bosses"] for look in boss["skins"]]
        cls.pages = {look["page"] for look in cls.looks}

    def test_every_boss_on_the_wiki_is_there(self):
        self.assertEqual(wiki_bosses().keys() - self.pages, ABSENT)

    def test_every_boss_on_the_hiscores_is_there(self):
        pages = {page.lower() for page in self.pages | {boss["name"] for boss in self.index["bosses"]}}
        for name in json.loads((NAMES / "hiscores.json").read_text()):
            for boss in GROUPS.get(name.partition(":")[0], [name]):
                self.assertIn(boss.lower(), pages)

    def test_names_are_different_within_a_boss_and_every_look_moves(self):
        for boss in self.index["bosses"]:
            names = [look["name"] for look in boss["skins"]]
            self.assertEqual(len(names), len(set(names)), boss["name"])
            for look in boss["skins"]:
                moves = [anim["name"] for anim in look["anims"]]
                self.assertEqual(len(moves), len(set(moves)), look["name"])
                self.assertTrue(boss["section"] and all(look["anims"][0]["t"]), look["name"])

    @unittest.skipUnless(CACHE_DIR.exists(), "needs RuneLite's game cache")
    def test_walk_fits_the_skeleton_of_the_idle_animation(self):
        # An animation for another skeleton pulls the model apart.
        for look in self.looks:
            own = {skeleton_of(anim["id"]) for anim in look["anims"] if "group" not in anim and anim["id"]}
            self.assertLessEqual(len(own - {None}), 1, look["name"])

    def test_the_page_knows_the_raids_and_the_group_of_other_moves(self):
        script = (DATA.parent / "viewer.js").read_text()
        raids = json.loads(re.search(r"const RAIDS = (\[.*?\]);", script)[1])
        self.assertLessEqual(set(raids), {boss["section"] for boss in self.index["bosses"]})
        self.assertIn(f"const OTHERS = {OTHERS};", script)

    def test_the_packs_hold_everything_that_the_looks_need(self):
        held = {key for entries in self.index["packs"].values() for key, _ in entries}
        needed = {texture["px"] for texture in self.index["textures"].values()}
        self.assertEqual(held, needed.union(*groups_of(self.looks)))

    def test_the_folder_holds_the_packs_and_nothing_else(self):
        sizes = {file.name: file.stat().st_size for file in DATA.iterdir() if file.name != "index.json"}
        packs = self.index["packs"].items()
        self.assertEqual(sizes, {name: sum(size for _, size in entries) for name, entries in packs})

    def test_the_page_loads_nothing_from_other_sites(self):
        files = [file for file in DATA.parent.iterdir() if file.suffix in (".html", ".css", ".js")]
        links = {link for file in files for link in re.findall(r"https?://[^/\"'`]+", file.read_text())}
        # The wiki is a link to click, and w3.org is the name of the SVG format in the icon.
        self.assertEqual(links, {"https://oldschool.runescape.wiki", "http://www.w3.org"})


if __name__ == "__main__":
    unittest.main()
