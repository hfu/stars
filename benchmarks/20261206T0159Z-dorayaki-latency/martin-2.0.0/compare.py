#!/usr/bin/env python3
"""Compare production Martin (:3000) with the trial (:3999). Read-only."""
import gzip, hashlib, http.client, json, math, os, random, re, sys
sys.path.insert(0, '/home/stars/loadwatch/lat'); import pmt
def get(port, path, ae=None, hdr=None):
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=60); h = dict(hdr or {})
    if ae: h['Accept-Encoding'] = ae
    c.request('GET', path, headers=h); r = c.getresponse(); b = r.read(); c.close()
    return r.status, {k.lower(): v for k, v in r.getheaders()}, b
def body(h, b):
    return gzip.decompress(b) if h.get('content-encoding') == 'gzip' else b
def jget(port, path):
    s, h, b = get(port, path); return s, (json.loads(body(h, b)) if s == 200 else None)
def norm(o): return json.loads(json.dumps(o).replace(':3999', ':3000'))
_, a = jget(3000, '/catalog'); _, b = jget(3999, '/catalog')
for k in sorted(set(a) | set(b)):
    x, y = a.get(k), b.get(k)
    if isinstance(x, dict) and isinstance(y, dict) and k in ('tiles', 'styles', 'sprites', 'fonts'):
        diff = [i for i in set(x) & set(y) if x[i] != y[i]]
        print('catalog.%s: prod %d trial %d | only prod %s | only trial %s | entries differing %d' % (k, len(x), len(y), sorted(set(x) - set(y)), sorted(set(y) - set(x)), len(diff)))
        for i in sorted(diff)[:2]: print('    e.g.', i, 'prod', json.dumps(x[i])[:200], '\n         trial', json.dumps(y[i])[:200])
    elif x != y: print('catalog.%s: prod %s | trial %s' % (k, json.dumps(x)[:150], json.dumps(y)[:150]))
rng = random.Random(3)
def local_tiles(path, k=6):
    f = open(path, 'rb'); h = f.read(127)
    import struct; q = lambda o: struct.unpack_from('<Q', h, o)[0]
    dec = gzip.decompress if h[97] == 2 else (lambda x: x)
    root = pmt.parse(dec(os.pread(f.fileno(), q(16), q(8)))); out = []
    leaves = [e for e in root if e[1] == 0]; tiles = [e for e in root if e[1] > 0]
    for e in rng.sample(leaves, min(3, len(leaves))):
        tiles += pmt.parse(dec(os.pread(f.fileno(), e[2], q(40) + e[3])))
    return [pmt.zxy(t[0]) for t in rng.sample(tiles, min(k, len(tiles)))]
tj_diff = {}; tile_n = tile_ok = 0; problems = []; hdr_seen = {}; enc_seen = {}
for sid in sorted(a['tiles']):
    s1, t1 = jget(3000, '/' + sid); s2, t2 = jget(3999, '/' + sid)
    if s1 != s2: problems.append('%s tilejson status %s/%s' % (sid, s1, s2)); continue
    if t1 is None: continue
    t2 = norm(t2)
    for key in set(t1) | set(t2):
        if t1.get(key) != t2.get(key): tj_diff.setdefault(key, []).append(sid)
    p = '/home/stars/data/%s.pmtiles' % sid
    if not os.path.exists(p): p = '/home/stars/data/%s.pmtiles' % re.sub('^pmtiles_', '', sid)
    if os.path.exists(p): coords = local_tiles(p)
    else:
        lon, lat = (t1.get('center') or [139.7, 35.7])[:2]; coords = []
        if abs(lon) < 1 and abs(lat) < 1: lon, lat = 139.7, 35.7
        for z in sorted(set([t1.get('minzoom', 0), min(10, t1.get('maxzoom', 10))])):
            n = 2 ** z; coords.append((z, int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)))
    for z, x, y in coords:
        for ae in (None, 'gzip'):
            path = '/%s/%d/%d/%d' % (sid, z, x, y); r1 = get(3000, path, ae); r2 = get(3999, path, ae); tile_n += 1
            same = r1[0] == r2[0] and r1[1].get('content-type') == r2[1].get('content-type') and body(r1[1], r1[2]) == body(r2[1], r2[2])
            e = (r1[1].get('content-encoding'), r2[1].get('content-encoding'))
            if e[0] != e[1]: enc_seen.setdefault('%s AE=%s: prod %s trial %s' % ('', ae, e[0], e[1]), set()).add(sid)
            if same: tile_ok += 1
            else: problems.append('%s AE=%s status %d/%d type %s/%s len %d/%d' % (path, ae, r1[0], r2[0], r1[1].get('content-type'), r2[1].get('content-type'), len(r1[2]), len(r2[2])))
            if r2[0] == 200:
                for k in ('cache-control', 'vary'): hdr_seen.setdefault((k, r1[1].get(k), r2[1].get(k)), set()).add(sid)
print('\ntiles compared: %d, identical (status, type, decompressed body): %d' % (tile_n, tile_ok))
for p in problems[:30]: print('  DIFF', p)
for k, v in enc_seen.items(): print('  encoding', k, len(v), 'sources e.g.', sorted(v)[:4])
for (k, x, y), v in hdr_seen.items(): print('  header %s: prod %r -> trial %r (%d sources)' % (k, x, y, len(v)))
print('TileJSON keys that differ (key: number of sources):', {k: len(v) for k, v in tj_diff.items()})
for k, v in tj_diff.items():
    sid = sorted(v)[0]; print('   %s e.g. %s: prod %s | trial %s' % (k, sid, json.dumps(jget(3000, '/' + sid)[1].get(k))[:160], json.dumps(norm(jget(3999, '/' + sid)[1]).get(k))[:160]))
n = ok = 0
for sid in a['styles']:
    r1 = jget(3000, '/style/' + sid); r2 = jget(3999, '/style/' + sid); n += 1; ok += (r1[0] == r2[0] and r1[1] == norm(r2[1]))
    if r1[1] != norm(r2[1]): print('  style differs', sid)
print('styles identical: %d/%d' % (ok, n))
for sid in a['sprites']:
    out = []
    for pre in ('/sprite/', '/sdf_sprite/'):
        j1 = jget(3000, pre + sid + '.json'); j2 = jget(3999, pre + sid + '.json')
        p1 = get(3000, pre + sid + '@2x.png'); p2 = get(3999, pre + sid + '@2x.png')
        k1, k2 = set(j1[1] or {}), set(j2[1] or {})
        out.append('%s status %d/%d icons %d/%d same-names %s json-equal %s png bytes %d/%d equal %s' % (pre.strip('/'), j1[0], j2[0], len(k1), len(k2), k1 == k2, j1[1] == j2[1], len(p1[2]), len(p2[2]), p1[2] == p2[2]))
    print('sprite', sid, '|', ' | '.join(out))
n = ok = 0; bad = []
for fn in a.get('fonts', {}):
    for rng_ in ('0-255', '12288-12543', '19968-20223'):
        path = '/font/%s/%s' % (fn.replace(' ', '%20'), rng_); r1 = get(3000, path); r2 = get(3999, path); n += 1
        if r1[0] == r2[0] and body(r1[1], r1[2]) == body(r2[1], r2[2]): ok += 1
        else: bad.append('%s %d/%d %d/%d' % (path, r1[0], r2[0], len(r1[2]), len(r2[2])))
print('font ranges identical: %d/%d' % (ok, n), bad[:4])
for pth, hdr in (('/health', None), ('/dorayaki-nagasaki/3/1/1', None), ('/no-such/1/1/1', None)):
    r1 = get(3000, pth, hdr=hdr); r2 = get(3999, pth, hdr=hdr); print('%-28s prod %d trial %d' % (pth, r1[0], r2[0]))
z = local_tiles('/home/stars/data/dorayaki-sasebo.pmtiles', 1)[0]; path = '/dorayaki-sasebo/%d/%d/%d' % z
for port in (3000, 3999):
    s, h, _ = get(port, path, 'gzip, br', {'Origin': 'https://example.org'})
    s304 = get(port, path, 'gzip, br', {'If-None-Match': h.get('etag', 'x'), 'Origin': 'https://example.org'})[0]
    print(port, 'tile headers:', {k: v for k, v in h.items() if k != 'date'}, '| revalidation', s304)
def names(port):
    s, h, b = get(port, '/_/metrics'); out = set()
    for l in body(h, b).decode().splitlines():
        if l.startswith('martin_'):
            m = re.match(r'(\w+)(?:\{(.*)\})? ', l); lab = tuple(sorted(re.findall(r'(\w+)="', m.group(2) or ''))); out.add((m.group(1), lab))
    return out, body(h, b).decode()
m1, _ = names(3000); m2, t = names(3999)
print('metrics only prod:', sorted(m1 - m2)[:20]); print('metrics only trial:', sorted(m2 - m1)[:20])
print('collect.py endpoint label present in trial:', 'martin_http_requests_total{endpoint="/{source_ids}/{z}/{x}/{y}"' in t, '| directory cache metric:', 'martin_tile_cache_requests_total{cache="pmtiles_directory"' in t)
