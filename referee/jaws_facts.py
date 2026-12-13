"""Facts read from Jaws' 2 KB of work RAM (found by diffing RAM dumps; see docs/RAM.md)."""

SCORE = range(0x380, 0x386)   # six decimal digits, one per byte, most significant first; the screen adds a trailing 0
LIVES = 0x387                 # lives left, counting the one being played (3 at the start)
SCENE = 0x5B5                 # what the game is doing (values seen so far below)
SCENES = {0xE9: "sea map", 0xF3: "encounter starting", 0xEA: "dive", 0xEC: "get ready"}


def facts(ram: bytes) -> dict:
    score = int("".join(str(ram[a] % 10) for a in SCORE)) * 10
    lives = ram[LIVES]
    return {"score": score, "lives": lives, "scene": SCENES.get(ram[SCENE], f"other {ram[SCENE]:#04x}"),
            "out": lives == 0}
