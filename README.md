# Jaws: AI plays the NES

Language models play the 1987 NES game **Jaws** (LJN) with no human on the controller. Every 12 frames (a fifth of a
second) the game pauses; the model gets a screenshot plus the score, lives and scene read from the game's memory, and
answers with the buttons to hold and one sentence about why. Every input goes on a tape that replays frame-exact, and
the replay renders to a 1080p video or a 1080x1920 Short with the game's own sound.

## Watch

| | |
|---|---|
| [**Claude Haiku, Sonnet and Opus play NES Jaws**](https://youtu.be/r_roU5Squ9A) | one full game each: Sonnet 1,830, Opus 1,700, Haiku 330 |
| [Claude Haiku's diver was sinking and it never noticed](https://youtu.be/BvVJ7KZmKHc) | Short |
| [Claude Sonnet took on Jaws with its last life](https://youtu.be/H6fzkuwyoK0) | Short |
| [Down to one life, Claude Opus kept hunting](https://youtu.be/xF0iz1AgolM) | Short |
| [Claude Opus lost its first life without scoring a point](https://youtu.be/3AIai938pPI) | Short |
| [Claude Sonnet scored 560 on its first dive, then Jaws showed up](https://youtu.be/D6_yldfIwYA) | Short |

Same setup as the Terminator 2 project (`~/repos/t2`): MAME in lockstep through a Lua bridge.

## Run

```bash
unzip ~/Downloads/Jaws.zip -d rom                      # bring your own ROM; never committed
uv sync
.venv/bin/python -I scripts/seq.py - /tmp/boot ''      # boots, presses Start, saves states/1p.sta
.venv/bin/python -I scripts/match.py --p1 claude:claude-haiku-5-5 --decisions 2500 --tag haiku-solo
.venv/bin/python -I scripts/render.py tapes/<id>            # 1920x1080
.venv/bin/python -I scripts/render.py tapes/<id> --short --from N --to M
```

Players: `claude:<model>` (claude -p, low effort, Read tool only), `ollama:<model>`, `dummy:1`.

Notes on the game, the controls and the RAM map: [`docs/RAM.md`](docs/RAM.md).
