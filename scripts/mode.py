import sys
from pathlib import Path
d = Path(sys.argv[1])
groups = eval(sys.argv[2])  # dict name -> list of frames
data = {n: [(d / f'{f:05d}.ram').read_bytes() for f in fr] for n, fr in groups.items()}
for a in range(2048):
    per = {n: set(x[a] for x in xs) for n, xs in data.items()}
    if all(len(s) == 1 for s in per.values()) and len(set(next(iter(s)) for s in per.values())) == len(per):
        print(hex(a), {n: hex(next(iter(s))) for n, s in per.items()})
