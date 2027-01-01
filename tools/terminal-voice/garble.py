#!/usr/bin/env python3
"""Make the sounds that stand in for scrambled terminal text.

  garble.py OUTDIR [COUNT]

Alex, 2027-01-01: "If the voice could make gibberish sounds, that would be
amazing. If not, just static would be fine. Like radio static."
Writes OUTDIR/glitch/N.m4a: voice 3 trying to say a code, broken up
(stutters, reversed grains, warbling pitch, crushed like a bad radio link,
light static under it), and OUTDIR/static/N.m4a: bursts of radio static.
web/terminal-voice.js plays one per code string, and a few for a paragraph
of machine garbage; GARBLE there picks which set.
"""
import os, random, re, subprocess, sys, tempfile
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, resample

SR = 24000
HERE = os.path.dirname(os.path.abspath(__file__))
CODES = ['facltebicubcc', 'fndsftcnscns', 'embcrdbrdsid', 'bfubrictefxal', 'thdmncobwbsnw',
         'ipwide lert', 'asaliskwl', 'stkevctnngld', 'kgf fkeoocp', 'siklicar clwaa']
DIGITS = ['nineteen two oh one', 'three eight one one one', 'two eight one nine nine', 'seven three one',
          'three nine four one', 'three one eight eight two']


def band(x, lo, hi):
    return sosfilt(butter(4, [lo, hi], 'band', fs=SR, output='sos'), x)


def static(rng, n, level):
    w = band(rng.normal(0, 1, n), 400, 5000)
    env = np.clip(np.abs(sosfilt(butter(2, 12, 'low', fs=SR, output='sos'), rng.normal(0, 1, n))) * 6, .2, 1)
    crack = (rng.random(n) < .0015) * rng.normal(0, 4, n)
    y = w * env + crack
    return y * level / np.sqrt((y ** 2).mean())


def garble(rng, x):
    out, i = [], 0
    while i < len(x):
        g = int(SR * rng.uniform(.03, .09)); seg = x[i:i + g].copy(); r = rng.random()
        if r < .25: seg = seg[::-1]
        elif r < .45: seg = np.tile(seg, rng.integers(2, 4))
        elif r < .6: seg = resample(seg, max(8, int(len(seg) * rng.uniform(.6, 1.5))))
        elif r < .68: seg = seg * 0
        out.append(seg * np.hanning(len(seg)) ** .3); i += g
    y = np.concatenate(out)
    y = np.round(y * 12) / 12
    y = band(y, 350, 3400)
    y = y * (.6 + .4 * np.sin(np.arange(len(y)) * 2 * np.pi * rng.uniform(25, 45) / SR))
    y = y * .07 / np.sqrt((y ** 2).mean())
    return y + static(rng, len(y), .012)


def save(y, path):
    y = np.clip(y, -.95, .95)
    with tempfile.NamedTemporaryFile(suffix='.wav') as f:
        sf.write(f.name, y, SR)
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', f.name, '-ac', '1', '-c:a', 'aac',
                        '-b:a', '48k', path], check=True)


def main(out, count=12):
    import torch
    from chatterbox.tts import ChatterboxTTS
    count = int(count)
    dev = 'mps' if torch.backends.mps.is_available() else 'cpu'
    tts = ChatterboxTTS.from_pretrained(device=dev)
    os.makedirs(os.path.join(out, 'glitch'), exist_ok=True)
    os.makedirs(os.path.join(out, 'static'), exist_ok=True)
    pick = random.Random(5)
    for n in range(count):
        rng = np.random.default_rng(n)
        code = pick.choice(CODES)
        syl = '-'.join(re.findall(r'[^aeiou ]*[aeiou]+|[^aeiou ]+$', code)) or code
        text = f'{pick.choice(DIGITS)}, {syl}.'
        torch.manual_seed(n)
        wav = tts.generate(text, audio_prompt_path=os.path.join(HERE, 'voice-3.wav'),
                           exaggeration=.55, cfg_weight=.5)[0].cpu().numpy()
        cut = wav[:int(SR * pick.uniform(1.1, 1.8))]
        save(garble(rng, cut), os.path.join(out, 'glitch', f'{n}.m4a'))
        save(static(rng, int(SR * pick.uniform(1.1, 1.7)), .05), os.path.join(out, 'static', f'{n}.m4a'))
        print(n, text, flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:3])
