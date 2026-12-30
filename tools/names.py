"""The names in data/, which update_data.py refreshes, and what the texts on the page need from them."""
import functools
import itertools
import json
import re
from pathlib import Path

DATA = Path(__file__).parent / "data"


@functools.cache
def names(kind):
    """The game's own names of its NPCs ("npc") or animations ("seq"), by id."""
    return {int(i): name for i, name in json.loads((DATA / "names.json").read_text())[kind].items()}


def npc_name(npc_id):
    return names("npc").get(npc_id, "")


def seq_name(seq_id):
    return names("seq").get(seq_id, "")


def words(name):
    return [word for word in re.split(r"[^A-Z0-9]+", name.upper()) if word]


def unique(labels):
    """Numbers the labels that occur more than once."""
    numbered = []
    for label in labels:
        free = (f"{label} {number}" for number in itertools.count(2))
        numbered.append(next(n for n in free if n not in labels + numbered) if label in numbered else label)
    return numbered
