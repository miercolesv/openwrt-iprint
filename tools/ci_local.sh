#!/usr/bin/env bash
# Run the build workflow's steps locally in a checkout (no publishing).
# Usage: SDK=... [APK_SIGN_KEY=...] [FEED_URL=...] ci_local.sh CHECKOUT
set -euo pipefail
cd "$1"
RUNNER_TEMP=$(mktemp -d)
echo "== Lint"
for f in files/iprint.init files/iprint.hotplug files/post-install files/pre-deinstall files/luci-refresh scripts/install.sh.in; do sh -n "$f"; done
for f in scripts/build scripts/build-luci scripts/build-feed tests/packages.sh; do bash -n "$f"; done
python3 -m py_compile tests/smoke.py tools/*.py
for f in $(git ls-files '*.json'); do python3 -m json.tool "$f" >/dev/null; done
node -e "new Function('view','form','poll','rpc','uci','ui','L','E','_', require('fs').readFileSync('luci/www/luci-static/resources/view/iprint.js', 'utf8'))"
echo "== Native build and smoke test"
./scripts/build native >/dev/null 2>&1
python3 tests/smoke.py build/native 2>&1 | tail -1
if [[ -n ${APK_SIGN_KEY:-} ]]; then
    echo "== Feed public key"
    (umask 077; printf '%s\n' "$APK_SIGN_KEY" >"$RUNNER_TEMP/feed.key")
    openssl pkey -in "$RUNNER_TEMP/feed.key" -pubout >"$RUNNER_TEMP/iprint-feed.pem"
    rm -f "$RUNNER_TEMP/feed.key"
    if [[ -f keys/iprint-feed.pem ]] && ! diff -q "$RUNNER_TEMP/iprint-feed.pem" keys/iprint-feed.pem; then exit 1; fi
    export FEED_PUBKEY=$RUNNER_TEMP/iprint-feed.pem
fi
echo "== Build packages"
./scripts/build openwrt 2>&1 | tail -1
./scripts/build-luci | tail -1
echo "== Smoke test the ARM64 package"
export STAGING_DIR_HOST="$SDK/staging_dir/host"
mkdir -p "$RUNNER_TEMP/arm"
"$STAGING_DIR_HOST/bin/apk" extract --allow-untrusted --destination "$RUNNER_TEMP/arm" "build/iprint-$(cat VERSION).aarch64_cortex-a53.apk" >/dev/null
python3 tests/smoke.py "$RUNNER_TEMP/arm" --emulator "qemu-aarch64 -L $SDK/staging_dir/toolchain-aarch64_cortex-a53_gcc-14.3.0_musl" 2>&1 | tail -1
echo "== Install and feed tests"
tests/packages.sh
if [[ -n ${APK_SIGN_KEY:-} ]]; then
    echo "== Signed feed"
    (umask 077; printf '%s\n' "$APK_SIGN_KEY" >"$RUNNER_TEMP/feed.key")
    status=0
    ./scripts/build-feed "$RUNNER_TEMP/feed.key" feed || status=$?
    rm -f "$RUNNER_TEMP/feed.key"
    [[ $status == 0 ]]
fi
echo "== Checksums"
(cd build && sha256sum *.apk >SHA256SUMS && cat SHA256SUMS)
rm -rf "$RUNNER_TEMP" tests/__pycache__ tools/__pycache__
