#!/bin/sh
set -eu
[ "$(id -u)" = 0 ] || { echo "Run as root." >&2; exit 1; }
command -v apk >/dev/null && grep -qx aarch64_cortex-a53 /etc/apk/arch ||
    { echo "Requires OpenWrt with apk for aarch64_cortex-a53." >&2; exit 1; }

key=/etc/apk/keys/iprint-feed.pem
list=/etc/apk/repositories.d/iprint.list
mkdir -p /etc/apk/keys /etc/apk/repositories.d
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cat > "$tmp/key" <<'PEM'
-----BEGIN PUBLIC KEY-----
MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEjWp+gG39UM9pcvqZM6l1T6upuxMj
oaaxuIi8LSLQKxUX38BBLstOJDEs2wQdWsQtXVagmUkzYzaTZvoaBm4I6g==
-----END PUBLIC KEY-----
PEM
echo 'https://raw.githubusercontent.com/miercolesv/openwrt-iprint/feed/packages.adb' > "$tmp/list"
for name in key list; do
    dest=$key
    [ "$name" = key ] || dest=$list
    if [ -e "$dest" ]; then
        [ "$(cat "$tmp/$name")" = "$(cat "$dest")" ] || { echo "Conflicting $dest" >&2; exit 1; }
    else
        cp "$tmp/$name" "$dest"
    fi
done
apk update
set -- iprint
if apk info -e luci-base >/dev/null 2>&1; then
    set -- "$@" luci-app-iprint
fi
apk add --upgrade "$@"
echo 'Installed. Open LuCI > Services > Printer Bridge or configure /etc/config/iprint.'
