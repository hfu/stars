import sys, os, random, http.client, json, time, hashlib
sys.path.insert(0, "/home/stars/loadwatch/lat"); sys.path.insert(0, "/home/stars/loadwatch/m2"); import pmt
H, tiles = pmt.load("dorayaki-nagasaki")
print("file %d B, header ok, tiles %d, leaves %d, metadata %d B (decompressed %d), data off %d" % (H["size"], len(tiles), H["n_leaves"], H["meta_len"], H["meta_decomp"], H["data_off"]))
def get(p, ae=None):
    c = http.client.HTTPConnection("127.0.0.1", 3000, timeout=60); c.request("GET", p, headers={"Accept-Encoding": ae} if ae else {}); r = c.getresponse(); b = r.read(); c.close(); return r.status, dict((k.lower(), v) for k, v in r.getheaders()), b
f = os.open(H["path"], os.O_RDONLY); rng = random.Random(int(time.time())); bad = 0; t0 = time.time(); lat = []
for tid, run, ln, off in rng.sample(tiles, 120):
    z, x, y = pmt.zxy(tid); t = time.time(); s, h, b = get("/dorayaki-nagasaki/%d/%d/%d" % (z, x, y)); lat.append((time.time() - t) * 1000); bad += not (s == 200 and b == os.pread(f, ln, off))
lat.sort(); print("120 random tiles served == file bytes: %d bad | latency p50 %.1f p90 %.1f ms" % (bad, lat[60], lat[108]))
s, h, b = get("/dorayaki-nagasaki"); j = json.loads(b); print("TileJSON %d, %d B; keys %s; cache-control %s" % (s, len(b), sorted(j), h.get("cache-control")))
print("TileJSON dorayaki key:", json.dumps(j.get("dorayaki"))[:200])
cat = json.loads(get("/catalog")[2]); print("catalog: tiles %d styles %d sprites %d fonts %d" % (len(cat["tiles"]), len(cat["styles"]), len(cat["sprites"]), len(cat["fonts"])))
