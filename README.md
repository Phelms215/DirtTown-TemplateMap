# Template Map for Dirt Town

A small map to try mods on, and to copy as a start for your own. It is 256 x 192 m and uses only things from the game, so it needs no other mod.
There is no story and no job on it.

![The map from above: x goes to the right, z goes down](preview.png)

The picture is drawn from the map file by `check.py`. It is not a screenshot.

## What is on it
- **The materials in one row**, each a strip 8 x 20 m and 3 m deep with a sign: sand, gravel, clay, dirt, topsoil, duff, moraine, snow, ice, rock, concrete, asphalt, quartz, quartz gravel, rusty ore and blue ore.
- **Layers under each other**: topsoil, gravel, clay and dirt, with a pit in three steps that shows each of them.
- **A hill** with a gentle side (1 in 10) and a steep one. **A pond** with a clay bed. A few trees and grass.
- **A paved road** of 240 m, and beside it room for a line of six poles 40 m apart.
- **Plots**, level and empty: three houses, a workshop, a slab of 10 x 10 m, a trench of 60 m, and free ground. A heap of sand and one of gravel lie by the slab.
- **A yard** with the station, an excavator, a dozer, a large loader with its bucket, a hauler, a truck and a compactor.

There is no selling place. The game does not need one to load a map.

## Install
1. Install the Dirt Town Mod Loader 4.0 or newer, by veilednet.
2. Put `TemplateMap-0.1.0.zip` in the `mods` folder next to `dirttown.exe`, as it is or unpacked.
3. Start the game. The loader copies the map to your own maps, and "Template Map" is in the list.

Without the loader: copy the folder `template_map/sites/template_map` from the zip to `%APPDATA%\Dirt Town\<number>\sites\`.

Made for Dirt Town 0.2.0 (`8bc760ee0dcf`).

## Make your own map from it
1. Copy the folder `sites/template_map` and give it a new name: small letters, digits and `_` only, such as `my_quarry`.
2. Give the `.toml` in it the same name: `my_quarry/my_quarry.toml`.
3. Change `name = "Template Map"` at the top of the file. That is what the game shows.
4. Put the folder in `%APPDATA%\Dirt Town\<number>\sites\`, start the game and open it.
5. Change a line, save the file and start a **new** game on the map. An old save keeps its own ground.

You can also shape it in the game's own editor. The editor writes its rows into the same file. We have not tried whether it keeps the comments, so keep a copy.

To give it to others, make a folder like `mod/` here: a `mod.toml` with your name for it, and `sites/my_quarry/` beside it. Zip that folder.
Do not call your map `template_map`, or the two get in each other's way.

## What is in the file
| Part | What it does |
|---|---|
| `name` | The name in the list of maps |
| `recipe` | How the map is made, one row after the other. A later row changes what an earlier one made |
| `[site]` | The materials the map may hold, and the layers of the ground |
| `[field]` | The net the ground hangs on: how far apart its points are and how high they start |
| `[avatar]` | Where you stand at the start |
| `[[prop]]` | The signs |

The rows in `recipe`:

| Row | What it does |
|---|---|
| `site_rect` | The size of the map |
| `site_set` | The ground everywhere, and the weather |
| `field_move` | Lifts or lowers points of the net: hills and slopes |
| `paint` | Swaps the ground for another material, down to `thickness` metres |
| `flatten` | Brings the ground to a height: pits and level places |
| `spread` | Lays a material on top |
| `vegetation`, `tree` | Grass and trees |
| `water_level` | Fills low ground with water up to a height |
| `road` | A road along its points |
| `machine`, `attachment`, `spawn` | Machines, buckets, the station and you |

`hardness` is how sharp the edge of a brush is: 1 cuts straight down, 0 fades out from the middle.

## Good to know about materials
- **A map holds 16 materials at most**, and this one is full. The game has 17: `rusty_ore_2` is left out, because it is the same as `rusty_ore` under another name.
- **One spot holds four layers at most.** The dirt at the bottom counts as one.
- **A material from a mod**, such as `wet_concrete`: take one out of `materials` that you do not need, with its `paint` row, and put the new name in. From then on the map only loads for people who have that mod. Say so where you share it.

## Not sure yet
The file was written from the game's own maps and texts, and checked without the game. Only the game can tell:
- how round it makes the hill: the steep side comes out between 37 and 45 degrees
- whether the steps of the pit stay up, and whether the pond keeps its water
- whether hard materials are as solid in a painted strip as elsewhere, and whether snow and ice stay in summer
- which way you look at the start (it should be toward the station and the road), and how signs of two lines look
- how firm the two heaps are

## Check your map
```
python3 check.py path/to/my_quarry.toml --picture my_quarry.png
```
It needs Python 3.11 with numpy. It looks for names the game does not have, places that overlap, plots that are not level, and more. It is made for this map and
expects its hill, pond, pit and row of materials. If you take one of those out, take its lines out of `check.py` too.

`./build.sh` checks the map and packs `build/TemplateMap-0.1.0.zip`.

## Licence
MIT. Copy it, change it, share it.
