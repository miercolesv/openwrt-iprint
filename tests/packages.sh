#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
# Check the built packages against the OpenWrt 25.12.6 release feeds:
#  1. they install with their dependencies into an empty aarch64_cortex-a53 root;
#  2. a feed signed with a throwaway key resolves on a root that trusts the key,
#     and is refused on a root that does not.
# Usage: SDK=... tests/packages.sh   (needs network access to downloads.openwrt.org)
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
build=${BUILD_DIR:-"$repo/build"}
version=$(cat "$repo/VERSION")
sdk=$(cd "${SDK:?Set SDK to an extracted 25.12.6 mediatek/filogic SDK}" && pwd)
export STAGING_DIR_HOST="$sdk/staging_dir/host"
apk="$STAGING_DIR_HOST/bin/apk"
release=https://downloads.openwrt.org/releases/25.12.6
feeds=(
    "$release/targets/mediatek/filogic/packages/packages.adb"
    "$release/packages/aarch64_cortex-a53/base/packages.adb"
    "$release/packages/aarch64_cortex-a53/luci/packages.adb"
    "$release/packages/aarch64_cortex-a53/packages/packages.adb"
)
tmp=$(mktemp -d)
# apk creates a root as an unprivileged user only in user mode.
usermode=()
[[ $(id -u) == 0 ]] || usermode=(--usermode)
trap 'rm -rf "$tmp"' EXIT

newroot() { # newroot DIR KEY...: empty root that trusts the given public keys
    local root=$1
    shift
    mkdir -p "$root/etc/apk/keys"
    printf 'aarch64_cortex-a53\n' >"$root/etc/apk/arch"
    cp "$@" "$root/etc/apk/keys/"
    printf '%s\n' "${feeds[@]}" >"$root/etc/apk/repositories"
    "$apk" --root "$root" --initdb "${usermode[@]}" --no-cache add >"$root.log" 2>&1 ||
        { cat "$root.log"; echo "FAIL: could not create $root" >&2; exit 1; }
}

# 1. Install the package files and their dependencies (no scripts run).
newroot "$tmp/install" "$repo/tests/keys/openwrt-25.12.pem"
"$apk" --root "$tmp/install" --no-cache --allow-untrusted --no-scripts add \
    "$build/iprint-$version.aarch64_cortex-a53.apk" "$build/luci-app-iprint-$version.noarch.apk" >"$tmp/install.log" ||
    { cat "$tmp/install.log"; exit 1; }
for f in usr/libexec/iprint/iprint-server usr/libexec/iprint/rastertobrother usr/libexec/iprint/iprint-discovery \
        etc/init.d/iprint etc/config/iprint usr/share/iprint/models usr/share/iprint/printer.conf usr/share/iprint/en.strings \
        usr/libexec/iprint/stdout/iprint-server usr/libexec/iprint/stdout/iprint-discovery \
        etc/hotplug.d/usbmisc/20-iprint usr/share/rpcd/ucode/luci.iprint usr/bin/avahi-publish; do
    [[ -e $tmp/install/$f || -L $tmp/install/$f ]] || { echo "FAIL: /$f missing after install" >&2; exit 1; }
done
[[ $(readlink "$tmp/install/usr/libexec/iprint/iprint-discovery") == /usr/bin/avahi-publish ]]
echo "PASS: install with dependencies ($(grep -c . "$tmp/install/etc/apk/world") world entries)"

# 2. Signed feed with a throwaway key.
(umask 077; openssl ecparam -name prime256v1 -genkey -noout -out "$tmp/feed.key")
openssl pkey -in "$tmp/feed.key" -pubout >"$tmp/iprint-feed.pem"
BUILD_DIR="$build" "$repo/scripts/build-feed" "$tmp/feed.key" "$tmp/feed" >/dev/null
feeds+=("$tmp/feed/packages.adb")
newroot "$tmp/trusted" "$repo/tests/keys/openwrt-25.12.pem" "$tmp/iprint-feed.pem"
"$apk" --root "$tmp/trusted" --no-cache --no-scripts add luci-app-iprint >"$tmp/trusted.log" 2>&1 ||
    { cat "$tmp/trusted.log"; echo "FAIL: signed feed did not resolve" >&2; exit 1; }
grep -q "Installing iprint ($version)" "$tmp/trusted.log" ||
    { cat "$tmp/trusted.log"; echo "FAIL: iprint $version not taken from the feed" >&2; exit 1; }
newroot "$tmp/untrusted" "$repo/tests/keys/openwrt-25.12.pem"
if "$apk" --root "$tmp/untrusted" --no-cache add --simulate luci-app-iprint >"$tmp/untrusted.log" 2>&1; then
    cat "$tmp/untrusted.log"; echo "FAIL: feed accepted without its key" >&2; exit 1
fi
grep -q UNTRUSTED "$tmp/untrusted.log" || { cat "$tmp/untrusted.log"; exit 1; }
echo "PASS: signed feed resolves with its key and is refused without it"
