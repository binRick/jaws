"""Boot Jaws, tap Start, save screenshots: python scripts/explore.py OUTDIR"""
import sys; sys.path.insert(0, '.')
from pathlib import Path
from PIL import Image
from referee.mame import Mame, START, A, B, RIGHT
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
m = Mame(Path('rom/Jaws (USA).nes'))
def shot(tag): Image.fromarray(m.frame()).save(out / f'{m.frame_number:05d}-{tag}.png')
for i in range(6): m.run(60); shot('boot')
m.run(5, START); m.run(60); shot('start1')
for i in range(5): m.run(60); shot('after')
m.run(5, START); m.run(60); shot('start2')
for i in range(10): m.run(60, RIGHT); shot('right')
for i in range(5): m.run(30, A); m.run(30); shot('a')
m.save('explore'); m.close()
