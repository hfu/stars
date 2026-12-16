# Contributing to stars

This repo gatekeeps two kinds of production assets for `stars.optgeo.org`. If you're a
Claude Code session (or a human) that found an issue while consuming a `stars`-served map
or tile source — e.g. tuning a style on real hardware, like the `dwg7/kaga0` appliance
project did — this is how to get a fix upstreamed instead of only patching your own local
copy.

See [CLAUDE.md](CLAUDE.md) and [docs/KNOWN_FACTS.md](docs/KNOWN_FACTS.md) for the full
operational picture; this file only covers the contribution path.

## What you can PR

| Path | What it is | Deploy needs |
|---|---|---|
| [`styles/*.json`](styles/) | MapLibre style JSON served at `stars.optgeo.org/style/<id>` | No restart for edits to an existing file; **a restart is needed when adding a brand-new style file** (Martin only discovers new style IDs at startup) |
| [`config/martin.yaml`](config/martin.yaml) | Martin's tile-source/style config, mirrors `/home/stars/.config/martin/config.yaml` exactly | Martin restart (brief full outage) |

Both are the canonical, versioned copies — treat them as the source of truth, not
production's live files.

## What you can't PR

- **pmtiles/COG data files.** Too large for GitHub (production sources run from tens of MB
  to hundreds of GB). If your fix needs a new or changed data file, say so in an issue or
  when reaching out to the gatekeeper session directly — the file transfer happens
  out-of-band (rsync/scp), separate from the config change that references it.
- **Font and sprite files on the host.** `stars` serves its own glyphs and sprites
  (`https://stars.optgeo.org/font/…`, `/sprite/<id>`). Changing which ones a style refers
  to is an ordinary `styles/*.json` edit. Adding or updating a font or sprite goes through
  the pinned records in [assets/](assets/README.md) and needs a transfer to the host and a
  Martin restart, so talk to the gatekeeper session.

## Static files (no PR, no Martin involvement at all)

For very small, standalone files that don't need tiling — a handful of GeoJSON
features, say — `depot.optgeo.org` (a plain Caddy `file_server` over the same
`/home/stars/data` directory Martin scans, with permissive CORS already configured) can
serve them directly at `depot.optgeo.org/<filename>`. No `config/martin.yaml` entry, no
PR, no Martin restart — just get the file transferred (same out-of-band process as
pmtiles data above) and it's live. Reserve this for genuinely tiny files; anything worth
tiling should go through `config/martin.yaml` as a pmtiles source instead. First used for
`dwg7/ferspas57`'s seven small GeoJSON files (2026-09-03, see Precedent below).

## Disk operation policy for data files

`/home/stars/data` shares one disk with the operating system, and a single source can be
hundreds of GB. This policy (agreed 2026-12-14) applies to everyone who puts files there,
including contributors with their own `scp` access.

### Names and versions

- **One file name per dataset. Update it by overwriting the same name.** Don't keep old
  versions, dated copies or `-v2` names beside it: they waste disk, and stale caches have
  rarely been a problem in practice (Cloudflare may serve old bytes for up to 4 hours).
- **When consumers have to change how they read a dataset** (for example from `depot`
  ranges to Martin tiles), switch them first while the file is unchanged, then overwrite it,
  so that no second name is needed. Only if that is impossible may the new file sit beside
  the old one under a different name; retire the old one once the switch is verified.
- Overwriting or deleting a served file needs the user's explicit confirmation first.

### Space

- **Keep at least 400 GB free.** Check `df -h /home/stars/data` before copying.
- **Ask the user before adding a file larger than 10 GB**, or one that would go below the
  400 GB floor.

### How to place a file

1. Copy to a staging folder **outside** `/home/stars/data`, on the same filesystem (e.g.
   `/home/stars/.<name>-stage`). Everything inside `data` is public through `depot`,
   dot-files and half-copied files included.
2. Check the size and SHA-256 on the host.
3. Move it in: `mv -n` for a new name, `mv -f` to replace. **Never `rm` the served file
   first** — the gap is cached as a 404 for up to 4 hours.
4. Verify, then remove the staging folder.

### Limits to check before placing

- A PMTiles archive that browsers read directly from `depot` must stay **under about
  500 MB**: above roughly 512 MiB the first request gets the whole file (`200`) instead of
  the range, which breaks readers. Serve larger archives as tiles through Martin.
- **No gzip-compressed MLT archives** in `data`: Martin 2.0.0 cannot read them and fails to
  start while one is there.

Measurements behind both limits are in [docs/KNOWN_FACTS.md](docs/KNOWN_FACTS.md).

## How to submit

1. Open a PR against `hfu/stars` touching only the file(s) your fix actually needs.
2. Keep the diff scoped tightly to the described change — don't bundle unrelated edits.
   Reviews check that the diff matches the PR description; an unexplained extra hunk will
   hold up the merge.
3. In the PR description, say what the problem was and how you validated the fix (e.g.
   "tested on kaga's 1440p display, onsen icon no longer dominates at z10-11").
4. For a `config/martin.yaml` change that references a file under
   `/home/stars/data/`, make sure that file already exists on production (or say clearly
   that it doesn't yet, so the gatekeeper can coordinate the transfer before merging).

## What happens after you open a PR

The gatekeeper session verifies the diff itself — via `gh pr diff`/`gh pr checkout`, not
by trusting the PR description — checking that only the expected file(s) changed, every
hunk matches what's described, syntax is valid, and (for config changes) any referenced
data file actually exists on production. See CLAUDE.md's "PR review checklist and
escalation rules" for the exact steps. A diff that includes anything unexplained gets
escalated to the user rather than merged.

Once merged, it deploys to production: backup the target file → copy the merged version
over → verify checksums → confirm the change is live (cache-busted `curl`) → restart
Martin if the change was to `config/martin.yaml` → delete the backup. You'll get a report
back once it's live.

## Precedent

Notable early pull requests. The later ones are in the
[merged pull request list](https://github.com/hfu/stars/pulls?q=is%3Apr+is%3Amerged).

- [PR #1](https://github.com/hfu/stars/pull/1) — VBM label text-size and onsen icon-size
  fixes (`styles/vbm.json`), the first exercised instance of this workflow.
- [PR #2](https://github.com/hfu/stars/pull/2) — VBM road line-width thinning
  (`styles/vbm.json`).
- [PR #3](https://github.com/hfu/stars/pull/3) — staggered 35 VBM point/symbol/line
  layers' `minzoom` across z10-14 instead of 38 layers appearing simultaneously at z11
  (`styles/vbm.json`). The largest PR under this workflow so far (35 layers across 5
  logical groups, reviewed value-by-value against the PR's own before/after table) and
  the first exercised under the `dwg7/kaga0` design-master division of labor: their local
  copy is a mechanical path substitution on top of what's merged here, not an independent
  fork — design changes land here first.
- [PR #4](https://github.com/hfu/stars/pull/4) — further VBM label text-size bump
  (13→18, `styles/vbm.json`), a second pass on the labels PR #1 first touched.
- [PR #5](https://github.com/hfu/stars/pull/5) — added `styles/positron.json`, a
  general-purpose light basemap adapted from OpenMapTiles' Positron style, requested by a
  different consumer (`dwg7/height-coverage`) than the VBM/VLCM work above. First PR to
  add a brand-new style file rather than edit an existing one — this is what surfaced the
  restart requirement noted in the table above. Also the first PR with content beyond a
  cosmetic tweak (a second commit excluding maritime/EEZ boundary lines, a politically
  sensitive call the gatekeeper session held for the user's explicit confirmation before
  merging, separate from the routine diff-verification review).
- [PR #6](https://github.com/hfu/stars/pull/6) — added `styles/std.json`, a traditional
  256px raster style for GSI's 標準地図 (std), requested by a third consumer
  (`dwg7/zukaku`, a Field-Papers-style print-atlas tool). First PR from a contributor
  that initially asked the gatekeeper session to file the PR on its behalf — declined, to
  keep contributor and reviewer roles separate, and the contributor filed it themselves
  as normal. Also went through one review round (a `background` fallback layer was
  proposed, discussed, and then dropped by the contributor before merge).
- [PR #7](https://github.com/hfu/stars/pull/7) — registered `glup2030_zoning` as a local
  `pmtiles` source in `config/martin.yaml`, for `dwg7/vientiane-planning-map` (a sister
  project of `dwg7/height-coverage`). First PR to exercise the "file doesn't exist on
  production yet" path documented above: the PR touched only the config line, the
  gatekeeper session read the actual `.pmtiles` file directly from the contributor's
  local path (same machine) and transferred it to `/home/stars/data` itself. Also the
  PR that corrected an earlier wrong answer from the gatekeeper session — it initially
  suggested committing the data file into `data/` in this repo, which contradicts
  `data/.gitignore` and this file's own "what you can't PR" section; the contributor
  caught the inconsistency before opening the PR.
- [PR #8](https://github.com/hfu/stars/pull/8) — added `styles/glup2030-zoning.json`, a
  translucent zoning-fill overlay for the `glup2030_zoning` source (#7), using Virgo's
  official GLUP2030 palette (19 zone codes). Review included independently re-fetching
  Virgo's own `GetLegendGraphic` endpoint and diffing all 19 colors against the PR's
  `match` expression by code (not by author-supplied description) — full match.
- [PR #9](https://github.com/hfu/stars/pull/9) and
  [PR #10](https://github.com/hfu/stars/pull/10) — 16 new `pmtiles` sources
  (`gaez-aez33`/`gaez-aez57`, and 14 FAO Hand-in-Hand DR Congo layers) for
  `dwg7/ferspas57`, split into two independent PRs as agreed in advance. First
  contribution to touch 23 files at once (16 pmtiles + 7 static GeoJSON, see "Static
  files" above) — all transferred same-machine, checksum-verified before either PR was
  even opened. Merging PR #9 first put PR #10 into a trivial adjacent-line conflict
  (both PRs appended entries near the same spot in `config/martin.yaml`); the gatekeeper
  session resolved it directly by rebasing the contributor's branch (mechanical, no
  content judgment involved — both sets of entries had already been reviewed
  independently) rather than sending it back to the contributor.
