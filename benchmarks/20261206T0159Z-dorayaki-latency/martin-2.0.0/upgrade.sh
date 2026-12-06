#!/bin/bash
# Upgrade production Martin 1.14.0 -> 2.0.0 (approved by hfu 2026-12-06). Rolls back if the catalog does not come up.
set -euo pipefail
BIN=/home/stars/.local/bin/martin; CFG=/home/stars/.config/martin/config.yaml; W=/home/stars/loadwatch/m2
check() { [ "$(sha256sum "$1" | cut -d' ' -f1)" = "$2" ] || { echo "ABORT: unexpected sha for $1"; exit 1; }; }
check $BIN 8bff5bce2b8216c6335254510e27dca5494560a6787b9aa5a790683e78105a7c
check $CFG 91345f4435d71ad9a9d7f0553e0cc82de141eb66c302e07775976217c98c6ef5
check $W/bin/martin 0a96d9671ac720db99b22f9dc3dadb891b7b519e35efeda788822d813064be44
check $W/config.candidate.yaml d29f6795cdbf8fb834ec4f62ef4bc6f8e494cea294700d40ac73bcf6e82b693d
echo "old pid $(systemctl --user show martin -p MainPID --value)"
TS=$(date +%Y%m%d_%H%M%S); cp -p $CFG $CFG.bak.$TS; cp -p $BIN $W/martin-1.14.0
check $W/martin-1.14.0 8bff5bce2b8216c6335254510e27dca5494560a6787b9aa5a790683e78105a7c
echo "backups: $CFG.bak.$TS  $W/martin-1.14.0"
cp $W/config.candidate.yaml $CFG.new && chmod --reference=$CFG $CFG.new
cp $W/bin/martin $BIN.new && chmod 755 $BIN.new
check $BIN.new 0a96d9671ac720db99b22f9dc3dadb891b7b519e35efeda788822d813064be44
mv -f $CFG.new $CFG; mv -f $BIN.new $BIN
SINCE=$(date '+%Y-%m-%d %H:%M:%S'); T0=$(date +%s%N); echo "restart at $(date '+%F %T %Z')"
systemctl --user restart martin
H=""; OK=""
for i in $(seq 200); do
  if curl -sf -m 1 -o /dev/null localhost:3000/health 2>/dev/null; then [ -z "$H" ] && H=$(( ($(date +%s%N)-T0)/1000000 )); fi
  n=$(curl -s -m 2 localhost:3000/catalog 2>/dev/null | python3 -c 'import sys,json; print(len(json.load(sys.stdin)["tiles"]))' 2>/dev/null || echo 0)
  if [ "$n" -ge 54 ]; then OK=$(( ($(date +%s%N)-T0)/1000000 )); break; fi
  read -t 0.3 <> <(:) || true
  [ $(( ($(date +%s%N)-T0)/1000000000 )) -ge 60 ] && break
done
if [ -z "$OK" ]; then
  echo "ROLLBACK: catalog incomplete"; journalctl _SYSTEMD_USER_UNIT=martin.service --since "$SINCE" --no-pager -o cat | tail -20
  cp -p $CFG.bak.$TS $CFG; cp $W/martin-1.14.0 $BIN.new; chmod 755 $BIN.new; mv -f $BIN.new $BIN; systemctl --user restart martin; exit 1
fi
echo "health after ${H} ms, full catalog (54 tile sources) after ${OK} ms"
systemctl --user is-active martin; systemctl --user show martin -p MainPID -p NRestarts
$BIN --version
journalctl _SYSTEMD_USER_UNIT=martin.service --since "$SINCE" --no-pager -o cat | sed -E 's/\x1b\[[0-9;]*m//g' | grep -E "Starting Martin|WARN|ERROR|Server has been|Listening" | cut -c1-250 | head
echo "warn/error lines: $(journalctl _SYSTEMD_USER_UNIT=martin.service --since "$SINCE" --no-pager -o cat | grep -cE 'WARN|ERROR' || true)"
