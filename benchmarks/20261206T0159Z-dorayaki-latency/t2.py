from bench import *
rng = random.Random(7)
base = metric('martin_http_requests_total{'); time.sleep(20); bg = metric('martin_http_requests_total{') - base
print('background requests in 20 s:', bg)
H, tiles = source('dorayaki-nagasaki'); used = set()
for c in (1, 2, 4, 6):
    sel = pick('dorayaki-nagasaki', tiles, 60, rng, used=used)
    stop = []; hl = []
    def probe():
        k = http.client.HTTPConnection(HOST, PORT, timeout=60)
        while not stop: hl.append(one(k, '/health')[2]); time.sleep(0.25)
    t = threading.Thread(target=probe); t.start()
    run('nagasaki cold c=%d' % c, [p for p, _, _ in sel], conc=c)
    stop.append(1); t.join(); print('   /health during c=%d: n=%d p50 %.1f p90 %.1f max %.1f ms' % (c, len(hl), pct(hl, .5), pct(hl, .9), max(hl)))
H, tiles = source('dorayaki-sasebo'); used = set()
for c in (1, 6):
    sel = pick('dorayaki-sasebo', tiles, 60, rng, used=used, want_cold=False)
    run('sasebo c=%d' % c, [p for p, _, _ in sel], conc=c)
H, tiles = source('dorayaki-nagasaki')
d = json.loads(H['metadata'])['dorayaki']
print('metadata.dorayaki sub-keys (bytes as JSON):', sorted(((k, len(json.dumps(v))) for k, v in d.items()), key=lambda x: -x[1])[:8] if isinstance(d, dict) else type(d))
if isinstance(d, dict):
    for k, v in d.items():
        if len(json.dumps(v)) > 100000: print('  ', k, type(v).__name__, 'len', len(v), 'sample', json.dumps(v[0] if isinstance(v, list) else v[next(iter(v))])[:400])
