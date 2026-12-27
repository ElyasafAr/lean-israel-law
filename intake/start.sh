#!/bin/sh
set -eu
umask 077
# Railway mounts the volume as root. Fail before accepting work on ephemeral storage.
test "${RAILWAY_VOLUME_MOUNT_PATH:-}" = /data || { echo 'Mount a persistent volume at /data' >&2; exit 1; }
case "$INTAKE_DB" in
    /data/intake.sqlite|/data/staging.sqlite) ;;
    *) echo 'Expected the intake or staging database on /data' >&2; exit 1 ;;
esac
chown intake /data
chmod 700 /data
exec gosu intake python -m intake serve --host 0.0.0.0 --https
