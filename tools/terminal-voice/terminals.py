#!/usr/bin/env python3
"""Pull every terminal paragraph the voice reads out of a Marathon game.

  terminals.py MAP_OR_APP OUT.json

Marathon 2 and Infinity keep terminals in each level's 'term' wad data
(Map.sceA); Marathon 1 keeps them as 'term' resources in Marathon.appl.
Text is split into paragraphs at blank lines, because the game shows and
the voice reads one paragraph at a time. Each paragraph gets a key that
the web page computes the same way from the text on screen (key() below,
web/terminal-voice.js), so the voice finds its clip however the engine
groups the text. Logon and logoff headers are not read, nor scrambled codes and
paragraphs of machine garbage (hex, source code): those are listed in
OUT-skipped.json, in case they are wanted later.
Writes {key: {text, say, where: [...]}}.
"""
import json, re, struct, sys

TYPES = ['logon', 'unfinished', 'success', 'failure', 'information', 'end',
         'interlevel_teleport', 'intralevel_teleport', 'checkpoint', 'sound',
         'movie', 'track', 'pict', 'logoff', 'camera', 'static', 'tag']
SPOKEN = {'unfinished', 'success', 'failure', 'information', 'checkpoint', 'pict', 'interlevel_teleport', 'briefing'}


def data_fork(raw):
    # MacBinary: byte 0 zero, name length 1..63, 4-char type at 65
    if raw[0] == 0 and 0 < raw[1] < 64 and raw[65:69].isascii() and len(raw) > 128:
        n = struct.unpack('>I', raw[83:87])[0]
        return raw[128:128 + n]
    return raw


def levels(d):
    ver, _dv = struct.unpack('>hh', d[:4])
    dir_off, count, app_size, entry_size, dir_base = struct.unpack('>ihhhh', d[72:84])
    if ver < 1:
        entry_size, dir_base = 12, 8
    dsize = (dir_base or 10) + app_size
    for i in range(count):
        e = dir_off + i * dsize
        start, length = struct.unpack('>ii', d[e:e + 8])
        tags, p = {}, start
        while True:
            tag = d[p:p + 4].decode('mac_roman')
            nxt, ln = struct.unpack('>ii', d[p + 4:p + 12])
            body = p + (entry_size or 16)
            tags[tag] = d[body:body + ln]
            if nxt == 0:
                break
            p = start + nxt
        yield i, tags


def decode(b):
    b = bytearray(b)
    for i in range(len(b) // 4):
        b[i * 4 + 2] ^= 0xfe
        b[i * 4 + 3] ^= 0xed
    for i in range(len(b) % 4):
        b[(len(b) // 4) * 4 + i] ^= 0xfe
    return bytes(b)


STYLE = re.compile(r'\$[A-Za-z]')


def key(t):
    """FNV-1a 32 of the paragraph's letters and digits, lower case."""
    h = 0x811c9dc5
    for c in re.sub(r'[^a-z0-9]', '', t.lower()):
        h = ((h ^ ord(c)) * 0x01000193) & 0xffffffff
    return '%08x' % h


def scrambled(word):
    """Infinity's ^codes and runs of hex: dropped wherever they are."""
    w = word.strip('.,;:!?()[]"\'')
    return (word.startswith('^') or bool(re.fullmatch(r'[0-9A-Fa-f]{12,}', w))
            or bool(re.fullmatch(r'[0-9A-F]{6,}', w) and re.search(r'\d', w) and re.search(r'[A-F]', w)))


def machine(word):
    """Looks like code or a dump; a paragraph mostly of these is not read."""
    return (scrambled(word) or bool(re.search(r'[{}=\\|$_#@]', word))
            or bool(re.fullmatch(r'[0-9A-F]{4}', word.strip('",')))
            or bool(re.search(r'\d', word) and re.search(r'[A-Za-z]', word) and len(word) > 8))


def say(par):
    """What the voice reads: no system stamps (~...~, <...>), no rules of stars,
    no ^codes or hex; a paragraph that is mostly machine garbage is not read."""
    words = par.split()
    if words and sum(map(machine, words)) > len(words) / 2:
        return ''
    par = '\n'.join(' '.join(w for w in line.split(' ') if not scrambled(w)) for line in par.split('\n'))
    out = []
    for line in par.split('\n'):
        l = line.strip()
        if not l or re.fullmatch(r'[~<{].*[~>}]\w*', l) or re.fullmatch(r'[-=_*. ]+', l):
            continue
        out.append(re.sub(r'^(?:[-<>=]{2,}|::)\s*|\s*(?:[-<>=]{2,}|::)$', '', l.strip('*').strip()))
    return ' '.join(out).strip()


def paragraphs(t):
    t = STYLE.sub('', t.replace('\0', '\r')).replace('\r', '\n')
    for par in re.split(r'\n\s*\n', t):
        if re.search(r'[A-Za-z]{2}', par):
            yield par.strip()


def terminals(term):
    p, n = 0, 0
    while p < len(term):
        total, flags, lpp, gcount, fcount = struct.unpack('>HhhHH', term[p:p + 10])
        q = p + 10
        groups = [struct.unpack('>hhhhhh', term[q + 12 * k:q + 12 * k + 12]) for k in range(gcount)]
        q += 12 * gcount + 6 * fcount
        text = term[q:p + total]
        if flags & 1:
            text = decode(text)
        yield n, groups, text
        p += total
        n += 1


def m1_terms(raw):
    dl, rl = struct.unpack('>II', raw[83:91])
    r = raw[128 + ((dl + 127) // 128) * 128:][:rl]
    doff, moff = struct.unpack('>II', r[:8])
    m = r[moff:]
    tl = m[struct.unpack('>H', m[24:26])[0]:]
    for i in range(struct.unpack('>H', tl[:2])[0] + 1):
        t, c, ro = struct.unpack('>4sHH', tl[2 + 8 * i:10 + 8 * i])
        if t != b'term':
            continue
        for k in range(c + 1):
            rid, _n, a = struct.unpack('>hHI', tl[ro + 12 * k:ro + 12 * k + 8])
            off = doff + (a & 0xffffff)
            ln = struct.unpack('>I', r[off:off + 4])[0]
            yield rid, r[off + 4:off + 4 + ln].decode('mac_roman')


def groups_m1(text):
    kind, buf = None, []
    for line in text.split('\r'):
        if line.startswith('#'):
            if kind:
                yield kind, '\r'.join(buf)
            kind, buf = line[1:].split()[0].lower(), []
        elif not line.startswith(';'):
            buf.append(line)
    if kind:
        yield kind, '\r'.join(buf)


def main(path, out):
    raw = open(path, 'rb').read()
    found = []
    if raw[65:69] == b'APPL':
        for rid, text in m1_terms(raw):
            for gi, (kind, body) in enumerate(groups_m1(text)):
                if kind in SPOKEN:
                    found.append(((rid - 1000) // 10, rid % 10, gi, kind, body))
    else:
        for lev, tags in levels(data_fork(raw)):
            for tn, groups, text in terminals(tags.get('term', b'')):
                for gi, (_f, gtype, _p, start, length, _m) in enumerate(groups):
                    kind = TYPES[gtype] if 0 <= gtype < len(TYPES) else str(gtype)
                    if kind in SPOKEN:
                        found.append((lev, tn, gi, kind, text[start:start + length].decode('mac_roman')))
    paras, skipped = {}, {}
    for lev, tn, gi, kind, body in found:
        for par in paragraphs(body):
            words = say(par)
            if not re.search(r'[A-Za-z]{2}', words):
                if re.search(r'[A-Za-z]{2}', par):
                    skipped.setdefault(key(par), par)
                continue
            e = paras.setdefault(key(par), dict(text=par, say=words, where=[]))
            e['where'].append([lev, tn, gi, kind])
    json.dump(paras, open(out, 'w'), indent=1)
    json.dump(skipped, open(out.replace('.json', '-skipped.json'), 'w'), indent=1)
    w = sum(len(e['say'].split()) for e in paras.values())
    print(f'{path}: {len(paras)} paragraphs, {w} words')


if __name__ == '__main__':
    main(*sys.argv[1:3])
