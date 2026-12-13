"""Extra visuals for the making-of video.
  ram TAPE DECISION OUT.png   the screen next to the RAM bytes the referee reads (score, lives, scene)
  ab  TAPE DECISION OUT.mp4   from that moment: 3 s holding A, then the same 3 s holding B, side by side
"""
import json, subprocess, sys; sys.path.insert(0, '.')
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from referee.mame import Mame, A, B
from referee.match import ROM, records, schedule, step

cmd, tape, dec, out = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3]), Path(sys.argv[4])
meta = json.loads((tape / 'meta.json').read_text()); F = meta['frames_per_decision']
SF = '/System/Library/Fonts/SFNS.ttf'; MONO = '/System/Library/Fonts/Menlo.ttc'
BG, CARD, DIM, TXT, ON = (6, 8, 14), (16, 20, 32), (130, 140, 160), (238, 238, 238), (255, 210, 63)

m = Mame(ROM)
m.load(tape / 'start.sta')
for rec in records(tape):
    if rec['decision'] >= dec: break
    step(m, rec, F)

if cmd == 'ram':
    ram = m.ram(); scr = Image.fromarray(m.frame()).resize((768, 720), Image.NEAREST)
    img = Image.new('RGB', (1920, 1080), BG); img.paste(scr, (80, 180))
    d = ImageDraw.Draw(img); mono = ImageFont.truetype(MONO, 34); small = ImageFont.truetype(SF, 30)
    hl = {**{a: (ON, 'score digits') for a in range(0x380, 0x386)}, 0x387: ((90, 200, 255), 'lives'), 0x5B5: ((255, 120, 120), 'scene')}
    y = 200
    for base in (0x370, 0x380, 0x390, None, 0x5A0, 0x5B0, 0x5C0):
        if base is None: y += 40; continue
        d.text((920, y), f'{base:04X}', font=mono, fill=DIM)
        for i in range(16):
            a = base + i; x = 1030 + i * 54
            if a in hl:
                d.rounded_rectangle([x - 6, y - 4, x + 46, y + 42], 6, fill=hl[a][0])
                d.text((x, y), f'{ram[a]:02X}', font=mono, fill=(0, 0, 0))
            else:
                d.text((x, y), f'{ram[a]:02X}', font=mono, fill=(90, 96, 112))
        y += 70
    ly = 760
    for col, label in ((ON, 'score: six bytes, one decimal digit each (the screen adds a 0)'), ((90, 200, 255), 'lives left'), ((255, 120, 120), 'which screen: sea map, dive, get ready...')):
        d.rounded_rectangle([920, ly + 6, 950, ly + 36], 6, fill=col); d.text((970, ly), label, font=small, fill=TXT); ly += 56
    img.save(out)
else:
    st = m.save('ab')
    clips = []
    for mask, name in ((A, 'A'), (B, 'B')):
        m.load(st); fr = []
        for k in range(660):
            m.run(1, mask if k % 6 < 2 else 0); fr.append(Image.fromarray(m.frame()))
        clips.append(fr)
    font = ImageFont.truetype(SF, 56)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1920x1080', '-r', '60.0988',
                           '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', str(out)], stdin=subprocess.PIPE)
    for k in range(660):
        img = Image.new('RGB', (1920, 1080), BG); d = ImageDraw.Draw(img)
        for i, (fr, name) in enumerate(zip(clips, ('Holding A', 'Holding B'))):
            x = 60 + i * 920
            img.paste(fr[k].resize((880, 825), Image.NEAREST), (x, 190))
            d.text((x + 440, 110), name, font=font, fill=ON if name.endswith('B') else TXT, anchor='mm')
        ff.stdin.write(img.tobytes())
    ff.stdin.close(); ff.wait()
m.close()
print('wrote', out)
