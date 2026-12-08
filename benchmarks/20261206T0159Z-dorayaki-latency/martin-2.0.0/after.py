import sys, random, subprocess
sys.path.insert(0, "/home/stars/loadwatch/lat")
import bench
rng = random.Random(99)
for name in ("dorayaki-nagasaki", "dorayaki-sasebo"):
    H, tiles = bench.source(name); used = set()
    sel = bench.pick(name, tiles, 30, rng, used=used, want_cold=name.endswith("nagasaki"))
    bench.run("prod2.0 %s tiles" % name[9:], [p for p, _, _ in sel]); bench.run("prod2.0 %s 204" % name[9:], bench.empties(name, tiles, 30, rng))
H, tiles = bench.source("dorayaki-nagasaki")
bench.run("prod2.0 nagasaki c=6", [p for p, _, _ in bench.pick("dorayaki-nagasaki", tiles, 90, rng)], conc=6)
