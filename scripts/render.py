"""Render a Jaws tape to video: the replayed game (every frame, with game audio) plus the model, its buttons, score
and stated reason. Normal game speed; model thinking time is removed (the game was paused while it decided).

uv run python -I scripts/render.py tapes/<id> [--short] [--from N] [--to N] [--out FILE] [--title T]
  default: 1920x1080 (game on the left, panel on the right); --short: 1080x1920 for YouTube Shorts
"""
import argparse, json, subprocess, sys, textwrap; sys.path.insert(0, '.')
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from referee.mame import Mame
from referee.match import ROM, ram_hash, records, step

ap = argparse.ArgumentParser()
ap.add_argument('tape'); ap.add_argument('--short', action='store_true')
ap.add_argument('--from', dest='first', type=int, default=1); ap.add_argument('--to', type=int, default=0)
ap.add_argument('--out', default=''); ap.add_argument('--title', default='')
a = ap.parse_args()
tape = Path(a.tape)
meta = json.loads((tape / 'meta.json').read_text())
recs = records(tape)
F = meta['frames_per_decision']
last = a.to or recs[-1]['decision']
out = Path(a.out) if a.out else Path('renders') / f"{tape.name}{'-short' if a.short else ''}{'' if (a.first, a.to) == (1, 0) else f'-{a.first}-{last}'}.mp4"
out.parent.mkdir(parents=True, exist_ok=True)

HZ = 60.0988                               # NES (NTSC) refresh rate in MAME
SF = '/System/Library/Fonts/SFNS.ttf'
font = lambda s: ImageFont.truetype(SF, s)
C = (70, 170, 255)
BG, CARD, DIM, TXT, ON = (6, 8, 14), (16, 20, 32), (130, 140, 160), (238, 238, 238), (255, 210, 63)
def who(spec):
    kind, model = spec.split(':', 1)
    model = model.removesuffix('@text')
    maker = {'claude': 'Anthropic', 'ollama': 'local model', 'dummy': 'test dummy'}.get(kind, kind)
    pretty = (' '.join(w.capitalize() for w in model.split('-')[:2]) if model.startswith('claude-') else model)
    return model, maker, pretty


coop = meta.get('p2', 'none') != 'none'
model, maker, pretty = who(meta['p1'])
if coop:
    pretty = f"{pretty} and {who(meta['p2'])[2]}"
COL = {meta['p1']: (70, 170, 255), meta.get('p2'): (255, 140, 60)}
last_player = [meta['p1']]

if a.short:
    W, H = 1080, 1920
    GW, GH = 1080, 1012; GX, GY = 0, 400
    box = (30, GY + GH + 24, 1050, 1890)
    fs = dict(name=54, sub=30, stat=40, why=40, wrap=44, lines=4, pad=120)
else:
    W, H = 1920, 1080
    GW, GH = 1024, 960; GX, GY = 40, 60
    box = (1104, 60, 1880, 1020)
    fs = dict(name=50, sub=30, stat=40, why=40, wrap=30, lines=11, pad=170)
F_ = {k: font(v) for k, v in fs.items() if k in ('name', 'sub', 'stat', 'why')}


def pad(d, x, y, held, s):
    """A small NES pad: the D-pad and B/A light up when held."""
    u = s // 3
    for name, (cx, cy) in {'up': (1, 0), 'left': (0, 1), 'right': (2, 1), 'down': (1, 2)}.items():
        d.rounded_rectangle([x + cx * u, y + cy * u, x + cx * u + u - 4, y + cy * u + u - 4], 6,
                            fill=ON if name in held else (40, 46, 62))
    d.rectangle([x + u, y + u, x + 2 * u - 4, y + 2 * u - 4], fill=(40, 46, 62))
    for i, b in enumerate(('b', 'a')):
        cx = x + 3.6 * u + i * 1.3 * u
        d.ellipse([cx, y + u * 0.9, cx + u * 1.1, y + u * 2.0], fill=(230, 60, 60) if b in held else (40, 46, 62))
        d.text((cx + u * 0.55, y + u * 2.5), b.upper(), font=F_['sub'], fill=DIM, anchor='mm')


def panel(img, rec):
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    ans = rec['answer']
    st = rec['facts']
    spec = rec.get('player') or last_player[0]
    last_player[0] = spec
    model, maker, _ = who(spec)
    C = COL.get(spec, (70, 170, 255))
    d.rounded_rectangle([x0, y0, x1, y1], 22, fill=CARD, outline=C, width=4)
    d.text((x0 + 28, y0 + 22), model, font=F_['name'], fill=C)
    if not a.short:
        d.text((x1 - 28, y0 + 32), maker, font=F_['sub'], fill=DIM, anchor='ra')
    y = y0 + 22 + fs['name'] + 18
    if st.get('game_over'):
        d.text((x0 + 28, y), f"GAME OVER   score {st['score']:,}", font=F_['stat'], fill=(255, 90, 90))
    else:
        d.text((x0 + 28, y), f"score {st['score']:,}    lives {st['lives']}", font=F_['stat'], fill=TXT)
    y += fs['stat'] + 24
    held = set(ans['buttons']) if ans else set()
    if a.short:   # pad in the top-right corner, the reason under the stats
        pad(d, x1 - 28 - round(fs['pad'] * 2.25), y0 + 26, held, fs['pad'])
        if ans:
            d.text((x0 + 28, y), f"#{rec['decision']}  thought {ans['seconds']:.1f}s", font=F_['sub'], fill=DIM)
        y += fs['sub'] + 26
    else:
        pad(d, x0 + 28, y, held, fs['pad'])
        if ans:
            d.text((x1 - 28, y + 8), f"#{rec['decision']}", font=F_['sub'], fill=DIM, anchor='ra')
            d.text((x1 - 28, y + 8 + fs['sub'] + 10), f"thought {ans['seconds']:.1f}s", font=F_['sub'], fill=DIM, anchor='ra')
        y += fs['pad'] + 30
    why = (ans or {}).get('why') or ('(no valid answer: no buttons this turn)' if ans else '')
    lines = textwrap.wrap(f'"{why}"', fs['wrap']) if why else []
    if len(lines) > fs['lines']:
        lines = lines[:fs['lines']]; lines[-1] = lines[-1].rstrip('.,') + '…'
    for i, line in enumerate(lines):
        d.text((x0 + 28, y + i * (fs['why'] + 12)), line, font=F_['why'], fill=TXT)


def header(img, rec):
    d = ImageDraw.Draw(img)
    title = a.title or f'Can {pretty} beat Jaws?'
    for i, line in enumerate(textwrap.wrap(title.upper(), 20)[:2]):
        d.text((W / 2, 90 + i * 100), line, font=font(84), fill=(255, 255, 255), anchor='mm')
    secs = (rec['decision'] - 1) * F / HZ
    d.text((W / 2, 330), f"{secs:4.0f}s played   ·   decision #{rec['decision']}", font=font(40), fill=DIM, anchor='mm')


wav = out.with_suffix('.wav')
m = Mame(ROM, wav=wav)
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                       '-r', str(HZ), '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18',
                       str(out.with_suffix('.video.mp4'))], stdin=subprocess.PIPE)
skip_frames = 0
try:
    m.load(tape / 'start.sta')
    for rec in recs:
        if rec['decision'] < a.first:
            step(m, rec, F); skip_frames += F; continue
        if rec['decision'] > last:
            break
        base = Image.new('RGB', (W, H), BG)
        panel(base, rec)
        if a.short:
            header(base, rec)
        def put(k):
            frame = base.copy()
            frame.paste(Image.fromarray(m.frame()).resize((GW, GH), Image.NEAREST), (GX, GY))
            ff.stdin.write(frame.tobytes())
        step(m, rec, F, put)
    ok = last != recs[-1]['decision'] or ram_hash(m.ram()) == meta.get('final_ram_sha1')
finally:
    m.close(); ff.stdin.close(); ff.wait()
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(out.with_suffix('.video.mp4')),
                '-ss', f'{(skip_frames + 2) / HZ:.4f}', '-i', str(wav),
                '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', str(out)], check=True)
out.with_suffix('.video.mp4').unlink(); wav.unlink()
print('render', out, 'replay verified' if ok else 'REPLAY MISMATCH')
