import random, os
from bench import pmt, pick, empties
rng = random.Random(int(os.urandom(4).hex(), 16))
for name, k in (('dorayaki-nagasaki', 400), ('dorayaki-sasebo', 150)):
    H, tiles = pmt.load(name)
    for p, o, l in pick(name, tiles, k, rng, want_cold=(name == 'dorayaki-nagasaki')): print('T', name, p)
    for p in empties(name, tiles, 30, rng): print('E', name, p)
