#!/bin/sh
set -eu

APP_DIR=/data/apps/renogy-shunt300-venus-monitor
SERVICE_NAME=renogy-shunt-monitor
SERVICE_LINK="/service/$SERVICE_NAME"
BOOT_LINE="sh $APP_DIR/install-service.sh --boot >> $APP_DIR/startup.log 2>&1 &"

mkdir -p /var/log/renogy-shunt-monitor
chmod 755 "$APP_DIR/service/run" "$APP_DIR/service/log/run"

if test -L "$SERVICE_LINK"; then
    ln -sfn "$APP_DIR/service" "$SERVICE_LINK"
elif test -e "$SERVICE_LINK"; then
    echo "$SERVICE_LINK exists and is not a symlink; refusing to replace it." >&2
    exit 1
else
    ln -s "$APP_DIR/service" "$SERVICE_LINK"
fi

if test "${1:-}" != "--boot"; then
    if ! test -r "$APP_DIR/config"; then
        cp "$APP_DIR/config.example" "$APP_DIR/config"
        echo "Created $APP_DIR/config. Set RENOGY_SHUNT_ADDRESS before starting."
    fi
    if ! grep -Fq "$APP_DIR/install-service.sh --boot" /data/rc.local; then
        cp /data/rc.local "/data/rc.local.before-$SERVICE_NAME"
        printf '%s\n' "$BOOT_LINE" >> /data/rc.local
        echo "Added persistent startup entry to /data/rc.local."
    fi
fi
