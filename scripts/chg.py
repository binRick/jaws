import sys
from pathlib import Path
d = Path(sys.argv[1]); fr = [int(x) for x in sys.argv[2].split(',')]
data = [ (d / f'{f:05d}.ram').read_bytes() for f in fr]
for a in range(2048):
    vals = [x[a] for x in data]
    if len(set(vals)) > 1 and (len(sys.argv) < 4 or eval(sys.argv[3])):
        print(hex(a), [hex(v) for v in vals])
