# dorayaki-nagasaki tile latency breakdown (2026-12-06 JST, measurement only)

**Result: the dominant cost is a fixed ~370 ms of Martin CPU on every request to
`dorayaki-nagasaki`, caused by ~4 MB of custom PMTiles metadata that Martin 1.14.0
deep-clones per request.** It grows with coverage, because the metadata holds one entry per
tile. No configuration, data or service was changed.

## Conditions
- Pi 4B, USB SSD, Martin 1.14.0 (restarted 2026-12-04 21:22 JST by `remote-watch`),
  `dorayaki-nagasaki.pmtiles` 66.578 GB (replaced 2026-12-05 22:44).
- Background traffic was ~1 request per 20 s at the start of the host tests.
- Concurrency never above 6. No throttling; Martin was not restarted.
- Host tests run on the Pi against `localhost:3000` (`t1.py`, `t2.py`; disk figures from
  `/proc/diskstats`, `iostat` is not installed). The LAN client was a Mac on **Wi-Fi**
  (RTT 3.5 ms), not the wired generator `BENCHMARKS.md` asks for, so treat LAN transfer
  times as indicative. The public path was measured from the same Mac, on the same home
  line as the Pi, via the Cloudflare NRT edge.

## 1. The archives
Measured:

| | nagasaki | sasebo |
|---|---|---|
| file size | 66.578 GB | 0.359 GB |
| tiles (all unique), zoom | 61,786, z6-17 | 538, z13-17 |
| directories (compressed / decompressed) | 151 kB / 369 kB, 16 leaves | 1.7 kB / 3.2 kB, root only |
| **metadata (compressed / decompressed)** | **590 kB / 4,070 kB** | 6.6 kB / 36 kB |
| tile compression | none (MLT) | none |
| tile size median / p90 / max | 975 / 2000 / 2000 kB | 722 / 1109 / 1461 kB |

Nagasaki z17: 45,169 tiles, 56.4 GB, median 1216 kB. No tile is 3 MB or larger.
In the metadata, `dorayaki.tiles` (one `{z,x,y,levels,bytes}` per tile) is 4.47 MB and
`dorayaki.stats` 0.22 MB as re-serialised JSON. `stats` includes file paths on the producer
machine, which are therefore public through TileJSON.

Interpretation: the directories are tiny. What grew with the area is the data (harmless)
and the metadata (not harmless).

## 2. Host-side breakdown (c=1, 40 requests each; p50)
| case | nagasaki TTFB | nagasaki CPU/req | sasebo TTFB | sasebo CPU/req |
|---|---|---|---|---|
| tile, not in page cache | 371 ms | 366 ms | 10.4 ms | 8.7 ms |
| tile, in page cache | 376 ms | 377 ms | 9.0 ms | 8.2 ms |
| same tile again | 366 ms | 366 ms | 8.5 ms | 8.0 ms |
| empty tile (204) | 369 ms | 370 ms | 4.5 ms | 4.0 ms |
| zoom out of range (404) | 373 ms | 375 ms | 7.4 ms | 5.5 ms |
| revalidation (304) | 354-369 ms | not sampled | | |
| TileJSON | 393 ms (4,070 kB) | 396 ms | 5.5 ms (36 kB) | 6.0 ms |
| TileJSON, `br` | total 510 ms (561 kB) | 510 ms | total 48 ms (6 kB) | 8 ms |

`/health` 0.8 ms; unknown source 404 0.6 ms. `Accept-Encoding` made no difference to
tiles (Martin sent them uncompressed every time).

Interpretation: neither disk nor tile size matters on the host. The cost is paid by any
request that resolves the source.

### Proof by A/B (`ab.py`)
A throwaway Martin on `127.0.0.1:3999` served four small archives with **identical tiles
and directory**, differing only in metadata. It was stopped and its files deleted after.

| metadata | tile, first | tile, tile-cache hit | 204 |
|---|---|---|---|
| 233 B | 5.7 ms CPU | 2.3 ms | 0.3 ms |
| 1.16 MB | 98 ms | 94 ms | 93 ms |
| 2.13 MB | 188 ms | 182 ms | 182 ms |
| 4.07 MB | 369 ms | 366 ms | 363 ms |

About 89 ms of CPU per MB of metadata, even on a tile-cache hit (40/40 hits). The temporary
process's RSS rose from 132 MB to 703 MB over the larger variants.

Cause in the code: Martin 1.14.0 deep-clones the source, TileJSON included, on every tile
request: maplibre/martin#3323, fixed by #3359 (merged 2026-09-19), contained in the
2.0.0 line and not in 1.14.0 (1.15.0 predates the merge).

## 3. How Martin reads the archive
Measured: no `.pmtiles` mapped or held open by the process; directory cache 128 MB, tile
cache 256 MB, sprite and font 64 MB each. Directory cache misses during the tests: about
one per source. On production, repeating the same 40 nagasaki tiles produced 0 tile-cache
hits (the temporary instance hit 40/40).

Interpretation: directory reading is not a factor. Why production's tile cache did not
retain the repeats was not established (an admission policy on a full cache is a guess).

## 4. Page cache and disk
Measured: Martin RSS 5.3 GB (anonymous) 38 hours after its restart; ~2.3 GB available.
Cold random reads from nagasaki: read latency 3.4-3.8 ms, device busy 1-2% at the rate
Martin could serve. Sasebo at c=6: 27% busy.

Interpretation: 8 GB cannot cache a 66 GB archive, but that does not show up in latency,
because the CPU cost is two orders of magnitude larger than a read. That Martin's own
memory is mostly retained clone allocations is an inference.

## 5. LAN against the tunnel (same Mac; p50, c=1)
| | LAN TTFB / total | public TTFB / total |
|---|---|---|
| `/health` | 4 / 4 ms | 60 / 60 ms |
| sasebo 204 | 8 / 8 | 69 / 69 |
| sasebo tile | 17 / 42 | 78 / 198 |
| nagasaki 204 | 386 / 386 | 435 / 435 |
| nagasaki 404 | 367 / 367 | 451 / 451 |
| nagasaki tile (~1 MB) | 387 / 438 | 516 / 858 |

TTFB and total are counted from the end of connection setup. cloudflared over the public
run: 256 requests (all ours), 0 new request errors, 2 lost QUIC packets in 161 MB sent,
RTT to the edge 16-25 ms, 4 connections (158 of the 161 MB went over one). cloudflared
exposes no per-request latency histogram.

Interpretation: the public path adds roughly 50-65 ms of fixed delay from this client, and
transfer time proportional to size (~330 ms for 1 MB, one request at a time). Transfer
figures include this home line in both directions.

## 6. Cloudflare caching
The report that tiles are always MISS **did not reproduce** from here (NRT):
- 10 of 10 sasebo URLs went MISS then HIT; nagasaki tiles and TileJSON also HIT. HEAD then
  GET, `Range`, and a client `Cache-Control: no-cache` were all served as HIT.
- **A different `Origin` header gets its own cache entry** (MISS then HIT for each of two
  origins, while requests without `Origin` stayed HIT).
- After 4 h (`max-age=14400`) entries show EXPIRED. A revalidation that ends in 304 still
  costs nagasaki ~360 ms at the origin. Since 12-04 21:22, 22% of Martin's tile requests
  were 304.
- A HIT answered in ~130 ms against ~590 ms for a MISS. The edge gzips the MLT
  (345,966 B to 307,437 B).

Interpretation: the tiles are cacheable and being cached. First views of a tile at a given
edge, a new `Origin`, another edge location or eviction of rarely used entries are all
possible reasons for the external MISSes; which one applied was not determined. Tile URLs
have no file extension, so some cache rule presumably exists in the zone; it was not
inspected.

## 7. Concurrency
Host, nagasaki, 60 uncached tiles per level:

| c | tiles/s | TTFB p50 / p90 | CPU cores used | `/health` p50 / max |
|---|---|---|---|---|
| 1 | 2.6 | 378 / 386 ms | 0.99 | 1 / 2 ms |
| 2 | 4.5 | 442 / 452 | 1.97 | 192 / 208 |
| 4 | 5.7 | 684 / 725 | 3.72 | 87 / 162 |
| 6 | 5.8 | 925 / 1470 | 3.79 | 316 / 796 |

Sasebo at c=6: 153 tiles/s, total p50 37 ms.
Public, c=6: nagasaki 3.6 tiles/s, TTFB 845 / 1382 ms, total 1661 / 2448 ms; sasebo
6.0 tiles/s, TTFB 117 ms, total 935 ms (transfer bound). LAN, c=6: nagasaki 5.5 tiles/s,
TTFB 777 / 1282 ms; sasebo 39 tiles/s.

Interpretation: **all of nagasaki's origin capacity is about 6 requests per second**, shared
by every viewer and also spent on empty tiles. Beyond about 4 concurrent requests they
queue, and even `/health` waits. This is the likely mechanism of the 12-01 21:31 `/health`
timeout.

## Conclusion: why it gets slower as the area grows
1. **Fixed per-request cost (②), driven by metadata growth.** ~370 ms of the 516 ms public
   TTFB. About 72 B of metadata per tile, hence roughly +60 ms per additional 10 GB at the
   current tile sizes (extrapolation). Earlier localhost timings fit: ~80 ms at 18 GB,
   ~140 ms at 28 GB, ~370 ms at 67 GB.
2. **Request waves (④).** They multiply the first item: capacity falls as the cost per
   request rises (c=6 TTFB ~0.9 s, p90 1.5 s on the host alone).
3. **Tile size (③).** Large in the viewer's total (330 ms to 700 ms of transfer per tile
   over the public path) but not something that grew with the area in any way measured
   here.
4. **File bloat through directories or page cache (①).** Not measurable.

## Options (none carried out; owner's decision)
| option | expected effect | cost and risk |
|---|---|---|
| A. Remove `dorayaki.tiles` (and the paths in `stats`) from the PMTiles metadata; ship them separately if the viewer needs them | per-request CPU back to ~6 ms; TileJSON from 561 kB to a few kB | producer-side change and a file replacement (no Martin restart); needs a check that no consumer reads those keys |
| B. Upgrade Martin to 2.0.0 (has #3359) | removes the per-request clone | major version: config and behaviour changes to test; the 4 MB TileJSON stays |
| C. Split into several smaller archives | cost per request falls in proportion | new source ids need restarts; viewer changes |
| D. Cache tuning (longer `max-age`, `Origin` out of the cache key) | fewer origin requests for repeat views | does nothing for first views; replacements then need purges; CORS must stay correct |
| E. Client: fewer requests, skip known-empty tiles | less queueing | 204s currently cost as much as tiles |

A is the smallest change with the largest expected effect.

*Update, 2026-12-06:* the owner dropped C and D. B was carried out at 11:32 JST (see
`martin-2.0.0/trial-and-upgrade.md`). A was carried out the same day by the dorayaki side: nagasaki, sasebo and
kawazu now have under-1 kB metadata (TileJSON 4.69 MB to 1.2 kB, replaced 15:50 JST).

## Corrections to earlier readings
Reports between 11-29 and 12-04 attributed slow responses mainly to large tiles queuing,
and treated the Pi's CPU as having headroom. Large tiles do lengthen transfer, but the
queueing at the origin was this per-request CPU cost: Martin's ~0.1-0.2 core-seconds per
tile in those samples was visible and was not questioned.
