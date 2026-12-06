#!/usr/bin/env python3
"""A/B: identical tiles, only the PMTiles metadata size differs; served by a throwaway Martin on 127.0.0.1:3999."""
import gzip, json, os, random, struct, subprocess, time, http.client, shutil
import pmt, bench
D = '/home/stars/loadwatch/lat/ab'; os.makedirs(D, exist_ok=True)
H, tiles = pmt.load('dorayaki-sasebo')
sel = sorted([t for t in tiles if pmt.zxy(t[0])[0] == 17])[:40]
src = open(H['path'], 'rb'); data = [os.pread(src.fileno(), ln, off) for _, _, ln, off in sel]
meta = json.loads(pmt.load('dorayaki-nagasaki')[0]['metadata'])
def vi(n):
    out = bytearray()
    while n >= 128: out.append(n & 127 | 128); n >>= 7
    out.append(n); return bytes(out)
def build(path, md):
    ids = [t[0] for t in sel]; b = bytearray(vi(len(ids))); last = 0
    for i in ids: b += vi(i - last); last = i
    for _ in ids: b += vi(1)
    for d in data: b += vi(len(d))
    for k in range(len(data)): b += vi(0 if k else 1)
    root = gzip.compress(bytes(b)); mj = json.dumps(md, separators=(',', ':')).encode(); mz = gzip.compress(mj)
    ro = 127; mo = ro + len(root); lo = mo + len(mz); do = lo; dl = sum(map(len, data))
    with open(H['path'], 'rb') as f: h = bytearray(f.read(127))
    for off, v in ((8, ro), (16, len(root)), (24, mo), (32, len(mz)), (40, lo), (48, 0), (56, do), (64, dl), (72, len(ids)), (80, len(ids)), (88, len(ids))):
        struct.pack_into('<Q', h, off, v)
    h[99] = H['tile_type']; h[100] = 17; h[101] = 17
    with open(path, 'wb') as f: f.write(h); f.write(root); f.write(mz); [f.write(d) for d in data]
    return len(mj)
small = {k: meta[k] for k in ('name', 'attribution')}
variants = {'ab-none': small}
for tag, frac in (('ab-quarter', .25), ('ab-half', .5), ('ab-full', 1.0)):
    m = dict(meta); dd = dict(m['dorayaki']); dd['tiles'] = dd['tiles'][:int(len(dd['tiles']) * frac)]; m['dorayaki'] = dd; variants[tag] = m
sizes = {n: build('%s/%s.pmtiles' % (D, n), m) for n, m in variants.items()}
cfg = D + '/ab.yaml'
open(cfg, 'w').write('listen_addresses: 127.0.0.1:3999\npmtiles:\n  sources:\n' + ''.join('    %s: %s/%s.pmtiles\n' % (n, D, n) for n in variants))
subprocess.run(['systemd-run', '--user', '--unit=stars-lat-martin', '/home/stars/.local/bin/martin', '--config', cfg], check=True)
try:
    for _ in range(40):
        try:
            c = http.client.HTTPConnection('127.0.0.1', 3999, timeout=2); c.request('GET', '/health'); c.getresponse().read(); break
        except OSError: time.sleep(0.5)
    bench.PORT = 3999
    bench.PID = int(subprocess.run(['systemctl', '--user', 'show', 'stars-lat-martin', '-p', 'MainPID', '--value'], capture_output=True, text=True).stdout)
    paths = {n: ['/%s/%d/%d/%d' % ((n,) + pmt.zxy(t[0])) for t in sel] for n in variants}
    for n in variants:
        print('-- %s: metadata %d bytes' % (n, sizes[n]))
        bench.run(n + ' tiles first', paths[n]); bench.run(n + ' tiles repeat', paths[n]); bench.run(n + ' 204', ['/%s/17/0/%d' % (n, i) for i in range(40)])
    for cc in (6,):
        bench.run('ab-none c=6', paths['ab-none'] * 2, conc=cc); bench.run('ab-full c=6', paths['ab-full'], conc=cc)
finally:
    subprocess.run(['systemctl', '--user', 'stop', 'stars-lat-martin'])
    shutil.rmtree(D)
    print('temp martin stopped:', subprocess.run(['systemctl', '--user', 'is-active', 'stars-lat-martin'], capture_output=True, text=True).stdout.strip(), '| temp files removed:', not os.path.exists(D))
