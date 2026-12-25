# TODO

Open items as of 2026-12-24. Remove a line when it is done; confirmed facts go to
[KNOWN_FACTS.md](KNOWN_FACTS.md). Anything that changes production still needs explicit
confirmation ([CLAUDE.md](../CLAUDE.md)).

## 1. Protect the data (first)

- [ ] Back up the data directory (about 614 GB) to an external disk on `slate`
      (plan below). **Copy running since 2026-12-25 19:00 JST; not yet verified.**
- [ ] Write `docs/DATA_SOURCES.md`: per file, producer, how to rebuild, other copies,
      size, SHA-256. `vbm` and `vlcm` have no recorded origin.
- [ ] Keep a private copy (not in git) of the tunnel configuration and credentials and of
      `authorized_keys`. (user)
- [ ] Write `docs/RECOVERY.md`: rebuild steps for the host as it actually runs, with the
      package list.

## 2. Repository only (no change on the host)

- [ ] Remove unneeded network identifiers from the docs.
- [ ] Stop publishing contributors' local paths in the specs snapshot.
- [ ] Asset fetch scripts: verify before replacing a file.
- [ ] Dashboard: escape all values, add integrity checks for CDN files.
- [ ] Correct `used_by` in `assets/fonts.json` and `assets/sprites.json`.
- [ ] Mark or remove target-design sections that look current (runbook backup, update and
      revert sections) and stale statements in KNOWN_FACTS and MARTIN_SOURCES.

## EqualTiles bundles on geodetic latitude

`equaltiles-hokkaido-face1.mltv1` and `equaltiles-syowa-face8` (see KNOWN_FACTS). The
policy, relayed by sister sessions: remove geodetic bundles, data last. Keep serving them
until the authalic versions are published and `hfu/bvmapet` reads those; then delete here,
**with the user's separate confirmation**.

## 3. Attribution (needs a style deploy)

- [ ] `std`: add the extra GSI credits required at zoom 5–8.
- [ ] `positron`: add the upstream licence and modification notice; note in README that
      CC0 does not cover third-party material.
- [ ] GSI-derived styles: say that the style was modified; credit the GSI icons in `vbm`.
- [ ] Check reuse terms for the GLUP2030 data and attribution for the JMA / KSJ sources.

## 4. Host (needs sudo)

- [ ] `depot`: do not serve hidden or partially transferred files.
- [ ] Tighten where the tunnel credentials are kept.
- [ ] Optional: `apt autoremove` (old 6.18.39 kernel packages).

## 5. Watch or optional

- [ ] Re-read SMART and compare `Power Cycles` with 96,275 (2026-12-17).
- [ ] After the next reboot, check that Martin waited for the network and the catalog has
      53 sources.
- [ ] Martin 2.1.0; bootloader (EEPROM) update; Cloudflare "Bypass cache" rule for large
      files.
- Deferred by decision: request logging.

## Backup plan (copy running)

- **Destination:** `slate`, `/Volumes/ngs/stars-backup/`. 750 GB free (2026-12-24). The
  disk (media name `HDJ-UT`) is a different model from the host's SSD. The other large
  volumes on `slate` with room (`pmtiles-store`, `gsi2024-5`, `Migrate-2025-04`) are the
  same SSD model as the host's, so they are not used.
- **Transfer:** `slate` pulls over the LAN from `http://stars.local:8080/` (read-only, no
  credentials), resumable, limited to about 50 MB/s so that serving is not affected
  (about 3.5 hours). Copy regular files only and recreate the symlinks in
  `plateau-mago-implicit/`.
- **Verify:** hash every file on the host (idle I/O priority) and on the copy, and
  compare. Two independent reads also check the host's SSD.
- **Refresh:** re-run and fetch only files whose size or time changed; one copy per name.
- **Run:** script, manifest and `backup.log` are in `/Volumes/ngs/stars-backup/`, the files
  in its `data/`. Re-running `stars-backup.sh manifest.tsv data` there resumes the copy.
  The user approved running it beside other jobs on `slate`.
- Partial copies already on `slate`: `bvmap-koicha.pmtiles` (same size) and older
  `dorayaki` builds on `/Volumes/dorayaki`.
