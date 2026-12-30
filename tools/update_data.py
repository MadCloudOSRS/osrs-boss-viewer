"""Refreshes data/: which NPCs are bosses, from the OSRS Wiki, and the names of NPCs and animations, from RuneLite."""
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

DATA = Path(__file__).parent / "data"
PAGE_SIZE = 5000  # the most that the wiki gives at once
API = "https://oldschool.runescape.wiki/api.php?"
GRADLE = Path.home() / ".gradle/caches/modules-2/files-2.1/net.runelite"
# Wiki pages that are not in its boss lists: bosses it files elsewhere, and parts and doubles of a boss.
MORE_PAGES = ["Kolodion", "JalTok-Jad", "Enormous Tentacle", "Tentacle (Abyssal Sire)", "Respiratory system",
              "Akkha's Shadow"]


def wiki(**query):
    request = urllib.request.Request(API + urllib.parse.urlencode({**query, "format": "json"}),
                                     headers={"User-Agent": "osrs-boss-viewer"})
    with urllib.request.urlopen(request, timeout=60) as answer:
        return json.load(answer)


def boss_sections(text):
    """Maps each page linked from the first column of the wiki's boss tables to the heading above it."""
    section, found = "", {}
    for line in text.splitlines():
        if heading := re.fullmatch(r"=+([^=]+)=+", line):
            section = heading[1].strip()
        elif link := re.match(r"\|(?:[^|\[]*\|)?\s*\[\[([^\]|]+)(\|[^\]]*)?\]\]\s*(?:<ref.*)?$", line):
            found.setdefault(link[1], section)
    return found


def fetch_monsters():
    monsters, page = [], None
    while page is None or len(page) == PAGE_SIZE:
        page = wiki(action="bucket", query="bucket('infobox_monster').select('page_name','name','id','version_anchor')"
                                           f".limit({PAGE_SIZE}).offset({len(monsters)}).run()")["bucket"]
        monsters += page
    return monsters


def redirects(titles):
    """Returns (page it leads to, title) -> title, for the titles that only send you on to another page."""
    moved = {}
    for at in range(0, len(titles), 50):  # the most that the wiki takes at once
        found = wiki(action="query", titles="|".join(titles[at:at + 50]), redirects=1)["query"].get("redirects", [])
        moved |= {(move["to"], move["from"]): move["from"] for move in found}
    return moved


def fetch_bosses():
    """Returns the wiki's bosses: page -> its section in the boss list, and the monsters on it with their NPC ids."""
    monsters = fetch_monsters()
    category = wiki(action="query", list="categorymembers", cmtitle="Category:Bosses", cmlimit=500)["query"]
    members = {member["title"] for member in category["categorymembers"] if member["ns"] == 0}
    sections = boss_sections(wiki(action="parse", page="Boss", prop="wikitext")["parse"]["wikitext"]["*"])
    in_section = {name.lower(): section for name, section in sections.items()}
    wanted = {name.lower() for name in [*members, *sections, *MORE_PAGES]}
    pages = {monster["page_name"].lower() for monster in monsters}
    links = sorted(name for name in members | sections.keys() if name.lower() not in pages and ":" not in name)
    # Some bosses are a part of a page about more: the page "Augur Metzli" sends you on to "Metzli, Teokan of Ranul".
    moved = redirects(links)
    bosses = {}
    for monster in monsters:
        page = moved.get((monster["page_name"], monster["name"]), monster["page_name"])
        if page.lower() in wanted:
            boss = bosses.setdefault(page, {"section": in_section.get(page.lower(), ""), "versions": []})
            ids = [int(i) for i in monster.get("id", []) if i.isdigit()]  # historical NPCs have ids like "hist123"
            boss["versions"].append({"name": monster["name"], "version": monster.get("version_anchor", ""), "ids": ids})
    print("Listed on the wiki without an NPC of that name, most are groups of bosses or places:")
    print("; ".join(link for link in links if link not in bosses))
    return dict(sorted(bosses.items()))


def constants(jar, name):
    """Returns the integer constants of a class in a jar as value -> name."""
    listing = subprocess.run(["javap", "-constants", "-cp", jar, name], capture_output=True, text=True,
                             check=True).stdout
    return {int(value): key for key, value in re.findall(r"int (\w+) = (\d+);", listing)}


def newest(artifact):
    """Returns the path of the newest jar of RuneLite that Gradle has downloaded."""
    jars = [p for p in GRADLE.glob(f"{artifact}/*/*/{artifact}-*.jar")
            if re.fullmatch(rf"{artifact}-[\d.]+\.jar", p.name)]
    if not jars:
        sys.exit(f"No {artifact} jar in {GRADLE}: build a RuneLite plugin first.")
    return str(max(jars, key=lambda p: [int(n) for n in p.parts[-3].split(".")]))


def hiscore_bosses(jar):
    """The bosses that have a kill count on the hiscores: a second list, which the tests check the first against."""
    listing = subprocess.run(["javap", "-c", "-p", "-constants", "-cp", jar,
                              "net.runelite.client.hiscore.HiscoreSkill"], capture_output=True, text=True,
                             check=True).stdout
    found = re.findall(r"// String ([^\n]+)\n(?:(?![^\n]*// String)[^\n]*\n)*?[^\n]*HiscoreSkillType\.BOSS", listing)
    return [name.replace("\\'", "'") for name in found]  # javap escapes them


def main():
    DATA.mkdir(exist_ok=True)
    bosses = fetch_bosses()
    api = newest("runelite-api")
    names = {kind: constants(api, f"net.runelite.api.gameval.{name}") for kind, name in
             (("npc", "NpcID"), ("seq", "AnimationID"))}
    hiscores = hiscore_bosses(newest("client"))
    for file, content in (("bosses", bosses), ("names", names), ("hiscores", hiscores)):
        (DATA / f"{file}.json").write_text(json.dumps(content, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(bosses)} wiki pages, {len(hiscores)} bosses on the hiscores, "
          f"{len(names['npc'])} NPC and {len(names['seq'])} animation names")


if __name__ == "__main__":
    main()
