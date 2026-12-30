#!/usr/bin/env bash
# Deliberately interrupts this app, never Ollama. Use only on your own idle demo.
set -euo pipefail
if [[ ${1:-} != --confirm ]]; then
  echo "This interrupts local-ai-api and any in-flight requests. To run the crash test, add --confirm."
  exit 2
fi
unit=local-ai-api.service
systemctl is-enabled "$unit"
systemctl is-active --quiet "$unit"
old=$(systemctl show "$unit" --property=MainPID --value)
echo "Before restart: PID $old"
sudo systemctl kill --signal=SIGKILL "$unit"
for ((i=0;i<180;i++)); do
  sleep 1
  new=$(systemctl show "$unit" --property=MainPID --value)
  if [[ "$new" != "$old" && "$new" != 0 ]] && curl -fsS --max-time 2 http://127.0.0.1:8000/health 2>/dev/null; then
    echo
    echo "After automatic restart: PID $new"
    systemctl status "$unit" --no-pager
    sudo journalctl -u "$unit" -n 25 --no-pager
    exit 0
  fi
done
echo "The service did not recover within the check window." >&2
sudo journalctl -u "$unit" -n 30 --no-pager
exit 1
