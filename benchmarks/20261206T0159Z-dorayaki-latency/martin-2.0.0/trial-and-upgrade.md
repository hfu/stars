# Martin 2.0.0: trial and production upgrade (2026-12-06 JST)

Martin 2.0.0 (released 2026-12-02 12:13 UTC) carries the fix for maplibre/martin#3323.
No 1.x release has it. It also fixes GHSA-fqq6-m93g-6cm3 (empty tiles are not counted
against the tile cache), which the 1.14.0 source shows too.

## Binary
`martin-aarch64-unknown-linux-gnu.tar.gz`, 26,503,914 B, sha256 `28782b37…0407a69`
(matches the release digest; `gh attestation verify` passed). Extracted `martin`: sha256
`0a96d967…e064be44`.

## Trial (a second instance on `127.0.0.1:3999`, production config, memory capped)
| dorayaki-nagasaki | 1.14.0 | 2.0.0 |
|---|---|---|
| tile, c=1, TTFB p50 | ~370 ms | 7 ms (4.7 ms CPU) |
| empty 204 / out-of-zoom 404 | ~370 ms | 0.6 ms |
| c=6 | 5.8 tiles/s, TTFB 925 ms | 230 tiles/s, TTFB 19 ms (disk ~56% busy) |
| TileJSON (4 MB) | 393 ms | 279 ms: still needs the metadata fix |

- Identical to production: 536 sampled tiles, 11 styles, 36 font ranges, every TileJSON,
  metric names and labels; normal sprites pixel for pixel. No startup warnings.
- Different: `/sdf_sprite/` images and coordinates (larger SDF padding; none of this
  repo's styles use it); `jma_1saibun_hkd` and `ksj_n03_hkd` are now also published
  under their file names (52 to 54 sources); `/catalog` `settings` has a new shape;
  `/ogc` exists; PMTiles tiles default to `max-age=0, stale-while-revalidate=86400`
  unless `cache_control` is set; tile `Vary` gains `Accept-Encoding`.
- Replacing a PMTiles file in a watched directory showed the new content within 0.1 s
  with an "Updated source" log and no removal (452 kB to 359 MB test file; not tried at
  66 GB). Adding and removing files also worked without a restart.
- An unreachable remote source at startup still aborts (as 1.14.0 does);
  `on_invalid: warn` would start without it. The default was kept.

## Production upgrade, 11:32 JST (approved by the user)
`upgrade.sh`: back up, add `cache_control: "public, max-age=14400"` to the config,
replace the binary, restart, roll back automatically if the catalog did not complete.
- Full catalog after 4.4 s; no WARN/ERROR at startup.
- 363 responses recorded from 1.14.0 just before were all identical afterwards.
- On production: nagasaki tile 6.3 ms, 204 0.6 ms, c=6 216 tiles/s (TTFB 20 ms).
  Public, uncached: nagasaki tile TTFB ~130-260 ms (was ~520 ms).
- Public responses carry `cache-control: public, max-age=14400`; a repeat was a
  Cloudflare HIT; `Timing-Allow-Origin` still applies to dorayaki. `depot` unaffected.
- `monitoring/collect.py` parses the new metrics.
- Memory: available 2.3 GB before, 7.1 GB a minute after; long-run behaviour on 2.0.0
  is not yet observed.
- 2.0.0 logs out-of-zoom requests (404) at ERROR level.

## Rollback
The 1.14.0 binary is kept for a few days at `/home/stars/loadwatch/m2/martin-1.14.0`
(sha256 `8bff5bce…83e78105a7c`). **Deleted 2026-12-09** (with the rest of
`loadwatch/m2/`) after three stable days; to roll back now, re-download the 1.14.0
`martin-aarch64-unknown-linux-gnu` release asset and check it against that sha256.
`after.py`, `swapcheck.py`, `snapshot-1.14.0.json` and `trial-configs/` were copied here
from `m2/` before deletion (`config.candidate.yaml` was identical to
`config/martin.yaml`, so it is not duplicated). Copy it over `/home/stars/.local/bin/martin` via a
temporary name, remove the `cache_control` line from the config, and
`systemctl --user restart martin`.

## Replacing a served file: `mv -f`, not `rm` (tested 2026-12-06 11:58 JST)
`t4.py`: a throwaway Martin 2.0.0 served a synthetic archive (3,000 tiles, 8 leaf
directories). Two versions held identical tiles but different metadata sizes, so every
data offset differed. Six threads read random tiles while the file was swapped.
- `mv -f` over the served file, 20 swaps: 83,166 requests, all with the right bytes, no
  errors; every tile correct afterwards. The log shows only "Updated source".
- `rm`, wait 1 s, `mv`, 7 swaps: 12,608 responses of 404 `Source ... does not exist`,
  each with `cache-control: public, max-age=14400` (the global `cache_control` applies to
  404s too), so a 404 seen during the gap can be cached for up to 4 h.
- Use `mv -f`. Not tested at 66 GB, but a rename does not depend on size.

## Slim-metadata replacement of the dorayaki archives (2026-12-06, done by the dorayaki side)
- sasebo and kawazu: `rm`, 8 s, `mv -n` at 11:55:52 and 11:56:11; each was off the
  catalog for about 8 s (log: Removed then Added source); no request hit the gap
  (no "does not exist" lines). Tiles identical to the 1.14.0 snapshot; metadata 648 B and
  542 B.
- nagasaki: the new file (66,577,700,681 B, sha256 `3037b55c…91c3ed`) arrived at
  12:44; `precheck.py` (read only) found the same 61,786 tile ids and sizes, one constant
  offset shift (-589,847 B), 320 compared tiles byte-identical, header fields and non-
  `dorayaki` metadata unchanged, metadata 589 B instead of 590,436 B, no producer paths.
  Replaced with `mv -f` at **15:50:17 JST**: log "Updated source" only, no gap.
  `postswap.py`: 120 random tiles equal to the file's bytes, TileJSON 1,214 B (was
  4,693,166 B), catalog 54/11/4/12. 360 of the 363 snapshot responses identical; the 3
  differing ones are the TileJSONs of nagasaki, sasebo and kawazu. Tile cost on the host:
  median 8.8 ms over 120 random tiles. The edge's copy of the old TileJSON (age 3.9 h)
  expires on its own at 4 h.
