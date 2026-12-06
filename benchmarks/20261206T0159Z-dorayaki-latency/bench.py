#!/usr/bin/env python3
"""Read-only host-side latency breakdown against the running Martin on localhost:3000."""
import ctypes, gzip, http.client, json, math, os, random, struct, sys, time, threading, queue, mmap
import pmt
HOST, PORT = '127.0.0.1', 3000
libc = ctypes.CDLL(None, use_errno=True)
libc.mmap.restype = ctypes.c_void_p
libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_long]
libc.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
libc.mincore.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
PG = os.sysconf('SC_PAGE_SIZE')
def resident(fd, off, ln):
    a = off // PG * PG; n = off + ln - a
    p = libc.mmap(None, n, 1, 1, fd, a); v = (ctypes.c_ubyte * ((n + PG - 1) // PG))()
    libc.mincore(p, n, v); libc.munmap(p, n)
    return sum(x & 1 for x in v) / len(v)
PID = int(os.popen('systemctl --user show martin -p MainPID --value').read())
def proc():
    s = open('/proc/%d/stat' % PID).read().rsplit(') ', 1)[1].split()
    io = dict(l.split(': ') for l in open('/proc/%d/io' % PID).read().splitlines())
    rss = int([l for l in open('/proc/%d/status' % PID) if l.startswith('VmRSS')][0].split()[1])
    d = [l.split() for l in open('/proc/diskstats') if l.split()[2] == 'sda'][0]
    avail = int([l for l in open('/proc/meminfo') if l.startswith('MemAvailable')][0].split()[1])
    return dict(t=time.time(), cpu=(int(s[11]) + int(s[12])) / 100, rb=int(io['read_bytes']), rss=rss / 1024, avail=avail / 1024,
                dr=int(d[3]), dsec=int(d[5]), drms=int(d[6]), dio=int(d[12]))
def metric(prefix):
    c = http.client.HTTPConnection(HOST, PORT, timeout=20); c.request('GET', '/_/metrics'); b = c.getresponse().read().decode(); c.close()
    return sum(float(l.rsplit(' ', 1)[1]) for l in b.splitlines() if l.startswith(prefix))
def tilehits():
    return (metric('martin_tile_cache_requests_total{cache="tile",result="hit"'), metric('martin_tile_cache_requests_total{cache="tile",result="miss"'),
            metric('martin_tile_cache_requests_total{cache="pmtiles_directory",result="miss"'))
def one(c, path, ae=None):
    h = {'Accept-Encoding': ae} if ae else {}
    t0 = time.perf_counter(); c.request('GET', path, headers=h); r = c.getresponse(); t1 = time.perf_counter(); b = r.read(); t2 = time.perf_counter()
    return r.status, len(b), (t1 - t0) * 1000, (t2 - t0) * 1000, r.getheader('content-encoding') or '-'
def pct(v, p): v = sorted(v); return v[min(len(v) - 1, int(len(v) * p))]
def run(label, paths, ae=None, conc=1):
    q = queue.Queue(); [q.put(p) for p in paths]; res = []
    def w():
        c = http.client.HTTPConnection(HOST, PORT, timeout=60)
        while True:
            try: p = q.get_nowait()
            except queue.Empty: break
            res.append(one(c, p, ae))
        c.close()
    h0 = tilehits(); a = proc(); th = [threading.Thread(target=w) for _ in range(conc)]; [t.start() for t in th]; [t.join() for t in th]; b = proc(); h1 = tilehits()
    n = len(res); wall = b['t'] - a['t']
    st = {}
    for r in res: st[r[0]] = st.get(r[0], 0) + 1
    out = dict(label=label, n=n, c=conc, status=st, enc=sorted(set(r[4] for r in res)), kB=sum(r[1] for r in res) / n / 1e3,
               ttfb50=pct([r[2] for r in res], .5), ttfb90=pct([r[2] for r in res], .9), tot50=pct([r[3] for r in res], .5), tot90=pct([r[3] for r in res], .9),
               wall=wall, rps=n / wall, cpu_ms=(b['cpu'] - a['cpu']) * 1000 / n, cores=(b['cpu'] - a['cpu']) / wall,
               martin_read_kB=(b['rb'] - a['rb']) / n / 1e3, disk_MB=(b['dsec'] - a['dsec']) * 512 / 1e6, disk_ios=b['dr'] - a['dr'],
               r_await=(b['drms'] - a['drms']) / max(1, b['dr'] - a['dr']), util=(b['dio'] - a['dio']) / 10 / wall,
               tcache_hit=h1[0] - h0[0], tcache_miss=h1[1] - h0[1], dir_miss=h1[2] - h0[2], rss0=a['rss'], rss1=b['rss'], avail=b['avail'])
    print('RESULT ' + json.dumps(out), flush=True)
    print('%-34s n=%3d c=%d %s enc=%s %6.0fkB | ttfb p50 %6.1f p90 %6.1f | total p50 %6.1f p90 %6.1f ms | %5.1f rps | cpu %6.1f ms/req %4.2f cores | disk %6.1f MB %4d ios r_await %4.1f ms util %3.0f%% | tcache h/m %d/%d dirmiss %d | rss %.0f->%.0f avail %.0f' % (
        label, n, conc, st, ','.join(out['enc']), out['kB'], out['ttfb50'], out['ttfb90'], out['tot50'], out['tot90'], out['rps'], out['cpu_ms'], out['cores'],
        out['disk_MB'], out['disk_ios'], out['r_await'], out['util'], out['tcache_hit'], out['tcache_miss'], out['dir_miss'], out['rss0'], out['rss1'], out['avail']), flush=True)
    if out['avail'] < 1200: print('ABORT: available memory below 1200 MB'); sys.exit(1)
    time.sleep(1.5)
    return out
def source(name):
    H, tiles = pmt.load(name)
    return H, tiles
def pick(name, tiles, k, rng, zooms=(16, 17), used=set(), want_cold=True):
    fd = os.open('/home/stars/data/%s.pmtiles' % name, os.O_RDONLY); out = []
    pool = [t for t in tiles if pmt.zxy(t[0])[0] in zooms]; rng.shuffle(pool)
    for tid, run_, ln, off in pool:
        if tid in used: continue
        if want_cold and resident(fd, off, ln) > 0.05: continue
        used.add(tid); z, x, y = pmt.zxy(tid); out.append(('/%s/%d/%d/%d' % (name, z, x, y), off, ln))
        if len(out) == k: break
    os.close(fd); return out
def warm_pagecache(name, sel):
    fd = os.open('/home/stars/data/%s.pmtiles' % name, os.O_RDONLY)
    for _, off, ln in sel: os.pread(fd, ln, off)
    r = sum(resident(fd, o, l) for _, o, l in sel) / len(sel); os.close(fd); return r
def empties(name, tiles, k, rng, z=17):
    have = set(t[0] for t in tiles); cells = [pmt.zxy(t[0]) for t in tiles if pmt.zxy(t[0])[0] == z]
    cellset = set((x, y) for _, x, y in cells); out = []
    while len(out) < k:
        _, x, y = rng.choice(cells); x += rng.randint(-40, 40); y += rng.randint(-40, 40)
        if (x, y) not in cellset: out.append('/%s/%d/%d/%d' % (name, z, x, y)); cellset.add((x, y))
    return out
