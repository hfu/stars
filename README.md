# stars

Decentralized geospatial data delivery server. Practical successor of [x-24b](https://github.com/unvt/x-24b).

Serves map tiles from PMTiles files on a Raspberry Pi using [Martin](https://maplibre.org/martin/), published through a [cloudflared](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/) named tunnel at **https://stars.optgeo.org**.

## What runs today

| Piece | What it does |
|---|---|
| Martin | tiles, TileJSON, styles, glyphs and sprites at `stars.optgeo.org` |
| Caddy | plain file access to the data directory at `depot.optgeo.org` |
| cloudflared | the tunnel to Cloudflare for both |

This repository is the canonical copy of the configuration ([config/](config/)), the map
styles ([styles/](styles/)), the systemd units ([systemd/](systemd/)) and the monitoring
([monitoring/](monitoring/), dashboard at https://hfu.github.io/stars/). There is no
checkout on the host; changes are copied there by the gatekeeper. To contribute, see
[CONTRIBUTING.md](CONTRIBUTING.md). The confirmed state of the host is in
[docs/KNOWN_FACTS.md](docs/KNOWN_FACTS.md) Section A, and day-to-day commands are at the
top of [docs/OPERATIONS_RUNBOOK.md](docs/OPERATIONS_RUNBOOK.md).

## Target design (not what runs)

The repository was started for a different design, and several documents still describe
it: Martin with experimental COG support built from source, a dedicated `stars` system
user with a checkout at `/opt/stars`, system-level units
([systemd/target/](systemd/target/)) and no Caddy. None of that is deployed.

## Repository Structure

```
config/       martin.yaml, Caddyfile and apt settings, as installed on the host
styles/       MapLibre styles served at /style/<id>
systemd/      units as installed; target/ holds the unused target-design units
monitoring/   collectors, host scripts, dashboard and load-test tools
assets/       pinned records of the fonts and sprites stars serves
benchmarks/   raw data of measurement runs
docs/         KNOWN_FACTS.md (confirmed state), runbook and design documents
data/         local, git-ignored data files
```

## Development (macOS)

Install Martin with experimental COG support:

```bash
cargo install martin --features=unstable-cog
```

Run Martin locally:

```bash
martin --config config/martin.yaml
```

Verify:

```bash
curl http://localhost:3000/catalog
```

## Deployment (Raspberry Pi OS) — target design, not yet applied

See [docs/RASPBERRY_PI_OS_SETUP.md](docs/RASPBERRY_PI_OS_SETUP.md) for full prerequisite setup. **This has not been carried out on the current production host** — see the status note above and [docs/KNOWN_FACTS.md](docs/KNOWN_FACTS.md) for what to actually do to change production today.

```bash
# 1. Install apt packages, rustc/cargo, cloudflared
# 2. Build Martin
cargo install martin --features=unstable-cog

# 3. Create stars user
sudo useradd -r -s /usr/sbin/nologin -d /opt/stars -m stars

# 4. Clone repo and set permissions
sudo git clone <this repo> /opt/stars
sudo chown -R stars:stars /opt/stars
sudo chmod 750 /opt/stars

# 5. Create secrets directory for tunnel credentials
sudo mkdir -p /opt/stars/secrets/cloudflared
sudo chown stars:stars /opt/stars/secrets/cloudflared
sudo chmod 700 /opt/stars/secrets/cloudflared

# 6. Configure cloudflared tunnel
# See docs/CLOUDFLARED_NAMED_TUNNEL.md for bootstrap and credentials placement
# Update config/cloudflared/config.yaml with tunnel UUID and credentials path

# 7. Add local data and config
# Place data files in data/
# Place config/martin.yaml locally

# 8. Install and enable systemd services
sudo cp /opt/stars/systemd/target/*.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable martin.service cloudflared.service
sudo systemctl start martin.service cloudflared.service
```

## Adding Data

On production, data files go to `/home/stars/data` on the host, following the disk operation policy in [CONTRIBUTING.md](CONTRIBUTING.md). `.pmtiles` files there are published automatically; other sources are registered in [config/martin.yaml](config/martin.yaml) by pull request. The table below is the target-design convention for this repo's `data/`.

| Format | Pattern | Notes |
|--------|---------|-------|
| PMTiles | `*.pmtiles` | Auto-discovered from `data/` |
| COG | `*_martin_compatible_cog.tif` | Register explicitly in `config/martin.yaml` |

For COG preparation, see [docs/COG_COMPATIBILITY_NOTES.md](docs/COG_COMPATIBILITY_NOTES.md).

## License

See [LICENSE](LICENSE).
