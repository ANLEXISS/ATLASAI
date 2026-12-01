#!/usr/bin/bash
set -u

service_name="atlas.service"
atlas_url="http://127.0.0.1:8765/"

if ! systemctl --user start "$service_name"; then
    notify-send "Atlas" "Le service n’a pas pu démarrer."
    exit 1
fi

for _attempt in $(seq 1 120); do
    if ! systemctl --user is-active --quiet "$service_name"; then
        notify-send "Atlas" "Le service s’est arrêté pendant le démarrage."
        exit 1
    fi
    if python3 -c '
import json
import urllib.request
with urllib.request.urlopen("http://127.0.0.1:8765/api/status", timeout=1) as response:
    raise SystemExit(0 if json.load(response).get("ready") else 1)
' 2>/dev/null; then
        xdg-open "$atlas_url"
        exit 0
    fi
    sleep 0.5
done

notify-send "Atlas" "Le démarrage a dépassé une minute. Consultez le journal du service."
exit 1
