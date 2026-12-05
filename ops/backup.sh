#!/bin/sh
set -eu

stamp=$(date -u +%Y%m%dT%H%M%SZ)
target="/backups/arena-${stamp}.dump"
temp=$(mktemp /backups/.arena.XXXXXX)
trap 'rm -f "$temp"' EXIT HUP INT TERM

pg_dump -Fc --no-owner --no-acl -f "$temp"
pg_restore --list "$temp" >/dev/null
mv "$temp" "$target"
printf '%s backup-ok bytes=%s file=%s\n' "$stamp" "$(wc -c < "$target" | tr -d ' ')" "$target"
