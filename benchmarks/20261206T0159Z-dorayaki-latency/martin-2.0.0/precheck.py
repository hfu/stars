import os, sys, struct, random, json, time
sys.path.insert(0, '/home/stars/loadwatch/lat'); import pmt
cur = '/home/stars/data/dorayaki-nagasaki.pmtiles'; new = '/home/stars/data/.dorayaki-nagasaki.pmtiles.new.slim'
def header(p):
    h = open(p, 'rb').read(127); q = lambda o: struct.unpack_from('<Q', h, o)[0]
    return h, dict(root=(q(8), q(16)), meta=(q(24), q(32)), leaf=(q(40), q(48)), data=(q(56), q(64)), addressed=q(72), entries=q(80), contents=q(88))
t0 = time.time(); a_h, A = header(cur); b_h, B = header(new)
print('size current %d new %d' % (os.path.getsize(cur), os.path.getsize(new)))
print('header tail identical (clustered, compressions, type, zooms, bounds, center):', a_h[96:] == b_h[96:], '| magic/version', b_h[:8])
print('counts current/new: addressed %d/%d entries %d/%d contents %d/%d' % (A['addressed'], B['addressed'], A['entries'], B['entries'], A['contents'], B['contents']))
print('data section: current off %d len %d | new off %d len %d | new end == file size: %s' % (*A['data'], *B['data'], B['data'][0] + B['data'][1] == os.path.getsize(new)))
print('metadata bytes: current %d new %d' % (A['meta'][1], B['meta'][1]))
def load(p, H):
    # same as pmt.load but for an arbitrary path
    import gzip
    f = os.open(p, os.O_RDONLY); rd = lambda o, l: os.pread(f, l, o)
    root = pmt.parse(gzip.decompress(rd(*H['root']))); tiles = []; leaves = 0
    for tid, run, ln, off in root:
        if run == 0:
            leaves += 1
            for t2, r2, l2, o2 in pmt.parse(gzip.decompress(rd(H['leaf'][0] + off, ln))): tiles.append((t2, r2, l2, H['data'][0] + o2))
        else: tiles.append((tid, run, ln, H['data'][0] + off))
    meta = gzip.decompress(rd(*H['meta']))
    return f, tiles, leaves, meta
fa, ta, la, ma = load(cur, A); fb, tb, lb, mb = load(new, B)
print('tiles current %d new %d | leaves %d/%d' % (len(ta), len(tb), la, lb))
ida = [(t[0], t[1], t[2]) for t in ta]; idb = [(t[0], t[1], t[2]) for t in tb]
print('tile ids, run lengths and sizes identical:', ida == idb)
shift = {tb[i][3] - ta[i][3] for i in range(len(ta))}; print('offset shift is a single constant:', len(shift) == 1, shift if len(shift) == 1 else '')
cont = all(tb[i][3] + tb[i][2] == tb[i+1][3] for i in range(len(tb) - 1)); print('new tiles contiguous in data section:', cont, '| spans to end of data section:', tb[-1][3] + tb[-1][2] == B['data'][0] + B['data'][1])
rng = random.Random(int(time.time())); sample = rng.sample(range(len(ta)), 300); bad = sum(os.pread(fa, ta[i][2], ta[i][3]) != os.pread(fb, tb[i][2], tb[i][3]) for i in sample)
big = sorted(range(len(ta)), key=lambda i: -ta[i][2])[:20]; bad += sum(os.pread(fa, ta[i][2], ta[i][3]) != os.pread(fb, tb[i][2], tb[i][3]) for i in big)
print('tile bytes compared: 300 random + 20 largest, differing: %d' % bad)
m = json.loads(mb); print('new metadata keys:', {k: (len(json.dumps(v)) if not isinstance(v, str) else len(v)) for k, v in m.items()}, '| contains /Volumes:', b'/Volumes' in mb, '| dorayaki.tiles present:', 'tiles' in m.get('dorayaki', {}))
mo = json.loads(ma); keep = {k: v for k, v in mo.items() if k != 'dorayaki'}; print('non-dorayaki metadata identical:', {k: v for k, v in m.items() if k != 'dorayaki'} == keep)
print('elapsed %.1f s' % (time.time() - t0))
