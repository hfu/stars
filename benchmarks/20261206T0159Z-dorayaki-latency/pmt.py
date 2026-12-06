#!/usr/bin/env python3
"""Read-only PMTiles v3 inspector. usage: pmt.py NAME... (files in /home/stars/data)"""
import struct, gzip, sys, json, math, os, time, pickle, collections
def varint(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1; r |= (c & 0x7f) << s
        if c < 128: return r, i
        s += 7
def parse(b):
    n, i = varint(b, 0); ids = []; last = 0
    for _ in range(n):
        d, i = varint(b, i); last += d; ids.append(last)
    run = []; 
    for _ in range(n):
        v, i = varint(b, i); run.append(v)
    ln = []
    for _ in range(n):
        v, i = varint(b, i); ln.append(v)
    off = []
    for k in range(n):
        v, i = varint(b, i)
        off.append(off[k-1] + ln[k-1] if v == 0 and k > 0 else v - 1)
    return list(zip(ids, run, ln, off))
def zxy(t):
    z = 0; acc = 0
    while acc + (1 << (2*z)) <= t: acc += 1 << (2*z); z += 1
    d = t - acc; x = y = 0; s = 1; n = 1 << z
    while s < n:
        rx = 1 & (d // 2); ry = 1 & (d ^ rx)
        if ry == 0:
            if rx == 1: x = s-1-x; y = s-1-y
            x, y = y, x
        x += s*rx; y += s*ry; d //= 4; s *= 2
    return z, x, y
def load(name):
    p = '/home/stars/data/%s.pmtiles' % name
    f = open(p, 'rb'); h = f.read(127)
    q = lambda o: struct.unpack_from('<Q', h, o)[0]
    H = dict(path=p, size=os.path.getsize(p), root_off=q(8), root_len=q(16), meta_off=q(24), meta_len=q(32),
             leaf_off=q(40), leaf_len=q(48), data_off=q(56), data_len=q(64), addressed=q(72), entries=q(80), contents=q(88),
             clustered=h[96], int_comp=h[97], tile_comp=h[98], tile_type=h[99], minz=h[100], maxz=h[101])
    dec = (lambda b: gzip.decompress(b)) if H['int_comp'] == 2 else (lambda b: b)
    rd = lambda o, l: os.pread(f.fileno(), l, o)
    root_raw = rd(H['root_off'], H['root_len']); root = parse(dec(root_raw))
    tiles = []; leaves = []; rawsum = 0
    for tid, run, ln, off in root:
        if run == 0:
            raw = rd(H['leaf_off'] + off, ln); d = dec(raw); rawsum += len(d); e = parse(d); leaves.append((ln, len(d), len(e)))
            for t2, r2, l2, o2 in e:
                assert r2 > 0
                tiles.append((t2, r2, l2, H['data_off'] + o2))
        else:
            tiles.append((tid, run, ln, H['data_off'] + off))
    meta = rd(H['meta_off'], H['meta_len']); metad = dec(meta)
    H.update(root_entries=len(root), root_decomp=len(dec(root_raw)), n_leaves=len(leaves), leaves=leaves, leaf_decomp=rawsum, meta_decomp=len(metad), metadata=metad)
    f.close()
    return H, tiles
if __name__ == '__main__':
    for name in sys.argv[1:]:
        t0 = time.time(); H, tiles = load(name); dt = time.time() - t0
        comp = {0:'unknown',1:'none',2:'gzip',3:'br',4:'zstd'}
        print('== %s: %.3f GB, z%d-%d, addressed %d, entries %d, contents %d, clustered %d' % (name, H['size']/1e9, H['minz'], H['maxz'], H['addressed'], H['entries'], H['contents'], H['clustered']))
        print('   internal=%s tile=%s type=%d' % (comp.get(H['int_comp']), comp.get(H['tile_comp']), H['tile_type']))
        print('   root %d B (%d decompressed, %d entries) | leaf dirs %d B total (%d decompressed) in %d leaves | metadata %d B (%d decompressed) | data %.3f GB' % (
            H['root_len'], H['root_decomp'], H['root_entries'], H['leaf_len'], H['leaf_decomp'], H['n_leaves'], H['meta_len'], H['meta_decomp'], H['data_len']/1e9))
        if H['leaves']:
            L = H['leaves']; print('   per leaf: %d-%d B compressed, %d-%d entries' % (min(x[0] for x in L), max(x[0] for x in L), min(x[2] for x in L), max(x[2] for x in L)))
        by = collections.defaultdict(list)
        for tid, run, ln, off in tiles: by[zxy(tid)[0]].append(ln)
        print('   z   entries  total GB   median kB    p90 kB    max kB  >=1MB%  >=3MB')
        for z in sorted(by):
            v = sorted(by[z]); n = len(v)
            print('  %2d %9d %9.3f %11.0f %9.0f %9.0f %6.0f %6d' % (z, n, sum(v)/1e9, v[n//2]/1e3, v[int(n*.9)]/1e3, v[-1]/1e3, 100*sum(x>=1e6 for x in v)/n, sum(x>=3e6 for x in v)))
        allv = sorted(l for _,_,l,_ in tiles); n=len(allv)
        print('   all: entries %d, mean %.0f kB, median %.0f kB, p90 %.0f kB, max %.0f kB' % (n, sum(allv)/n/1e3, allv[n//2]/1e3, allv[int(n*.9)]/1e3, allv[-1]/1e3))
        try:
            m = json.loads(H['metadata']); print('   metadata keys:', {k: len(json.dumps(v)) for k, v in m.items()})
        except Exception as e: print('   metadata not JSON', e)
        print('   walked in %.2f s' % dt)
