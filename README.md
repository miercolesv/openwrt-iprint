# OpenWrt IPP bridge for the Brother HL-1210W

The router exposes an IPP 2.0 printer at `ipp://ROUTER_LAN_IP:8631/ipp/print`. Phones render pages as Apple Raster (URF) or PWG Raster. The router converts the raster to the HL-1210W's Brother print language and sends it to the printer over Wi-Fi on TCP port 9100. The mobile targets are the iOS AirPrint menu and Android's Default Print Service.

The packages target **OpenWrt 25.12.6, mediatek/filogic, aarch64_cortex-a53**, including the Cudy WR3000H v1. The printer needs a stable IPv4 address, for example a DHCP reservation. The router and the phones should share a trusted LAN with multicast enabled. The service accepts unauthenticated, unencrypted IPP on the selected network's IPv4 address. Avahi publishes on the interfaces enabled in its own configuration. Scope Avahi to the LAN if it also serves other networks. Phones find the printer on the host name `iprint-XXXXXXXX.local`, which resolves only to the router's IPv4 address on that network, the address the service listens on.

## Install

The packages are attached to each release on the repository's **Releases** page: `iprint-VERSION.aarch64_cortex-a53.apk`, `luci-app-iprint-VERSION.noarch.apk` and `SHA256SUMS`. The repository is private, so download them while signed in to GitHub, either from the latest release's **Assets** or with the GitHub CLI. Use an empty directory, so the commands below match only one version.

```sh
mkdir iprint-release && cd iprint-release
gh release download --repo miercolesv/openwrt-iprint --pattern '*.apk' --pattern SHA256SUMS
```

In that directory on your computer, check the files and copy them to the router. Substitute the router's SSH address if the default differs.

```sh
sha256sum -c SHA256SUMS
scp -O iprint-*.apk luci-app-iprint-*.apk root@192.168.1.1:/tmp/
ssh root@192.168.1.1
```

On the router, check the board and available overlay storage. Install the dependencies from the OpenWrt feeds, then the two unsigned packages from `/tmp`, and remove the copies. If the bridge is already installed, you can install the LuCI add-on by itself.

```sh
ubus call system board
df -h /overlay
apk update
apk add libstdcpp6 avahi-dbus-daemon avahi-utils
apk add --allow-untrusted /tmp/iprint-*.apk /tmp/luci-app-iprint-*.apk
rm -f /tmp/iprint-*.apk /tmp/luci-app-iprint-*.apk
```

The publisher uses the D-Bus variant of Avahi. If the router already runs the conflicting no-D-Bus variant, review its existing services before switching. Installing the bridge reloads the D-Bus configuration so that Avahi can register even when D-Bus was installed in the same session. In a clean package database the resolver calculated 4.5 MiB installed including dependencies. A running router already has some of these packages.

### Update

Download the newer release into a new empty directory and repeat the `sha256sum -c` and `scp` steps above. The dependencies are already installed, so on the router only install the new packages, remove the copies and restart the bridge, which keeps running the old version until then:

```sh
apk add --allow-untrusted /tmp/iprint-*.apk /tmp/luci-app-iprint-*.apk
rm -f /tmp/iprint-*.apk /tmp/luci-app-iprint-*.apk
/etc/init.d/iprint restart
apk list -I iprint luci-app-iprint
```

The last command shows the installed versions. apk only replaces a package with a newer version. Your settings in `/etc/config/iprint` are kept; when a release changes the default file, apk saves it next to yours as `/etc/config/iprint.apk-new`, which you can delete. If LuCI was open, sign out and back in to load the new page.

## Set up the bridge in LuCI

1. Sign in to LuCI and open **Services → Printer Bridge**. If LuCI was already open during installation, sign out and back in.
2. Select **Enable printing**. Enter the printer’s Wi-Fi IPv4 address, choose the trusted LAN where clients will print, and set the name that phones should display.
3. Select **Save & Apply**, then **Enable and start at boot**. This starts the bridge and enables D-Bus, Avahi and the bridge at startup. For a single session, use **Start** instead.
4. Under **Status**, check that **IPP server** and **Discovery publisher** both show **Running**. **Waiting for the Avahi daemon** means the publisher is ready but Avahi is not running; check the system log for `avahi-daemon`. Copy the displayed IPP address for clients configured manually.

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

On x86-64 Linux, use the official OpenWrt SDK with Bash, curl, a native C/C++ toolchain, make, patch, tar, zstd, OpenSSL and GNU coreutils. Download and unpack the SDK from the target directory. The SHA-256 of the specific SDK archive is `1c04ac47bdfc361d6aab299eb520d570e368013dedcb8d29cf39dc7168ae642e`. [OpenWrt 25.12.6 Filogic downloads](https://downloads.openwrt.org/releases/25.12.6/targets/mediatek/filogic/)

```sh
export SDK=/absolute/path/to/openwrt-sdk-25.12.6-mediatek-filogic_gcc-14.3.0_musl.Linux-x86_64
./scripts/build openwrt
./scripts/build-luci
```

Both packages take their version from `VERSION`. The bridge build verifies the two upstream source archives, cross-compiles the server and renderer, and packages them using the SDK's apk tool. The server is installed as `iprint-server` and discovery runs as `iprint-discovery`, a link to `avahi-publish`, so their system log lines carry the bridge's name. The LuCI build packages the view, menu and RPC methods independently. Both APKs are written to `build/`. To exercise a native build on Linux, install Python 3 and `ipptool` (Debian package `cups-ipp-utils`) and run:

```sh
./scripts/build native
python3 tests/smoke.py build/native
```

The smoke test checks A4 and Letter media negotiation, sends matching test pages through the IPP service, compares the Brother bytes captured on a local socket, decodes them with brlaser's `brdecode` (built by the native build) to check that the page is cropped to the advertised margins, and checks that an offline backend aborts the job and releases the spool file. The two small raster fixtures contain the same synthetic gray square on Letter paper. With `--emulator 'qemu-aarch64 -L <SDK toolchain directory>'` it runs the extracted ARM64 package.

`tests/packages.sh` installs the built packages with their dependencies from the 25.12.6 release feeds into an empty root, and checks that a feed signed with a throwaway key resolves for a root that trusts the key and is refused by one that does not. It needs network access.

The LuCI add-on was installed and tested in a browser against OpenWrt 25.12.6 running under full-system ARM64 emulation, including setup, live status, service controls, logs and read-only access. Physical printing, discovery from actual phones and service startup on a live WR3000H remain hardware tests.

## Publishing

`.github/workflows/build.yml` lints, builds and tests every pull request and push to `main`: native build and smoke test, SDK packages, the smoke test on the ARM64 package under QEMU, and `tests/packages.sh`. The packages are kept as a workflow artifact. On `main`, a `VERSION` that has no release yet gets a GitHub release with the packages; apk does not reinstall a version a router already has, so every change to the packages needs a new `VERSION`.

Optionally, CI also publishes a signed package feed with each release. Routers then install and update with one command instead of copying files:

```sh
wget -O - https://<project>.pages.dev/install.sh | sh
```

The installer trusts the feed's signing key, adds the feed, installs the bridge plus the LuCI add-on when LuCI is present, and moves a bridge installed from files onto the feed. Later updates arrive with `apk update && apk upgrade`. To set the feed up:

1. On your computer, create the signing key and keep the file somewhere safe. If it is lost, every router has to trust a new key.

   ```sh
   (umask 077; openssl ecparam -name prime256v1 -genkey -noout -out iprint-feed.key)
   ```

2. In Cloudflare, create a Pages project with Direct Upload and an API token with the **Cloudflare Pages: Edit** permission for the account.
3. In the repository's **Settings → Secrets and variables → Actions**, add the repository secrets `APK_SIGN_KEY` (the contents of `iprint-feed.key`), `CF_PAGES_PROJECT` (the project name), `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`.
4. Optionally commit the public key as `keys/iprint-feed.pem` (`openssl pkey -in iprint-feed.key -pubout`). CI then refuses to sign with any other key.
5. Run the workflow from the **Actions** tab on `main` to publish the feed for the current version.

The feed is served at `https://<project>.pages.dev/` with `packages.adb`, the packages, the public key and `install.sh`. Packages built with the secrets carry the public key and the feed line, so routers keep receiving updates. Anyone with the URL can download the packages.

## Components and licenses

The service uses OpenPrinting CUPS 2.4.16's ippeveprinter with a router-specific patch and the brlaser 6.2.8 encoder. The filter processes raster rows and bands in memory. Brother's APK and native libraries are unnecessary for building or running the bridge. [CUPS source](https://github.com/OpenPrinting/cups/tree/v2.4.16) · [brlaser source](https://github.com/Owl-Maintain/brlaser/tree/v6.2.8)

Bridge code is available under GPL-2.0-or-later. The CUPS patch is available under the upstream CUPS license. The package includes upstream license texts in `/usr/share/licenses/iprint`.
