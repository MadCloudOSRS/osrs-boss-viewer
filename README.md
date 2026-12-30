# OSRS Boss Viewer

Every Old School RuneScape boss, with its phases and looks, as an animated 3D model in the browser: turn it, zoom in,
step through its animations frame by frame and copy the address to share what is on screen. The list can be searched,
and filtered on the kind of boss.

## Run it locally

The site in `docs/` is static and has no dependencies, but a browser only loads it from a web server:

```sh
python3 -m http.server --directory docs
```

Then open <http://localhost:8000>. It needs a browser with WebGL and `DecompressionStream`: Chrome 108, Firefox 113,
Safari 16.4 or newer.

## Update it after a game update

The models come from the game cache that [RuneLite](https://runelite.net) keeps on disk, which the build only reads. It
needs Python 3.12 or newer and nothing else. Start RuneLite once so that it downloads the update, and then run:

```sh
python3 tools/build.py
python3 -m unittest discover tools
```

This replaces `docs/data`. For a new boss, run `python3 tools/update_data.py` first. It refreshes the lists in
`tools/data` from the OSRS Wiki and from the RuneLite version that Gradle last downloaded for a plugin, and needs a JDK.

A few lists at the top of `tools/looks.py`, `tools/moves.py` and `tools/build.py` hold what the game data does not say,
such as which pages of the wiki are one boss. The build or a test fails when a list needs a new entry.

## How it works

| File | Purpose |
| --- | --- |
| `tools/cache.py` | Reads the game cache and its models, animations and NPCs |
| `tools/animation.py` | Poses a model for each frame of an animation |
| `tools/bake.py` | Colours the models and writes the compact files in `docs/data` |
| `tools/update_data.py` | Refreshes the lists of bosses and names in `tools/data` |
| `tools/names.py` | Looks up those names |
| `tools/looks.py` | Finds the bosses and their different looks |
| `tools/moves.py` | Finds the animations of a boss |
| `tools/build.py` | Bakes all of it |
| `docs/data.js` | Downloads and unpacks the data, only when it is needed |
| `docs/model.js` | Turns the data into meshes and frames |
| `docs/renderer.js` | Draws them with WebGL, in the game's own drawing order |
| `docs/camera.js` | Mouse, touch and keyboard control |
| `docs/viewer.js` | The page itself |

## Credits

Created using intellectual property belonging to Jagex Limited under the terms of Jagex's Fan Content Policy. This content
is not endorsed by or affiliated with Jagex.

The licence in `LICENSE` covers the code. The models, animations and textures in `docs/data` belong to Jagex.

The list of bosses in `tools/data/bosses.json` comes from the [OSRS Wiki](https://oldschool.runescape.wiki), under
[CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/). The names in `tools/data/names.json` and
`tools/data/hiscores.json` come from [RuneLite](https://github.com/runelite/runelite), under its BSD 2-Clause licence.
