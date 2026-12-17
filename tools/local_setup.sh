#!/usr/bin/env bash
# Prepare a machine to build the packages without GitHub Actions:
# download and unpack the pinned OpenWrt SDK into DIR, and place the source
# archives in build/. scripts/build still checks every archive's sha256.
# Usage: tools/local_setup.sh DIR    then: SDK=DIR/<sdk name> scripts/build openwrt
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
dest=$(mkdir -p "${1:?Usage: $0 DIR}" && cd "$1" && pwd)
name=$(sed -n 's/^ *SDK_NAME: *//p' "$repo/.github/workflows/build.yml")
hash=$(sed -n 's/^ *SDK_SHA256: *//p' "$repo/.github/workflows/build.yml")
release=$(sed 's/^openwrt-sdk-\([0-9.]*\)-.*/\1/' <<<"$name")
url="https://downloads.openwrt.org/releases/$release/targets/mediatek/filogic/$name.tar.zst"

unzstd() {
    if command -v zstd >/dev/null; then
        zstd -dc
    else
        # pip install zstandard
        python3 -c 'import sys, zstandard; zstandard.ZstdDecompressor().copy_stream(sys.stdin.buffer, sys.stdout.buffer)'
    fi
}

cd "$dest"
if [[ ! -d $name ]]; then
    [[ -f $name.tar.zst ]] || curl --fail --location --retry 3 -o "$name.tar.zst" "$url"
    echo "$hash  $name.tar.zst" | sha256sum --check
    unzstd <"$name.tar.zst" | tar -xf -
    # Some tar setups unpack links to absolute paths outside DIR as plain
    # files holding the target; turn them back into links.
    unzstd <"$name.tar.zst" | tar -tvf - | awk '$1 ~ /^l/ { for (i = 1; i <= NF; i++)
        if ($i == "->" && $(i+1) ~ /^\//) print $(i-1), $(i+1) }' |
    while read -r path target; do
        if [[ -f $path && ! -L $path ]]; then rm "$path"; ln -s "$target" "$path"; fi
    done
fi
echo "SDK=$dest/$name"

# GitHub's tag archives are git archive output with the tag name prefix, so
# when codeload.github.com is unreachable the same bytes can be made from a
# clone. scripts/build rejects them if they differ.
mkdir -p "$repo/build"
grep -o 'fetch [^ ]* https://codeload.github.com/[^ ]*' "$repo/scripts/build" |
while read -r _ archive url; do
    [[ -f $repo/build/$archive ]] && continue
    if curl --fail --silent --location --retry 2 -o "$repo/build/$archive.part" "$url"; then
        mv "$repo/build/$archive.part" "$repo/build/$archive"
        continue
    fi
    rm -f "$repo/build/$archive.part"
    project=$(sed 's#https://codeload.github.com/\([^/]*/[^/]*\)/.*#\1#' <<<"$url")
    tag=${url##*/}
    clone=$(mktemp -d)
    git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$tag" "https://github.com/$project" "$clone"
    git -C "$clone" archive --format=tar --prefix="${archive%.tgz}/" HEAD | gzip -cn >"$repo/build/$archive"
    rm -rf "$clone"
done
