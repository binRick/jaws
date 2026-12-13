"""Drive the standalone `mame` binary (system nes, cartridge Jaws (USA)) in lockstep through referee/bridge.lua.

One joypad: run(frames, mask) holds the buttons in mask (see the bit constants) for that many frames."""
import subprocess
import tempfile
from pathlib import Path

import numpy as np

BRIDGE = Path(__file__).with_name("bridge.lua")
A, B, SELECT, START, UP, DOWN, LEFT, RIGHT = 1, 2, 4, 8, 16, 32, 64, 128
BUTTONS = {"a": A, "b": B, "select": SELECT, "start": START, "up": UP, "down": DOWN, "left": LEFT, "right": RIGHT}


class MameError(Exception):
    pass


class Mame:
    def __init__(self, cart: Path, mame: str = "mame", sound: bool = False, wav: Path | None = None):
        self.tmp = tempfile.TemporaryDirectory(prefix="jaws-mame-")
        t = Path(self.tmp.name)
        (t / "cart.nes").write_bytes(Path(cart).read_bytes())
        for d in ("nvram", "cfg", "sta", "snap", "diff"):
            (t / d).mkdir()  # fresh nvram/eeprom every run: no high-score table carried between matches
        args = [mame, "nes", "-cart", str(t / "cart.nes"), "-nvram_directory", str(t / "nvram"),
                "-cfg_directory", str(t / "cfg"), "-state_directory", str(t / "sta"),
                "-snapshot_directory", str(t / "snap"), "-diff_directory", str(t / "diff"),
                "-noreadconfig", "-skip_gameinfo", "-nothrottle", "-video", "none", "-window",
                "-autoboot_script", str(BRIDGE), "-autoboot_delay", "0"]
        if wav:
            args += ["-wavwrite", str(wav), "-sound", "none" if not sound else "coreaudio"]
        elif not sound:
            args += ["-sound", "none"]
        self.p = subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=(t / "mame.log").open("w"),
                                  text=True, bufsize=1)
        self.frame_number = int(self._expect("ready").split()[1])

    def _send(self, line: str) -> None:
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def _expect(self, word: str) -> str:
        for line in self.p.stdout:
            if line.startswith("@@ "):
                body = line[3:].strip()
                if body.startswith("error"):
                    raise MameError(body)
                if body.startswith(word):
                    return body
        log = (Path(self.tmp.name) / "mame.log").read_text()[-1500:]
        raise MameError(f"mame exited (code {self.p.poll()}) while waiting for {word!r}: {log}")

    def run(self, frames: int, mask: int = 0) -> None:
        self._send(f"run {frames} {int(mask)}")
        self.frame_number = int(self._expect("ready").split()[1])

    def frame(self) -> np.ndarray:
        """Current screen as an RGB array (the visible area)."""
        path = Path(self.tmp.name) / "frame.raw"
        _, w, h = self._ask(f"frame {path}", "frame").split()
        a = np.frombuffer(path.read_bytes(), dtype=np.uint8).reshape(int(h), int(w), 4)
        return a[:, :, [2, 1, 0]].copy()  # BGRA -> RGB

    def ram(self) -> bytes:
        path = Path(self.tmp.name) / "ram.bin"
        self._ask(f"ram {path}", "ram")
        return path.read_bytes()

    def _ask(self, line: str, word: str) -> str:
        self._send(line)
        return self._expect(word)

    def load(self, sta: Path) -> None:
        """Load a state file written by save() (copied into this session's state folder)."""
        d = Path(self.tmp.name) / "sta" / "nes"
        d.mkdir(parents=True, exist_ok=True)
        (d / "_load.sta").write_bytes(Path(sta).read_bytes())
        self._ask("load _load", "load")
        self.run(2)  # MAME applies the load at the end of a frame; the next frame redraws the screen

    def save(self, name: str) -> Path:
        self._ask(f"save {name}", "save")
        self.run(1)  # MAME writes the state at the end of the frame
        return Path(self.tmp.name) / "sta" / "nes" / f"{name}.sta"

    def close(self) -> None:
        if self.p.poll() is None:
            try:
                self._send("quit")
                self.p.wait(timeout=10)
            except Exception:
                self.p.kill()
        self.tmp.cleanup()
