# OpenWrt IPP bridge for the Brother HL-1210W

The router exposes an IPP 2.0 printer at `ipp://ROUTER_LAN_IP:8631/ipp/print`. Phones render pages as Apple Raster (URF) or PWG Raster. The router converts the raster to the HL-1210W's Brother print language and sends it to the printer over Wi-Fi on TCP port 9100. The mobile targets are the iOS AirPrint menu and Android's Default Print Service.

The print server package in `dist/` targets **OpenWrt 25.12.6, mediatek/filogic, aarch64_cortex-a53**, including the Cudy WR3000H v1. The printer needs a stable IPv4 address, for example a DHCP reservation. The router and the phones should share a trusted LAN with multicast enabled. The service accepts unauthenticated, unencrypted IPP on the selected network's IPv4 address. Avahi publishes on the interfaces enabled in its own configuration. Scope Avahi to the LAN if it also serves other networks.

## Install

On your computer, open the repository's `dist` directory and run the following. Substitute the router's SSH address if the default differs.

```sh
sha256sum -c SHA256SUMS
scp -O iprint-0.1.0-r2.aarch64_cortex-a53.apk luci-app-iprint-0.1.0-r1.noarch.apk root@192.168.1.1:/tmp/
ssh root@192.168.1.1
```

On the router, check the board and available overlay storage. Install the dependencies from the OpenWrt feeds and the two unsigned packages from `/tmp`. If the bridge is already installed, you can install the LuCI add-on by itself.

```sh
ubus call system board
df -h /overlay
apk update
apk add libstdcpp6 avahi-dbus-daemon avahi-utils
apk add --allow-untrusted /tmp/iprint-0.1.0-r2.aarch64_cortex-a53.apk /tmp/luci-app-iprint-0.1.0-r1.noarch.apk
```

The publisher uses the D-Bus variant of Avahi. If the router already runs the conflicting no-D-Bus variant, review its existing services before switching. In a clean package database the resolver calculated 4.5 MiB installed including dependencies. A running router already has some of these packages.

## Set up the bridge in LuCI

1. Sign in to LuCI and open **Services → Printer Bridge**. If LuCI was already open during installation, sign out and back in.
2. Select **Enable printing**. Enter the printer’s Wi-Fi IPv4 address, choose the trusted LAN where clients will print, and set the name that phones should display.
3. Select **Save & Apply**, then **Enable and start at boot**. This starts the bridge and enables D-Bus, Avahi and the bridge at startup. For a single session, use **Start** instead.
4. Under **Status**, check that **IPP server** and **Discovery publisher** both show **Running**. Copy the displayed IPP address for clients configured manually.

The page refreshes status every five seconds. **Stop** and **Restart** act on the bridge immediately. **Disable startup** changes the bridge’s boot setting. **View log** shows bridge messages from the most recent 250 system log entries. Existing UCI settings appear in the form on first use.

<details>
<summary>Command-line setup for headless installations</summary>

Enter the **printer's** Wi-Fi IPv4 address below. For a network other than the default UCI network `lan`, set `iprint.main.interface` accordingly.

```sh
printf 'Brother printer IPv4 address: '
read -r printer_ip
uci set iprint.main.printer_ip="$printer_ip"
uci set iprint.main.enabled='1'
uci commit iprint
/etc/init.d/dbus enable
/etc/init.d/dbus start
/etc/init.d/avahi-daemon enable
/etc/init.d/avahi-daemon start
/etc/init.d/iprint enable
/etc/init.d/iprint restart
```

</details>

## Print and check

- On iOS, open a document, choose **Share → Print → Printer**, then select **Brother HL-1210W**.
- On Android, enable **Default Print Service** in system printing settings, open a document in an app with a Print action, then select **Brother HL-1210W**.
- On a Linux client, query the router directly with `ipptool -tv ipp://ROUTER_LAN_IP:8631/ipp/print get-printer-attributes.test`. Test with a one-page document before sending a longer job.
- If the IPP query succeeds but phones cannot find the printer, check Avahi, client isolation and multicast DNS (UDP 5353). If the printer appears but a job aborts, open **Services → Printer Bridge → View log** and check the printer IP and port. The print queue accepts Apple Raster and PWG Raster. A raw PDF submission needs a client that renders it first.

The first version advertises monochrome, simplex, 600 dpi, one copy, A4 and US Letter, with a 4.27 mm unprintable margin on every side, the printable area Brother uses for its monochrome lasers. It accepts one job at a time and spools up to 24 MiB per document in volatile storage. “Completed” means the backend delivered the data over TCP. The service does not collect the printer's physical page or paper-jam status. There is no scanner service.

To remove the bridge, run `/etc/init.d/iprint stop` followed by `apk del luci-app-iprint iprint` if both packages are installed. Independently installed shared services can continue running.

## Build and verification

On x86-64 Linux, use the official OpenWrt SDK with Bash, curl, a native C/C++ toolchain, make, patch, tar, zstd and GNU coreutils. Download and unpack the SDK from the target directory. The SHA-256 of the specific SDK archive is `1c04ac47bdfc361d6aab299eb520d570e368013dedcb8d29cf39dc7168ae642e`. [OpenWrt 25.12.6 Filogic downloads](https://downloads.openwrt.org/releases/25.12.6/targets/mediatek/filogic/)

```sh
export SDK=/absolute/path/to/openwrt-sdk-25.12.6-mediatek-filogic_gcc-14.3.0_musl.Linux-x86_64
./scripts/build openwrt
./scripts/build-luci
```

The bridge build verifies the two upstream source archives, cross-compiles the server and renderer, and packages them using the SDK's apk tool. The server is installed as `iprint-server` and discovery runs as `iprint-discovery`, a link to `avahi-publish`, so their system log lines carry the bridge's name. The LuCI build packages the view, menu and RPC methods independently. Both APKs are written to `build/`. To exercise a native build on Linux, install Python 3 and `ipptool` (Debian package `cups-ipp-utils`) and run:

```sh
./scripts/build native
python3 tests/smoke.py build/native
```

The smoke test checks A4 and Letter media negotiation, sends matching test pages through the IPP service, compares the Brother bytes captured on a local socket, decodes them with brlaser's `brdecode` (built by the native build) to check that the page is cropped to the advertised margins, and checks that an offline backend aborts the job and releases the spool file. The two small raster fixtures contain the same synthetic gray square on Letter paper. The test passed with the native build and with the extracted ARM64 package under QEMU user-mode emulation. The package dependencies resolved against the 25.12.6 release feeds. The LuCI add-on was installed and tested in a browser against OpenWrt 25.12.6 running under full-system ARM64 emulation, including setup, live status, service controls, logs and read-only access. Physical printing, discovery from actual phones and service startup on a live WR3000H remain hardware tests.

## Components and licenses

The service uses OpenPrinting CUPS 2.4.16's ippeveprinter with a router-specific patch and the brlaser 6.2.8 encoder. The filter processes raster rows and bands in memory. Brother's APK and native libraries are unnecessary for building or running the bridge. [CUPS source](https://github.com/OpenPrinting/cups/tree/v2.4.16) · [brlaser source](https://github.com/Owl-Maintain/brlaser/tree/v6.2.8)

Bridge code is available under GPL-2.0-or-later. The CUPS patch is available under the upstream CUPS license. The package includes upstream license texts in `/usr/share/licenses/iprint`.
