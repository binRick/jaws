"""Run an input sequence from a state, dumping screens + RAM: python scripts/seq.py STATE OUTDIR 'down:120,a:30,...' [every]
STATE '-' boots and presses start twice (saves states/1p.sta)."""
import sys, json; sys.path.insert(0, '.')
from pathlib import Path
from PIL import Image
from referee.mame import Mame, BUTTONS, START
state, out, seq = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
every = int(sys.argv[4]) if len(sys.argv) > 4 else 30
out.mkdir(parents=True, exist_ok=True)
m = Mame(Path('rom/Jaws (USA).nes'))
if state == '-':
    m.run(360); m.run(5, START); m.run(300); m.run(5, START); m.run(120)
    Path('states').mkdir(exist_ok=True); Path('states/1p.sta').write_bytes(m.save('1p').read_bytes())
else:
    m.load(Path(state))
n = 0
for part in seq.split(','):
    if not part: continue
    keys, frames = part.rsplit(':', 1)
    mask = sum(BUTTONS[k] for k in keys.split('+') if k and k != 'none')
    for i in range(int(frames)):
        m.run(1, mask); n += 1
        if n % every == 0:
            Image.fromarray(m.frame()).save(out / f'{n:05d}-{keys}.png'); (out / f'{n:05d}.ram').write_bytes(m.ram())
(out / 'end.sta').write_bytes(m.save('end').read_bytes())
m.close()
