# Jaws (NES) notes

ROM: `~/Downloads/Jaws.zip` holds `Jaws (USA).nes` (65,552 bytes, SHA-1 `52d1645037756d76a656ea358e88209aefbd1bd6`).
Bring your own ROM: `rom/` is gitignored and the ROM is never committed.

Emulator: standalone MAME, system `nes` with `-cart`, driven frame by frame through `referee/bridge.lua`
(the same lockstep bridge as the Terminator 2 project). Screen 256x240 at 60.0988 Hz.

## Controls (found by testing)

| Button | Sea map | Dive |
|---|---|---|
| D-pad | steer the boat | swim |
| B | | fire a harpoon in the facing direction (one per press) |
| A | | no visible effect found yet |

## RAM ($0000-$07FF, found by diffing dumps)

| Address | Meaning |
|---|---|
| `$0380-$0385` | score, six decimal digits one per byte, most significant first; the screen adds a trailing 0 |
| `$0387` | lives left, counting the one being played (3 at the start; 0 = game over) |
| `$05B5` | scene: `$E9` sea map, `$F3` "you've hit something", `$EA` dive, `$EC` get ready |

Scenes not yet labelled (ports, the bonus stage, the Jaws fight) show up in the facts as `other 0x..`.
