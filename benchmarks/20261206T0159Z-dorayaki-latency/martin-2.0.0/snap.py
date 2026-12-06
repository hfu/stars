#!/usr/bin/env python3
"""Snapshot production responses before/after the upgrade. usage: snap.py save|check"""
import gzip, hashlib, http.client, json, math, os, random, re, struct, sys, time
sys.path.insert(0, '/home/stars/loadwatch/lat'); import pmt
F = '/home/stars/loadwatch/m2/snapshot-1.14.0.json'
def get(path, ae=None):
    c = http.client.HTTPConnection('127.0.0.1', 3000, timeout=60); c.request('GET', path, headers={'Accept-Encoding': ae} if ae else {}); r = c.getresponse(); b = r.read(); c.close()
    h = {k.lower(): v for k, v in r.getheaders()}
    if h.get('content-encoding') == 'gzip': b = gzip.decompress(b)
    return r.status, h, b
def sig(path, ae=None):
    s, h, b = get(path, ae)
    if path.startswith('/style/') or path.count('/') == 1:
        if s == 200: b = json.dumps(json.loads(b), sort_keys=True).encode()
    return [s, h.get('content-type'), hashlib.sha256(b).hexdigest(), len(b)]
def local_tiles(path, rng, k=6):
    f = open(path, 'rb'); h = f.read(127); q = lambda o: struct.unpack_from('<Q', h, o)[0]
    dec = gzip.decompress if h[97] == 2 else (lambda x: x)
    root = pmt.parse(dec(os.pread(f.fileno(), q(16), q(8)))); leaves = [e for e in root if e[1] == 0]; tiles = [e for e in root if e[1] > 0]
    for e in rng.sample(leaves, min(3, len(leaves))): tiles += pmt.parse(dec(os.pread(f.fileno(), e[2], q(40) + e[3])))
    return [pmt.zxy(t[0]) for t in rng.sample(tiles, min(k, len(tiles)))]
if sys.argv[1] == 'save':
    cat = json.loads(get('/catalog')[2]); rng = random.Random(11); paths = []
    for sid in sorted(cat['tiles']):
        s, h, b = get('/' + sid); paths.append('/' + sid)
        if s != 200: continue
        t = json.loads(b); p = '/home/stars/data/%s.pmtiles' % sid
        if not os.path.exists(p): p = '/home/stars/data/%s.pmtiles' % re.sub('^pmtiles_', '', sid)
        if os.path.exists(p): coords = local_tiles(p, rng)
        else:
            lon, lat = (t.get('center') or [139.7, 35.7])[:2]
            if abs(lon) < 1 and abs(lat) < 1: lon, lat = 139.7, 35.7
            coords = [(z, int((lon + 180) / 360 * 2**z), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * 2**z)) for z in sorted({t.get('minzoom', 0), min(10, t.get('maxzoom', 10))})]
        paths += ['/%s/%d/%d/%d' % ((sid,) + c) for c in coords]
    paths += ['/style/' + s for s in cat['styles']]
    for s in cat['sprites']: paths += ['/sprite/%s.json' % s, '/sprite/%s@2x.json' % s]
    for fn in cat['fonts']: paths += ['/font/%s/%s' % (fn.replace(' ', '%20'), r) for r in ('0-255', '12288-12543')]
    json.dump(dict(catalog=cat, sigs={p: sig(p) for p in paths}), open(F, 'w'))
    print('saved', len(paths), 'responses;', {k: len(v) for k, v in cat.items() if isinstance(v, dict) and k != 'settings'})
else:
    S = json.load(open(F)); cat = json.loads(get('/catalog')[2])
    for k in ('tiles', 'styles', 'sprites', 'fonts'):
        a, b = set(S['catalog'][k]), set(cat[k]); print('catalog.%s: before %d now %d | missing %s | added %s' % (k, len(a), len(b), sorted(a - b), sorted(b - a)))
    bad = [(p, v, n) for p, v in S['sigs'].items() for n in [sig(p)] if n != v]
    print('responses compared %d, identical %d' % (len(S['sigs']), len(S['sigs']) - len(bad)))
    for x in bad[:15]: print('  DIFF', x)
