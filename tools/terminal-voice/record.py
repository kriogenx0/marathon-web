#!/usr/bin/env python3
"""Record the terminal voice: every paragraph in lines-GAME.json, read by
voice 3 in the "steady resolve" tone Alex chose (2026-12-31).

  record.py GAME [LIMIT]       GAME = m1, m2 or inf

Chatterbox (MIT licence) speaks, starting from voice-3.wav (Kokoro
am_onyx, Apache 2.0), exaggeration .55, cfg .5. Long paragraphs are read
a few sentences at a time and joined. Each take is checked with
faster-whisper; a take that drops or garbles words is recorded again
with another seed (up to 3 tries, best kept). Writes
web/voice/GAME/KEY.m4a (AAC 48 kbps mono) and web/voice/GAME/index.json
{key: seconds}. Safe to stop and rerun: finished clips are skipped.
said.json beside them records what each clip says, so a clip whose line
changed is recorded again and one whose line is gone is removed. Clips
from before said.json existed are kept unless redo.json names them.

by-hand.json gives the words to read for paragraphs the game scrambles on
purpose, keeping to what can still be read on screen. An empty line has
nothing to read: it gets no clip but 0 seconds in index.json, and the page
plays garbled bursts for it.

Setup (python 3.11): pip install chatterbox-tts faster-whisper
"setuptools<81"; ffmpeg on PATH. Uses Apple's GPU (mps) when there is one.
"""
import difflib, gc, json, os, re, subprocess, sys, tempfile
# PyTorch's own limits let its GPU cache outgrow a 16 GB Mac (it reached 20 GB
# and crashed), so start reclaiming sooner. Must be set before importing torch.
os.environ.setdefault('PYTORCH_MPS_LOW_WATERMARK_RATIO', '0.4')
os.environ.setdefault('PYTORCH_MPS_HIGH_WATERMARK_RATIO', '1.0')
import torch, torchaudio as ta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
SAY = {r"\bPfhor\b": "Fore", r"\bS'pht'Kr\b": "Sfit Ker", r"\bS'pht'Mnr\b": "Sfit Menner",
       r"\bS'pht'(?=[A-Z])": "Sfit ", r"\bS'pht\b": "Sfit",
       r"\bLh'owon\b": "Luh-owon", r"\bJjaro\b": "Jaro", r"\bW'rkncacnter\b": "Work-nack-nter"}
CHUNK = 45  # words per generation; Chatterbox drifts on longer text


def spoken(t):
    for a, b in SAY.items():
        t = re.sub(a, b, t)
    return t


def load_lines(game):
    """The lines to record, with by-hand.json's in place. Alien names get
    straight apostrophes, whichever kind the game used, so SAY finds them."""
    lines = json.load(open(os.path.join(HERE, f'lines-{game}.json')))
    by_hand = json.load(open(os.path.join(HERE, 'by-hand.json'))).get(game, {})
    for k, say in by_hand.items():
        lines[k]['say'] = say
    for e in lines.values():
        e['say'] = re.sub(r"\b(?:S’pht(?:’(?=[A-Z]))?|Lh’owon|W’rkncacnter)", lambda m: m[0].replace('’', "'"), e['say'])
    return lines


def chunks(t):
    sents = re.split(r'(?<=[.!?])\s+', t)
    out, cur = [], []
    for s in sents:
        if cur and len(' '.join(cur + [s]).split()) > CHUNK:
            out.append(' '.join(cur)); cur = []
        cur.append(s)
    if cur:
        out.append(' '.join(cur))
    return out


def words(t):
    return re.sub(r'[^a-z0-9 ]', '', t.lower().replace('-', ' ')).split()


def trim_mps_cache(every=25):
    """Empty the GPU cache every few steps of a take: the attention cache grows
    a little each step and PyTorch keeps every outgrown buffer."""
    from chatterbox.models.t3.inference.t3_hf_backend import T3HuggingfaceBackend as Backend
    forward, n = Backend.forward, 0

    def trimmed(self, *a, **k):
        nonlocal n
        n += 1
        if n % every == 0:
            torch.mps.empty_cache()
        return forward(self, *a, **k)
    Backend.forward = trimmed


def main(game, limit=None):
    from chatterbox.tts import ChatterboxTTS
    from faster_whisper import WhisperModel
    dev = 'mps' if torch.backends.mps.is_available() else 'cuda' if torch.cuda.is_available() else 'cpu'
    if dev == 'mps':
        trim_mps_cache()
    tts = ChatterboxTTS.from_pretrained(device=dev)
    asr = WhisperModel('small.en', device='cpu', compute_type='int8')
    lines = load_lines(game)
    out = os.path.join(ROOT, 'web', 'voice', game)
    os.makedirs(out, exist_ok=True)
    ipath = os.path.join(out, 'index.json')
    index = json.load(open(ipath)) if os.path.exists(ipath) else {}
    spath = os.path.join(out, 'said.json')
    said = json.load(open(spath)) if os.path.exists(spath) else {}
    redo = set(json.load(open(os.path.join(HERE, 'redo.json'))).get(game, []))
    for k in list(index):
        stale = k in said and said[k] != lines.get(k, {}).get('say')
        if k not in lines or stale or (k not in said and k in redo):
            del index[k]
            if not lines.get(k, {}).get('say') and os.path.exists(os.path.join(out, k + '.m4a')):
                os.remove(os.path.join(out, k + '.m4a'))
    for k in index:
        said.setdefault(k, lines[k]['say'])
    for k in lines:
        if not lines[k]['say']:
            index[k], said[k] = 0, ''
    for path, data in ((ipath, index), (spath, said)):
        json.dump(data, open(path, 'w'), indent=0, sort_keys=True, ensure_ascii=False)
    todo = [k for k in lines if lines[k]['say'] and (k not in index or not os.path.exists(os.path.join(out, k + '.m4a')))]
    if limit:
        todo = todo[:int(limit)]
    weak = []
    for n, k in enumerate(todo):
        text = spoken(lines[k]['say'])
        pieces = []
        for c in chunks(text):
            best = None
            # Chatterbox pads very short lines with stray words: try more
            # takes, and of equally good ones keep the shortest.
            short = len(c.split()) < 5
            for seed in (7, 11, 23, 31, 43, 59) if short else (7, 11, 23):
                torch.manual_seed(seed)
                wav = tts.generate(c, audio_prompt_path=os.path.join(HERE, 'voice-3.wav'),
                                   exaggeration=.55, cfg_weight=.5)
                with tempfile.NamedTemporaryFile(suffix='.wav') as f:
                    ta.save(f.name, wav, tts.sr)
                    heard = ' '.join(s.text for s in asr.transcribe(f.name)[0])
                score = difflib.SequenceMatcher(None, words(c), words(heard)).ratio()
                if not best or score > best[0] or (score == best[0] and wav.shape[1] < best[1].shape[1]):
                    best = (score, wav)
                if score >= (1 if short else .9):
                    break
            if best[0] < .9:
                weak.append((k, round(best[0], 2), c[:60]))
            pieces.append(best[1])
            pieces.append(torch.zeros(1, int(tts.sr * .35)))
        wav = torch.cat(pieces[:-1], dim=1)
        with tempfile.NamedTemporaryFile(suffix='.wav') as f:
            ta.save(f.name, wav, tts.sr)
            subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', f.name, '-ac', '1',
                            '-c:a', 'aac', '-b:a', '48k', os.path.join(out, k + '.m4a')], check=True)
        if dev == 'mps':
            gc.collect()
            torch.mps.empty_cache()
        index[k] = round(wav.shape[1] / tts.sr, 2)
        said[k] = lines[k]['say']
        json.dump(index, open(ipath, 'w'), indent=0, sort_keys=True)
        json.dump(said, open(spath, 'w'), indent=0, sort_keys=True, ensure_ascii=False)
        print(f'{game} {n + 1}/{len(todo)} {k} {index[k]}s', flush=True)
    for w in weak:
        print('check by ear:', *w)


if __name__ == '__main__':
    main(*sys.argv[1:3])
