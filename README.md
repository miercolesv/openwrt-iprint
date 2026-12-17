# Printer Bridge for OpenWrt

Print from iPhones, Android phones and computers to an older Brother laser printer that has no AirPrint. The bridge runs on your OpenWrt router: phones see a normal driverless printer, and the router converts each page into the printer's own language.

- Works with the iPhone/iPad **Print** menu, Android's built-in print service and Linux computers, with no app or driver to install.
- Set up from the router's web interface (LuCI).
- Black and white, one-sided, A4 or US Letter. No scanning.

## What you need

- A router running **OpenWrt 25.12.6** on the **mediatek/filogic** target (aarch64_cortex-a53), for example the Cudy WR3000H.
- A [supported Brother printer](#supported-printers), connected to your network or to the router's USB port.
- For a network printer, a fixed IP address, for example a DHCP reservation in your router.
- Phones and computers on the same home network as the router.

## Install

1. Open the [latest release](https://github.com/miercolesv/openwrt-iprint/releases/latest) and download the three files under **Assets**: `iprint-….apk`, `luci-app-iprint-….apk` and `SHA256SUMS`. Put them in an empty folder.
2. In that folder, check the files and copy them to the router (replace `192.168.1.1` with your router's address):

   ```sh
   sha256sum -c SHA256SUMS
   scp -O iprint-*.apk luci-app-iprint-*.apk root@192.168.1.1:/tmp/
   ssh root@192.168.1.1
   ```

3. On the router, install:

   ```sh
   apk update
   apk add libstdcpp6 avahi-dbus-daemon avahi-utils
   apk add --allow-untrusted /tmp/iprint-*.apk /tmp/luci-app-iprint-*.apk
   rm -f /tmp/iprint-*.apk /tmp/luci-app-iprint-*.apk
   ```

   For a printer plugged into the router's USB port, also run `apk add kmod-usb-printer`.

## Set up

1. In LuCI, open **Services → Printer Bridge**. If LuCI was open during the install, sign out and back in first.
2. Tick **Enable printing** and choose your **Printer model**.
3. Under **Connection**, choose **Network** and enter the printer's IP address, or choose **USB port of this router**.
4. Click **Save & Apply**, then **Enable and start at boot**.

Under **Status**, **IPP server** and **Discovery publisher** should show **Running**, and **Printer** should show a green **Connected**.

## Print

- **iPhone / iPad:** **Share → Print**, then pick the printer (by default **Brother** and the model).
- **Android:** turn on **Default Print Service** in the phone's printing settings, then use **Print** in any app.
- **Linux:** the printer appears by itself in print dialogs.

If the printer shows up twice, pick the entry without "series". The other one is the printer announcing itself, and it can't print from phones. Turning off **mDNS** in the printer's own web page removes it.

The printer can't print on both sides by itself. To print on both sides by hand, print the odd pages, put the stack back in the tray, then print the even pages.

## Update

Download the new release as in [Install](#install) and copy it to the router, then run on the router:

```sh
apk add --allow-untrusted /tmp/iprint-*.apk /tmp/luci-app-iprint-*.apk
rm -f /tmp/iprint-*.apk /tmp/luci-app-iprint-*.apk
/etc/init.d/iprint restart
```

Your settings are kept. From version 0.3.2 on, the update restarts the bridge by itself; the last line is only needed when updating from an older version.

## If something doesn't work

- **Phones don't see the printer:** check that the phone is on the same network as the router, not a guest network, and that **Status** shows everything **Running**.
- **The printer appears but nothing prints:** check that **Printer** shows **Connected**, then look at **View log** on the Printer Bridge page. Also check the printer itself for paper and toner. The bridge can't see those errors, so a phone only reports a general printer error.
- **You need more detail:** set **Log detail** to **Full IPP requests and responses**, print again and check the log. Set it back to **Normal** afterwards, because it fills the log quickly.

More checks and command-line setup are in [docs/advanced.md](docs/advanced.md).

## Supported printers

Brother models without AirPrint that use the same print language. Regional variants are in parentheses. A printer with AirPrint doesn't need the bridge.

<details>
<summary>Network printers (Wi-Fi or Ethernet)</summary>

DCP-1610W (DCP-1610WE, DCP-1610WR, DCP-1610WVB), DCP-7055W (DCP-7055WR), DCP-7065DN (DCP-7065DNR), DCP-7070DW (DCP-7070DWR), DCP-8065DN, DCP-L2520DW (DCP-L2520DWR), DCP-L2540DW, HL-1210W (HL-1210WE, HL-1210WR, HL-1210WVB), HL-2250DN (HL-2250DNR), HL-2270DW, HL-2280DW, HL-5250DN, HL-5350DN, HL-5370DW (HL-5370DWT), MFC-1910W (MFC-1910WE), MFC-7360N (MFC-7360NR), MFC-7365DN, MFC-7460DN, MFC-7860DW (MFC-7860DWR), MFC-8860DN.

</details>

<details>
<summary>USB printers (plugged into the router)</summary>

DCP-1510 (DCP-1510E, DCP-1510R), DCP-7080 (DCP-7080D), DCP-B7500D, DCP-L2500D, DCP-L2510D, DCP-L2520D, HL-1110 (HL-1110E, HL-1110R), HL-1200, HL-2260 (HL-2260D), HL-L2300D, HL-L2310D, HL-L2320D, HL-L2335D, HL-L5000D, MFC-1810 (MFC-1810E, MFC-1810R), MFC-7240. Network models can also be connected by USB.

</details>

## Remove

```sh
/etc/init.d/iprint stop
apk del luci-app-iprint iprint
```

## More

- [docs/advanced.md](docs/advanced.md): network and security notes, command-line setup, logs and technical details.
- [docs/development.md](docs/development.md): building, tests and publishing.

The bridge is based on OpenPrinting CUPS (ippeveprinter) and the brlaser driver. Bridge code is GPL-2.0-or-later; see [docs/development.md](docs/development.md#components-and-licenses).
