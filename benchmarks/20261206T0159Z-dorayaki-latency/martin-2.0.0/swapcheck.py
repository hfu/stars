import json, sys, gzip
sys.path.insert(0, "/home/stars/loadwatch/lat"); sys.path.insert(0, "/home/stars/loadwatch/m2")
import pmt, http.client, hashlib
S = json.load(open("snapshot-1.14.0.json"))["sigs"]
def get(p):
    c = http.client.HTTPConnection("127.0.0.1", 3000, timeout=30); c.request("GET", p); r = c.getresponse(); b = r.read(); c.close(); return r.status, dict((k.lower(), v) for k, v in r.getheaders()), b
for n in ("dorayaki-sasebo", "dorayaki-kawazu"):
    H, tiles = pmt.load(n); m = H["metadata"].decode()
    print(n, "entries", len(tiles), "metadata", H["meta_decomp"], "B; has /Volumes:", "/Volumes" in m, "; keys", list(json.loads(m)))
    paths = [p for p in S if p.startswith("/" + n + "/")]; same = 0
    for p in paths:
        s, h, b = get(p); same += [s, h.get("content-type"), hashlib.sha256(b).hexdigest(), len(b)] == S[p]
    print("   tiles identical to the pre-upgrade snapshot: %d/%d" % (same, len(paths)))
    bad = 0; import random, os
    f = os.open(H["path"], os.O_RDONLY)
    for tid, run, ln, off in random.sample(tiles, 40):
        s, h, b = get("/%s/%d/%d/%d" % ((n,) + pmt.zxy(tid))); bad += not (s == 200 and b == os.pread(f, ln, off))
    s, h, b = get("/" + n); print("   40 random tiles served == file bytes: %d bad | TileJSON %d, %d B" % (bad, s, len(b)))
s, h, b = get("/no-such-source/1/1/1"); print("unknown-source 404 cache-control:", h.get("cache-control"))
s, h, b = get("/dorayaki-sasebo/3/1/1"); print("out-of-zoom 404 cache-control:", h.get("cache-control"))
for l in get("/_/metrics")[2].decode().splitlines():
    if l.startswith("martin_http_requests_total") and "{z}" in l: print(l.split("endpoint=")[1][:90])
