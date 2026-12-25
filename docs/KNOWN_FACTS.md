# Known Facts

This document has two parts. Section A is what's confirmed true of production
(`stars.optgeo.org` / `spacex.optgeo.org`) — treat it as authoritative over anything in
Section B or in other docs in this repo. Section B is the target design this repo was
originally written to describe, most of which has not been implemented.

Section A is compacted periodically (most recently 2026-09-05) by folding resolved
"correction chains" into single current statements once they're no longer actively
useful history. New facts that turn out wrong should still be corrected by *appending* a
correction rather than silently rewriting — compaction is an occasional cleanup pass, not
a change to that ongoing convention.

## A. Confirmed Facts About Current Production

### Current state at a glance (checked 2026-12-24)

Where a statement further down disagrees with this table, the table is newer; the older
text is kept as history. Re-check anything that matters before acting on it.

| Item | State |
|---|---|
| Host | Raspberry Pi 4B 8 GB, Debian 13 (Raspberry Pi OS), kernel 6.18.65 |
| Network | eth0 1000 Mb/s, LAN `stars.local` = 192.168.50.244 |
| Disk | one USB SSD (WD Elements SE, UAS) for OS and data; 576 GB of 1.8 TB used (33%) (2026-12-26) |
| Martin | 2.0.0, user unit, `on_invalid: warn`; 51 tile sources, 11 styles, 4 sprites; last (re)start 2026-12-19 10:09 JST |
| depot | Caddy 2.11.9, `file_server` over `/home/stars/data` |
| cloudflared | 2026.12.2, system unit, tunnel shared with depot and SSH |
| SSD health | SMART `PASSED`, 0 media errors, 16% used (2026-12-17); read with `-d sntasmedia` |
| Data directory | 39 `.pmtiles` (2026-12-26); `plateau-mago-implicit/` subfolder served by depot only |
| Journal | volatile (lost at every reboot) |
| Updates | apt lists refresh daily; installing is a user-attended step; nothing pending on 2026-12-24 |

Units, config, styles and monitoring scripts on the host were identical to this repo on
2026-12-17 (see [systemd/README.md](../systemd/README.md)).

### Host and access
- Public hostname `stars.optgeo.org` and the SSH-reachable host `spacex.optgeo.org` are
  the same physical machine.
- SSH access lands directly as the `stars` user (a regular sudo-capable login user, not a
  nologin system account).
- **Hardware, confirmed 2026-09-15:** Raspberry Pi 4 Model B Rev 1.5, 8 GB RAM, 4 cores
  (`scaling_max_freq` 1.8 GHz; the ondemand governor idles it at 900 MHz, which is normal
  and not throttling). Root and `/home/stars/data` are on a USB-attached SSD
  (WD Elements SE 1.8 TB); swap is 2 GB zram. Martin listens on `0.0.0.0:3000`, so the
  origin is reachable directly on the LAN (`http://stars.local:3000`, 192.168.11.14)
  without going through Cloudflare.
- **The Pi's Ethernet link negotiates at 100 Mb/s, not gigabit** (`/sys/class/net/eth0/speed`
  = 100, full duplex), though the Pi 4 supports 1000BASE-T. That caps everything the host
  serves — including traffic leaving through the Cloudflare tunnel — at ~12.5 MB/s at the
  NIC. `slate.local` on the same LAN also links at 100BASE-TX, so the likely cause is the
  shared switch or cabling rather than the Pi; unconfirmed, needs a physical check.
- **Measured serving limit (2026-09-15, [BENCHMARKS.md](BENCHMARKS.md) Phase 1): the
  100 Mb/s link, not the Pi.** LAN-direct to Martin, every tile workload tested
  plateaued at 11.3–11.7 MB/s of tile bodies (12.40 MB/s on the wire): ~280 rps for
  `vbm` (42 KB gzip pbf), ~800 rps for `freetown-mapterhorn` (14 KB WebP), ~140 rps for
  cold random reads from `kitaphoto17` (81 KB, 178 GB). At those plateaus the Pi peaked at
  69% CPU, ≤ 9% disk busy even on the cold 178 GB reads, and 69.6 °C with no active
  throttling. A never-fetched ~200-tile z16 block of `mapterhorn-japan-bridge` arrives in
  about its size ÷ 11.6 MB/s (1.55–2.16 s measured). Gzip vector tiles use far more CPU
  per request than raster even when passed through (~60% for 280 rps vs ~15% for 800 rps)
  — the likeliest next limit if the link is ever upgraded. Public viewers also pass through
  Cloudflare and the ISP uplink, not yet measured.
  - **Correction, same day: the network interface did give out at saturation with many
    concurrent connections.** The kernel logged 103
    `bcmgenet … eth0: NETDEV WATCHDOG: transmit queue timed out` events — 2.0–9.9 s
    transmit stalls — in every sustained test, but only in steps with c ≥ 16 (c ≥ 8 for
    the cold `kitaphoto17` test), and never at c=6 even with the link equally full. First
    ever in 100+ days (`eth0` `tx_errors` = 103 accounts for exactly them). The link
    stayed up and recovered on its own. (An earlier wording of this note placed all 103
    in one minute of one test; that came from reading only the log's last 20 lines.) A TX stall freezes everything
    leaving the host, SSH management over the tunnel included, so sustained saturation is
    an availability risk, not only a speed ceiling. Cause unconfirmed; see
    BENCHMARKS.md finding 8. Separately, `slate.local`'s NIC supports 1000BASE-T yet also
    negotiates 100BASE-TX, pointing at the shared switch as the reason both links are at
    100 Mb/s. Kernel log: `journalctl -k`.
  - **`ethtool` settles the 100 Mb/s cause and supports the PAUSE hypothesis** (2026-09-15).
    `ethtool` *is* installed — `/usr/sbin/ethtool` — but `/usr/sbin` isn't on the `stars`
    user's SSH `PATH`, so call it by full path; no sudo needed for these reads.
    `ethtool eth0`: the Pi advertises 10/100/1000baseT, but the **link partner advertises
    only 10/100** — the switch port is 100 Mb/s-capable only, not a cable fault (a bad cable
    would still show the partner offering 1000). `ethtool -a eth0`: pause autonegotiated,
    RX and TX on. `ethtool -S eth0`: **`rx_pause` = 11,659** since boot — the switch has been
    sending PAUSE frames, telling the Pi to stop transmitting. That is consistent with the
    TX-queue watchdog stalls being PAUSE-induced, but the counter is cumulative, so how many
    arrived during the benchmark isn't known; sampling `rx_pause` during a run would confirm.
  - **Decision 2026-09-15 (user): the switch stays for now**, so the 100 Mb/s link and
    the stall behaviour above are the standing state. Keep load tests at c ≤ 6. If the
    link speed ever changes, re-run the benchmark rather than assuming the stalls went away.
  - **Correction 2026-11-08: the link now negotiates 1000 Mb/s full duplex.** After the
    reboot below, `/sys/class/net/eth0/speed` = 1000 and the kernel logged
    `eth0: Link is Up - 1Gbps/Full - flow control rx/tx` at 23:47:32; `ethtool eth0` now
    shows the **link partner advertising 1000baseT/Full** (it was 10/100 only on
    2026-09-15). `rx_pause`/`tx_pause`/`tx_errors` are all 0 since boot, and the host's
    LAN address is `192.168.50.244/24` behind gateway `192.168.50.1`, not the
    `192.168.11.x` network recorded above — so the switch/gateway in front of the Pi is
    no longer the old one. **The user states the Pi is now connected to the ASUS RT-AX59U**
    (the candidate replacement discussed earlier; the gateway's MAC `10:7c:61:e0:da:f2`
    is consistent with an ASUS device, but that is only the user's statement plus an
    unchecked vendor-prefix match, not something verified from the Pi). When the swap
    happened is **not recorded** (the last recorded link speed was 100 Mb/s;
    renegotiation only happens when the link drops, so it cannot be dated from the Pi). The 2026-09-15 benchmark
    ceilings (~11.6 MB/s) and the "keep load tests at c ≤ 6" rule describe the old
    100 Mb/s link: re-measure before relying on either. Note that the TX-stall cause is
    still unexplained — 0 stalls in 2 minutes of uptime proves nothing.
  - **apt security update and reboot, 2026-11-08** (user attended, entered the sudo
    password in their own terminal; `stars` has no passwordless sudo). 129 packages
    upgraded (libc6 2.41-12+rpt1+deb13u4, openssl 3.5.7, curl, glib, gpg, nodejs,
    libnss3, perl, python3.13, raspi-firmware, …), then `caddy` 2.11.4 → 2.11.9 and
    `cloudflared` 2026.8.2 → 2026.10.7 as a separate step (cloudflared restart drops the
    SSH path, so it ran in a host-side tmux). `cloudflared.service` is a hand-written
    unit in `/etc/systemd/system/`, so the package upgrade does not restart it — it needs
    an explicit `systemctl restart`. The running kernel went **6.12.75 → 6.18.39** on the
    reboot (`kernel8.img` had been 6.18.39 since an earlier upgrade, never booted until
    now); it came back in under 3 minutes with no failed units, `throttled=0x0`,
    Martin/caddy/cloudflared active, `/catalog` 46 tiles/9 styles. Martin takes ~20 s
    (after a plain restart) to answer — 502 from the edge in that window is expected.
    The 6.12.75 `vmlinuz`/`initrd` are staged as `/boot/firmware/kernel8_612.img` and
    `initramfs8_612` for a fallback (set `kernel=` / `initramfs … followkernel` in
    `config.txt` from another machine); delete them once 6.18 has proven stable. The
    root-owned `/boot/firmware` backup taken before the upgrade was deleted on 2026-11-22
    (the user typed the sudo password), after 13+ days of uptime on 6.18.39. **The staged
    fallback `kernel8_612.img` / `initramfs8_612` were deleted too (2026-11-22, same way),
    so there is no longer a ready-made 6.12.75 fallback in `/boot/firmware`** — the
    6.12.75 `vmlinuz`/`initrd` and `/lib/modules` are still installed under `/boot`, so
    one could be re-staged from the root filesystem if ever needed.
    `rpi-eeprom` is still **held** (bootloader update 2026-01-09 → 2026-05-17 pending,
    deliberately not combined with the kernel change). `apt upgrade` keeps the
    `linux-image-rpi-*`/`linux-base-rpi-*`/`rpi-swap` packages back; that is the normal
    behaviour here, not a hold.
  - **Second apt round, 2026-11-27** (user attended, sudo typed by the user, run over
    LAN SSH in a host-side tmux). **The package lists had not been refreshed since our
    own 2026-11-08 run — `APT::Periodic` is not configured, so `apt-daily` never
    updates them and `apt list --upgradable` on the host silently shows nothing new.**
    A read-only probe (`apt-get -o Dir::State::lists=/tmp/… update` as `stars`) found 54
    upgrades, 19 from trixie-security. Applied: 53 packages (openssl/libssl 3.5.7 → 3.5.9,
    sudo, krb5, zstd, nghttp2, freetype, c-ares, rsync, passwd, firmware-*, …), then
    `cloudflared` 2026.10.7 → 2026.11.2 (restarted explicitly), then a Martin restart —
    Martin was the only process still mapping the replaced libssl/libzstd (back at
    `/health` 200 in ~6 s). Firmware packages regenerated `initramfs8`/`initramfs_2712`,
    which only take effect at the next boot, so a stars-owned `/boot/firmware` copy
    (`/home/stars/boot-firmware.bak.20261127_211639`) is kept until that reboot.
    Still pending: kernel 6.18.39 → 6.18.60 (kept back, needs a reboot), `rpi-eeprom`
    (held). *Update 2026-11-28:* the lists are now refreshed daily —
    `/etc/apt/apt.conf.d/02periodic-stars` (mirrored at
    [config/apt/02periodic-stars](../config/apt/02periodic-stars)) sets
    `APT::Periodic::Update-Package-Lists "1"` and explicitly **0** for download,
    autoclean and unattended-upgrade, so `apt-daily.timer` keeps `apt list --upgradable`
    current while installing stays a user-attended step. Installed 2026-11-28 04:33 JST
    (sha256 `becd53b5…`, identical to the repo) and verified by a manual
    `apt-daily.service` run that wrote `/var/lib/apt/periodic/update-stamp` at 04:33:43
    (an `InRelease` file's mtime is the archive's own timestamp, not the fetch time, so
    check the stamp instead).
  - **Kernel 6.18.60 reboot, 2026-11-29** (user attended, sudo typed by the user, LAN SSH).
    `apt-get full-upgrade` on 11-28 (in a host-side tmux; `rpi-eeprom` stayed held): kernel
    6.18.39 → 6.18.60 (`linux-image/headers/base-rpi-*`), `libcamera` 0.7 → 0.8, `rpicam-apps`
    1.15, `rpi-swap` 1.2.4 (which now depends on `ack` + `libfile-next-perl`, so those got
    installed too). Before rebooting: `cmp` showed `/boot/firmware/kernel8.img` =
    `/boot/vmlinuz-6.18.60+rpt-rpi-v8` and `initramfs8` = its `initrd.img`; `dpkg --audit`
    clean; no transfer in flight. Rebooted 00:46 JST, up in under a minute on
    `6.18.60+rpt-rpi-v8`: no failed units, `throttled=0x0`, eth0 1000 Mb/s, zram swap,
    Martin/caddy/cloudflared/remote-watch active, `/catalog` 52 sources / 10 styles /
    4 sprites (public, `?cb=`). The stars-owned `/home/stars/boot-firmware.bak.20261127_211639`
    was deleted afterwards. Left for later: `libyuv0` is now autoremovable; the 6.12.75
    image/headers/kbuild packages are still installed and the purged 6.18.33/6.18.34 leave
    11-file `/lib/modules` stubs; `rpi-eeprom` still held. *(All done the same day — next entry.)*
    **Martin's first start at boot failed and systemd restarted it 17 s later**
    (`NRestarts=1`): at 00:46:31 the network/DNS was not up yet, the two remote sources
    (`bvmap` on cyberjapandata.gsi.go.jp and `japan-seamless-aerial-z18` on
    data.source.coop) failed after their retries, and Martin 1.14 exits on
    `TileResolutionWarningsIssued`; the 00:46:48 start succeeded (`Restart=on-failure`,
    `RestartSec=5`). The installed user unit only has `After=network.target`, which a
    *user* manager cannot use to wait for the system's network-online. Harmless as long as
    `Restart=on-failure` stays, but worth knowing when reading the boot log.
  - **Deferred cleanup + bootloader update, 2026-11-29** (user asked to do the deferred
    items right after the 6.18.60 reboot; sudo typed by the user). Purged `libyuv0`, the
    6.12.75 image/headers/kbuild packages and the rc-state 6.18.33/6.18.34 images (11 in
    all, per `/var/log/apt/history.log`), and removed the leftover `/lib/modules` dirs
    that held only generated `modules.*` files — 6.18.39 (fallback) and 6.18.60 remain;
    `kernel8.img`/`initramfs8` re-checked = 6.18.60 afterwards. **`rpi-eeprom` is no
    longer held** (28.30 → 28.38): upgrades stay user-attended anyway, and the boot-time
    `rpi-eeprom-update.service` (`-s -a`) only flashes automatically when the current
    bootloader is below the package's critical minimum (it logged *Skipping automatic
    bootloader upgrade. current … >= min …* for 2026-01-09), so a newer package alone
    does not flash anything. The update was staged with `rpi-eeprom-update -a`
    (note: plain `rpi-eeprom-update` on a tty asks *Install the update now? [y/N]*) and
    applied by a reboot at 05:29 JST: bootloader **2026-01-09 → 2026-10-30**
    (`vcgencmd bootloader_version`), VL805 000138c0 unchanged, the staged
    `pieeprom.upd`/`recovery.bin` gone from `/boot/firmware`. Back in about a minute:
    6.18.60, no failed units, `throttled=0x0`, eth0 1000, `/health` 200, `/catalog` 52 / 10 / 4
    publicly. Martin again needed one automatic retry at boot (`NRestarts=1`, as above).
  - **Measured at 1 Gb/s, 2026-11-11 ([BENCHMARKS.md](BENCHMARKS.md)):** LAN-direct, the Pi
    serves raster tiles at the line rate — `freetown-mapterhorn` 8,022 rps / 112.8 MB/s and
    cold `kitaphoto17` 1,371 rps / 112.2 MB/s (wire TX 121–125 of 125 MB/s) — about ten
    times the 100 Mb/s figures above, with the disk ≤ 27% busy. Vector tiles from `vbm`
    stay CPU-bound at ~290 rps (12 MB/s) however fast the link is (a partial run the
    same week measured 420 rps; unexplained, see `benchmarks/20261111T1030Z-phase1-gbit/`).
    No `tx_errors`, PAUSE frames or watchdog events in 30 s steps up to c=32 — **not proof
    the stalls are gone** (they took minutes to appear before). The "keep load tests at
    c ≤ 6" and "~11.6 MB/s ceiling" statements above describe the old link only.
- **Thermal margin is already thin without any load test.** At 100 days' uptime,
  `vcgencmd get_throttled` = `0xe0000`: ARM frequency capping, throttling, and the soft
  temperature limit have each *occurred* since boot (under-voltage has not); none active
  at the time of reading. Idle runs ~56 °C, with a 60.3 °C maximum over 2026-09-12..15.

### No repo checkout in production
- `/opt/stars` exists but is an **empty directory owned by root**, untouched since
  creation. It is not a git repository — this repo (`hfu/stars`) has never been cloned
  onto this host, and there's no other checkout of it under `/home/stars` either.
  (`/home/stars/martin` **is** a git checkout, but of upstream
  `https://github.com/maplibre/martin.git`, used to build the Martin binary — unrelated
  to this repo.)
- GitHub `origin` (`git@github.com:hfu/stars`), by contrast, is fully up to date:
  README.md, docs/, systemd/, .github/, .gitignore, `styles/*.json`,
  `config/martin.yaml`, and CONTRIBUTING.md are all pushed to `main`. Production itself
  remains un-checked-out regardless — GitHub state and host state are independent facts.

### Martin
- Supervised by a working, `enabled` **user-level** systemd unit
  (`/home/stars/.config/systemd/user/martin.service`, `systemctl --user status martin`,
  `WantedBy=default.target`, `Restart=on-failure`) — this is the intended way to run
  Martin, not a raw background process.
- **Known failure mode:** `Restart=on-failure` only fires on a non-zero exit or signal
  death. Killing the systemd-managed process directly with a bare `kill`/`pkill` makes it
  exit cleanly (status 0) — systemd logs this as an intentional stop and does **not**
  restart it, leaving `systemctl --user status martin` stuck showing `inactive (dead)`
  even if someone relaunches it by hand (`nohup`/`setsid nohup`) afterward, since that
  doesn't restore systemd supervision. This has happened twice. **Correct procedure:**
  always use `systemctl --user stop/start/restart martin`, never a bare kill, even just
  to pick up a config change. If Martin must be killed directly for some reason, follow
  up with `systemctl --user start martin` (not a raw relaunch) to restore supervision.
- `loginctl enable-linger stars` has been run (self-linger, no sudo needed) —
  `Linger=yes` confirmed, so `martin.service` starts automatically at boot even with no
  `stars` login session (not yet verified against an actual reboot).
- **Update 2026-12-06 11:32 JST: production runs Martin 2.0.0** (official prebuilt
  `martin-aarch64-unknown-linux-gnu`, checksum and build attestation verified; binary
  sha256 `0a96d967…`). Approved by the user to fix the per-request TileJSON clone and
  GHSA-fqq6-m93g-6cm3. The config gained one line, `cache_control: "public,
  max-age=14400"`, without which 2.x sends `max-age=0` on PMTiles tiles. The catalog now
  has 54 tile sources (`jma_1saibun_hkd` and `ksj_n03_hkd` also appear under file names),
  `/ogc` is served, the web UI is still `enable-for-all`, and `/sdf_sprite/` output
  changed. The 1.14.0 binary is kept for a few days at
  `/home/stars/loadwatch/m2/martin-1.14.0`. **Update 2026-12-09:** after three days with
  no restart, no 5xx and a flat memory curve (24 h watch 12-06 11:48–12-07 11:47: Martin
  RSS 462 → max 729 → 669 MB, peak 12 req/s, SoC max 78.8 °C during a depot crawl with
  `throttled=0x0`), the 1.14.0 binary and the trial/latency work directories
  (`loadwatch/m2/`, `loadwatch/lat/`) were deleted with the user's approval; the small
  scripts, trial configs and the 1.14.0 response snapshot were copied into the benchmark
  directory first. `loadwatch/` now holds only the sampler scripts and baseline CSVs.
  `martin-cp` and `mbtiles` in `~/.local/bin`
  are old standalone binaries and were not touched. Statements below about 1.14.0
  behaviour have not all been re-verified on 2.0.0. Details:
  `benchmarks/20261206T0159Z-dorayaki-latency/martin-2.0.0/trial-and-upgrade.md`.
- **Replacing a served `.pmtiles` file on 2.0.0: use `mv -f` over it, never `rm` first.**
  Tested under 6-way load: no errors and no wrong bytes across 20 swaps; with `rm` the
  source disappears for the gap and clients get 404s that carry `max-age=14400`.
  `dorayaki-nagasaki`, `-sasebo` and `-kawazu` were replaced on 2026-12-06 with versions
  whose metadata shrank from up to 4.07 MB to under 1 kB (the per-tile list and producer
  file paths were removed); nagasaki at 15:50:17 JST by `mv -f`. Details:
  `benchmarks/20261206T0159Z-dorayaki-latency/martin-2.0.0/trial-and-upgrade.md`.
- Binary (history): version **1.14.0** (upgraded from 1.10.1 via
  the official prebuilt `martin-aarch64-unknown-linux-gnu` release binary — checksum
  verified, no rebuild needed, install method unchanged: a raw binary, not
  package-managed). **`unstable-cog` remains a non-default, opt-in Cargo feature even in
  1.14.0** (confirmed against upstream's `Cargo.toml`) — COG is not served in production,
  and upgrading Martin's version alone doesn't change that; a separate
  `--features=unstable-cog` build would be needed. Also picked up in the 1.14.0 upgrade:
  filesystem-watch live-reload for local PMTiles/COG sources (upstream since v1.11.0, see
  below), and two security fixes (a `rendering`-only render-worker crash — not
  applicable, rendering is disabled; and a sprite-id amplification DoS — not currently
  exploitable, no `sprites:` sources are configured, but worth having patched anyway).
- Config: `/home/stars/.config/martin/config.yaml` (not `/opt/stars/config/martin.yaml`).
  Combines directory auto-discovery (`pmtiles.paths: [/home/stars/data]`, publishing
  every `*.pmtiles` file under a source ID derived from the filename) with explicit
  `sources:` entries for custom IDs/remote URLs (`bvmap`, `openstreetmap_jp_planet`, the
  `overture_*` Overture Maps mirrors, and others — see [config/martin.yaml](../config/martin.yaml),
  the canonical tracked copy, for the current full list). Also declares `styles.paths`
  pointing at `/home/stars/styles`, mirrored by this repo's [styles/](../styles/)
  directory. A timestamped backup is kept alongside on each edit
  (`config.yaml.bak.<timestamp>`, deleted once the change is verified live).
  - **Directory scan behavior, confirmed by reading Martin's source**
    (`martin-core/src/resources/walk.rs`, `walk_files`): the `pmtiles.paths` scan is
    **recursive** (walks subdirectories) but **strict-extension-filtered** (exact,
    case-sensitive match on `.pmtiles` only — everything else is silently skipped, not an
    error). So non-pmtiles data (e.g. 3D Tiles: `.glb`/`.json`/`.subtree`) can safely
    share a subdirectory under `/home/stars/data` without being picked up. Since the
    directory is also watched for filesystem changes (next bullet), uploading many small
    files (e.g. via `rsync`) can trigger repeated rescans mid-transfer — harmless, but
    staging elsewhere and `mv`-ing in as one atomic operation avoids the churn.
  - **Live-reload, confirmed live in production:** Martin's fs-watch reload for local
    PMTiles/COG sources (upstream since v1.11.0) means **swapping an existing pmtiles
    file's content at its already-registered path needs no restart at all** — an atomic
    `scp`-to-`.new`-then-`mv` replacement is picked up within seconds (new
    `minzoom`/`maxzoom`/`bounds` observed in TileJSON without touching the service).
    Registering a **new** source ID in `config.yaml` still needs
    `systemctl --user restart martin` — Martin only discovers the *set* of configured
    sources at startup/config-reload, not by scanning for new config entries live.
  - **`name`/`description`/`attribution` shown in `/catalog` come from the pmtiles file's
    own embedded metadata, not config.yaml** — Martin's `PmtConfig` struct has no
    per-source override field for these (confirmed by reading
    `martin/src/config/file/tiles/pmtiles.rs` upstream). To fix a bad name/description,
    edit the file itself: `pmtiles show --metadata <file>` to dump the current JSON,
    edit it, then `pmtiles edit <file> --metadata=<edited.json>` (the `pmtiles` CLI is at
    `/home/stars/.local/bin/pmtiles`). Picked up live via the same fs-watch reload as
    above — no restart needed, confirmed by testing on `hih-fishfarm-open.pmtiles`
    (2026-09-07). **Caveat: `pmtiles edit` rewrites the entire file**, not just a small
    header patch (confirmed even on a 1.2 MB test file — "writing file 100%") — treat
    this as a full-file operation for sizing/risk purposes, not a lightweight metadata
    tweak. Not viable for very large files (e.g. `kitaphoto17.pmtiles`, 190 GB) without
    healthy disk headroom for the rewrite. It does write to `<file>.tmp` and rename
    rather than editing in place, so an interrupted run leaves the original intact —
    confirmed the hard way on 2026-09-12, when a 13.7 GB rewrite outlived the two-minute
    SSH command timeout. **The remote `pmtiles edit` kept running after the SSH client
    gave up**; the right response was to wait for it, not to re-run or clean up. Budget
    well over two minutes per ~10 GB and run it detached rather than inside a
    timeout-bounded SSH command. (While checking whether it was still alive, `pgrep -f
    'pmtiles edit freetown'` reported it running *after* it had finished — the pattern
    matched the SSH command string doing the checking, exactly the self-match trap noted
    under "Practical implication" below. `ps -eo pid,comm,args | grep '^ *[0-9]* *pmtiles'`
    answers it correctly.) Only works on locally-stored files in the
    first place — sources pointing at a remote URL (`bvmap`, `openstreetmap_jp_planet`,
    `overture_*`) can't be fixed this way at all; `bvmap`'s current `name` (a leaked
    internal file-path concatenation string from GSI's own pipeline) is a known,
    currently-unfixable-from-here defect for exactly this reason.
  - **Gotcha: Martin silently drops `name` from `/catalog` if it equals the source ID.**
    Confirmed in `martin-core/src/tiles/source.rs`:
    `name: tilejson.name.as_ref().filter(|v| *v != id).cloned()`. Hit this directly
    (2026-09-07) setting `kitaphoto`'s embedded name to literally `"kitaphoto"` (matching
    its config.yaml/catalog source ID) — the edit was on disk and correct, but `/catalog`
    kept showing no `name` at all, which looks identical to the edit having silently
    failed or not propagated. It hadn't — the value just needs to differ from the id.
  - **2026-09-07 metadata cleanup**: 23 locally-stored sources' `name`/`description` were
    rewritten from pipeline-default placeholders (`{id}_raw`, or empty) to human-readable
    text, sourced from the contributing projects' own docs (`dwg7/ferspas57` for the 21
    FAO GAEZ/Hand-in-Hand layers, `kitaphoto17-navara-18` for `kitaphoto`,
    `faceless-cartographer-8b`/mapterhorn-japan-bridge for
    `mapterhorn-japan-bridge-lineage`) rather than guessed. Still open: `kitaphoto17.pmtiles`
    (190 GB), and `bvmap` (remote, unfixable from here, see above).
    `mapterhorn-japan-bridge.pmtiles` is now handled upstream — that project's publish
    pipeline sets `name`/`description` itself from 2号 onward (`hfu-mapterhorn` commit
    `010b558`), so no rewrite is needed here; its `pmtiles merge` step carries metadata
    through from the first input.
  - **Beware: a contributor's republish silently wipes metadata set here.** The 2026-09-11
    `mapterhorn-japan-bridge-lineage` replacement dropped the `name`/`description` set on
    2026-09-07, because their pipeline wrote only `attribution`. Re-applied 2026-09-12,
    and the durable fix was upstream (above), not repeated manual edits. For any source a
    contributor republishes on a cycle, get the metadata into *their* pipeline.
  - **2026-09-12, `freetown-mapterhorn`**: identified without an owning project by
    matching the archive against OpenAerialMap directly rather than guessing. Its data
    footprint, probed tile-by-tile at z13, is exactly the OAM record "Freetown Urban with
    Sensitive Areas Blurred" bbox rounded out to tile boundaries (so: one record, not a
    merge), and OAM's own TMS returns the same scene at the same z/x/y. Notable finding
    for anyone else citing OAM: **its top-level `license` field is null on all 30 records
    covering Freetown** — the real value is in `properties.license`, and those disagree
    between neighbouring records of the same programme (`CC-BY 4.0` here vs `CC BY-SA 4.0`
    for `Aberdeen_Freetown`, a materially different licence). `provider` likewise mixes
    orgs, tools, communities, individuals and companies; `contact` is sometimes a tool's
    generic address; some drone flights are tagged `platform: aircraft`. Verify a specific
    record's `properties.license` rather than assuming a programme-wide licence.
- **2026-09-11: `japan-seamless-aerial-z18` and `seamlessphoto512` switched from local
  files to remote Source Cooperative URLs** (`data.source.coop/smartmaps/japan-seamlessphoto/pmtiles/{z18,seamlessphoto512}.pmtiles`
  — same pattern already used by `bvmap`/`openstreetmap_jp_planet`/`overture_*`), and the
  now-redundant local copies (`z18.pmtiles` 424 GB, `seamlessphoto512.pmtiles` 767 GB)
  deleted, freeing `/home/stars/data` from 76% to **13%** used (announced in advance via
  [UNopenGIS/7#999](https://github.com/UNopenGIS/7/issues/999), no objections in the
  comment window). Remote serving confirmed *before* deletion by renaming the local file
  aside and re-testing (not just inferring from timing) — both sources kept serving
  fresh, never-before-requested tile coordinates successfully.
  - **Gotcha hit along the way**: switching `japan-seamless-aerial-z18`'s config value
    from a local path to a remote URL freed up that local file path from being "claimed"
    by an explicit source, so `pmtiles.paths` auto-discovery picked `z18.pmtiles` back up
    as a *separate* bare-id `z18` source (duplicate of `japan-seamless-aerial-z18`,
    same content) until the local file was actually deleted. Registering
    `seamlessphoto512` as an explicit source while the identically-named local file was
    still auto-discovered under the same id did *not* produce a visible duplicate in
    `/catalog` (only one `seamlessphoto512` entry ever showed) — the explicit entry won
    the id collision silently; confirmed by the same rename-and-retest method, not by
    trusting that just because only one entry was visible.
- **Remote sources break silently when upstream replaces the file in place.** Martin reads
  a remote archive's header and directory once at startup and never again; if the file at
  that URL is replaced, Martin keeps seeking to the old offsets in the new bytes and every
  uncached tile returns HTTP 500 (`An error occurred with the directory cache: Moka cache
  fetch error: IO Error Invalid gzip header`). Hit on `openstreetmap_jp_planet` — upstream
  `planet.pmtiles` was replaced 2026-09-11 14:30 UTC, a few hours after Martin's last
  start — and it stayed broken ~4 days, taking the stars-hosted `positron` and
  `openstreetmap_jp_planet` styles with it, until found incidentally on 2026-09-15 while
  planning a benchmark. `systemctl --user restart martin` fixed it immediately. The
  dashboard *had* shown it (one telemetry window with 398 of 491 tile requests as 5xx),
  but nothing alerted on it.
  - Martin 1.14.0 offers no way around this: there is no reload endpoint (`refresh` /
    `reload` are merely reserved source-id keywords), and its remote reloader explicitly
    skips individually-configured URLs, only re-listing prefixes (upstream test
    `new_skips_remote_individually_configured_sources`). Every remote source here is
    individually configured.
  - Error responses carry no `cache-control`, so Cloudflare did not cache the 500s —
    viewers recovered the moment Martin did.
  - Recurs on every upstream republish (OSM Japan's planet; `overture-latest/` is a
    rolling path by name). `monitoring/remote-watch.sh` + `systemd/remote-watch.{service,timer}`
    were written and tested against it on 2026-09-15 (HEAD each remote URL every 15 min,
    fingerprint ETag + Last-Modified + Content-Length, restart only after the same new
    fingerprint is seen on two consecutive runs, at most one restart per 30 min) —
    **not yet enabled in production**. *Update: enabled 2026-09-15 07:19 JST* (user-level
    `remote-watch.timer`; first run recorded all 10 remote fingerprints without
    restarting). Its log lines, including any automatic restart, are in
    `journalctl _SYSTEMD_USER_UNIT=remote-watch.service` — not `journalctl --user`, see
    the journal correction under "Log" below. It is cause-based (upstream fingerprint);
    Martin's own `Invalid gzip header` ERROR lines are the matching symptom signal, and
    nothing alerts on those yet.
- Data lives at `/home/stars/data`, currently a few hundred GB (13% used as of
  2026-09-11, see above) across pmtiles files from various consumer projects — sizes
  worth knowing: `kitaphoto17.pmtiles` 190 GB, `mapterhorn-japan-bridge.pmtiles` 315 GB
  (confirmed 2026-09-07, it's actually the 1.5号 archive despite the stable filename).
  `abidjan.tif` (COG) has not been deployed — still no COG support in the production
  Martin build.
  - Disk usage moves day to day (files get added/removed regularly) — always re-check
    with `df -h` rather than trusting a previously-recorded percentage.
  - **Trusted contributors can have their own direct SSH/scp access to
    `/home/stars/data`**, bypassing the gatekeeper's own file-transfer step — confirmed
    with the user (`dwg7/ferspas57` is one such case): pmtiles files can be too large for
    gatekeeper-mediated transfer to scale to every case. This doesn't change who
    gatekeeps `config.yaml`/`styles/*.json` (still this session, via PR) — but don't
    assume the directory's contents only ever change via this session's own transfers.
- Log: `/home/stars/martin.log` (plain redirected stdout, not journald) — mostly
  historical now that the service runs under proper systemd supervision. Request-level
  text logging via `RUST_LOG` is not currently configured (unset in the systemd unit), so
  `journalctl --user -u martin` retains zero entries.
  - **Correction (2026-09-15): that conclusion was wrong — it was the query, not the
    logs.** User-unit output here goes into the *system* journal (persistent,
    `/var/log/journal`, oldest entry 2026-04-21), tagged `_SYSTEMD_USER_UNIT`, and there
    is no separate user journal, so `journalctl --user -u martin` shows nothing even
    though everything is recorded. Query it as
    `journalctl _SYSTEMD_USER_UNIT=martin.service` (the `stars` user is in `adm`, so no
    sudo needed); same for `host-status.service`, `remote-watch.service`, etc. It held
    14,447 Martin lines going back to June at the time of correction — startup, WARNs,
    and every tile ERROR with its message. What *is* still true: there is no per-request
    access log (no path/status line per request at the default level), and ERROR lines
    don't name the source.
  - **Correction (2026-12-06): the journal is no longer persistent.** Raspberry Pi OS
    ships `/usr/lib/systemd/journald.conf.d/40-rpi-volatile-storage.conf` (volatile
    storage); `/var/log/journal` exists but is empty, and the journal lives in
    `/run/log/journal` (runtime cap ~156 MB; 32 MB after a week), starting at the
    2026-11-29 05:28 boot — `journalctl --list-boots` shows only that boot. Everything
    before that boot, including the history quoted above, is gone, and future reboots will
    clear it again. When or why this changed is not established (the drop-in directory's
    mtime is 2026-11-08 23:36, the same night as a dpkg run). On Martin 2.0.0, successful
    requests are still not logged even at `RUST_LOG=debug` (checked on a throwaway
    instance on 127.0.0.1:3999); error lines now carry error text naming the source plus
    `http.method`, `http.route`, `http.host` and `http.client_ip` fields. Caddy (`depot.optgeo.org`) has no `log`
    directive, so no access log exists for it either; cloudflared only logs cancelled
    requests, with a Cloudflare edge IP rather than the client's.
  - **These logs would have caught both directory-cache outages.** Every failing request
    logs `An error occurred with the directory cache: Moka cache fetch error: IO Error
    Invalid gzip header` (~3 lines per request). Grouping by Martin PID shows two separate
    episodes, not one: **2026-09-04** (~97 failing requests; ended by a restart that day at
    20:30 JST done for an unrelated config change — fixed by accident; source unknown,
    since the log line doesn't say) and **after the 2026-09-11 upstream replacement**
    (errors began 2026-09-15 05:26 JST, ~536 failing requests, once traffic reached
    directory ranges Martin hadn't cached before the swap). So "broken ~4 days" above is
    better read as "broken since the swap, visibly failing only once uncached areas were
    requested" — and it had happened once before.
  - **Self-inflicted watcher noise, found in the same logs:** `host-status.sh` and
    `host-inventory.sh` write `*.json.tmp` *inside* the watched `/home/stars/data` before
    renaming, so Martin's fs-watch reacts to every write and occasionally logs
    `failed to canonicalize path ".../host-status.json.tmp"` when the rename wins the race
    (42 times in 24 h). Harmless, but it's a rescan trigger every two minutes; staging the
    temp file outside the watched tree on the same filesystem would avoid it.
    **Fixed 2026-09-15 20:13 JST:** both scripts now stage their temp file in
    `~/.local/state/stars-monitoring/` (same filesystem as `/home/stars/data`, so the
    final `mv` is still an atomic rename) and only the finished `.json` lands in the
    watched directory. Baseline before the fix: 38 such warnings in the preceding 24 h.
- **Replacements in `/home/stars/data` are surfaced since 2026-09-26:** the 10-minute
  collector reads `host-inventory.json`, keeps a `{name: [size, mtime]}` fingerprint of
  the served archives, and writes a `data_changes` entry whenever one is added, removed
  or replaced; the dashboard shows it as the second panel, right under liveness. Written
  after a 272 GB archive was swapped on 2026-09-19 by a contributor and went unnoticed
  here for a week — the daily specs snapshot *had* recorded it, but a record nobody reads
  is not a notice. Detection lags by up to ~1 h 10 min (the inventory itself is hourly),
  and the fingerprint is stored only on rows where it changed, since writing 1.3 KB every
  10 minutes would add ~15 MB to the telemetry file a browser fetches.
- **The asset pins are checked daily since 2026-09-26:** the specs collector runs
  `assets/check-pins.py` (stdlib + GitHub REST, no `gh`) and the dashboard's 資産諸元 panel
  shows how many of the 18 pins still match upstream, plus what stars serves itself (12
  fonts, 3 sprites, 240 icons). **Reporting only — a moved pin is never followed
  automatically**, since taking a new upstream version is a judgement call. The workflow
  passes `github.token` because unauthenticated GitHub allows 60 requests an hour per
  runner address. Verified live 2026-09-26: 18/18 current, and the styles panel now lists
  exactly one external host (`cyberjapandata.gsi.go.jp`, the std style's own subject).
- **stars serves its own sprites since 2026-09-20:** `/sprite/positron` (2 SVG icons from
  openmaptiles/positron-gl-style), `/sprite/optimal-bvmap` and `/sprite/bvmap-starlight`
  (119 GSI icons each, the second greyscaled by `dwg7/bvmap`). GSI publishes only a built
  sheet, so those SVGs are **cut from the sheet at GSI's own coordinates and wrap the
  pixels as an embedded PNG** (`assets/build-sprite-from-sheet.py`); Martin bakes the
  sheet from them. Fidelity: alpha and every fully-opaque pixel identical, colour drifting
  under one 8-bit level (premultiplied) on soft edges — resvg's premultiplied-alpha round
  trip. **`sprites.paths` takes one directory per sprite and names the sprite after that
  directory**, so pointing it at a parent publishes `/sprite/<parent>` with icons named
  `<subdir>/<icon>`. Registering a sprite needs a Martin restart.
- **`bvmap-nightsky` deployed 2026-11-22 12:59 JST** (PR #18, `f8412337`, from
  `dwg7/bvmap#1` @ `6d74f864`; the user approved the merge and the immediate deployment
  directly in this session). A dark, light-on-dark companion of `bvmap-starlight` (123
  layers, same `bvmap` source and layer ids, stars' own glyphs, `sprite`
  `/sprite/bvmap-nightsky`), made as the base map for the dorayaki splat demos. Review
  found the style byte-identical to upstream and both sprite sheet files matching their
  pinned sha256 (`f5184d39…`, `a5a4fe23…`). Deployed in this order: back up
  `config.yaml` → scp the 119 sprite SVGs (built locally with
  `assets/build-sprite-from-sheet.py`, because production has no Pillow) to a hidden
  `.bvmap-nightsky.new` and `mv` them into `/home/stars/sprites/bvmap-nightsky` → replace
  `config.yaml` and add `styles/bvmap-nightsky.json` (sha256 checked on the host) →
  `systemctl --user restart martin` (back at `/health` 200 in ~6 s) → verify →
  delete the backup. The sprite directory had to exist **before** the restart, since
  `sprites.paths` lists it. After: `/catalog` still 48 sources, now 10 styles and 4
  sprites; `/style/bvmap-nightsky` (JSON-equal to the repo file; Martin re-serialises it,
  so it is not byte-identical), `/sprite/bvmap-nightsky{,@2x}.{json,png}` all `200`; the
  other styles unchanged. **Sprite fidelity measured** (119 icons, 478,025 pixels, live
  sheet vs upstream): alpha identical, every fully-opaque pixel identical, worst
  alpha-weighted colour error 0.98/255 on semi-transparent edge pixels — recorded in
  `assets/sprites.json`. The style's on-screen rendering is **not** judged here.
- **`styles/bvmap-starlight.json` added 2026-09-20** via PR #12 from `dwg7/bvmap`: the
  first style here whose glyphs, sprite and tiles all come from stars. Note for future
  reviews: a PR opened from the `hfu` account cannot be approved on GitHub (self-approval
  is blocked), so the review was posted as a comment instead.
- **`styles/bvmap-koicha-starlight.json` added 2026-10-12** via PR #14: `bvmap-starlight`
  with every zoom value shifted by −1 (layer `minzoom`/`maxzoom` and the `step`/`interpolate`
  stops on `["zoom"]`), because `dwg7/bvmap-koicha`'s tiles carry bvmap's z+1 content at
  zoom z. Reviewed by re-applying that shift to this repo's `bvmap-starlight.json` and
  diffing: all 123 layers matched exactly. Its source is `bvmap-koicha-tokyo`
  (`encoding: "mlt"`, `application/vnd.maplibre-tile`, z3–16, 24 vector layers, bounds
  139.73–139.80 / 35.65–35.71) — the **first MLT-encoded source served here**; a
  nationwide replacement is expected later. Glyphs, sprite and tiles are all stars'.
- **Line-placed annotations render upside-down in MapLibre GL JS, and the cause is still
  open (2026-10-24..27).** `styles/bvmap-starlight.json`'s `bvmap-注記角度付き線` layer —
  `symbol-placement: line-center`, `text-rotation-alignment: map`,
  `text-writing-mode: ["horizontal","vertical"]`, `text-keep-upright` unset (default
  true) — draws many steep CJK annotations rotated 180°. **The layer is GSI's upstream
  `std.json` verbatim** (also in `bvmap-dark.json`), so this is not a starlight change,
  and the style spec says `text-keep-upright` exists "to prevent it from being rendered
  upside-down", so the behaviour contradicts the documented contract. GSI's own demo does
  not show it because it sets `localIdeographFontFamily: false` (its index.html).
  What is **established** by measurement here:
  - The orientation decision lives in `requiresOrientationChange()`
    (`src/symbol/projection.ts`). Its horizontal→vertical test is
    `|dy| > |dx| × aspectRatio` in **clip space**, where `aspectRatio` is the viewport's
    `width/height` — the factor cancels clip-space normalisation, so the real threshold is
    **θ > 45°**, independent of window shape. Verified by instrumenting the published
    unminified `maplibre-gl-dev.mjs`.
  - For a reproducing case (53.6°), that function's inputs and outputs are **identical**
    between a render that comes out upright and one that comes out inverted. **The flip is
    not decided there.**
  - Local (TinySDF) and server (PBF) glyph metrics for the same CJK characters are nearly
    identical — `advance` 24 and `top` −7 in both; the one categorical difference is
    `isDoubleResolution: true`, used only for texture scale (`src/symbol/quads.ts`).
  What is **refuted** (do not re-test):
  - A MapLibre version regression — v2.4.0 reproduces it too.
  - A race between TinySDF glyph generation and symbol layout — adding the probe layer
    after `idle` still reproduced it.
  - The style's `sprite`, an unused vector `source`, `text-variable-anchor` +
    `text-radial-offset` + `text-justify` + `text-max-width`, and collision
    (`text-allow-overlap: false`) — each added to a minimal style on its own, all upright.
  - Line digitisation direction and curvature — reversing the vertex order, and
    straightening the real 4-point geometry, changed nothing.
  **Open:** in every *controlled* single-variable configuration built so far (minimal
  style, GeoJSON line, the layer's own layout) the label renders **upright** under both
  glyph paths; the inversion is reliable only with the real style on real tile features.
  Also note the orientation calls so far were judged from small screenshot crops, which is
  not a sound basis — the next step is an objective check (read back canvas pixels with
  `preserveDrawingBuffer` and compare against the 180°-rotated reference) before bisecting
  the real layer's remaining properties (`text-size`/`text-font` expressions,
  `symbol-sort-key`) and the real tile geometry.
  **Mitigation available today:** a consuming viewer can set
  `localIdeographFontFamily: false`, which also makes the maps actually use the fonts
  stars hosts — with the default `'sans-serif'`, CJK is drawn from the browser's local
  font and our glyph hosting is bypassed entirely.
  **Decision 2026-10-30 (user): this is not being communicated to downstream viewers.**
  The user's position is that system fonts are the intended future, so asking consumers to
  switch the local-font path off is the wrong direction; the line-label inversion is
  therefore left to be fixed upstream (or avoided in `bvmap-koicha`, which owns its
  tiles), not worked around in consumers. Consequence worth remembering: with the default
  `localIdeographFontFamily`, the fonts stars hosts are not what readers see.
- **Martin's composite source (comma-separated IDs in the path) works for MLT, and does
  not re-encode the tile.** Since 2026-10-24 `styles/bvmap-koicha-starlight.json` reads
  `https://stars.optgeo.org/bvmap-koicha-hokkaido,bvmap-koicha-tokyo` (PR #15) instead of
  the single Tokyo source, so regional `bvmap-koicha-<area>` cells can be added without
  touching the style again. Measured here before merging: tiles fetched through the
  composite are **byte-identical** to the same tiles from the single source (4 of 4
  cases), and the content type stays `application/vnd.maplibre-tile` — so for cells that
  do not overlap, nothing is merged or rewritten. The composite TileJSON spans both
  (`minzoom` 3 from Tokyo, `maxzoom` 16, bounds covering both), and its `vector_layers`
  holds **48 entries: all 24 layer IDs twice**, one set per source. That is cosmetic for
  rendering — MapLibre resolves `source-layer` by the name inside the tile — but worth
  knowing before reading a layer count off a composite TileJSON. Overlapping cells were
  deliberately not tested, by `dwg7/bvmap-koicha`'s design (spatial-ID cells are
  mutually exclusive); when a nationwide `bvmap-koicha.pmtiles` exists the style goes
  back to a single source. **MLT PMTiles must stay uncompressed** — Martin 1.14.0 cannot
  read MLT + gzip/brotli/zstd ("not yet supported"); reported by that session, not
  verified here.
- **A brand-new pmtiles file in a scanned `pmtiles.paths` directory is registered without
  a restart.** Observed 2026-10-12: `bvmap-koicha-tokyo.pmtiles` was copied into
  `/home/stars/data` at 20:57 and appeared in `/catalog` while Martin was still running
  from its 10-09 23:45 start. This refines the rule recorded below and in CLAUDE.md — the
  restart is needed when a **new source ID is introduced by editing config.yaml** (config
  is read only at startup), not when a new file lands in a directory Martin scans. A new
  *style* file still needs a restart (`styles.paths` is scanned once at startup).
- **`dorayaki-numazu` — an experimental, non-vector MLT source, hosted 2026-11-14
  (`dwg7/dorayaki`).** `/home/stars/data/dorayaki-numazu.pmtiles`, 603,132 B, sha256
  `7c3ce0b1…b017` (re-hashed here from `depot.optgeo.org`, matches what the uploading
  session reported), PMTiles v3, tile_type 6, tile compression none, internal compression
  gzip, z18–19, 2 tiles (`18/232154/103715` 122,294 B, `19/464309/207430` 479,894 B).
  The tiles are MLT frames carrying an unknown tag-0x7e frame and an experimental
  tag-0xD0 "Surfel Block" frame — **not vector layers, not a standard**; the metadata name
  says "Dorayaki experimental surfel tiles". Source data: Shizuoka Prefecture VIRTUAL
  SHIZUOKA MMS point cloud (CC BY), attribution carried in the TileJSON. Registered with
  no restart and no config change; `/catalog` went 46 → 47. Verified over public HTTPS:
  both tiles come back **byte-identical in size and sha256 to what the producer
  reported**, `application/vnd.maplibre-tile`, no `Content-Encoding`; missing tiles inside
  z18–19 → `204`, outside (z17, z20) → `404`; `Access-Control-Allow-Origin` echoes the
  request Origin (Martin's behaviour, any origin), preflight `200`. So Martin 1.14.0
  passes tile bytes it does not understand through unchanged, and reads an archive with a
  gzip-compressed directory and uncompressed tiles. **Provenance of the upload:** the
  `dorayaki` session ran the commands (read-only check, `scp` to a hidden
  `.dorayaki-numazu.pmtiles.new.<rand>`, size + sha256 on the host, `mv -n`) after the user
  completed the Cloudflare Access login for `ssh spacex.optgeo.org` in *that* session;
  the user had told this session directly that they would do the upload. This session did
  not see the commands, only the result. The file is expected to be **replaced** (same
  name/id) as the format evolves (v3 → v4, coarser pyramids); a different sha256 or tile
  size later is not by itself a fault. TileJSON copies a `?cb=` query from the request
  into its `tiles` template, so fetch the clean URL (no query) for a template you intend
  to reuse.
- **`dorayaki-kawazu` appeared in `/catalog` (48 sources) on 2026-11-17 JST**
  (`/home/stars/data/dorayaki-kawazu.pmtiles`, 84,036,082 B, zoom 15–17, nine merged
  `kawazu-cls6-*` point-cloud tiles around Kawazu, same Shizuoka CC BY attribution and a
  custom `dorayaki` metadata object as `dorayaki-numazu`). The user remembers adding it
  (via the `dorayaki` session); this session did **not** verify its tile contents — no
  checksums were received.
- **Nationwide `bvmap-koicha` (one file) is live, and `bvmap-koicha-starlight` reads it
  since 2026-11-28 04:28 JST.** `/home/stars/data/bvmap-koicha.pmtiles`, 21,758,339,372 B,
  sha256 `847e5564…8ad0` (re-hashed on the host here in 2 m 29 s, matches the producer),
  PMTiles v3, tile_type 6, tile compression none, internal gzip, z3–16, 2,906,869
  addressed tiles, 24 vector layers, bounds 122,17 – 154.77,46, small metadata (2,958 B,
  no tilestats); GSI source of 2026-11-26 (`hfu/bvmap-koicha` D37–D39). Placed by the
  `bvmap-koicha` session over the **LAN** (`stars.local`) after the user confirmed it
  directly here: rsync at 25–28 MB/s for the first 0.98 GB, then — `rsync --inplace`
  stalled after its checksum pass on resume — the remaining 20.78 GB appended as one
  `tail -c +N | ssh 'cat >>'` stream in 19 m 58 s (~17 MB/s); `chmod 644`, `mv` at
  2026-11-27 14:32:32 UTC. Registered by fs-watch without a restart (TileJSON 200 within
  ~20 s, first fetch 1.09 s); `/catalog` 50 → 51. Eight check tiles across Japan
  (Sapporo, Tokyo, Umeda, Tenjin, Naha, the Northern Alps' heaviest 328 KB tile,
  Okinotorishima, the z3 overview) matched the producer's sizes and sha256 when fetched
  publicly. PR #19 (one-line `sources.bvmap.url` → `https://stars.optgeo.org/bvmap-koicha`)
  was squash-merged by the user (`c37c6ad6`) before this session reviewed it; a
  post-merge review found nothing beyond that line. Deployed after the user's explicit
  go (backup → scp → sha256 `de2f8b7e…` → `?cb=` → backup deleted), no restart. The
  `hokkaido`/`tokyo` files stay for a 3-week transition (to ~2026-12-18); deleting them
  is to be confirmed with the user then.
- **`bvmap-koicha-nightsky` deployed, 2026-11-29 09:14 JST** (hfu/stars#20, merged by the user
  as `425c3561`; deployed after the user's explicit go in this session, at `dwg7/bvmap-koicha`'s
  request for the `hfu/bvmap-nightsky-globe` site). The koicha port of `bvmap-nightsky`: source
  `https://stars.optgeo.org/bvmap-koicha` (MLT, z3–16), sprite `bvmap-nightsky` (reused, no new
  sprite dir), stars' glyphs, 125 layers. Post-merge review here: every `source-layer` exists in
  the nationwide TileJSON, every icon in the `bvmap-nightsky` sprite; layer order, filters and
  zoom ranges are identical to `bvmap-koicha-starlight`; the differences from `bvmap-nightsky`
  are the −1 zoom shift plus the same 12 koicha adaptations the starlight port has (contours
  from #16 — including the contour colour, `rgba(110,118,110)` → `rgba(93,101,91)` — and
  road/rail widths from #17). Deploy: `scp` to `.new` → `mv` (new file, nothing to back up) →
  sha256 `87e7d1f8…` on both sides → `systemctl --user restart martin` (`/health` 200 after
  7 s, no new errors) → `/catalog` 52 sources / **11 styles** / 4 sprites and
  `/style/bvmap-koicha-nightsky?cb=` 200, `cf-cache-status: MISS`, JSON-equal to the repo.
- **More sources the user added themselves (confirmed by the user, 2026-11-27):**
  `ax-asahikawa` (3,414,637 B, 2026-11-23) and `dorayaki-sasebo` (713,970,031 B,
  2026-11-25); `dorayaki-kawazu` was also replaced on 2026-11-22 (83,887,706 B). `/catalog`
  is at 50 sources. Not reviewed or checksummed here.
  *Update 2026-11-29:* `dorayaki-nagasaki` (9,292,294,957 B, 00:27 JST, "nagasaki-01je",
  MLT z13–17, attribution 長崎県 オープンナガサキ CC BY 4.0) added by the user and picked up
  by fs-watch without a restart — `/catalog` 52 sources; z13/z15/z17 tiles at its centre
  return 200 publicly. `dorayaki-sasebo` was replaced again on 2026-11-28 15:44
  (359,202,276 B). Not checksummed here.
- **`bvmap-koicha-hokkaido.pmtiles` replaced with the seam-free build, 2026-11-21 ~20:43
  JST** (`dwg7/bvmap-koicha` D31–D33; the user approved it directly in this session
  before it started). Verified here afterwards over SSH and publicly: 3,153,480,332 B
  (was 3,305,776,770 B), sha256 `3749a333…9c35` (matches what the producer reported),
  PMTiles v3, tile_type 6, tile compression none, internal gzip, z4–16, addressed tiles
  768,230 (identical to the old file; entries 767,027 vs 767,011, contents 680,668 vs
  680,686). `/catalog` still lists it; the composite `bvmap-koicha-hokkaido,
  bvmap-koicha-tokyo` serves z3–16 / 48 layers; the Tokyo tile is unchanged. The source's
  TileJSON `name` is now `bvmap-koicha-hokkaido-roads-seams` (from the new file's
  metadata; styles reference the source id, so nothing broke). The producer's transfer
  over the Cloudflare SSH tunnel swung between 0.03 and 3.8 MB/s and hung once, so a 21 GB
  nationwide file is **not realistic over that route** — it needs a same-LAN copy or a
  physical hand-over. A `.bak.20261121_204314` of the old file was still on the host when
  checked, to be deleted by the producer after its own verification.
- **Martin restarts on 2026-11-13 15:56:26 and 2026-11-21 22:34:28 JST were
  `remote-watch.service`, not a person** (first thought to be unexplained; the user and
  this session both said they had not done them, and the first write-up here said
  "cause unknown" — that was wrong, the mechanism was already documented above). The
  user-level `remote-watch.timer` (every 15 min, enabled 2026-09-15) restarts Martin when
  an upstream remote archive's fingerprint changes on two consecutive runs: both times it
  was OSM Japan republishing `https://tile.openstreetmap.jp/static/planet.pmtiles`
  (`Last-Modified` Fri 13 Nov 05:39:30 GMT, then Sat 21 Nov 01:53:47 GMT; the restart
  follows the first sighting by ~16 min). Read it with
  `journalctl _SYSTEMD_USER_UNIT=remote-watch.service` and
  `/home/stars/.local/state/stars-remote-watch/state.json` (`last_restart` was
  1795268062 = 2026-11-21 22:34:22 JST, matching Martin's start). **Expect a restart —
  ~20 s of 502 at the edge, then normal — every time OSM Japan republishes** (about weekly
  so far). Two details worth knowing: the 11-21 restart logged `WARNING: martin health
  check failed after restart` only 7 s after the restart — Martin needs ~20 s to answer,
  so that check looks too eager; Martin was in fact healthy afterwards. *Fixed
  2026-11-28:* `monitoring/remote-watch.sh` now waits 12 s before the health check
  (it logged the same false WARNING again on 2026-11-27 at 5 s); deployed to
  `/home/stars/.local/bin/remote-watch.sh` (sha256 `020fdc9f…`, identical to the repo). And a restart
  coincident with someone's `.pmtiles` swap is not proof the swap needed or caused it
  (the Hokkaido swap on 11-21 20:43 did not).
- **stars serves its own glyphs since 2026-09-20:** Martin's `fonts.paths`
  (`/home/stars/fonts`, 12 files, 13 MB) serves `https://stars.optgeo.org/font/{fontstack}/{range}`
  — **no `.pbf` suffix**, unlike the two hosts it replaced (`gsi-cyberjapan.github.io`,
  `tile.openstreetmap.jp`). Glyphs are generated per request (30–55 ms for a CJK range,
  64 MB font cache); we host the font files, not anyone's rendered PBFs. Martin names a
  font from its own family + style, so three style font names changed with the move
  (`NotoSansJP-Regular` → `Noto Sans JP Regular`, `NotoSerifJP-SemiBold` →
  `Noto Serif JP SemiBold`, `Open Sans Semibold` → `Open Sans SemiBold`) — downstream
  consumers serving glyphs locally need the same names. Provenance, hashes and licences:
  `assets/fonts.json`; adding or updating a font goes through `assets/fetch-fonts.py`.
  **Registering fonts needed a Martin restart** (new source kind), unlike a style edit.
- **Benchmarking stopped 2026-09-17, deliberately:** measured capacity is ~112× the p99 of
  real demand and the host is never the limit, so further runs would not change any
  decision. `host-status.json` carries `net_tx_errors` instead, and the dashboard shows
  new NIC stalls per interval — monitoring in place of testing. Conditions for re-opening
  are listed in `docs/BENCHMARKS.md`.
- **The Pi's NIC stalls under sustained saturation, at any concurrency (2026-09-17):** a
  three-hour soak at concurrency 6 over the LAN produced 729 `NETDEV WATCHDOG: transmit
  queue timed out` events (`tx_errors` 103 → 832) while CPU (~7%), temperature (66–67 °C),
  memory and disk all stayed calm and no request failed. Individual tiles took 2.8–27 s
  while medians stayed at 13–43 ms. Flow-control PAUSE frames are **not** the cause
  (r = −0.03 across 5-minute buckets; the largest PAUSE burst coincided with zero stalls).
  Practical effect: when the 100 Mb/s link is full, a few requests per minute stall for
  seconds. Consumers see slow tiles, not errors. See `docs/BENCHMARKS.md` finding 8 and
  its 2026-09-17 correction.
- **Martin's per-tile-request CPU scales with the source's TileJSON size, not the tile
  (found 2026-09-15):** Martin 1.14.0 deep-copies a source, TileJSON included, at least
  twice per tile request (still true on upstream main at 1.16.1). vbm's 73.5 KB of
  metadata (mostly `tilestats`) costs ~4–5 ms of CPU per tile even on tile-cache hits,
  vs ~0.4–1 ms for sources with small metadata; stripping `tilestats` from a test copy
  cut it ~4×. Not a limit today (the 100 Mb/s link saturates first, at ~56% CPU), but it
  is the first CPU limit for vbm if the link gets faster. A large `tilestats` block in a
  newly contributed archive is a serving cost, not just file size. See
  `docs/BENCHMARKS.md` finding 3. Reproduced on upstream main and reported as
  [maplibre/martin#3323](https://github.com/maplibre/martin/issues/3323) (2026-09-16), with a
  measured 2-line `Arc<TileJSON>` fix; if it ships, re-measure vbm after upgrading.
- **Prometheus metrics endpoint, confirmed live in production (2026-09-06):** `/_/metrics`
  (not `/metrics` — that 404s) returns HTTP 200 with real counters
  (`curl https://stars.optgeo.org/_/metrics`), even though this is gated behind a
  non-default upstream Cargo feature (`metrics`) with no flag or note anywhere in this
  repo — the prebuilt 1.14.0 release binary apparently already has it built in. Exposes
  `martin_http_requests_total` / `martin_http_requests_duration_seconds` (labeled by
  **route pattern**, e.g. `/{source_ids}/{z}/{x}/{y}`, plus method/status — **not** by
  concrete source ID) and `martin_tile_cache_requests_total` /
  `martin_cache_requests_total` (pmtiles-directory cache hit/miss, broken down by zoom
  level). Counters reset on every Martin restart. No per-source-id breakdown is available
  from this endpoint as shipped; Martin's own changelog explicitly invites metric feature
  requests upstream. Being origin-side, these metrics (like any Martin-side logging) only
  see Cloudflare edge-cache **misses** — a tile response served straight from Cloudflare's
  edge cache (see cloudflared section below) never reaches Martin and is invisible here;
  real end-user demand for a popular/cached tileset can't be measured this way.

### cloudflared
- Managed by systemd (`cloudflared.service`, real, `enabled`, long-running) — the one
  piece of the target design that actually matches reality in shape.
- Config: `/etc/cloudflared/config.yml` (root-owned, needs `sudo`) — not
  `/opt/stars/config/cloudflared/config.yaml`. Credentials:
  `/home/stars/.cloudflared/<uuid>.json` — not
  `/opt/stars/secrets/cloudflared/<uuid>.json`.
- **The tunnel is shared across multiple projects, not dedicated to stars.** Ingress
  rules route `spacex.optgeo.org` → `ssh://localhost:22`, `stars.optgeo.org` →
  `http://localhost:3000` (Martin), and `depot.optgeo.org` → `http://localhost:8080` (a
  separate service — do not assume changes here are stars-only). Restarting
  `cloudflared.service` affects all three simultaneously.
- **`depot.optgeo.org` (`:8080`), confirmed via `/etc/caddy/Caddyfile`** (world-readable,
  no sudo needed): a plain Caddy `file_server browse` with `root * /home/stars/data` and
  permissive CORS (`Access-Control-Allow-Origin *`) — i.e. it's a raw directory
  listing/download of the **exact same** directory Martin scans for pmtiles. Dropping a
  file there makes it both raw-downloadable via `depot.optgeo.org/<path>` and (if it's a
  `.pmtiles` file) auto-discovered by Martin — the two aren't independent. Caddy itself
  correctly honors HTTP Range requests even for very large files (tested up to 424 GB via
  direct-to-origin access), **but Cloudflare's proxy silently drops Range support for
  large files served through the public domain** — confirmed empirically: a 190 GB file
  got a correct `206 Partial Content` through the public URL, a 424 GB file got `200`
  (full content) instead. The exact size threshold is somewhere between those two and
  hasn't been pinned down further. This matters for anyone planning to have a browser
  make direct range-based reads (e.g. a COG reader) against a large file hosted here —
  Martin-mediated pmtiles serving is unaffected, since Martin does the range reading
  server-side and returns ordinary tile responses to the client either way.
- **depot answers CORS preflights since 2026-10-22, and its Caddyfile is now mirrored at
  [config/Caddyfile](../config/Caddyfile).** Before that, a browser on another origin
  could not read a `.pmtiles` from depot through a pmtiles library: a `Range` header makes
  the request non-simple, and the preflight `OPTIONS` hit Caddy's `file_server`, which
  answers `405` with `allow: GET, HEAD` and no `Access-Control-Allow-Headers` — so the
  preflight failed even though the ranged `GET` itself was a correct `206`. Reported by
  `dwg7/waterloo` and reproduced here. The fix adds `Access-Control-Allow-Headers: Range,
  If-Match, If-None-Match`, `Access-Control-Expose-Headers: Content-Range, Content-Length,
  Accept-Ranges, ETag` (needed because `Content-Range` is not CORS-safelisted, so JS
  cannot read it otherwise), `Access-Control-Max-Age`, and a `route` block answering
  `OPTIONS` with `204` ahead of `file_server`. Verified live: preflight `204` with those
  headers, ranged `GET` `206` with `content-range`, directory browse still `200`.
  Notes for next time:
  - **`Access-Control-Allow-Origin` stays `*`, deliberately** — depot's GETs are
    edge-cached, so reflecting the request's origin risks serving one origin's
    `Access-Control-Allow-Origin` to another from cache. Preflights are not cached
    (`cf-cache-status: DYNAMIC`), so the change took effect immediately.
  - `/etc/caddy/Caddyfile` is root-owned and `stars` has **no passwordless sudo**
    (`sudo: a password is required`), so this session cannot apply it. What worked: stage
    the new file as `stars` (`/home/stars/Caddyfile.new`), validate it without root
    (`caddy validate --config ...` — Caddy 2.11.4), then have the user run the
    `sudo install` + `systemctl reload caddy` in their own terminal.
  - **`reload`, not `restart`** — and it touches depot only, not Martin or the shared
    `cloudflared`.
  - The Cloudflare large-file Range caveat above still applies; this changes nothing
    about it. `waterloo-oam.pmtiles` (7.4 GB) ranges correctly — **but not always.** On
    2026-10-24, three identical ranged GETs through the public domain came back `200`
    with the full 7.4 GB body instead of `206`, inside one ~3-minute window; before and
    after it, 17 of 17 attempts were `206`, and the origin (`localhost:8080`, bypassing
    Cloudflare) was `206` 6 times out of 6. So it is Cloudflare, not Caddy, and it is not
    the Origin header (the same value produced both). The window coincided with a full
    7.4 GB fetch of ours that was aborted part-way, so Cloudflare serving concurrent
    range requests as full-content streams during an origin fetch is a plausible
    mechanism — **not confirmed**; `cf-cache-status` was `BYPASS` throughout. Practical
    consequence for any browser client: **treat a `200` answer to a ranged request as a
    failure and abort**, or the visitor starts pulling 7.4 GB.
- *(Later upgrades: 2026.12.0 as of 2026-12-14, 2026.12.1 as of 2026-12-17.)* Installed version **2026.8.2** (upgraded from 2026.6.0 via Cloudflare's official apt
  repository — `/etc/apt/sources.list.d/cloudflared.list`,
  `sudo apt-get install --only-upgrade cloudflared`), confirmed live via `cloudflared
  --version` and a successful `systemctl restart cloudflared.service` (tunnel
  reconnected, all 4 connections re-registered).
- Cloudflare edge-caches `/catalog`, style/tile responses, and other GETs for up to 4
  hours (`cache-control: max-age=14400`). After restarting Martin or changing sources,
  verify with a cache-busting query string (`curl
  https://stars.optgeo.org/catalog?cb=$(date +%s)`) — an unbusted request can return
  stale pre-change content for up to 4 hours (`cf-cache-status: HIT`).

### Cloudflare response header rule: `Timing-Allow-Origin` for dorayaki (added 2026-12-04)
- The user created a **Response Header Transform Rule** in the optgeo.org Cloudflare
  dashboard, named `dorayaki timing-allow-origin`: when hostname equals
  `stars.optgeo.org` and URI path starts with `/dorayaki-`, set static
  `Timing-Allow-Origin: *`. Deployed 2026-12-04 between 05:55 JST (header absent) and
  06:00 JST (present). It was the only active rule of that type. This lives only in
  Cloudflare: nothing in this repo or on the host configures it.
- Requested by the dorayaki side so that browser Resource Timing can split time to first
  byte from download time. On a cache MISS both still include the origin and tunnel, so
  compare HIT and MISS separately; page JavaScript cannot read `cf-cache-status` (no
  `Access-Control-Expose-Headers` for it).
- **Verified 06:00 JST**: present on dorayaki tiles (MISS and HIT), TileJSON (MISS and
  HIT), 204 (MISS and HIT) and 304 responses, and on the `dorayaki-sasebo`, `-kawazu` and
  `-numazu` TileJSON. Absent on `/catalog`, `/health`, `bvmap-koicha` (tile and
  TileJSON), `/style/bvmap-nightsky` and `depot.optgeo.org`. So the rule also applies to
  responses served from Cloudflare's cache, which the docs pages read beforehand did not
  state. Browsers holding older copies get it after `max-age=14400` expires.
- Any future source whose id starts with `dorayaki-` is covered automatically.
- **Revert**: disable or delete the rule in the dashboard. Martin and cloudflared were not
  touched.

### Style.json gatekeeper workflow

- This repo's [styles/](../styles/) directory is the canonical, versioned source for
  production's `/home/stars/styles/*.json`. Contributors PR against `styles/*.json`
  here; this session reviews, merges, and deploys. See
  [CONTRIBUTING.md](../CONTRIBUTING.md)'s Precedent list for the full history of PRs
  under this workflow (`dwg7/kaga0`'s VBM/VLCM zoom-tier redesign, `dwg7/height-coverage`'s
  Positron basemap, `dwg7/zukaku`'s GSI std raster style, `dwg7/vientiane-planning-map`'s
  zoning overlay, and others) — `dwg7/kaga0` in particular treats `hfu/stars` as the
  design master for VBM/VLCM, keeping only a mechanical path-substitution diff locally.
- The public style-serving endpoint is `stars.optgeo.org/style/<id>` (e.g.
  `/style/vbm`) — **not** `/styles/<id>.json`, which 301-redirects.
- Martin serves style files straight off disk per request. **Replacing an *existing*
  style file's content needs no restart** — takes effect immediately on the next
  request. **Adding a brand-new style file does need a restart**
  (`systemctl --user restart martin`) before it's reachable — Martin only discovers the
  *set* of available style IDs by scanning `styles.paths` at startup (confirmed via
  `styles/positron.json` 404ing until restarted). Same same-file/new-file split as
  pmtiles sources above.
- Deploy sequence: back up the target file → copy the merged file over → verify
  checksums match → confirm live via a cache-busted `curl` against the `style/<id>`
  endpoint → delete the backup once confirmed.

### config.yaml gatekeeper workflow

- [config/martin.yaml](../config/martin.yaml) is the canonical, tracked mirror of
  `/home/stars/.config/martin/config.yaml`.
- Treated as **higher-risk than styles/**, with a stricter review bar:
  - A config.yaml PR that adds a `pmtiles_foo: /home/stars/data/foo.pmtiles`-style entry
    is only valid if `foo.pmtiles` already exists at that exact path on production — the
    file itself can't ride along in a GitHub PR (too large). **Verify the referenced
    file exists via SSH before merging.**
  - A bad config.yaml (syntax error, wrong path) can stop Martin from serving *every*
    source, not just degrade one layer's look the way a bad style.json would — validate
    YAML before merging, and don't apply the same "diff matches description → merge" bar
    used for styles/.
- Deploying a config.yaml change **requires a Martin restart** only when registering a
  *new* source ID (swapping existing content at an already-registered path doesn't — see
  the Martin section above). Sequence: back up
  `/home/stars/.config/martin/config.yaml` → copy the merged file over → verify
  checksums → get explicit user confirmation before restarting (this briefly takes down
  all tile serving) → restart → verify via cache-busted `curl .../catalog` → delete the
  backup.

### Monitoring dashboard (added 2026-09-06/07)
- `monitoring/collect.py` (GitHub Actions, cron every 10 min, see
  `.github/workflows/monitoring.yml`) scrapes Martin's `/_/metrics` endpoint (see above)
  and `https://depot.optgeo.org/host-status.json`, and appends one row to
  `telemetry/uptime.jsonl` on the `gh-pages` branch (capped at 12,000 lines, ~83 days at
  this cadence). The dashboard (`monitoring/dashboard/index.html`, a real Open MCT
  object/view loaded from the unpkg CDN, custom SVG panels rather than the stock Plot
  view per `dwg7/m3xx-fleet-ops`'s implementation notes) is synced to the same branch and
  served at `https://hfu.github.io/stars/`.
- **Specs snapshot (added 2026-09-11)**: `monitoring/collect-specs.py` runs daily at
  **19:00 UTC / 04:00 JST** (`.github/workflows/specs.yml`) and writes
  `specs/specs.json` + an append-only `specs/changes.jsonl` to `gh-pages`, surfaced as a
  「諸元」folder in the dashboard. Separate cadence from telemetry on purpose: 41 TileJSON
  + 7 style fetches every 10 minutes would be ~7k pointless origin requests/day. It
  captures three things nothing else does:
  - **Per-dataset provenance from TileJSON** — builder and version (`tippecanoe`,
    `tile-join`, `planetiler:version`/`buildtime`/`githash`) and, for
    `openstreetmap_jp_planet`, `planetiler:osm:osmosisreplicationtime` (i.e. how stale
    the OSM extract is).
  - **Repo-vs-production style drift** — hashes `styles/*.json` here against what
    `/style/<id>` actually serves, making the CLAUDE.md gatekeeper invariant
    (repo is canonical, production is the deploy target) continuously checked rather
    than checked by hand. Verified working; all 7 matched at first run.
  - **Catalog-vs-disk reconciliation** — cross-checks Martin's catalog against
    `host-inventory.json` (below), in both directions (configured but no file on disk /
    file on disk that nothing serves).
    - **Known blind spot, found immediately in practice:** this check cannot see an
      *auto-discovered* source vanishing, because when its file goes away the source
      disappears from the catalog at the same moment — so both sides agree and the
      reconciliation reports "clean". `mapterhorn-japan-bridge.pmtiles` going missing on
      2026-09-11 was in fact caught by the **snapshot diff** (`dataset_removed` in
      `changes.jsonl`), not by reconciliation. Only explicitly-registered sources are
      protected by reconciliation itself.
    - That particular disappearance turned out to be a **publish in progress**, not a
      deletion: `dwg7/mapterhorn-japan-bridge` was mid-transfer of a new 258 GB archive,
      staged as a dotfile (`.mapterhorn-japan-bridge.pmtiles.new.<rand>`) — invisible
      both to Martin's `*.pmtiles` scan and to `host-inventory.sh`'s own glob. Verified
      independently via SSH rather than taken on the peer's word. Their publish script
      deleted the old archive *before* transferring the new one (a leftover from when
      stars had no headroom); with 1.5 TB now free they've switched to
      transfer-then-swap (their D159/D160), so this gap shouldn't recur. **When a large
      source vanishes, check for a staged dotfile before concluding it was deleted.**
  - Caution when reading it: a dataset with no stars-hosted style is **not** unused —
    only 5 of 41 are dressed in a stars-hosted style, and the rest are consumed by
    external projects shipping their own. The view is worded to avoid that misreading;
    keep it that way.
- **`host-inventory.service`/`host-inventory.timer` (added 2026-09-11)**: hourly
  user-level timer running `/home/stars/.local/bin/host-inventory.sh`, writing the
  `*.pmtiles` file inventory (name/size/mtime, ~3 KB) to
  `/home/stars/data/host-inventory.json` for the daily specs collector to read via
  `depot.optgeo.org`. Deliberately separate from `host-status.sh` (every 2 min): this
  payload is larger and changes rarely, and it must **not** be folded into
  `uptime.jsonl`'s per-row telemetry (12,000 rows × ~3 KB would be tens of MB in git).
- **Two dashboard gotchas found while verifying the specs views on the live site**
  (2026-09-11), both of which had been silently wrong before anyone looked closely:
  - **Open MCT rewrites a view container's `className`** (to add
    `is-object-type-<type>`), which silently drops any class the view adds to that
    element in `show()`. The dashboard's own CSS had therefore never actually applied in
    production — what looked "styled" was Open MCT's theme plus browser defaults. Scope
    custom styles with a wrapper `<div>` the view owns, not by classing the container.
  - **`fetch(..., {cache: "no-store"})` only bypasses the *browser* cache, not the CDN.**
    GitHub Pages served a `404` that its CDN had captured during the window between a
    `gh-pages` push and the Pages deploy finishing, so the specs view kept reporting
    "specs fetch failed: 404" well after the file was live. Cache-bust data fetches with
    a query string, exactly as required against `stars.optgeo.org` (see cloudflared
    section). Note Pages also sends `cache-control: max-age=600` on `index.html` itself,
    so a browser can keep running the previous dashboard build for up to 10 minutes
    after a deploy — expected, not a bug, but it makes "did my fix deploy?" checks
    misleading unless the URL is varied.
- **Cloudflare 403s requests with Python's default `urllib` User-Agent** (curl is fine).
  Any collector must send an explicit `User-Agent` — hit this while surveying TileJSON
  endpoints, where all 41 returned `403 Forbidden` until a UA header was added.
- **`host-status.service`/`host-status.timer`, confirmed live in production**: unlike
  every other file in [systemd/](../systemd/) (which is target-design only, see Section
  B), these two **are** actually deployed — user-level units
  (`/home/stars/.config/systemd/user/host-status.{service,timer}`), running
  `/home/stars/.local/bin/host-status.sh` every 2 minutes. The script snapshots
  uptime/load average/temperature (`vcgencmd measure_temp` — confirmed available; this
  host is a real Raspberry Pi 4 Model B, not just aarch64 in the abstract) and
  `/home/stars/data` disk headroom into `/home/stars/data/host-status.json` (atomic
  write-then-`mv`), which `depot.optgeo.org`'s static file serving then exposes
  automatically — no new Martin/Cloudflare config needed, and no SSH credentials in
  GitHub Actions (a deliberate choice after `dwg7/m3xx-fleet-ops` reported their own
  fleet-status collector runs from a personal machine's `launchd`, SSHing into their
  bastion, specifically because GitHub-hosted Actions runners can't reach either fleet's
  internal network — not viable for stars' design goal of no SSH secrets in CI).
- Gotcha hit while building the collector: Prometheus label values can themselves contain
  literal `{`/`}` (Martin's own `endpoint` label is literally
  `/{source_ids}/{z}/{x}/{y}`) — a naive `\{([^}]*)\}` regex stops at the first `}` inside
  the value itself and silently truncates, not errors. Match greedily through the *last*
  `}` on the line instead.
- Gotcha hit deploying the GitHub Actions workflow: `rsync --delete` deleted the
  `gh-pages` git worktree's `.git` link file on the first two runs (it isn't part of the
  dashboard source being synced in, so `--delete` treated it as cruft to remove) — this
  silently collapsed the worktree back into a plain subdirectory of the main checkout,
  so both commits landed on `main`'s own tree instead of an isolated `gh-pages` branch.
  Fixed by adding `--exclude '.git'` alongside the existing `--exclude 'telemetry'`.

### Load observation around the public dorayaki-nagasaki release (2026-11-29 to 12-02 JST)
- **Method**: a read-only sampler on the host (`/home/stars/loadwatch/`, one CSV row per
  minute, transient user units, not installed software) ran from 11-29 17:18 to 12-02
  05:17 JST, starting after the user announced the demo on social media. The CSVs are
  still on the host, kept as a baseline for dorayaki's client-side change. No server
  configuration was changed. Nothing is being sampled now.
- **Totals over ~60 h**: 37,528 tiles returned 200 and 3,812 returned 204. Host TX 25.4 GB
  (RX 72.9 GB, mostly data-file uploads). Tile latency: 74.5% within 0.25 s, 94.0% within
  1 s, 98.3% within 2.5 s, mean 0.29 s. No Martin restart and no throttling. Max SoC
  temperature 73.0 C; minimum available memory 2.43 GB; max established TCP connections
  (all ports, one snapshot per minute) 403 at 11-30 08:45.
- **Slow responses follow simultaneous requests for large tiles**, not host CPU, disk or
  link saturation. Over the first ~37 h, minutes with fewer than 50 connections had 0.2%
  of responses over 1 s; minutes with 200 or more had 31.6% (mean 1.29 s). A 15-minute
  run at 4-5 MB/s with only 17-68 connections (12-01 10:07-10:24) had none over 1 s.
  Sampled dorayaki-nagasaki tiles were 0.6-1.5 MB. Where the requests queue (Martin,
  cloudflared or the tunnel streams) was not measured.
  *Correction 2026-12-06:* the main origin-side cause was not tile size. Every
  `dorayaki-nagasaki` request cost 0.1-0.4 s of CPU because Martin 1.14.0 deep-clones the
  source's multi-MB metadata per request; large tiles add transfer time on top. See
  `benchmarks/20261206T0159Z-dorayaki-latency/summary.md`. The same mechanism most likely
  explains the `/health` timeout and the memory growth below (the latter is inference).
- **12-01 21:31 JST: `/health` on localhost did not answer within 5 s** on one sample, the
  only failure in the run. Connections went from 0 to 343 within a minute; Martin used
  ~58% of one core; 77% of that minute's responses took over 1 s. Normal at 21:32. This
  looks like requests queuing inside Martin, not CPU exhaustion (not verified).
- **11-30 20:32 JST** was a different shape: Martin at 139% of one core, mean 5.6 s, with
  many z16-17 cache misses, shortly after a file replacement. Martin's resident memory
  grew by about 2.3 GB in that minute to ~5.1 GB (of 7.8 GB RAM) and had not been
  released by 12-04. The cause was not established.
- **`dorayaki-nagasaki.pmtiles` replacements** (by the user's side, in place; file mtime,
  size, then Martin's reload from its journal): 11-29 14:56, 18.1 GB, 16:40:47-57; 11-30
  19:03, 27.7 GB, 19:06:52-19:07:01; 12-01 22:17, 39.9 GB, 22:22:53-23:02; 12-02 06:04,
  41.5 GB, 06:09:27-36. Each reload invalidates that source's tile cache and logs the
  source as removed for about 9-10 s before adding it back; what requests received in that
  gap was not checked. Localhost time per tile went from ~0.08 s to ~0.14-0.19 s across
  the 11-30 19:03 replacement. The 12-01 upload ran at ~28 MB/s inbound for ~25 minutes
  with the SoC rising from 56 C to 69 C; the 73.0 C peak came just after it (22:22, ~27% total CPU with no network traffic, process not identified).
- **Host throughput**: about 12 MB/s (~95 Mbit/s) outbound through the tunnel was observed
  (11-30 10:26-10:30, depot downloads), with cloudflared at 115-131% of one core. This is a
  floor for the link, not its measured limit.
- **depot.optgeo.org is being crawled by someone else** (the user says it is not them):
  the same 8 `.pmtiles` files requested in turn and cancelled, seen in cloudflared's journal
  at 11-30 10:23-10:30 (~3.0 GB host TX), 12-01 01:17-01:19 (~0.16 GB) and 12-02
  01:45-01:51 (~1.0 GB). None overlapped tile serving. **User's decision (relayed by the
  dorayaki orchestration session as the user's words, then confirmed by the user in this
  session): leave it as is while there is no significant loss** -- no blocking, no
  configuration change. Report it again if it grows or starts to affect tile serving.
- **2026-12-06 15:33-15:49 JST: a much longer depot crawl.** Same 8 archives plus the
  incoming `.dorayaki-nagasaki.pmtiles.new.slim` (hidden names are listed and downloadable
  from depot too), then `bvmap-koicha*` at 15:47. About 7.7 GB at ~11.8 MB/s for ~13
  minutes; cloudflared at 115-140% of one core, whole-host CPU up to 65%, **SoC
  temperature up to 78.8 C** (throttling begins near 80 C; none occurred, clock stayed at
  1.8 GHz). Martin served almost no tiles then. The user had decided to leave the crawler
  alone while it caused no real loss; this was reported to them as the first time it came
  close to mattering. Options raised (not taken): leave it, rate-limit depot in Cloudflare
  (could affect legitimate users), better cooling.
- **Not measurable server-side**: tile latency by tile size, client-aborted requests and
  bytes left unsent. Martin keeps no per-request log, and cloudflared logs only some
  cancellations.

### EqualTiles bundles from bvmapet (added 2026-12-11)

The user decided that bvmapet's delivery is served from this host. Two PMTiles bundles
and their manifests are in `/home/stars/data`:

| Source ID / file stem | Bytes | SHA-256 | Tiles (order 11–14) |
|---|---|---|---|
| `equaltiles-sapporo-face1` | 13,942,498 | `87f3b6de28c8329dd5c345924df9bdbeae6a01e6bd9989ce70f5e98d57e2948f` | 974 |
| `equaltiles-syowa-face8` | 1,626,978 | `78dd17cb197c2262a75da60c3c32f5c4916abf3bd384497988330b4ab96e2728` | 108 |

- Public URLs: `https://depot.optgeo.org/<stem>.pmtiles` (what the bvmapet site reads)
  and `https://depot.optgeo.org/<stem>.manifest.json`.
- **Tile addresses are HEALPix face coordinates (order/x/y, y up), not Web Mercator.**
  Martin lists and serves them like any other source (`https://stars.optgeo.org/<stem>`),
  and the TileJSON `bounds` are ordinary lon/lat, so a Web Mercator viewer will not draw
  them correctly. The user accepted that they appear in the catalog.
- Attribution is the one in each manifest, embedded in the PMTiles metadata and shown in
  TileJSON.
- Added without a config change or restart: staged outside `/home/stars/data`, SHA-256
  checked on the host, moved in with `mv -n`; Martin registered both by itself
  (`/catalog` 54 → 56, same PID, `NRestarts=0`).
- Verified after the move: TileJSON, one real tile per bundle through Martin (identical
  to the tile in the bundle), depot Range 206 with CORS for `https://hfu.github.io`,
  OPTIONS 204, full download SHA-256, manifests byte-identical. Not checked: rendering in
  the bvmapet client.
- depot sends `cache-control: max-age=14400`. Replacing a bundle under the same name
  could mix old and new byte ranges in a client for up to 4 hours; a new file name per
  version avoids that. Overwriting needs the user's confirmation either way.
  *Correction 2026-12-14:* new names per version are **not** the policy. The same name is
  overwritten; see "Disk operation policy" in [CONTRIBUTING.md](../CONTRIBUTING.md).
- **Added later on 2026-12-11: `equaltiles-hokkaido-face1`** (86,873,668 B, SHA-256
  `b1722d0a4d343e77fc42b37ffccbe406aaa8913aa4f1d2108d1b6608a4cc4b8c`, 48,655 tiles,
  order 11–14; an initial Hokkaido version covering parts of Sapporo, Soya and Etorofu).
  Its manifest lists the coverage `boxes`; empty cells are not written. The first box is
  the same area as `equaltiles-sapporo-face1`, which was left in place. Same procedure
  and checks as above (three tiles compared through Martin); `/catalog` 56 → 57, no
  restart.

**Deleted 2026-12-17 05:39 JST (the user's decision):** `equaltiles-hokkaido-face1`
(the MVT bundle) and `equaltiles-sapporo-face1`, `.pmtiles` and `.manifest.json` each.
The published bvmapet site (commit `081d77c`) refers only to
`equaltiles-hokkaido-face1.mltv1` and `equaltiles-syowa-face8`, which stay. Martin removed
both sources by itself (catalog 58 → 56), no restart. The statements in the sections below
that these two bundles stay or are served are history.

### depot ignores `Range` on large files (found 2026-12-12)

Measured with `HEAD` plus a `Range: bytes=0-…` header on `depot.optgeo.org`, one file per
row (sizes from `host-inventory.json`):

| Size | Answer | `cf-cache-status` |
|---|---|---|
| 64, 84, 217, 359 MB | 206 | MISS |
| 783 MB, 3.15 GB, 7.4 GB, 13.7 GB, 21.8 GB, 66.6 GB, 190 GB, 275 GB | **200 with the full `content-length`** | BYPASS |

- A real `GET` with `Range: bytes=0-16383` on `bvmap-koicha-hokkaido.pmtiles` (3.15 GB)
  streamed the whole body: 1.4 GB had arrived when the request was stopped (no load or
  `net_tx_errors` change was seen). So a client that reads a PMTiles archive from depot with
  range requests downloads the entire file on every read once the file is over the limit.
- The boundary lies somewhere between 359 and 783 MB. Cloudflare's usual 512 MB cache-size
  limit would explain it, but that is a hypothesis, not checked here; whether a Cloudflare
  setting or plan change lifts it is also unchecked.
- **Update 2026-12-12 — measured more finely** (with the user's approval, four valid PMTiles
  files padded with zeros to the sizes below were put in `/home/stars/data`, probed with
  `HEAD` + `Range: bytes=0-16383`, and deleted again within minutes; Martin registered and
  removed them by itself, no restart):

  | Size (bytes) | Answer | `cf-cache-status` |
  |---|---|---|
  | 359,196,109 / 420,000,000 / 480,000,000 / 520,000,000 | 206 | MISS |
  | 600,000,000 | **200 with the full `content-length`** | BYPASS |

  A real `GET` with `Range: bytes=519999900-519999999` on the 520 MB file returned 206 with
  100 bytes. So the boundary is between 520,000,000 and 600,000,000 bytes, which fits
  Cloudflare's 512 MiB (536,870,912 B) cache-size limit; the exact byte was not pinned down
  (it would take two more files, at 536,870,912 and 536,870,913 B). Working rule: keep a
  directly-read archive **below 512 MiB with some margin** (say 500 MB), not the 360 MB
  written above, which is only the size verified first.
- Practical rules: a PMTiles archive meant to be read directly from depot by browsers must
  stay below about 360 MB (the largest size verified to work), or be split, or be reached
  through Martin (`https://stars.optgeo.org/<source>/{z}/{x}/{y}`, which is not affected —
  tile responses are small). To probe a large file, use `HEAD`, never a ranged `GET`.
- Consequence for the bvmapet EqualTiles `hokkaido` bundle: the full Hokkaido extent is
  estimated at roughly 0.4 GB through order 12, 1 GB through order 13 and 1.6 GB through
  order 14 (±50%), so only the shallow orders can be one directly-read file.

**Correction 2026-12-14 — the statement above is wrong about which requests fail.** Ranges
are not ignored on every read. Measured on files of 783 MB to 13.7 GB:

- The **first** request to a large file got **200 with the full length**, whatever the byte
  position (4 of 4 files). Later requests got **206** with a correct `Content-Range`,
  including at 2 GiB and at the end of a 3.15 GB file (`cf-cache-status: BYPASS`). The
  earlier tests sent only one request per file, all from offset 0.
- How long Cloudflare remembers that a file is uncacheable is not measured, nor whether it
  is per data centre. It had lapsed after two days.
- An aborted first request keeps pulling the whole file from the Pi: after the probes one
  connection from Caddy to cloudflared carried 3.16 GB at about 11 MB/s, ending 06:43 JST,
  which matches `bvmap-koicha-hokkaido.pmtiles` (3,153,480,332 B) although the client had
  stopped at once.
- The origin is not the cause: Caddy 2.11.9 on the Pi answers 206 with correct bytes for the
  3.13 GB bundle at offset 0, at 2 GiB and at the end, without `Content-Encoding`.
- Cloudflare's documentation says a bypassed request forwards the client's `Range` to the
  origin, so a "Bypass cache" rule for the large files should fix the first request
  (**not yet tried**). It does not describe the first-request behaviour seen here.

### Martin 2.0.0 rejects gzip-compressed MLT PMTiles (found 2026-12-13)

**Do not put a PMTiles archive with MLT tiles and gzip tile compression directly in
`/home/stars/data`.** Martin 2.0.0 answers `Format Mlt and compression Gzip are not yet
supported`, and:

- **Running Martin:** the hot reload fails as a whole ("reload apply failed; retaining
  baseline for retry", WARN in the journal). The other sources keep being served, but other
  changes in the directory are presumably held back until the file is gone (not tested).
- **Starting Martin:** startup **aborts**, so no tile source is served at all. A reboot or
  restart while such a file is present takes the whole tile server down.

MLT archives with uncompressed tiles (PMTiles `tile_compression` = 1) are served normally;
`bvmap-koicha*` are of that kind. Check byte 98 of the header (2 = gzip) and byte 99
(6 = MLT) before placing an MLT file.

Subfolders of `/home/stars/data` are **not** scanned by Martin, neither at startup nor
while running (tested with a short-lived second instance on another port), while Caddy on
`depot` serves them as static files.

Seen with `equaltiles-hokkaido-face1.mltv1.pmtiles` (359,584,816 B): it was in the data
directory from 08:22:14 to about 08:22:54 JST on 2026-12-13, then moved out again. No
restart happened and the existing sources stayed up.

### EqualTiles `hokkaido` MLT v1 bundle (added 2026-12-13)

| File in `/home/stars/data` | Bytes | SHA-256 |
|---|---|---|
| `equaltiles-hokkaido-face1.mltv1.pmtiles` | 439,083,550 | `e507420e65fb64040668744e2778f7fc8cfd29d8abefd8bb0857e0115f316aee` |
| `equaltiles-hokkaido-face1.mltv1.manifest.json` | 2,967 | `888dfe6620cef75228ef42d768b5ea4aec2e67832a11c77ae57e2b7a591b68ab` |

- Baked by Codex in bvmapet: MLT v1, HEALPix face 1, orders 2–11, 17,748 tiles, the whole
  Hokkaido extent, **uncompressed tiles** (see the gzip note above).
- URLs: `https://depot.optgeo.org/equaltiles-hokkaido-face1.mltv1.pmtiles` (and
  `.manifest.json`); Martin source `equaltiles-hokkaido-face1.mltv1` (catalog 57 → 58, no
  restart).
- Updates to this bundle keep the same file name (the user's handoff instruction,
  2026-12-13).
- The MVT `equaltiles-hokkaido-face1.pmtiles` stays; it holds orders 12–14 for the partial
  areas, which the MLT bundle does not have.
- Checked after placement: public `HEAD`/`GET` ranges 206 with total 439083550, bytes equal
  to the local file (start, middle, end); full download SHA-256 matches; OPTIONS 204; a real
  `fetch` from an `https://hfu.github.io` page reads `Content-Range` and `ETag`; Martin tile
  `11/1215/859` equals the bundle's tile.
- To test a doubtful archive before placing it: run a second Martin for a few seconds under
  `timeout`, on `127.0.0.1:3999`, against a temporary folder holding a hard link to the file.

### Complete Hokkaido bundle in place (2026-12-14 06:47 JST)

`equaltiles-hokkaido-face1.mltv1.pmtiles` was overwritten (same name, same Martin source and
URL) with the complete bundle: **3,130,937,083 B**, SHA-256
`b8ed764e9c668972186af55dbdcf96e2e20c391ab69cdc0c0b780b44155f1228`, 954,952 tiles, orders
2–14, MLT v1, uncompressed. Manifest SHA-256
`a57a3ed04e857696b53577acc7d931d37d46e37b19c2002ccc640d8c6118a8d7`.

- Read it **through Martin only**:
  `https://stars.optgeo.org/equaltiles-hokkaido-face1.mltv1/{z}/{x}/{y}`. The file is also
  visible on `depot`, where it is far above the range limit.
- The bvmapet site (commit `e0657ca`) had stopped reading `depot` before the switch. The
  17,748 tiles of orders 2–11 are identical to the old bundle's.
- Martin reloaded it in place (tile cache invalidated, no restart). Checked: TileJSON 2–14,
  test tiles equal to the bundle's on localhost, LAN and public HTTPS, empty cell 204, CORS
  for `https://hfu.github.io`.

- **TileJSON stayed stale in one cache variant.** At 06:57 JST the public TileJSON still
  answered `maxzoom` 11 (`cf-cache-status: HIT`) to requests **without** an `Origin` header,
  and 14 to requests with `Origin: https://hfu.github.io`. Cloudflare keeps separate copies
  by `Origin`, so after replacing a source, check both; a copy cached before the change can
  live up to 4 hours. The check right after the switch sent `Origin` and missed this.

### OS update and reboot (2026-12-14)

`apt full-upgrade` (56 upgraded, 8 new) and a reboot about 07:15 JST: kernel 6.18.60 →
6.18.65, libc6/openssl updated, `cloudflared` 2026.11.2 → 2026.12.0; Caddy 2.11.9 was already
the latest. All services came back. A bootloader (EEPROM) update, 30 Oct → 17 Nov 2026, is
offered but **not applied**. `unattended-upgrades` is not installed.

- **Martin failed once at boot and was restarted by systemd.** It started at 07:15:30, the
  network was up at 07:15:37, and the 10 remote (`https://`) PMTiles sources could not be
  read. Martin 2.0.0's default `on_invalid: abort` then stops the whole server, local
  sources included. The retry 5 s later succeeded. So an unreachable remote source at
  startup can keep all tiles down.
- Tested on a second instance: with one local and one unreachable source, `on_invalid:
  abort` does not serve at all and `on_invalid: warn` serves the local one.
- **Fixed 2026-12-14 07:21 JST** (with the user's approval): `on_invalid: warn` in
  `config.yaml`, and `ExecStartPre=-/usr/bin/nm-online -q -t 60` in the user unit
  `~/.config/systemd/user/martin.service`; Martin restarted, healthy 3 s later with 58
  sources. With `warn`, a remote source that cannot be read at startup is missing until the
  next restart, so check the catalog count after one. The network wait has not been
  exercised by a reboot yet.

### Maintenance review (2026-12-17)

- **Services:** `systemctl is-system-running` = `running`, no failed units (system or
  user); Martin `NRestarts=0` since 2026-12-14 07:21. Since then Martin logged no WARN and
  five failed requests, all for a font `Noto Sans Bold` that stars does not host and no
  style in this repo asks for. The `ERR` lines in cloudflared's journal were requests canceled
  by the remote side.
- **References:** all 25 local paths and 10 remote sources in `config.yaml` exist; every
  stars source, font and sprite named by the 11 styles is in the catalog.
- **SSD:** ext4 `errors_count` 0; no kernel I/O error, USB reset or under-voltage since
  boot; about 6.4 TB written over the filesystem's life; TRIM works and `fstrim.timer` is
  enabled; USB 3 with `uas`. SMART has **not** been read (`smartmontools` is not
  installed).
- **Heat:** 54 °C at idle, `get_throttled` = `0x0`.
- **Updates:** three NetworkManager packages pending, `cloudflared` 2026.12.1 released
  upstream the same day, Caddy current, Martin 2.1.0 released upstream (its notes show
  renderer, `.pmtiles` tooling and dependency changes, and no security fix). Martin 2.0.0
  is outside the affected range of the four published Martin advisories checked.
- **Assets:** 18 of 20 pins match upstream; `dwg7/bvmap` has moved for the
  `bvmap-nightsky` sprite (reporting only, not followed).

**Update 2026-12-17 05:53–05:56 JST** (run by the user): the pending packages were
installed (NetworkManager 1.52.1-1+rpt5, `login.defs`, `passwd`, `cloudflared`
2026.12.1); nothing is left to upgrade and no reboot is required. NetworkManager kept the
same address. Restarting `cloudflared` took about 30 s, during which the public hostname
answered 530.

`smartmontools` was installed, but the USB bridge of this SSD does not answer ATA
`IDENTIFY DEVICE` through SAT, so `smartctl -d sat` fails and `smartd` exits at start,
leaving the system `degraded` until the service is disabled. Do not try vendor-specific
`-d snt…` types on this disk: it is the boot disk.

*Correction, same day:* `sudo smartctl -d sntasmedia -x /dev/sda` **works** and is
read-only. It was tried after another unit of the same model (USB `1058:266e`) had been
read that way; `smartd` is now disabled and the system is `running` again.

### SSD health (2026-12-17 07:29 JST)

Prompted by a report, relayed from a sister session, that another unit of the same model
went SMART "Failing" and returned different content on each read without I/O errors.

- The drive inside is a `WDC SN350QE 2TB` NVMe SSD behind an ASMedia-compatible bridge.
- Overall health `PASSED`; critical warning `0x00`; media and data integrity errors 0;
  error log entries 0; available spare 100% (threshold 10%).
- Percentage used 16%; 45.0 TB written, 38.1 TB read; 46 °C; 3,682 power-on hours; 25
  unsafe shutdowns; 96,275 power cycles (high for the hours; the meaning is not
  established).
- The retail WD Green SN350 2TB (QLC) is rated at 100 TBW. Whether that rating applies to
  this `SN350QE` variant is not established.
- The filesystem records only about 6.4 TB written, against the drive's 45 TB; the
  difference is unexplained.
- Read-back check the same day: four files with recorded SHA-256 (about 28 GB, read with
  `O_DIRECT`) all matched. This covers a small part of the 560 GB in use.
- Re-check now and then; nothing monitors SMART automatically.

### Status check (2026-12-22)

Everything answered: public `/health`, `/catalog` (56 sources, 11 styles, 4 sprites, 12 fonts)
and depot `host-status.json` all `200`; the host is `running` after 8 days of uptime
with no failed unit, 52 °C, `throttled=0x0`, ext4 and I/O errors 0, `net_tx_errors` 0.
The dashboard's telemetry and the daily specs run (now on `actions/checkout@v7`) are
current, with no style drift and 18 of 20 pins matching.

- **Martin restart 2026-12-19 10:09 JST was `remote-watch`**: OSM Japan's `planet.pmtiles`
  changed (`Last-Modified` 2026-12-19 00:50:16 GMT), seen at 09:53 and confirmed at 10:09;
  Martin was healthy 13 s later (`NRestarts` 0). The Overture sources failed their `HEAD`
  at 09:53 and were skipped, as designed.
- **`dorayaki-nagasaki.pmtiles` was replaced 2026-12-17 21:37 JST**, 66.6 GB → 106.4 GB
  (same name, registered source unchanged). Placed by its owner's side; not checksummed
  here. It is the only data file that changed after the maintenance review; free space is
  still far above the 400 GB floor (1.16 TB).
- **Martin logged two lines since 2026-12-17**: an ERROR for a `bvmap-koicha` request at
  zoom 2 (the source starts at zoom 3) and a WARN for a request to `/styles/positron.js`
  (the correct path is `/style/<id>`). Both are client requests, not faults.
- **`ssh spacex.optgeo.org` asked for a new Cloudflare Access login** (the earlier session
  had expired) and timed out without it; the LAN path `ssh stars@stars.local` works
  without it. Do not paste the login URL anywhere: it carries a token.
- The sister session that suggested the SMART check reported, for a healthy unit of the
  same model with the same firmware, 17.8 TB written, 8% used, 14,813 power cycles in
  12,362 h (not verified here). This host's 96,275 power cycles in 3,682 h stands out; a
  second reading (`Power Cycles`, needs `sudo`) would show whether it is still growing.
  Not done yet.

### Cleanup (2026-12-24 06:27 JST, approved by the user)

- **Deleted** `bvmap-koicha-hokkaido.pmtiles` (3.15 GB) and `bvmap-koicha-tokyo.pmtiles`
  (6 MB), the two files kept for the transition to the nationwide `bvmap-koicha`. No style
  or config referred to them. Martin removed both sources by itself; no restart. No copy
  was kept by this session.
- **Deleted** the leftovers of building Martin on the host: `~/martin` (upstream clone,
  clean, nothing unpushed), `~/.cargo` and `~/.rustup`. Production runs the release
  binary, so nothing depended on them. The `cargo/env` line in `~/.bashrc` and
  `~/.profile` now runs only if the file exists. `/home/stars` outside `data` is 287 MB.
- **Deleted** the last merged remote branch (`koicha-nightsky`); `main` and `gh-pages`
  remain.
- **`waterloo-oam.pmtiles` had already gone**, on 2026-12-23 21:27:35 JST, one second
  after an SSH login from the LAN; not done by this session. The source `waterloo-oam` now
  answers 404. Catalog: 56 − 1 − 2 = 53.

**OS update 2026-12-24 06:41 JST** (run by the user over the LAN): `cloudflared` 2026.12.2,
`bluez`, `libbluetooth3`, `libtalloc2`, `libwbclient0` and `sudo`; `cloudflared` restarted
at 06:41:45, system `running`, no reboot required.

Open items are collected in [TODO.md](TODO.md).

**Latitude of the served EqualTiles bundles (checked 2026-12-25).**
`equaltiles-hokkaido-face1.mltv1` (made 2026-12-13) and `equaltiles-syowa-face8` have no
`lat` key, in their manifests or in their PMTiles metadata (`healpix` holds only `scheme`,
`face`, `tileY`). The specification now accepts `"lat": "authalic"` only
(`hfu/equat` `documents/SPEC.md` section 5, following ET SPEC `e67760c`), so **neither is
an EqualTiles bundle under the current specification**. That they use geodetic latitude is
inferred from their age, not checked against the baking code. Both stay served under the
same names (no link is to break); stopping or replacing them is the user's decision.

*Added 2026-12-26:* the sister session `equat` reports that it confirmed both are geodetic,
by comparing named points with the new authalic bundles (median 0.1 m when read as geodetic;
14.2 km for Hokkaido and 9.5 km for Syowa when read as authalic).

**Removed 2026-12-26 (the user's approval, given in this repo's session):** the two geodetic
bundles, four files (`equaltiles-hokkaido-face1.mltv1` and `equaltiles-syowa-face8`, each
`.pmtiles` and `.manifest.json`). Checked first: the old `bvmapet` catalogs were gone and the
host's SHA-256 matched the backup. Martin dropped both sources without a restart: the catalog
has **51** sources. No EqualTiles bundle is served now. Copies remain in the `slate` backup
and, as reported by `equat`, in `~/equaltiles-g-archive-2026-12-25/stars/` on the user's Mac.

**First data backup (2026-12-25/26).** All 28,227 regular files (613.7 GB) were copied to
`slate` (`/Volumes/ngs/stars-backup/`) and every SHA-256 matched between host and copy, which
also means the whole data directory read back from the SSD without error. Details and how to
refresh: [TODO.md](TODO.md), "Backup".

### Practical implication for future changes
- Restarting the Martin process affects only `stars.optgeo.org` (nothing else routes to
  port 3000).
- Restarting `cloudflared.service` affects `stars.optgeo.org`, `depot.optgeo.org`, and
  SSH routing over the tunnel simultaneously — treat it as shared-infrastructure change,
  not a stars-only action.
- Restart gotcha: kill the Martin PID **by exact number**, not via `pgrep -f
  "martin ..."` run inside the same SSH command string — the remote shell's own
  `bash -c '...'` argv contains that same substring, so the pattern matches the shell
  itself too and a broad kill/pgrep can target the wrong process. Confirm the port is
  free (`ss -ltnp | grep 3000`) before starting a replacement process, since Martin fails
  to bind (and silently exits) if the old one is still listening.

## B. Target Design (not yet implemented on production)

The rest of this repo (README.md, PROJECT_PLAN.md, RASPBERRY_PI_OS_SETUP.md,
CLOUDFLARED_NAMED_TUNNEL.md, SYSTEMD_SERVICES.md, systemd/*.service,
COG_COMPATIBILITY_NOTES.md) describes a design that was never carried out end-to-end:

- stars is a practical edition derived from x-24b; x-24b combined Martin, Caddy, and
  cloudflared; stars removes Caddy.
- Data files intended to be tracked under `data/` (`.pmtiles`, `.cog.tiff`), served via a
  Martin build with `cargo install martin --features=unstable-cog`.
- Internet exposure via a **dedicated** cloudflared named tunnel, credentials at
  `/opt/stars/secrets/cloudflared/<UUID>.json`.
- Startup via `martin.service` and `cloudflared.service` systemd units, running as a
  dedicated `stars` system user (nologin), repo checked out at `/opt/stars` (0750),
  secrets directory at `/opt/stars/secrets/cloudflared` (0700), credentials at 0600.
- Raspberry Pi OS target: latest (experimental phase).

None of this should be assumed true of the current production host. If/when a migration
to this design is undertaken, it needs to account for the existing shared cloudflared
tunnel (depot.optgeo.org) and the large existing data footprint under `/home/stars/data`.

## Assumptions To Verify (target design, Section B)
- Required Martin config keys for COG in the chosen version.
- Exact COG generation profile needed for stable Martin acceptance on target data.
