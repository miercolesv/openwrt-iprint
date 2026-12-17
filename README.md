# openwrt-iprint

Print from AirPrint or Android’s Default Print Service to a [supported Brother laser printer](files/models) over Wi-Fi, Ethernet or USB.

## Install

The packages target OpenWrt 25.12.6 on `mediatek/filogic` (`aarch64_cortex-a53`).

Run as root on the router, including when switching from a manual installation.

```sh
wget -O - https://raw.githubusercontent.com/miercolesv/openwrt-iprint/feed/install.sh | sh
```

The installer adds the signed repository and installs the LuCI app if LuCI is present.
Update with `apk update && apk upgrade`.

For USB printers, also run `apk add kmod-usb-printer`.

## Set up the printer

1. Open **LuCI → Services → Printer Bridge**.
2. Check **Enable printing** and select your model.
3. Choose **Network** and enter the printer’s IPv4 address, or choose **USB** and select the device (usually `/dev/usb/lp0`).
4. Select your LAN, click **Save & Apply**, then **Enable and start at boot**.

When the printer shows **Connected**, open a document on your phone, tap **Print** and select the Brother printer.

Use a trusted LAN with multicast DNS enabled. IPP traffic is unencrypted and requires no login.
