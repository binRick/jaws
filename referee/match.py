"""Run one Jaws game: every N frames the model sees the screen and facts and chooses buttons to hold.

Tape (tapes/<id>/): meta.json, start.sta, decisions.jsonl (one line per decision with the answer and the exact inputs
applied), shots/<n>.png (what the player saw, 3x). replay() re-runs the inputs and checks the final RAM hash.
"""
import hashlib
import json
import shutil
import time
from datetime import datetime
from pathlib import Path

from PIL import Image

from referee import players as P
from referee.mame import Mame, BUTTONS
from referee.jaws_facts import facts as raw_facts

ROM = Path("rom/Jaws (USA).nes")
TAIL = 15                     # after the last life is lost, keep recording this many idle turns (the game-over screen)
FIRE_ON, FIRE_PERIOD = 2, 6   # a held fire button is tapped: pressed 2 frames of every 6 (the game fires once per press)


def schedule(buttons: list[str], frames: int) -> list[int]:
    """Per-frame joypad mask for one decision. Deterministic: replay and render reuse it."""
    held = sum(BUTTONS[b] for b in buttons if b not in ("a", "b"))
    fire = sum(BUTTONS[b] for b in buttons if b in ("a", "b"))
    return [held | (fire if k % FIRE_PERIOD < FIRE_ON else 0) for k in range(frames)]


def player_facts(raw: dict) -> dict:
    if raw["out"]:
        return {"game_over": True, "score": raw["score"]}
    return {"score": raw["score"], "lives": raw["lives"], "scene": raw["scene"]}


def ram_hash(ram: bytes) -> str:
    return hashlib.sha1(ram).hexdigest()


def step(m: Mame, rec: dict, frames: int, on_frame=None) -> None:
    for k, mask in enumerate(schedule(rec["answer"]["buttons"] if rec["answer"] else [], frames)):
        m.run(1, mask)
        if on_frame:
            on_frame(k)


def run_match(p1: str, *, decisions: int = 300, frames: int = 12, tapes: Path = Path("tapes"),
              tag: str = "", start: Path = Path("states/1p.sta"), log=print) -> Path:
    mid = datetime.now().strftime("%Y%m%d-%H%M%S") + (f"-{tag}" if tag else "")
    tape = tapes / mid
    (tape / "shots").mkdir(parents=True)
    shutil.copy(start, tape / "start.sta")
    seat = P.make(p1, "Player 1", None, frames)
    meta = {"id": mid, "p1": p1, "p2": "none", "frames_per_decision": frames, "max_decisions": decisions,
            "fire_on": FIRE_ON, "fire_period": FIRE_PERIOD,
            "start_state": str(start), "start_sha1": hashlib.sha1(start.read_bytes()).hexdigest(),
            "prompt": P.rules("Player 1", None, frames), "started": time.time()}
    (tape / "meta.json").write_text(json.dumps(meta, indent=2))
    m = Mame(ROM)
    m.load(start)
    out = (tape / "decisions.jsonl").open("w")
    n = tail = 0
    try:
        for n in range(1, decisions + 1):
            shot = tape / "shots" / f"{n:04d}.png"
            Image.fromarray(m.frame()).resize((P.SHOT_W, P.SHOT_H), Image.NEAREST).save(shot)
            raw = raw_facts(m.ram())
            if raw["out"]:
                if tail == 0:
                    log("game over")
                tail += 1
                if tail > TAIL:
                    n -= 1; break
                rec = {"decision": n, "frame": m.frame_number, "facts": player_facts(raw), "raw": raw, "answer": None}
                step(m, rec, frames)
                out.write(json.dumps(rec) + "\n"); out.flush()
                continue
            facts = player_facts(raw)
            a = seat.decide(n, shot, facts)
            rec = {"decision": n, "frame": m.frame_number, "facts": facts, "raw": raw, "answer": a.__dict__}
            step(m, rec, frames)
            out.write(json.dumps(rec) + "\n"); out.flush()
            log(f"#{n:4d} {seat.label()}: {'+'.join(a.buttons) or '-'} ({a.seconds:.1f}s)"
                f"{'' if a.ok else ' !' + a.error[:40]} {a.why[:70]}  {facts}")
        meta.update(ended=time.time(), decisions=n, final_ram_sha1=ram_hash(m.ram()), final_frame=m.frame_number,
                    final=raw_facts(m.ram()))
        (tape / "meta.json").write_text(json.dumps(meta, indent=2))
    except BaseException as e:
        (tape / "error.txt").write_text(f"{type(e).__name__}: {e}")
        raise
    finally:
        out.close(); m.close()
    return tape


def records(tape: Path) -> list[dict]:
    return [json.loads(line) for line in (tape / "decisions.jsonl").open() if line.strip()]


def replay(tape: Path) -> bool:
    """Re-run the recorded inputs from start.sta; True when the final RAM matches the tape exactly."""
    meta = json.loads((tape / "meta.json").read_text())
    m = Mame(ROM)
    try:
        m.load(tape / "start.sta")
        for rec in records(tape):
            step(m, rec, meta["frames_per_decision"])
        return ram_hash(m.ram()) == meta.get("final_ram_sha1")
    finally:
        m.close()
