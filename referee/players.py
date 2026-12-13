"""AI players for the NES game Jaws. Every button press comes from a model reply; a broken or late reply means no
buttons are pressed for that turn."""
import base64
import json
import re
import subprocess
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

SHOT_W, SHOT_H = 768, 720  # players see the 256x240 NES screen at 3x
MOVES = ("up", "down", "left", "right", "a", "b")

RULES = """You are playing the 1987 NES game Jaws (LJN). Your goal is to hunt down and destroy the great white shark
Jaws while staying alive. You have one controller: the D-pad and the A and B buttons.
How the game works:
- On the SEA MAP (seen from above) you steer Brody's boat with the D-pad. Sailing the open sea leads to encounters
  ("YOU'VE HIT SOMETHING!") that drop you into a dive. Ports (anchor icons) on the coast are where shells can be
  traded for better weapons and gear.
- In a DIVE the sea is seen from the SIDE: sky at the top, waves, deep blue water and sometimes the sea bed. You are
  the small black-and-yellow diver. The D-pad swims him and B fires a harpoon in the direction he faces.
  Shoot the jellyfish, stingrays and sharks: they give points and some leave shells to collect (swim into them).
  Touching a creature hurts the diver; losing too much costs a life.
- When Jaws appears, keep hitting him: every hit lowers JAWS' POWER (bottom right of the screen).
- The status bar shows SCORE, SHELLS, your weapon POWER level and JAWS' POWER. When your lives run out, the game is over.
Every {frames} frames (about 0.2 seconds) the game pauses and you choose which buttons to hold until the next pause.
Pressing "b" (or "a") fires repeatedly while held.
Answer with ONLY one JSON object:
{{"buttons": [zero or more of "up", "down", "left", "right", "a", "b"], "why": "one short sentence"}}"""




COOP = """
CO-OP: you are {hero}, and you share this one controller with your teammate {partner} (another AI). You take turns:
you choose the buttons for one turn, then {partner} chooses the next, and so on. The score and the lives belong to
the team. The recent choices below include your teammate's, with their reasons: keep the team's plan going, and
correct it when the screen shows it is wrong."""


def rules(hero: str, partner: str | None, frames: int) -> str:
    return RULES.format(frames=frames) + (COOP.format(hero=hero, partner=partner) if partner else "")


@dataclass
class Answer:
    buttons: list[str]      # held for the whole turn
    why: str
    raw: str
    seconds: float
    ok: bool
    error: str = ""


def parse(raw: str) -> tuple[list[str], str, str]:
    """-> buttons, why, error. Anything malformed means: press nothing this turn."""
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return [], "", "no JSON object"
    try:
        obj = json.loads(m.group(0))
    except ValueError as e:
        return [], "", f"bad JSON: {e}"
    why = str(obj.get("why", ""))[:200]
    b = obj.get("buttons")
    if isinstance(b, str):
        b = [b]
    if not isinstance(b, list) or not all(isinstance(x, str) for x in b):
        return [], why, f"bad buttons: {b!r}"
    b = [x.strip().lower() for x in b]
    bad = [x for x in b if x not in MOVES]
    if bad:
        return [], why, f"unknown buttons: {bad!r}"
    return sorted(set(b), key=MOVES.index), why, ""


def observation(decision: int, facts: dict, history: list[dict], me: str = "") -> str:
    lines = [f"Decision {decision}.", "Facts read from the game: " + json.dumps(facts, separators=(",", ":"))]
    if history:
        team = any(h.get("who", me) != me for h in history)
        lines.append(("The team's" if team else "Your") + " recent choices (oldest first):")
        lines += [f"  #{h['decision']}{(' ' + ('you' if h.get('who', me) == me else h['who'])) if team else ''}: "
                  f"buttons {h['buttons']} - {h['why']}" for h in history]
    return "\n".join(lines)


@dataclass
class Player:
    name: str               # e.g. "claude:claude-haiku-5-5" or "ollama:qwen3:4b"
    hero: str
    partner: str | None
    frames: int
    vision: bool = True
    timeout_s: float = 60.0
    history: list[dict] = field(default_factory=list)
    keep: int = 4
    effort: str = ""

    def label(self) -> str:
        return self.name.split(":", 1)[1]

    def decide(self, decision: int, screenshot: Path, facts: dict) -> Answer:
        t = time.monotonic()
        try:
            raw = self._ask(decision, screenshot, facts)
        except Exception as e:  # timeouts, HTTP errors: the player stands still this turn
            return Answer([], "", "", time.monotonic() - t, False, f"{type(e).__name__}: {e}")
        buttons, why, err = parse(raw)
        ans = Answer(buttons, why, raw, time.monotonic() - t, not err, err)
        self.history = (self.history + [{"decision": decision, "who": self.hero, "buttons": buttons, "why": why}])[-self.keep:]
        return ans

    def _ask(self, decision, screenshot, facts) -> str:
        raise NotImplementedError


class ClaudePlayer(Player):
    """claude -p, one fresh call per decision (the recent-choice window gives it short memory)."""

    def _ask(self, decision, screenshot, facts):
        model = self.label()
        prompt = observation(decision, facts, self.history, self.hero)
        if self.vision:
            prompt += f"\nThe current screen is the image file {Path(screenshot).absolute()} - Read it, then answer."
        # A bare game-playing session: only the Read tool, no MCP, skills, hooks or user/project settings, and the
        # game rules as the whole system prompt (cheap, and nothing else for the model to wander into).
        cmd = ["claude", "-p", prompt, "--model", model, "--output-format", "json",
               "--system-prompt", rules(self.hero, self.partner, self.frames),
               "--tools", "Read" if self.vision else "", "--strict-mcp-config", "--disable-slash-commands",
               "--setting-sources", "", "--no-session-persistence"]
        if self.effort:
            cmd += ["--effort", self.effort]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout_s,
                           cwd=str(Path(screenshot).parent))
        if p.returncode != 0:
            raise RuntimeError((p.stderr or p.stdout)[-300:])
        return json.loads(p.stdout).get("result", "")


class OllamaPlayer(Player):
    endpoint: str = "http://127.0.0.1:11434"

    def _ask(self, decision, screenshot, facts):
        msg = {"role": "user", "content": observation(decision, facts, self.history, self.hero)}
        if self.vision:
            msg["images"] = [base64.b64encode(Path(screenshot).read_bytes()).decode()]
        body = {"model": self.label(), "stream": False, "think": False,
                "messages": [{"role": "system", "content": rules(self.hero, self.partner, self.frames)}, msg],
                "format": {"type": "object", "properties": {
                    "buttons": {"type": "array", "items": {"type": "string", "enum": list(MOVES)}},
                    "why": {"type": "string", "maxLength": 160}}, "required": ["buttons", "why"]},
                "options": {"temperature": 0.2, "seed": 17, "num_ctx": 4096, "num_predict": 200}}
        req = urllib.request.Request(self.endpoint + "/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout_s) as r:
            msg = json.loads(r.read())["message"]
        # some thinking builds (qwen3-vl) put the whole structured answer in "thinking" even with think=false
        return msg.get("content") or msg.get("thinking", "")


class DummyPlayer(Player):
    def _ask(self, decision, screenshot, facts):
        d = ("left", "right", "up", "down")[(decision // 5) % 4]
        return json.dumps({"buttons": [d, "b"] if decision % 2 else [d], "why": "sweep"})


VISION_MODELS = {"qwen3-vl:4b", "gemma3:4b", "llava:7b"}


def make(spec: str, hero: str, partner: str | None, frames: int) -> Player | None:
    """spec: none | claude:<model> | ollama:<model>  (append @text to withhold the screenshot)."""
    if spec in ("none", ""):
        return None
    vision = not spec.endswith("@text")
    spec = spec.removesuffix("@text")
    kind = spec.split(":", 1)[0]
    if kind == "dummy":   # dummy:<seed> swims in a square firing (tests and smoke runs)
        return DummyPlayer(spec, hero, partner, frames)
    if kind == "claude":
        return ClaudePlayer(spec, hero, partner, frames, vision=vision, timeout_s=90, effort="low")
    if kind == "ollama":
        model = spec.split(":", 1)[1]
        return OllamaPlayer(spec, hero, partner, frames, vision=vision and model in VISION_MODELS, timeout_s=120)
    raise ValueError(f"unknown player spec {spec!r}")
