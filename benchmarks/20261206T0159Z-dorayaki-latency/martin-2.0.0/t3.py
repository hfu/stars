import http.client, json, os, shutil, subprocess, time
D = '/home/stars/loadwatch/m2'; U = 'stars-m2-trial'; BIN = D + '/bin/martin'
def sh(*a): return subprocess.run(a, capture_output=True, text=True).stdout.strip()
def get(p, port=3999, hdr=None):
    try:
        c = http.client.HTTPConnection('127.0.0.1', port, timeout=5); c.request('GET', p, headers=hdr or {}); r = c.getresponse(); b = r.read(); c.close()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, b
    except Exception as e: return type(e).__name__, {}, b''
def stop():
    sh('systemctl', '--user', 'stop', U); sh('systemctl', '--user', 'reset-failed', U)
def start(cfg, *extra):
    subprocess.run(['systemd-run', '--user', '--unit=' + U, '-p', 'MemoryMax=1500M', '-p', 'MemorySwapMax=0', *extra, BIN, '--webui', 'enable-for-all', '--config', cfg], check=True, capture_output=True)
def log(since): return sh('journalctl', '_SYSTEMD_USER_UNIT=%s.service' % U, '--since', since, '--no-pager', '-o', 'cat')
base = open('/home/stars/.config/martin/config.yaml').read() + '\nlisten_addresses: 127.0.0.1:3999\n'
os.makedirs(D + '/hot', exist_ok=True); shutil.copy('/home/stars/data/dorayaki-numazu.pmtiles', D + '/hot/hot-a.pmtiles')
assert '    - /home/stars/data\n' in base
cfg = base.replace('    - /home/stars/data\n', '    - /home/stars/data\n    - %s/hot\n' % D) + 'cache_control: "public, max-age=14400"\n'
open(D + '/trial-b.yaml', 'w').write(cfg)
stop(); t0 = time.time(); since = time.strftime('%Y-%m-%d %H:%M:%S'); start(D + '/trial-b.yaml')
first = full = None
while time.time() - t0 < 40:
    if first is None and get('/health')[0] == 200: first = time.time() - t0
    s, _, b = get('/catalog')
    if s == 200 and 'seamlessphoto512' in b.decode() and 'hot-a' in b.decode(): full = time.time() - t0; break
    time.sleep(0.1)
print('startup: first /health 200 after %.1f s, full catalog after %s s' % (first, full and round(full, 1)))
tl = '/dorayaki-sasebo/13/7048/3290'
paths = [('tile 204', tl), ('tile 404 zoom', '/dorayaki-sasebo/3/1/1'), ('tilejson', '/dorayaki-sasebo'), ('catalog', '/catalog'), ('style', '/style/bvmap-nightsky'),
         ('sprite json', '/sprite/bvmap-nightsky.json'), ('sprite png', '/sprite/bvmap-nightsky.png'), ('font', '/font/Noto%20Sans%20Regular/0-255'), ('health', '/health'), ('metrics', '/_/metrics'), ('webui /', '/'), ('ogc', '/ogc'), ('remote tile', '/bvmap/10/909/403'), ('local tile', '/bvmap-koicha/10/909/403')]
print('endpoint        status  cache-control (trial, with setting)        | prod 1.14.0')
for n, p in paths:
    s, h, _ = get(p); s0, h0, _ = get(p, 3000); print('%-15s %-6s %-42s | %s %s' % (n, s, h.get('cache-control'), s0, h0.get('cache-control')))
s, h, _ = get('/bvmap-koicha/10/909/403'); s2, h2, _ = get('/bvmap-koicha/10/909/403', hdr={'If-None-Match': h.get('etag', '')}); print('304:', s2, h2.get('cache-control'))
# hot reload, same method as a production file replacement
name = lambda: (lambda s, h, b: json.loads(b).get('name') if s == 200 else s)(*get('/hot-a'))
print('hot-a before:', name())
since2 = time.strftime('%Y-%m-%d %H:%M:%S'); shutil.copy('/home/stars/data/dorayaki-sasebo.pmtiles', D + '/hot/.hot-a.new'); os.rename(D + '/hot/.hot-a.new', D + '/hot/hot-a.pmtiles'); t1 = time.time(); seen = []
while time.time() - t1 < 30:
    n = name()
    if not seen or seen[-1][1] != n: seen.append((round(time.time() - t1, 2), n))
    if n not in (seen[0][1],) and n != 404 and len(seen) > 1: break
    time.sleep(0.05)
time.sleep(3); print('after replace (seconds, TileJSON name or status):', seen, '| now', name())
shutil.copy('/home/stars/data/dorayaki-numazu.pmtiles', D + '/hot/hot-b.pmtiles'); time.sleep(8); print('new file without restart: hot-b', get('/hot-b')[0])
os.remove(D + '/hot/hot-b.pmtiles'); time.sleep(8); print('removed file: hot-b', get('/hot-b')[0])
import re
print('\n'.join(re.sub(r'\x1b\[[0-9;]*m', '', l)[:230] for l in log(since2).splitlines() if 'hot-' in l or 'WARN' in l or 'ERROR' in l))
# an unreachable remote source at startup (what a reboot without DNS looks like)
for label, extra in (('default on_invalid', ''), ('on_invalid: warn', 'on_invalid: warn\n')):
    stop(); c = base.replace('  sources:\n', '  sources:\n    zz_unreachable: https://unreachable.invalid/x.pmtiles\n', 1) + extra; open(D + '/trial-c.yaml', 'w').write(c)
    t0 = time.time(); since = time.strftime('%Y-%m-%d %H:%M:%S'); start(D + '/trial-c.yaml'); tl_ = []
    while time.time() - t0 < 25:
        st = (get('/health')[0], sh('systemctl', '--user', 'is-active', U), get('/dorayaki-sasebo')[0])
        if not tl_ or tl_[-1][1] != st: tl_.append((round(time.time() - t0, 1), st))
        if st[1] != 'active' and time.time() - t0 > 1: break
        time.sleep(0.2)
    print('\n%s -> (seconds, (health, unit, local TileJSON)):' % label, tl_)
    print('\n'.join(re.sub(r'\x1b\[[0-9;]*m', '', l)[:260] for l in log(since).splitlines() if 'WARN' in l or 'ERROR' in l or 'unreachable' in l)[:1500])
stop(); shutil.rmtree(D + '/hot')
print('\ntrial unit now:', sh('systemctl', '--user', 'is-active', U) or 'inactive', '| production:', sh('systemctl', '--user', 'is-active', 'martin'), get('/health', 3000)[0])
