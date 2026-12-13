import sys, glob
from pathlib import Path
d = Path(sys.argv[1]); rams = sorted(d.glob('*.ram'))
data = {int(p.stem): p.read_bytes() for p in rams}
conds = eval(sys.argv[2])  # list of (frame, value) pairs
hits = [a for a in range(2048) if all(data[f][a] == v for f, v in conds)]
print([hex(a) for a in hits][:60])
