#!/usr/bin/env bash
# Exercise the packaged hook with simulated OpenWrt services.
set -eu
IPKG_INSTROOT=
hook=$(sed 's|/etc/init.d/||g' files/post-install)
pidof() { [[ $bus == up ]] && echo 42; }
kill() { echo "kill $*"; }
dbus() { echo "dbus $*"; }
avahi-browse() { [[ $discovery == up ]]; }
avahi-daemon() { echo "avahi $*"; }
iprint() {
    if [[ $1 == running ]]; then
        [[ $bridge == up ]]
    else
        echo "iprint $*"
    fi
}
check() {
    local bus=$1 discovery=$2 bridge=$3 actual
    actual=$(eval "$hook")
    [[ $actual == "$4" ]] || { printf 'Unexpected service actions: %s\n' "$actual"; exit 1; }
}
check down down down $'dbus start\navahi restart'
check up down up $'kill -HUP 42\navahi restart\niprint restart'
check up up up $'kill -HUP 42\niprint restart'
IPKG_INSTROOT=/image check down down up ''
