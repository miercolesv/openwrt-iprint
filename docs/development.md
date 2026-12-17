# Development

## Build

On x86-64 Linux, use the official OpenWrt SDK with Bash, curl, a native C/C++ toolchain, make, patch, tar, zstd, OpenSSL and GNU coreutils. Download and unpack the SDK from the [OpenWrt 25.12.6 Filogic downloads](https://downloads.openwrt.org/releases/25.12.6/targets/mediatek/filogic/). The SHA-256 of the SDK archive is `1c04ac47bdfc361d6aab299eb520d570e368013dedcb8d29cf39dc7168ae642e`. `tools/local_setup.sh DIR` does the download, check and unpacking for you.

```sh
export SDK=/absolute/path/to/openwrt-sdk-25.12.6-mediatek-filogic_gcc-14.3.0_musl.Linux-x86_64
./scripts/build openwrt
./scripts/build-luci
```

Both packages take their version from `VERSION`. The bridge build verifies the two upstream source archives, cross-compiles the server and renderer, and packages them with the SDK's apk tool. The LuCI build packages the view, menu and RPC methods separately. Both APKs are written to `build/`.

The server is installed as `iprint-server`, and discovery runs as `iprint-discovery`, a link to `avahi-publish`, so their system log lines carry the bridge's name. procd starts both through small wrappers in `/usr/libexec/iprint/stdout/` that send the programs' messages to standard output, so routine activity is logged as `daemon.info` rather than `daemon.err`.

## Tests

To exercise a native build on Linux, install Python 3 and `ipptool` (Debian package `cups-ipp-utils`) and run:

```sh
./scripts/build native
python3 tests/smoke.py build/native
```

The smoke test checks that the server refuses to start without its printer attributes and that it reports its capabilities. It checks A4 and Letter media negotiation, sends matching test pages through the IPP service, and compares the Brother bytes captured on a local socket. It decodes them with brlaser's `brdecode` (built by the native build) to check that the page is cropped to the advertised margins, prints a page a few dots short of A4 as Android's print service sends it, and checks that an offline backend aborts the job and releases the spool file. The two small raster fixtures contain the same synthetic gray square on Letter paper. With `--emulator 'qemu-aarch64 -L <SDK toolchain directory>'` it runs the extracted ARM64 package.

`tests/packages.sh` installs the built packages with their dependencies from the 25.12.6 release feeds into an empty root. It also checks that a feed signed with a throwaway key resolves for a root that trusts the key and is refused by one that does not. It needs network access.

The LuCI add-on was installed and tested in a browser against OpenWrt 25.12.6 under full-system ARM64 emulation, including setup, live status, service controls, logs and read-only access. Under emulation, a TCP listener and a character device stood in for the printer.

Development helpers are described in [tools/README.md](../tools/README.md).

## Publishing

`.github/workflows/build.yml` lints, builds and tests every pull request and push to `main`: native build and smoke test, SDK packages, the smoke test on the ARM64 package under QEMU, and `tests/packages.sh`. The packages are kept as a workflow artifact. On `main`, a `VERSION` that has no release yet gets a GitHub release with the packages. apk does not reinstall a version a router already has, so every change to the packages needs a new `VERSION`.

### Optional signed package feed

CI can also publish a signed package feed with each release. Routers then install and update with one command instead of copying files:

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

The service uses OpenPrinting CUPS 2.4.16's ippeveprinter with a router-specific patch, and the brlaser 6.2.8 encoder. The filter processes raster rows and bands in memory. Brother's APK and native libraries are not needed to build or run the bridge. [CUPS source](https://github.com/OpenPrinting/cups/tree/v2.4.16) · [brlaser source](https://github.com/Owl-Maintain/brlaser/tree/v6.2.8)

Bridge code is available under GPL-2.0-or-later. The CUPS patch is available under the upstream CUPS license. The package includes the upstream license texts in `/usr/share/licenses/iprint`.
