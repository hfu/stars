# TODO

Open items as of 2026-12-24. Remove a line when it is done; confirmed facts go to
[KNOWN_FACTS.md](KNOWN_FACTS.md). Anything that changes production still needs explicit
confirmation ([CLAUDE.md](../CLAUDE.md)).

## 1. Protect the data (first)

- [ ] Refresh the backup when data changes (first copy verified 2026-12-26, see
      "Backup" below); decide how often.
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

To be removed **with the user's confirmation** (surveyed 2026-12-26, nothing changed yet).

- **Files** in `/home/stars/data`: `equaltiles-hokkaido-face1.mltv1.pmtiles` and
  `.manifest.json`, `equaltiles-syowa-face8.pmtiles` and `.manifest.json`. No entry in the
  Martin config (found through `paths`), no style refers to them.
- **Effect:** Martin drops the two sources by itself (no restart, as on 2026-12-17). The
  `stars` tile URLs and `depot` file URLs stop working; cached copies may answer for up to
  4 hours. No other source is affected.
- **Copies:** all four are in the `slate` backup with matching SHA-256.
- **Readers:** `hfu/bvmapet` now reads authalic bundles from Source Cooperative (read in
  `src/regions.js`; checked in a browser by the sister session `equat`). Its published
  `bundle/*.json` catalogs still list the old `stars` URLs. Other readers are unknown:
  there is no request log.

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

## Backup

- **Where:** `slate`, `/Volumes/ngs/stars-backup/` — files in `data/`, hashes in
  `SHA256SUMS`, with the script (`stars-backup.sh`) and `manifest.tsv`.
- **First copy:** 2026-12-25, 28,227 regular files (613.7 GB) and the six symlinks, pulled
  from `http://stars.local:8080/`. All 28,227 SHA-256 values matched the host's.
- **Refresh:** make a new manifest on the host (`size`, `mtime`, path, without
  `host-*.json`), then `bash stars-backup.sh manifest.tsv data`; unchanged files are
  skipped. Files deleted on the host stay in the copy. Hash again after a refresh.
- One copy, on one disk, in the same place as the host: it covers disk failure and wrong
  deletion, not loss of the site.
