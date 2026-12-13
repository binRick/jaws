"""Mix the making-of soundtrack and mux the final video.
Run with a Python that has numpy + soundfile:  python doc_mix.py renders/doc OUT.mp4"""
import json, re, subprocess, sys
from pathlib import Path
import numpy as np, soundfile as sf
DOC, OUT = Path(sys.argv[1]), Path(sys.argv[2]); SR = 48000
T = json.loads((DOC / 'timeline.json').read_text())
total = T[-1]['start'] + T[-1]['len']
mix = np.zeros((int(total * SR) + SR, 2), 'float32')

def load(src, ss=0.0, n=None):
    # the NES square waves start on hard edges; a gentle low-pass keeps them from clicking under the voice
    cmd = ['ffmpeg', '-v', 'error', '-ss', f'{ss:.3f}', '-i', str(src)] + (['-t', f'{n:.3f}'] if n else []) + ['-af', 'lowpass=f=7000', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-']
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, 'float32').reshape(-1, 2).copy()

def fades(a, fin, fout):
    for n, end in ((int(fin * SR), False), (int(fout * SR), True)):
        n = min(n, len(a) // 2)
        if n < 2: continue
        r = (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, n))).astype('float32')[:, None]
        if end: a[-n:] *= r[::-1]
        else: a[:n] *= r
    return a

BED = 10 ** (-17 / 20)   # game sound sits well under the voice
for t in T:
    for b in t['beds']:
        try:
            a = fades(load(b['src'], 0, b['len']) * BED, 0.25, 0.25)
        except subprocess.CalledProcessError:   # a clip with no sound track (the button test)
            continue
        i = int((t['start'] + b['at']) * SR); mix[i:i + len(a)] += a[:len(mix) - i]
    v, sr = sf.read(t['vo'], dtype='float32', always_2d=True)
    assert sr == SR, sr
    if v.shape[1] == 1: v = np.repeat(v, 2, axis=1)
    i = int(t['vo_at'] * SR); mix[i:i + len(v)] += v
mix = mix[:int(total * SR)]
fades(mix, 0.02, 1.5)
sf.write(DOC / 'mix-raw.wav', mix, SR, subtype='FLOAT')
m = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(DOC / 'mix-raw.wav'), '-af', 'loudnorm=I=-16:TP=-1.5:print_format=json', '-f', 'null', '-'], capture_output=True, text=True).stderr
j = json.loads(re.search(r'\{[^{}]*"input_i"[^{}]*\}', m).group(0))
gain = min(-16 - float(j['input_i']), -1.5 - float(j['input_tp']))
mix *= 10 ** (gain / 20)
sf.write(DOC / 'mix.wav', mix, SR, subtype='FLOAT')
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', str(DOC / 'scenes.txt'), '-i', str(DOC / 'mix.wav'),
                '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', str(OUT)], check=True)
print('gain', round(gain, 2), 'dB; wrote', OUT, 'marks', ','.join(f"{t['start']:.2f}" for t in T[1:]))
