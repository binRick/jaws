"""Build the making-of video's scenes: python -I scripts/doc_make.py renders/doc
Reads scenes.json + vo-trim/*.wav; writes clips/ (tape renders), scenes/<id>.mp4 (silent video), beds/<id>.wav
(game sound under the scene) and timeline.json, for doc_mix.py to finish."""
import json, subprocess, sys; sys.path.insert(0, '.')
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
DOC = Path(sys.argv[1]); cfg = json.loads((DOC / 'scenes.json').read_text())
LEAD, TAIL, FPS, DEC = 0.45, 0.75, 60, 12 / 60.0988
SF = '/System/Library/Fonts/SFNS.ttf'; AB = '/System/Library/Fonts/Supplemental/Arial Black.ttf'
for d in ('clips', 'scenes', 'beds', 'caps'): (DOC / d).mkdir(exist_ok=True)

def sh(*a): subprocess.run([str(x) for x in a], check=True)
def dur(p): return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(p)], capture_output=True, text=True).stdout)

def clip(k, a, b):
    out = DOC / 'clips' / f'{k}-{a}-{b}.mp4'
    for attempt in range(3):   # a render once stalled with MAME idle; give each a deadline and retry
        if out.exists(): break
        try:
            subprocess.run([sys.executable, '-I', 'scripts/render.py', f"tapes/{cfg['tapes'][k]}", '--from', str(a), '--to', str(b),
                            '--out', str(out)], check=True, timeout=120 + 2 * b)
        except subprocess.TimeoutExpired:
            print('render timed out, retrying', out.name, flush=True)
            for p in out.parent.glob(out.stem + '*'): p.unlink()
    return out

def pill(text, path, color=(255, 210, 63)):
    f = ImageFont.truetype(AB, 40); w = int(ImageDraw.Draw(Image.new('RGB', (1, 1))).textlength(text, font=f)) + 56
    img = Image.new('RGBA', (w, 76), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, 75], 14, fill=(6, 8, 14, 225)); d.text((28, 38), text, font=f, fill=color, anchor='lm')
    img.save(path); return path

def title(lines, path):
    img = Image.new('RGBA', (1920, 1080), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.rectangle([0, 340, 1920, 740], fill=(6, 8, 14, 215))
    d.text((960, 480), lines[0], font=ImageFont.truetype(AB, 120), fill=(255, 210, 63), anchor='mm', stroke_width=6, stroke_fill='black')
    d.text((960, 630), lines[1], font=ImageFont.truetype(SF, 52), fill=(239, 239, 239), anchor='mm')
    img.save(path); return path

timeline = []; t0 = 0.0
for s in cfg['scenes']:
    sid = s['id']; vo = DOC / 'vo-trim' / f'{sid}.wav'
    total = LEAD + dur(vo) + TAIL
    items = []; left = total
    for i, v in enumerate(s['v']):
        last = i == len(s['v']) - 1
        if 'img' in v:
            n = v.get('secs', left / (len(s['v']) - i)); items.append(('img', DOC / v['img'], 0, n if not last else left, 1))
        else:
            src = clip(*v['clip']) if 'clip' in v else DOC / v['file']
            slow = v.get('slow', 1); nat = dur(src) * slow
            n = left if last else min(nat, left)
            items.append(('vid', src, 0, n, slow))
        left -= items[-1][3]
    args = ['ffmpeg', '-y', '-loglevel', 'error']; parts = []; beds = []
    for j, (kind, src, ss, n, slow) in enumerate(items):
        if kind == 'img':
            args += ['-loop', '1', '-framerate', str(FPS), '-t', f'{n:.3f}', '-i', str(src)]
            frames = int(n * FPS) + 1
            parts.append(f"[{j}:v]scale=3840:2160,zoompan=z='1+0.05*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1920x1080:fps={FPS},trim=duration={n:.3f},setsar=1[p{j}]")
            beds.append(None)
        else:
            nat = dur(src)
            use = min(nat, n / slow)
            args += ['-t', f'{use:.3f}', '-i', str(src)]
            pad = max(0.0, n - use * slow)
            parts.append(f"[{j}:v]setpts={slow}*(PTS-STARTPTS),fps={FPS},scale=1920:1080,setsar=1,tpad=stop_mode=clone:stop_duration={pad:.3f},trim=duration={n:.3f}[p{j}]")
            beds.append((str(src), use) if slow == 1 else None)
    chain = ''.join(f'[p{j}]' for j in range(len(items))) + f'concat=n={len(items)}:v=1:a=0[base]'
    over = []; idx = len(items); cur = '[base]'
    if s.get('cap'):
        args += ['-i', str(pill(s['cap'], DOC / 'caps' / f'{sid}-cap.png'))]
        over.append(f"{cur}[{idx}:v]overlay=60:50:enable='between(t,0.3,5.5)'[o{idx}]"); cur = f'[o{idx}]'; idx += 1
    if any(it[4] > 1 for it in items):
        sl = max(it[4] for it in items)
        args += ['-i', str(pill(f'{sl}x SLOWER', DOC / 'caps' / f'{sid}-slow.png', (239, 239, 239)))]
        over.append(f"{cur}[{idx}:v]overlay=60:{140 if s.get('cap') else 50}[o{idx}]"); cur = f'[o{idx}]'; idx += 1
    if s.get('title'):
        args += ['-i', str(title(s['title'], DOC / 'caps' / f'{sid}-title.png'))]
        over.append(f"{cur}[{idx}:v]overlay=0:0:enable='between(t,0.4,7.5)'[o{idx}]"); cur = f'[o{idx}]'; idx += 1
    graph = ';'.join(parts + [chain] + over)
    out = DOC / 'scenes' / f'{sid}.mp4'
    sh(*args, '-filter_complex', graph, '-map', cur, '-r', FPS, '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', out)
    # game sound under the scene: each real-speed clip's own audio, placed where it plays
    bed_parts = []; at = 0.0
    for (kind, src, ss, n, slow), b in zip(items, beds):
        if b: bed_parts.append({'src': b[0], 'at': at, 'len': b[1]})
        at += n
    timeline.append({'id': sid, 'start': t0, 'len': total, 'vo': str(vo), 'vo_at': t0 + LEAD, 'beds': bed_parts})
    t0 += total
    print(f'{sid}: {total:.1f}s', flush=True)
(DOC / 'timeline.json').write_text(json.dumps(timeline, indent=1))
(DOC / 'scenes.txt').write_text(''.join(f"file 'scenes/{t['id']}.mp4'\n" for t in timeline))
print('total', round(t0, 1))
