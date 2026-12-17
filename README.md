# openwrt-iprint

Print from AirPrint or Android’s Default Print Service to a [supported Brother laser printer](files/models) over Wi-Fi, Ethernet or USB.

## Install

The packages target OpenWrt 25.12.6 on `mediatek/filogic` (`aarch64_cortex-a53`).

**On your computer**, download both `.apk` files and `SHA256SUMS` from the [latest release](https://github.com/miercolesv/openwrt-iprint/releases/latest) into an empty folder. Run these commands there, replacing `192.168.1.1` with your router’s address.

```sh
router=192.168.1.1
sha256sum -c SHA256SUMS &&
scp -O iprint-*.apk luci-app-iprint-*.apk root@"$router":/tmp/ &&
ssh root@"$router"
```

**On the router**, install the bridge and LuCI app.

```sh
apk update &&
apk add libstdcpp6 avahi-dbus-daemon avahi-utils &&
apk add --allow-untrusted /tmp/iprint-*.apk /tmp/luci-app-iprint-*.apk &&
rm -f /tmp/iprint-*.apk /tmp/luci-app-iprint-*.apk
```

For USB printers, also run `apk add kmod-usb-printer`.

## Set up the printer

1. Open **LuCI → Services → Printer Bridge**.
2. Check **Enable printing** and select your model.
3. Choose **Network** and enter the printer’s IPv4 address, or choose **USB** and select the device (usually `/dev/usb/lp0`).
4. Select your LAN, click **Save & Apply**, then **Enable and start at boot**.

When the printer shows **Connected**, open a document on your phone, tap **Print** and select the Brother printer.

Use a trusted LAN with multicast DNS enabled. IPP traffic is unencrypted and requires no login.

## Update

Repeat the [installation steps](#install) with the newer release, then run `/etc/init.d/iprint restart`. Your settings are preserved.
