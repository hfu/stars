#!/usr/bin/env python3
"""Client-side timing with curl. usage: net.py BASE list.txt"""
import subprocess, sys, time, os
BASE = sys.argv[1]; rows = [l.split() for l in open(sys.argv[2])]
pool = {}
for k, n, p in rows: pool.setdefault((k, n), []).append(p)
def take(k, n, m):
    out = pool[(k, n)][:m]; del pool[(k, n)][:m]; return out
FMT = 'T %{http_code} %{size_download} %{time_connect} %{time_appconnect} %{time_pretransfer} %{time_starttransfer} %{time_total} %header{cf-cache-status}\n'
def pct(v, p): v = sorted(v); return v[min(len(v)-1, int(len(v)*p))]
def run(label, paths, par=1):
    args = ['curl', '-s', '--max-time', '60', '-H', 'Accept-Encoding: gzip, br']
    if par > 1: args += ['--parallel', '--parallel-max', str(par)]
    for p in paths: args += ['-o', os.devnull, BASE + p]
    args += ['-w', FMT]
    t0 = time.time(); o = subprocess.run(args, capture_output=True, text=True).stdout; wall = time.time() - t0
    r = [l.split() for l in o.splitlines() if l.startswith('T ')]
    wait = [(float(x[6]) - float(x[5]))*1000 for x in r]; tot = [(float(x[7]) - float(x[5]))*1000 for x in r]; xfer = [(float(x[7]) - float(x[6]))*1000 for x in r]
    st = {}; cf = {}; 
    for x in r: st[x[1]] = st.get(x[1], 0)+1; c = x[8] if len(x) > 8 else '-'; cf[c] = cf.get(c, 0)+1
    mb = sum(int(x[2]) for x in r)/1e6
    first = r[0]
    print('%-34s n=%3d c=%d %s cf=%s | wait(ttfb) p50 %6.0f p90 %6.0f | receive p50 %5.0f | req total p50 %6.0f p90 %6.0f ms | %6.1f MB %5.1f s %4.1f rps %5.2f MB/s | first conn: tcp %3.0f tls %3.0f ms' % (
        label, len(r), par, st, cf, pct(wait,.5), pct(wait,.9), pct(xfer,.5), pct(tot,.5), pct(tot,.9), mb, wall, len(r)/wall, mb/wall, float(first[3])*1000, float(first[4])*1000), flush=True)
    time.sleep(2)
N, S = 'dorayaki-nagasaki', 'dorayaki-sasebo'
run('health', ['/health']*20)
run('nagasaki tiles c=1', take('T', N, 30)); run('nagasaki empty 204 c=1', take('E', N, 15)); run('nagasaki 404 z3 c=1', ['/%s/3/%d/1' % (N, i) for i in range(10)])
run('sasebo tiles c=1', take('T', S, 30)); run('sasebo empty 204 c=1', take('E', S, 15))
run('nagasaki tiles c=6', take('T', N, 60), 6); run('sasebo tiles c=6', take('T', S, 60), 6)
run('nagasaki empty 204 c=6', take('E', N, 15), 6)
