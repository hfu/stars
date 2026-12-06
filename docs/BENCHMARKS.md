# Benchmarks

Measured limits of `stars.optgeo.org`. Raw data for each run lives in
[`benchmarks/<run id>/`](../benchmarks/) (environment, generator JSON per test, the
Pi-side sampler CSV, Martin `/_/metrics` before and after, and a generated
`summary.md` joining the two). Tooling is in [`monitoring/bench/`](../monitoring/bench/).
Confirmed limits are also carried into [KNOWN_FACTS.md](KNOWN_FACTS.md) Section A.

## Method (shared across runs)

- **Measure the Pi, not Cloudflare.** Load goes straight to Martin's origin on the LAN
  (`http://192.168.11.14:3000`). The public URL is edge-cached and would mostly measure
  Cloudflare.
- **The load generator must be wired and must not be the Pi.** A Wi-Fi client measured
  its own jitter (RTT stddev 20 ms, p99 57 ms on a near-free endpoint); the wired
  `slate.local` gives RTT 0.5 ms and reached 15,298 rps on Martin's `/health` at 32
  concurrent connections, so the client is not what caps any tile result below.
- **Confirm the generator machine is free with whoever else uses it — before every run,
  even for load that looks network-only.** `slate.local` is shared: during Phase 1 (and
  its 07:26 JST calibration) it was also running `tokachi20260911`'s ODM repeatability
  experiment, which measures run-to-run variance and whose non-determinism comes from
  thread completion order — exactly what a concurrent load generator can perturb. That
  project had said ODM was running there; it was used anyway without asking, and **all
  three** of their runs lost their equal-conditions premise (e17 overlapped the
  calibration, e18 tests A–B, e19 tests B–D), leaving no clean run — the experiment has to
  be repeated on a quiet machine. (This entry first said "two of three", written from an
  overlap table that listed only the last run's windows.) **Convention agreed with
  `tokachi20260911` afterwards for `slate.local`:** whoever starts a *measurement*
  (benchmark or repeatability run) there announces "measuring — load nothing" at the
  start — "in use" is not enough; while anyone is measuring, nobody else loads it, not
  even near-zero-CPU work; the measurer announces "free" when done. Outside those windows
  slate is fine to use, so the question to ask before a run is simply "is anyone
  measuring on slate?". The stars results themselves
  are unaffected (the generator had >10× headroom and the link was the limit), but the
  cost landed on someone else's measurement.
- **Only local sources.** `loadgen.py` refuses any source backed by a remote URL in
  `config/martin.yaml` — load on those lands on third parties (GSI, OSM Japan, Source
  Cooperative, smellman's server).
- **Real tiles only.** `pmtiles_list.py` reads each archive's directories and lists the
  tiles that exist; random coordinates inside bounds mostly hit empty-tile 204s on sparse
  archives, and Mapterhorn builds declare whole-world bounds.
- **Send `Accept-Encoding` like a browser.** Without it Martin decompresses gzip-stored
  vector tiles on the fly and returns bodies 2–2.4× larger — a path real viewers never
  take. Test D omits it on purpose, as a CPU-bound variant.
- **Sample every machine the run uses, not just the one under test.** `host-sampler.sh`
  on the Pi, `gen-sampler.sh` on the generator (macOS, no sudo: load, free/inactive
  memory, swap, interface bytes, top process; no temperature, because Apple Silicon needs
  `powermetrics` with sudo and an empty column beats an invented one). Added after the
  2026-09-17 soak ended with a watchdog reset on the generator that nothing had measured.
- **Pi-side sampling every 2 s** with `host-sampler.sh` (`/proc` + `/sys` only; column
  schema shared with the `rpi-geoserver0` project so Pi 4B hardware limits compare
  across OSes).
- **Brakes:** generator stops a test above 5% errors; the orchestrator's watchdog stops
  the run at 80 °C.
- **Don't read a difference between steps that was measured once.** Phase 1 ran each
  concurrency level a single time, so a small gap between two steps (e.g. 279.8 vs 278.1
  rps) says "same, within noise", not "slightly lower". Where a step is pinned to the
  line rate that's fine; where it isn't (the CPU-bound test D), repeat the step and report
  whether the intervals overlap rather than ranking the runs. (Method borrowed from
  `tokachi20260911`, which hit the same wall selecting among repeated ODM runs: the tool
  should say "these are indistinguishable" itself. A soak run gets this for free, having
  many samples over time.)
- **Report tile size next to latency.** Two tile sets can differ in latency because
  their tiles differ in weight (e.g. 1 m vs 10 m DEM coverage in
  `mapterhorn-japan-bridge`), not because conditions differed.

## 2026-09-15 — Phase 1: origin curves (`20260914T2330Z-phase1`)

**Question:** with the Pi's Ethernet negotiating at 100 Mb/s, does the Pi give out before
the link does?

**Answer: no.** Every workload plateaued at the link — 11.3–11.7 MB/s of tile bodies,
12.40 MB/s peak on the wire against a 12.5 MB/s line rate — while the Pi still had
headroom in CPU, disk and temperature.

> **Correction, same day (found reading the kernel log after the run):** "the Pi did
> not give out" holds for the Pi's *compute* — CPU, disk, temperature — but **not for
> its network interface.** The Ethernet driver logged **103 `bcmgenet … eth0: NETDEV
> WATCHDOG: transmit queue timed out` events** — transmit stalls of 2.0–9.9 s — spread
> across **every sustained test (A, B, C, D), and only in their high-concurrency steps**
> (c=16/32; c=8 and up for C). None had occurred in the preceding 100+ days of uptime, and
> the interface's `tx_errors` counter — 103 — accounts for exactly these events. The link
> stayed up and recovered without intervention; none since the run ended. See finding 8.
>
> *(A first version of this correction said all 103 happened in one minute during D. That
> was read off `journalctl … | tail -20` — the last twenty lines — and generalised to the
> whole run. Mapping all 103 timestamps onto the test steps showed otherwise.)*

Environment: Pi 4 Model B Rev 1.5, 8 GB, kernel 6.12.75+rpt-rpi-v8, Martin 1.14.0,
USB SSD (WD Elements SE), eth0 **100 Mb/s**; generator `slate.local` (Apple M4, wired
100BASE-TX); concurrency steps 1–32, 30 s each; repo commit `da10829`.

| test | workload | plateau | MB/s | tile KB | Pi CPU % at plateau | disk busy % | bound by |
|---|---|---|---:|---:|---:|---:|---|
| A | `vbm`, 62 MB, fully in page cache, gzip pbf | 275–280 rps (c ≥ 8) | 11.4–11.7 | 42 | 56–61 | 0 | link |
| B | `freetown-mapterhorn`, 13 GB WebP raster | 800–814 rps (c 8–16) | 11.3–11.6 | 14 | 11–15 | ≤ 3 | link |
| C | `kitaphoto17`, 178 GB JPEG, random tiles (cold vs 8 GB RAM) | 139–144 rps (c ≥ 4) | 11.3–11.7 | 81 | 10–15 | ≤ 9 | link |
| D | `vbm` without `Accept-Encoding` (forced decompression) | 170–176 rps (c ≥ 8) | 11.5–11.7 | 68 | 60–69 | 0 | link |
| E | `mapterhorn-japan-bridge`, 258 GB terrarium, z16 block, sustained c=6 | 110 rps | 11.7 | 107 | 10 | ≤ 6 | link |
| F1–F3 | same archive, three never-fetched 196-tile z16 blocks, **fetched once** at c=6 | 1.55–2.16 s per block | 11.6–11.7 | 92–128 | ≤ 8 | ≤ 3 | link |

Latency before saturation (c=1–2) was p50 3–16 ms. Once the link was full, p50 ranged
5–120 ms depending on concurrency (worst: C at c=32) and the tail stretched: p99
70 ms–1.2 s, and a handful of requests hit the generator's 30 s timeout (error rate
≤ 0.09%). Full per-step numbers:
[`benchmarks/20260914T2330Z-phase1/summary.md`](../benchmarks/20260914T2330Z-phase1/summary.md).

**Findings**

1. **The 100 Mb/s link is the binding limit for every tile type tested**, including the
   one designed to stress the disk (C: 178 GB of random reads against 8 GB of RAM kept
   the SSD ≤ 9% busy) and the one designed to stress the CPU (D: forced decompression
   peaked at 69%). Upgrading the link is what would raise stars' ceiling; the Pi's
   compute is not yet the constraint — but see finding 8 for what the network interface
   did at saturation.
2. **The batch time for a cold block is simply bytes ÷ link rate.** F1–F3 took
   1.66 s / 1.55 s / 2.16 s for 19.3 / 18.0 / 25.1 MB — each exactly its size over
   ~11.6 MB/s. The heavier block (F3, 128 KB/tile) is slower because its tiles are
   heavier, not because the server behaved differently.
3. **Gzip vector tiles cost far more CPU per request than raster, even passed through.**
   A (gzip pbf, `Accept-Encoding` sent) ran the Pi at 56–61% CPU for ~280 rps, while B
   (WebP) used 11–15% for ~800 rps at the same byte rate. Cause not yet identified — the
   bodies match stored compressed sizes, so it isn't obviously re-compression. This is
   the likeliest *next* limit: on a gigabit link, vector-tile serving would probably run
   out of CPU somewhere above 100 Mb/s. Not measured; an inference to test if the link is
   upgraded.
   *Update, same day — cause found:* it isn't the tiles at all, it's the **size of the
   source's TileJSON metadata**. Martin deep-copies the source (including its whole
   TileJSON) at least twice on every tile request, and vbm's metadata is 73.5 KB, almost
   all `tilestats`. With identical tile bytes, stripping `tilestats` took vbm from
   4.0–4.9 ms to 0.9–1.5 ms of Martin CPU per request, and stripping `vector_layers` as
   well to 0.4–0.8 ms (vlcm: 0.7–1.3 → 0.2–0.5 ms). Gzip pass-through, declared format,
   file size and the tile cache were each ruled out by experiment. Details, numbers and
   the upstream code path: `benchmarks/20260915-tilejson-clone/results.md`; reproduce
   with `monitoring/bench/tilejson-probe.sh`. So the "vector tiles hit CPU first" inference
   above holds only for sources with large metadata — today vbm, and to a lesser degree
   the remote openstreetmap_jp_planet (18.5 KB), bvmap (15.2 KB) and vlcm (12.0 KB).
4. **Overload degrades raster throughput.** B fell from 814 rps to 596 rps (8.4 MB/s) at
   c=32 with the Pi at 11% CPU — not a CPU limit. First written up here as "likely TCP
   congestion"; the kernel log shows B's c=32 step coincided with 14 NIC transmit-queue
   stalls of up to 6.0 s (finding 8), which account for the lost throughput.
5. **Thermal:** 55.5 → 69.6 °C over ~20 minutes of load, highest during the CPU-heavy D;
   `get_throttled` showed no active throttling in any 2 s sample (the sticky
   "has occurred" bits were already set before the run, so only the live bits are
   informative). A ~10 °C margin to the 80 °C firmware throttle point after 20 minutes is
   why a multi-hour soak is still worth running.
6. Martin's RSS grew 81 → 502 MB across the run (caches filling); open file descriptors
   peaked at 64.
7. **Martin's own timing agrees that the wait was on the wire.** The monitoring
   telemetry (Martin's server-side `/_/metrics` request-duration histogram, 10-minute
   windows) averaged **0.55–9 ms per tile** through the run, while clients saw p50 of
   5–120 ms at saturation. Almost all of the client-side latency was queueing on the
   link, not work inside Martin.

8. **With the link full *and* many concurrent flows, the Pi's Ethernet driver stalls.**
   All 103 transmit-queue watchdog timeouts, mapped onto the test steps
   ([`kernel-eth0.log`](../benchmarks/20260914T2330Z-phase1/kernel-eth0.log)):

   | test | c=8 | c=16 | c=32 | longest stall |
   |---|---:|---:|---:|---:|
   | A `vbm` | 0 | 1 | 17 | 9.9 s |
   | B `freetown` | 0 | 1 | 14 | 6.0 s |
   | C `kitaphoto17` | 11 | 15 | 18 | 5.9 s |
   | D `vbm` no-AE | 0 | 10 | 16 | 6.0 s |

   None at c ≤ 4 in any test, and **none in E or F (c=6)** — even though C at c=4,
   E and F all ran the link just as full (11.6–11.7 MB/s). So saturation alone doesn't
   trigger it; saturation with many concurrent connections does. These stalls line up
   with the worst latencies in the run (multi-second to 30 s maxima at c ≥ 16) and
   with B's throughput collapse (finding 4).

   This is a failure mode, not just a ceiling: a multi-second TX stall freezes
   *everything* leaving the host, including the Cloudflare tunnel that carries both
   public traffic and SSH management. Cause not established. One candidate: the link runs
   with `flow control rx/tx`, so a congested 100 Mb/s switch sending PAUSE frames could
   hold the NIC's queue past the watchdog; confirming it needs `ethtool` pause statistics,
   and `ethtool` isn't installed.
   *Update, same day:* `ethtool` is installed after all (`/usr/sbin/ethtool`, just not on
   the SSH `PATH`). It shows the switch advertising only 10/100 (so the 100 Mb/s link is
   the switch port's limit, not the cable) and **`rx_pause` = 11,659** PAUSE frames
   received since boot. That makes the PAUSE mechanism the leading explanation, though
   the counter is cumulative; sampling `rx_pause` during the next run would tie it to the
   stalls directly.

   **Practical consequences:** keep future load tests at or below ~c=6 at saturation
   unless deliberately probing this; treat many simultaneous clients saturating the link
   as a risk to the host's availability, not merely to speed; and a consumer fetching at
   6 in parallel (as `tokachi20260911` does) did not trigger it.
   **Correction, 2026-09-17 (Phase 3):** the last clause is wrong, and so is the PAUSE
   explanation above. A three-hour soak at c=6 produced **729 stalls** (`tx_errors`
   103 → 832). They simply need minutes to appear, and Phase 1's 30-second steps were too
   short to see them. Sampling `rx_pause` at the same time also broke the PAUSE
   hypothesis: 76,000 of the run's 80,005 PAUSE frames arrived in one 60-second burst
   during which **no** stalls occurred, and across 5-minute buckets the correlation is
   r = −0.03. Keep c ≤ 6 for load tests because it keeps the rate modest — not because it
   avoids the stalls. See `benchmarks/20260916T1956Z-phase3/summary.md`.

**Side effect on the dashboard:** the run's requests are counted by `/_/metrics` like any
others, so the monitoring history shows a spike of up to 13,549 req/min on 2026-09-15
08:30–08:55 JST. That is this benchmark, not real demand. No 5xx and no downtime were
recorded in that window.

**Caveats**

- These are **LAN-direct origin** numbers. Public viewers additionally go through
  Cloudflare (edge cache hits are faster; misses add the tunnel) and the site's ISP
  uplink, which may be narrower than 100 Mb/s — to be measured in Phase 2.
- The generator's own link is also 100BASE-TX, so this run cannot separate "Pi NIC" from
  "generator NIC" as the 100 Mb/s wall. It doesn't change the answer to the question
  asked (the Pi had headroom either way).
- Public traffic shares the same saturated link, so viewers were slowed during the run.

**Re-run this whole phase if the link speed changes.** Finding 8 (TX stalls at c ≥ 16,
none at c=6) and every plateau above were measured at 100 Mb/s; at gigabit the pressure on
the driver takes a different shape, so "fixed the switch, so the stalls are gone" is
not a safe reading — measure again.

**Decision (2026-09-15, user):** the switch stays as it is for now, so stars keeps its
100 Mb/s link. Operating consequence: run future load tests at c ≤ 6, and treat the TX
stalls in finding 8 as a standing property of the host rather than something about to be
fixed.

## 2026-09-17 — Phase 2 (through Cloudflare) and Phase 3 (3-hour soak)

- **Phase 2** (`benchmarks/20260916T1920Z-phase2/summary.md`): the public route scales
  linearly to c=6 (7.68 MB/s) with flat ~61 ms latency and no errors, so the uplink
  ceiling was *not* found — it is at least 61 Mb/s. One connection is limited by round
  trip, not bandwidth (~1.3 MB/s for 82 KB tiles). The tunnel costs ~5× the LAN latency
  and ~4× the CPU per request; an edge cache hit halves the wait and keeps the origin out
  of the path entirely. Hand consumers the Cloudflare number, not the LAN number.
- **Phase 3** (`benchmarks/20260916T1956Z-phase3/summary.md`): 2 h 58 m at c=6 held
  12.29 MB/s with zero errors, temperature plateauing at 66–67 °C and Martin's memory
  flattening at 732 MB — but produced 729 NIC transmit stalls, which is what retires the
  "c ≤ 6 avoids them" reading of finding 8 and refutes the PAUSE-frame hypothesis.
  The run ended early because the **generator** (`slate.local`, shared) took a hardware
  watchdog reset at 07:56:38 JST, 6.5 minutes into the final leg, after a kernel panic in
  the PCIe link to its own Ethernet controller (`apcie[2:lan-1gb]` completion timeout) —
  a layer nothing in the run was sampling. Sample the generator too from now
  on, and treat a shared generator's health as part of the blast radius of a long soak.

## Decision, 2026-09-17: the benchmark programme stops here

**The Pi is not the bottleneck, and no further measurement would change what we do.**

- Every test was limited by the 100 Mb/s link, never by the host: at saturation the Pi ran
  at 7–11% CPU (26% through the tunnel), 66–67 °C against an 80 °C ceiling, flat memory,
  idle disk, and zero errors in ~1.55 M requests over three hours.
- Real demand, with our own benchmark windows excluded from 11 days of telemetry: median
  0 req/min, p95 11.7, p99 76.3, and only 6 samples out of 947 above 100 req/min. Measured
  capacity is ~8,580 req/min on the LAN and ~5,580 req/min through Cloudflare on cold
  tiles — roughly **112× the p99 of actual demand**.
- The two open questions were dropped deliberately. The exact uplink ceiling would not
  change any advice we give (">= 61 Mb/s, ~1.3 MB/s per connection, scales with
  concurrency" is enough to size a consumer's fetch), and finding it means deliberately
  entering the range where the NIC stalls. The cause of the stalls sits in the driver or
  the hardware, neither of which we would fix; the effect is slow tiles, never errors.
- What actually changed operations came from the work around the measurements, not the
  numbers: the silent-breakage watch on remote sources, the TileJSON cloning cost
  (maplibre/martin#3323), the monitoring gaps this exposed, and the retirement of the
  false "c ≤ 6 is safe" rule.

**Instead of testing, watch.** `host-status.sh` now reports `net_tx_errors` every two
minutes and the dashboard shows new stalls per interval, so a saturated link is visible in
ordinary operation without anyone running a benchmark.

**Re-open the programme only if:** the link speed changes (everything above was measured
at 100 Mb/s and must be redone); Martin is upgraded, especially past a fix for #3323
(re-measure vbm); sustained demand exceeds ~1,000 req/min; or the hardware changes.

**Next:** check the switch the Pi and `slate.local` share — `slate.local`'s NIC supports
1000BASE-T yet also autoselects 100BASE-TX, so the shared switch (not the Pi) is the
likeliest reason both links are at 100 Mb/s; sample interface `tx_errors` alongside the
existing columns and install `ethtool` (needs sudo) for pause-frame counters, to pin down
finding 8; add TCP retransmit counters to sampling (to confirm finding 4); Phase 2
(through Cloudflare, low rate) to find the uplink limit; Phase 3 soak for thermal
behaviour over hours; profile finding 3 before any link upgrade.
*Update, 2026-09-15 evening:* `net_rx_pause`/`net_tx_pause` are now sampled
(`host-sampler.sh`), and the analyzer prints per-step `tx_errors` and PAUSE deltas.
Finding 3 is explained (TileJSON cloning); what's left there is a decision — report it
upstream, and/or trim `tilestats` from vbm's metadata — not more profiling.

## 2026-11-09 — Phase 1 re-run at gigabit: partial (`20261108T2155Z-phase1-gbit`)

The link changed (the user's RT-AX59U; eth0 now 1000 Mb/s, see KNOWN_FACTS.md), which is
one of the re-open conditions above. Tests A–D of Phase 1 were re-run from the wired
`slate.local` straight at Martin on the LAN (`monitoring/bench/phase1-gbit.sh`; E/F
omitted because the original blocks' coordinates were never recorded). **Only A finished;
B stopped at its c=8 step and C/D did not run.** Per-step numbers and the full account of
the stop: [`summary.md`](../benchmarks/20261108T2155Z-phase1-gbit/summary.md).

- **(Superseded by the complete re-run below: a later run of the same test gave 289 rps,
  so 420 rps was not a stable ceiling.)** **`vbm` is now CPU-bound, not link-bound.** Plateau 419–422 rps (was 275–280) at only
  17.6 MB/s on the wire (was the 11.4–11.7 MB/s link ceiling), with the Pi at 93–98% CPU
  (100% max) from c=8. That is ~1.5× the old rate, and 16% of the new line rate. The
  kernel also changed (6.12.75 → 6.18.39) between the two runs, so the gain is not
  attributable to the link alone; the rate is in the range expected from the TileJSON
  cloning cost (finding 3), which is unchanged (Martin is still 1.14.0).
- **No TX stalls seen**: `tx_errors` 0 and PAUSE 0/0 across A and the part of B that ran.
  That is not evidence they are gone — Phase 3 showed they need minutes to appear, and
  these steps were 30 s.
- **B (`freetown`, WebP) reached 107.4 MB/s TX (~86% of the line) at c=8, then traffic
  stopped dead at 22:05:26Z**; the run was lost to a connection reset to the generator.
  Cause unestablished (not a Pi `tx_errors`/watchdog event). Until it is explained the
  gigabit ceiling for raster tiles is **not measured** — c=4 (62 MB/s) is the highest
  completed step.

## 2026-11-11 — Phase 1 re-run at gigabit: complete (`20261111T1030Z-phase1-gbit`)

Tests A–D again from the wired `slate.local` (it had just rebooted; Spotlight was busy, but
the `/health` calibration was unchanged), after a 60 s single-stream line-rate transfer
(116.6 MB/s, no stall) had cleared the path. Per-step numbers, environment and the open
question below: [`summary.md`](../benchmarks/20261111T1030Z-phase1-gbit/summary.md).

| test | was (100 Mb/s) | now (1 Gb/s) | bound by now |
|---|---|---|---|
| A `vbm` warm | 275–280 rps, 11.4–11.7 MB/s | 289 rps, 12.0 MB/s | **Pi CPU** (93–100%) |
| B `freetown` WebP | 800–814 rps, 11.3–11.6 MB/s | 8,022 rps, 112.8 MB/s | **link** (wire TX 121.5 of 125 MB/s) |
| C `kitaphoto17` cold | 139–144 rps, 11.3–11.7 MB/s | 1,371 rps, 112.2 MB/s | **link** (wire TX 124.7; disk ≤ 27% busy) |
| D `vbm` no-AE | 170–176 rps, 11.5–11.7 MB/s | 252 rps, 16.9 MB/s | **Pi CPU** |

- **Raster tiles went ~10× (B) and ~10× (C) and are link-bound again, at 1 Gb/s.** The Pi
  keeps up with a gigabit link for pass-through raster; the disk was not the limit even for
  178 GB of cold random reads (≤ 27% busy).
- **Vector tiles from `vbm` did not benefit from the link** (A: 280 → 289 rps): they are
  CPU-bound at ~3.3 ms of Pi CPU per request, consistent with finding 3 (TileJSON cloning,
  maplibre/martin#3323). The prediction in finding 3 — that on a faster link vector serving
  runs out of CPU first — holds.
- **No NIC TX stalls in 30-second steps**: `tx_errors` 0, PAUSE 0/0, no watchdog line, at
  c=32 on a full line (B, C). The 2026-09 run logged 103 at the same concurrency, so the
  old failure does not appear on the new link — but Phase 3 showed that these stalls needed
  minutes to appear. **A long soak at the new link speed is the only way to say they are
  gone.** Thermal: max 71.6 °C (was 69.6), no live throttling.
- **The earlier partial run's A (420 rps) and this run's A (289 rps) disagree by 1.4×**,
  same Pi and test, unexplained; see `summary.md`. Do not quote either vbm number as the
  ceiling until a Martin-restart re-run of A settles it. The earlier run's B stop (traffic
  ceased at c=8) did not recur: B ran to c=32 at line rate here; its cause remains unknown,
  but nothing on the Pi side pointed at it.

**Update, 2026-11-14 — a re-run of A on a freshly restarted Martin gave 401 rps**
(`benchmarks/20261113T2148Z-phase1-gbit-A/`; Martin restarted 2026-11-13 15:56 JST by
someone else, RSS 205 MB). So the partial run's 420 rps and this 400 rps both came from a
young Martin, while the 289 rps came from one 3 days old with RSS 598 MB. Consistent with
Martin slowing as it ages, **not proven** (one sample per age; nothing was varied on
purpose). Run-to-run variance at one age is unmeasured: a second repeat was abandoned when
the benchmark machines became unreachable. Treat `vbm` as ~290–420 rps CPU-bound until this
is settled.

## 2026-12-06 — dorayaki-nagasaki latency breakdown (measurement only, c ≤ 6)

Every request to `dorayaki-nagasaki` (tile, 204, 404, 304) cost **~370 ms of Pi CPU**,
against ~8 ms for `dorayaki-sasebo`: its PMTiles metadata is 4.07 MB and Martin 1.14.0
deep-clones it per request (maplibre/martin#3323, fixed in the 2.0.0 line). Origin capacity
for that source is about 6 requests/s. Proven by an A/B on identical tiles. Disk, page
cache and directories were not factors. Full numbers, method and options:
[`summary.md`](../benchmarks/20261206T0159Z-dorayaki-latency/summary.md).

This also revisits finding 3: the TileJSON cloning cost is not only a `vbm` matter. **Any
source with large metadata pays it**; check metadata size when hosting a new archive.

*Update, 2026-12-06 11:32 JST:* production moved to Martin 2.0.0. `dorayaki-nagasaki`
went from ~370 ms to ~6 ms per tile and from 5.8 to 216 tiles/s at c=6, and TileJSON
cloning (finding 3) no longer applies per tile. Earlier throughput figures for CPU-bound
vector sources were measured on 1.x. See
[`trial-and-upgrade.md`](../benchmarks/20261206T0159Z-dorayaki-latency/martin-2.0.0/trial-and-upgrade.md).
