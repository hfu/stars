from bench import *
rng = random.Random(int(sys.argv[1]))
base = metric('martin_http_requests_total{'); time.sleep(20); print('background requests in 20 s (incl. 2 metric polls):', metric('martin_http_requests_total{') - base)
run('/health', ['/health'] * 50)
for name in ('dorayaki-nagasaki', 'dorayaki-sasebo'):
    H, tiles = source(name); used = set()
    n = 40
    cold = pick(name, tiles, n, rng, used=used) if name.endswith('nagasaki') else pick(name, tiles, n, rng, used=used, want_cold=False)
    fd = os.open(H['path'], os.O_RDONLY); print(name, 'page-cache residency of picked tiles before request: %.2f' % (sum(resident(fd, o, l) for _, o, l in cold) / len(cold))); os.close(fd)
    run(name + ' A first fetch', [p for p, _, _ in cold])
    pc = pick(name, tiles, n, rng, used=used, want_cold=False); print(name, 'residency after pread: %.2f' % warm_pagecache(name, pc))
    run(name + ' B page-cache warm', [p for p, _, _ in pc])
    run(name + ' C repeat (Martin cache)', [p for p, _, _ in pc])
    run(name + ' D empty tile (204)', empties(name, tiles, n, rng))
    run(name + ' E out-of-zoom z3', ['/%s/3/%d/%d' % (name, i % 8, i // 8) for i in range(20)])
    run(name + ' F TileJSON', ['/%s' % name] * 5)
    run(name + ' G TileJSON AE=br', ['/%s' % name] * 5, ae='br')
    for ae in ('gzip', 'br', 'gzip, br', 'zstd'):
        run('%s C2 repeat AE=%s' % (name, ae), [p for p, _, _ in pc[:15]], ae=ae)
run('unknown source 404', ['/no-such-source/15/1/1'] * 20)
