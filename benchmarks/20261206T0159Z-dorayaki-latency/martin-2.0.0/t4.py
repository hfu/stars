#!/usr/bin/env python3
"""Replace a served PMTiles file under load on the trial Martin. Same tiles, shifted offsets (like the slim-metadata swap)."""
import gzip, hashlib, http.client, json, os, random, re, shutil, struct, subprocess, threading, time
D = '/home/stars/loadwatch/m2'; H = D + '/hot4'; U = 'stars-m2-trial'; os.makedirs(H, exist_ok=True); os.makedirs(D + '/var', exist_ok=True)
def vi(n):
    o = bytearray()
    while n >= 128: o.append(n & 127 | 128); n >>= 7
    o.append(n); return bytes(o)
def zid(z, x, y):
    acc = sum(4 ** i for i in range(z)); d = 0; s = 1 << (z - 1)
    while s > 0:
        rx = 1 if x & s else 0; ry = 1 if y & s else 0; d += s * s * ((3 * rx) ^ ry)
        if ry == 0:
            if rx == 1: x = s - 1 - x; y = s - 1 - y
            x, y = y, x
        s >>= 1
    return acc + d
Z = 10; coords = [(Z, 100 + i, 200 + j) for i in range(60) for j in range(50)]
tiles = sorted((zid(*c), c) for c in coords)
rng = random.Random(1); data = [rng.randbytes(rng.randrange(2000, 6000)) for _ in tiles]
want = {tiles[i][1]: hashlib.sha256(data[i]).hexdigest() for i in range(len(tiles))}
def directory(ids, runs, lens, offs):
    b = bytearray(vi(len(ids))); last = 0
    for i in ids: b += vi(i - last); last = i
    for r in runs: b += vi(r)
    for l in lens: b += vi(l)
    for k, o in enumerate(offs): b += vi(0 if k and o == offs[k-1] + lens[k-1] else o + 1)
    return gzip.compress(bytes(b), mtime=0)
def build(path, pad):
    off = []; p = 0
    for d in data: off.append(p); p += len(d)
    leaves = []; 
    for s in range(0, len(tiles), 375):
        e = range(s, min(s + 375, len(tiles))); leaves.append((tiles[s][0], directory([tiles[i][0] for i in e], [1]*len(e), [len(data[i]) for i in e], [off[i] for i in e])))
    loff = []; q = 0
    for _, l in leaves: loff.append(q); q += len(l)
    root = directory([t for t, _ in leaves], [0]*len(leaves), [len(l) for _, l in leaves], loff)
    meta = gzip.compress(json.dumps({'name': 'swap-test', 'pad': random.Random(pad).randbytes(pad).hex()}).encode(), mtime=0)
    ro = 127; mo = ro + len(root); lo = mo + len(meta); do = lo + q
    h = bytearray(127); h[0:7] = b'PMTiles'; h[7] = 3
    for o, v in ((8, ro), (16, len(root)), (24, mo), (32, len(meta)), (40, lo), (48, q), (56, do), (64, p), (72, len(tiles)), (80, len(tiles)), (88, len(tiles))): struct.pack_into('<Q', h, o, v)
    h[96] = 1; h[97] = 2; h[98] = 1; h[99] = 2; h[100] = Z; h[101] = Z
    struct.pack_into('<iiii', h, 102, -1450000000, -600000000, -1200000000, 750000000)
    with open(path, 'wb') as f: f.write(h); f.write(root); f.write(meta); f.write(lo and b''.join(l for _, l in leaves)); f.write(b''.join(data))
    return do
oa, ob = build(D + '/var/A', 400000), build(D + '/var/B', 200)
print('data offset A', oa, 'B', ob, '| leaf dirs', (len(tiles) + 374) // 375)
open(D + '/trial-d.yaml', 'w').write('listen_addresses: 127.0.0.1:3999\ncache_control: "public, max-age=14400"\npmtiles:\n  paths:\n    - %s\n' % H)
def sh(*a): return subprocess.run(a, capture_output=True, text=True).stdout.strip()
shutil.copy(D + '/var/A', H + '/swap.pmtiles')
sh('systemctl', '--user', 'stop', U); sh('systemctl', '--user', 'reset-failed', U)
subprocess.run(['systemd-run', '--user', '--unit=' + U, '-p', 'MemoryMax=1500M', '-p', 'MemorySwapMax=0', D + '/bin/martin', '--config', D + '/trial-d.yaml'], check=True, capture_output=True)
def get(c, t):
    c.request('GET', '/swap/%d/%d/%d' % t); r = c.getresponse(); return r.status, r.getheader('cache-control'), r.read()
def conn(): return http.client.HTTPConnection('127.0.0.1', 3999, timeout=10)
for _ in range(100):
    try:
        if get(conn(), coords[0])[0] == 200: break
    except OSError: pass
    time.sleep(0.1)
def phase(label, swapper, seconds):
    res = {}; stop = threading.Event(); events = []; samples = []
    def worker(seed):
        r = random.Random(seed); c = conn()
        while not stop.is_set():
            t = r.choice(coords)
            try:
                s, cc, b = get(c, t)
                k = ('ok' if hashlib.sha256(b).hexdigest() == want[t] else 'WRONG BYTES') if s == 200 else str(s)
                if k != 'ok' and len(samples) < 4: samples.append((k, cc, b[:90] if s != 200 else len(b)))
            except Exception as e: k = type(e).__name__; c = conn()
            res[k] = res.get(k, 0) + 1
    th = [threading.Thread(target=worker, args=(i,)) for i in range(6)]; [t.start() for t in th]
    t0 = time.time(); n = 0
    while time.time() - t0 < seconds:
        time.sleep(2.2); swapper(n); n += 1
    time.sleep(2.5); stop.set(); [t.join() for t in th]
    c = conn(); after = {}
    for t in coords:
        s, _, b = get(c, t); k = ('ok' if hashlib.sha256(b).hexdigest() == want[t] else 'WRONG BYTES') if s == 200 else str(s); after[k] = after.get(k, 0) + 1
    print('\n%s: %d swaps\n  during: %s\n  every tile afterwards: %s' % (label, n, res, after))
    for x in samples: print('  sample:', x)
def put(n):
    shutil.copy(D + '/var/' + 'BA'[n % 2], H + '/.swap.new')
def mvf(n): put(n); os.replace(H + '/.swap.new', H + '/swap.pmtiles')
def rmmv(n): put(n); os.remove(H + '/swap.pmtiles'); time.sleep(1.0); os.rename(H + '/.swap.new', H + '/swap.pmtiles')
try:
    phase('mv -f over the served file (atomic rename)', mvf, 44)
    phase('rm, wait 1 s, mv', rmmv, 22)
    log = sh('journalctl', '_SYSTEMD_USER_UNIT=%s.service' % U, '--since', '-90s', '--no-pager', '-o', 'cat')
    log = [re.sub(r'\x1b\[[0-9;]*m', '', l) for l in log.splitlines()]
    kinds = {}
    for l in log:
        m = re.search(r'(INFO|WARN|ERROR) +(\S+) (.{0,50})', l)
        if m: kinds.setdefault(m.group(1) + ' ' + m.group(3)[:45], []).append(l)
    for k, v in sorted(kinds.items(), key=lambda x: -len(x[1]))[:8]: print('  log x%d: %s' % (len(v), v[0][28:230]))
finally:
    sh('systemctl', '--user', 'stop', U); shutil.rmtree(H); shutil.rmtree(D + '/var')
    print('\ntrial:', sh('systemctl', '--user', 'is-active', U), '| production:', sh('systemctl', '--user', 'is-active', 'martin'))
