# systemd units

The files in this directory are verbatim copies of the units running on production.
Treat a difference between a file here and the host as drift to be explained.

| File | Installed at | Scope |
|---|---|---|
| `martin.service` | `/home/stars/.config/systemd/user/` | user (`systemctl --user`) |
| `host-status.{service,timer}` | `/home/stars/.config/systemd/user/` | user |
| `host-inventory.{service,timer}` | `/home/stars/.config/systemd/user/` | user |
| `remote-watch.{service,timer}` | `/home/stars/.config/systemd/user/` | user |
| `cloudflared.service` | `/etc/systemd/system/` (root) | system |

[`target/`](target/) holds the units of the target design (a `stars` system user and a
checkout at `/opt/stars`). They have never been installed.
