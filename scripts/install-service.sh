#!/usr/bin/env bash
# Run as your normal Linux user. Only the service-management steps need sudo.
set -euo pipefail
cd "$(dirname "$0")/.."
project=$(pwd -P)
user=$(id -un)
unit=local-ai-api.service
if [[ "$user" = root || ! "$user" =~ ^[a-zA-Z_][a-zA-Z_0-9.-]*$ ]]; then
  echo "Use a regular Linux account, without sudo." >&2
  exit 1
fi
if [[ ! "$project" =~ ^/[a-zA-Z0-9_./-]+$ || "$project" == /tmp/* || "$project" == /var/tmp/* ]]; then
  echo "Use a folder such as ~/local-ai-api, outside /tmp, with no spaces or special characters." >&2
  exit 1
fi
render() {
  sed -e "s|/home/YOUR_USERNAME/local-ai-api|$project|g" -e "s|YOUR_USERNAME|$user|g" "$unit"
}
if [[ ${1:-} == --render ]]; then render; exit 0; fi
if [[ $(ps -p 1 -o comm=) != systemd ]]; then
  echo "systemd is not PID 1. Follow the WSL steps in README.md." >&2
  exit 1
fi
if [[ ! -x venv/bin/python ]]; then
  echo "Run bash scripts/setup.sh first." >&2
  exit 1
fi
venv/bin/python -c 'from app.main import app'
if ! systemctl is-active --quiet "$unit"; then
  venv/bin/python - <<'PORT'
import socket
with socket.socket() as sock:
    sock.settimeout(1)
    if sock.connect_ex(("127.0.0.1", 8000)) == 0:
        raise SystemExit("Port 8000 is busy. Stop your foreground app before installing the service.")
PORT
fi
mkdir -p data
chmod 700 data
tmp=$(mktemp -d)
trap 'rm -f "$tmp/$unit"; rmdir "$tmp"' EXIT
render > "$tmp/$unit"
systemd-analyze verify "$tmp/$unit"
sudo install -m 0644 "$tmp/$unit" "/etc/systemd/system/$unit"
sudo systemctl daemon-reload
sudo systemctl enable "$unit"
sudo systemctl restart "$unit"
for ((i=0; i<180; i++)); do
  if systemctl is-active --quiet "$unit" && curl -fsS --max-time 2 http://127.0.0.1:8000/health 2>/dev/null; then
    echo
    systemctl --no-pager status "$unit"
    exit 0
  fi
  sleep 1
done
echo "Service did not become ready. Run sudo journalctl -u local-ai-api -n 30 --no-pager" >&2
exit 1
