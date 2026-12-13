"""Charts for the making-of video (1920x1080 PNGs, dark). Data: renders/doc/series.json (from the tapes)."""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
out = Path(sys.argv[1]); D = json.loads((out / 'series.json').read_text())
SF = '/System/Library/Fonts/SFNS.ttf'
f = lambda s: ImageFont.truetype(SF, s)
BG, GRID, TXT, DIM = (6, 8, 14), (44, 48, 60), (239, 239, 239), (156, 156, 156)
COL = {'opus': '#338ced', 'sonnet': '#e76624', 'haiku': '#00a888', 'coop': '#d28e05', 'dummy': '#8a8f9c'}
NAME = {'opus': 'Claude Opus', 'sonnet': 'Claude Sonnet', 'haiku': 'Claude Haiku', 'coop': 'Opus + Sonnet team', 'dummy': 'Test dummy (no AI)'}

def canvas(title, sub):
    img = Image.new('RGB', (1920, 1080), BG); d = ImageDraw.Draw(img)
    d.text((120, 80), title, font=f(64), fill=TXT); d.text((120, 165), sub, font=f(34), fill=DIM)
    return img, d

def hbars(rows, title, sub, fmt, name):
    img, d = canvas(title, sub)
    top, h, gap, x0, x1 = 290, 110, 34, 560, 1650
    mx = max(v for _, v in rows)
    for i, (k, v) in enumerate(rows):
        y = top + i * (h + gap)
        d.text((x0 - 30, y + h / 2), NAME[k], font=f(40), fill=TXT, anchor='rm')
        w = max(8, (x1 - x0) * v / mx)
        d.rounded_rectangle([x0, y + 14, x0 + w, y + h - 14], 4, fill=COL[k])
        d.text((x0 + w + 22, y + h / 2), fmt(v), font=f(44), fill=TXT, anchor='lm')
    img.save(out / name)

S = D['stats']
hbars(sorted([(k, S[k]['final']) for k in S], key=lambda r: -r[1]), 'Final scores', 'One full game each, same start, no time limit', lambda v: f'{v:,}', 'scores.png')
hbars([(k, float(S[k]['fire'].rstrip('%'))) for k in ('opus', 'sonnet', 'coop', 'haiku')], 'How often they held the fire button', 'Share of decisions with B held', lambda v: f'{v:.0f}%', 'fire.png')
hbars([(k, float(S[k]['mean'])) for k in ('coop', 'opus', 'sonnet', 'haiku')], 'Thinking time per decision', 'Average seconds each 0.2-second turn waited for an answer', lambda v: f'{v:.1f} s', 'think.png')

img, d = canvas('The score race', 'Score against seconds of game played')
L, T, R, B = 220, 270, 1380, 960
mx_t = max(s[-1][0] for s in D['series'].values()); mx_s = 2000
X = lambda t: L + (R - L) * t / mx_t; Y = lambda s: B - (B - T) * s / mx_s
for s in range(0, 2001, 500):
    d.line([L, Y(s), R, Y(s)], fill=GRID, width=1); d.text((L - 20, Y(s)), f'{s:,}', font=f(28), fill=DIM, anchor='rm')
for t in range(0, int(mx_t) + 1, 30):
    d.text((X(t), B + 30), f'{t}s', font=f(28), fill=DIM, anchor='mm')
ends = []
for k in ('dummy', 'haiku', 'coop', 'opus', 'sonnet'):
    pts = []; prev = None
    for t, s in D['series'][k]:
        if prev is not None: pts.append((X(t), Y(prev)))
        pts.append((X(t), Y(s))); prev = s
    d.line(pts, fill=COL[k], width=5 if k != 'dummy' else 3, joint='curve')
    ends.append([pts[-1][1], k, pts[-1][0]])
ends.sort()
for i in range(1, len(ends)):
    if ends[i][0] - ends[i - 1][0] < 46: ends[i][0] = ends[i - 1][0] + 46
for y, k, x in ends:
    yy = Y(D['series'][k][-1][1])
    d.ellipse([x - 8, yy - 8, x + 8, yy + 8], fill=COL[k])
    d.text((1420, y), f"{NAME[k]}  {D['series'][k][-1][1]:,}", font=f(32), fill=TXT, anchor='lm')
img.save(out / 'race.png')

img, d = canvas('Steering a diver who was already dead', 'After a fatal hit the game plays a two-second sinking animation: about 11 turns')
d.text((960, 470), f"{D['dead']['turns']}", font=f(260), fill=(255, 210, 63), anchor='mm')
d.text((960, 640), 'turns spent swimming a dead diver, across 12 deaths', font=f(48), fill=TXT, anchor='mm')
d.text((960, 760), f"{D['dead']['minutes']:.1f} minutes of thinking.  Times a model noticed: 2 (both in the co-op game)", font=f(40), fill=DIM, anchor='mm')
img.save(out / 'dead.png')
print('charts ok')
