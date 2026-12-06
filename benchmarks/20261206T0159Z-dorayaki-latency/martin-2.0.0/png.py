import http.client, json, struct, zlib
def get(port, p):
    c = http.client.HTTPConnection('127.0.0.1', port); c.request('GET', p); b = c.getresponse().read(); c.close(); return b
def decode(b):
    i = 8; idat = b''; plte = b''; trns = b''
    while i < len(b):
        n = struct.unpack('>I', b[i:i+4])[0]; t = b[i+4:i+8]; d = b[i+8:i+8+n]; i += 12 + n
        if t == b'IHDR': w, h, depth, ct = struct.unpack('>IIBB', d[:10])
        elif t == b'IDAT': idat += d
        elif t == b'PLTE': plte = d
        elif t == b'tRNS': trns = d
    ch = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ct]
    raw = zlib.decompress(idat); s = (w * ch * depth + 7) // 8; bpp = max(1, ch * depth // 8); prev = bytearray(s); out = bytearray()
    for y in range(h):
        f = raw[y*(s+1)]; r = bytearray(raw[y*(s+1)+1:(y+1)*(s+1)])
        for x in range(s):
            a = r[x-bpp] if x >= bpp else 0; up = prev[x]; c = prev[x-bpp] if x >= bpp else 0
            if f == 1: r[x] = (r[x] + a) & 255
            elif f == 2: r[x] = (r[x] + up) & 255
            elif f == 3: r[x] = (r[x] + (a + up) // 2) & 255
            elif f == 4:
                p = a + up - c; pa, pb, pc = abs(p-a), abs(p-up), abs(p-c); r[x] = (r[x] + (a if pa <= pb and pa <= pc else up if pb <= pc else c)) & 255
        out += r; prev = r
    # normalise every image to RGBA; fully transparent pixels compare equal
    px = bytearray()
    for y in range(h):
        row = out[y*s:(y+1)*s]
        for x in range(w):
            if depth == 8: v = row[x*ch:(x+1)*ch]
            else: v = [(row[x*depth//8] >> (8 - depth - (x*depth) % 8)) & ((1 << depth) - 1)]
            if ct == 6: q = v
            elif ct == 2: q = [v[0], v[1], v[2], 255]
            elif ct == 3: k = v[0]; q = [plte[3*k], plte[3*k+1], plte[3*k+2], trns[k] if k < len(trns) else 255]
            elif ct == 4: q = [v[0], v[0], v[0], v[1]]
            else: g = v[0] * 255 // ((1 << depth) - 1); q = [g, g, g, 255]
            px += bytes(q) if q[3] else b'\0\0\0\0'
    return w, h, 6, bytes(px)
for sid in ('positron', 'optimal-bvmap', 'bvmap-starlight', 'bvmap-nightsky'):
    for pre in ('/sprite/', '/sdf_sprite/'):
        for sc in ('', '@2x'):
            j1 = json.loads(get(3000, pre + sid + sc + '.json')); j2 = json.loads(get(3999, pre + sid + sc + '.json'))
            a = decode(get(3000, pre + sid + sc + '.png')); b = decode(get(3999, pre + sid + sc + '.png'))
            keys = sorted(set(k for i in j1 for k in set(j1[i]) | set(j2.get(i, {})) if j1[i].get(k) != j2.get(i, {}).get(k)))
            # compare icon by icon, so a different packing is not counted as a pixel change
            def icon(img, e):
                w, h, ct, px = img; ch = {2: 3, 6: 4, 0: 1, 4: 2}[ct]
                return b''.join(px[((e['y']+r)*w + e['x'])*ch:((e['y']+r)*w + e['x'] + e['width'])*ch] for r in range(e['height']))
            diff = [i for i in j1 if i in j2 and icon(a, j1[i]) != icon(b, j2[i])]
            extra = ''
            if keys:
                i = next(i for i in j1 if j1[i] != j2.get(i)); extra = 'e.g. %s prod %s trial %s' % (i, j1[i], j2.get(i))
            print('%-12s %-16s %-3s sheet %dx%d/%dx%d same-pixels %s | json fields differing %s | icons with different pixels %d/%d %s' % (pre.strip('/'), sid, sc or '1x', a[0], a[1], b[0], b[1], a[3] == b[3], keys, len(diff), len(j1), extra[:230]))
