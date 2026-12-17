#!/bin/sh
# Install or update the Brother printer bridge from its signed feed:
#   wget -O - https://raw.githubusercontent.com/miercolesv/openwrt-iprint/feed/install.sh | sh
set -e
FEED="https://raw.githubusercontent.com/miercolesv/openwrt-iprint/feed"
KEY=/etc/apk/keys/iprint-feed.pem
LIST=/etc/apk/repositories.d/iprint.list

[ "$(id -u)" = 0 ] || { echo "Run this as root." >&2; exit 1; }
command -v apk >/dev/null || { echo "This needs an apk-based OpenWrt release (25.12 or later)." >&2; exit 1; }
grep -qx aarch64_cortex-a53 /etc/apk/arch ||
    { echo "The bridge is built for aarch64_cortex-a53 routers; this one is $(cat /etc/apk/arch)." >&2; exit 1; }

mkdir -p /etc/apk/keys /etc/apk/repositories.d
wget -q -O "$KEY.tmp" "$FEED/iprint-feed.pem"
grep -q "BEGIN PUBLIC KEY" "$KEY.tmp" || { rm -f "$KEY.tmp"; echo "Could not download the feed key." >&2; exit 1; }
mv "$KEY.tmp" "$KEY"
echo "$FEED/packages.adb" >"$LIST"

# Packages installed from files are pinned to them in /etc/apk/world.
sed -i -e 's/^iprint><.*/iprint/' -e 's/^luci-app-iprint><.*/luci-app-iprint/' /etc/apk/world

apk update
set -- iprint
if apk info -e luci-base >/dev/null 2>&1; then
    set -- "$@" luci-app-iprint
fi
apk add --upgrade "$@"
