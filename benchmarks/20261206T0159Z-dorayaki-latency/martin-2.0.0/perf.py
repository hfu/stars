import sys, random, threading, time, http.client, subprocess
sys.path.insert(0, '/home/stars/loadwatch/lat')
import bench
bench.PORT = 3999
bench.PID = int(subprocess.run(['systemctl', '--user', 'show', 'stars-m2-trial', '-p', 'MainPID', '--value'], capture_output=True, text=True).stdout)
rng = random.Random(21)
for name in ('dorayaki-nagasaki', 'dorayaki-sasebo'):
    H, tiles = bench.source(name); used = set()
    cold = bench.pick(name, tiles, 40, rng, used=used, want_cold=name.endswith('nagasaki'))
    bench.run('2.0 %s first' % name[9:], [p for p, _, _ in cold]); bench.run('2.0 %s repeat' % name[9:], [p for p, _, _ in cold])
    bench.run('2.0 %s 204' % name[9:], bench.empties(name, tiles, 40, rng)); bench.run('2.0 %s 404 z3' % name[9:], ['/%s/3/%d/1' % (name, i) for i in range(8)] * 3)
    bench.run('2.0 %s TileJSON' % name[9:], ['/' + name] * 5); bench.run('2.0 %s TileJSON br' % name[9:], ['/' + name] * 5, ae='br')
H, tiles = bench.source('dorayaki-nagasaki'); used = set()
for c in (1, 2, 4, 6):
    sel = bench.pick('dorayaki-nagasaki', tiles, 90, rng, used=used)
    stop = []; hl = []
    def probe():
        k = http.client.HTTPConnection('127.0.0.1', 3999, timeout=60)
        while not stop: hl.append(bench.one(k, '/health')[2]); time.sleep(0.1)
    t = threading.Thread(target=probe); t.start(); bench.run('2.0 nagasaki cold c=%d' % c, [p for p, _, _ in sel], conc=c); stop.append(1); t.join()
    print('   /health: p50 %.1f max %.1f ms' % (bench.pct(hl, .5), max(hl)))
