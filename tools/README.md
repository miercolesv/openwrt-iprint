# Development tools

None of these are packaged or needed on the router.

## Printing path

- `fake_printer.py PORT OUTDIR` listens on `127.0.0.1:PORT` in place of the printer's raw port and saves each connection's bytes to `OUTDIR/job-N.prn`. A router running in QEMU user-mode networking reaches the host's loopback as `10.0.2.2`, so set `iprint.main.printer_ip` to `10.0.2.2` and run it on port 9100. Decode the result with `build/brdecode OUTDIR/job-1.prn OUTDIR/page`.
- `sigpipe_check.py ROOT` starts the IPP server from a native build or an extracted package, fills the socket buffers with pipelined requests and resets the connection, so the server's next write fails. The server must keep running. `keep_sigpipe.c` is an `LD_PRELOAD` shim that stops the process from ignoring SIGPIPE, to show the check failing:

  ```sh
  gcc -shared -fPIC -o /tmp/keep_sigpipe.so tools/keep_sigpipe.c -ldl
  python3 tools/sigpipe_check.py build/native                                  # PASS
  LD_PRELOAD=/tmp/keep_sigpipe.so python3 tools/sigpipe_check.py build/native  # FAIL, signal 13
  ```

## LuCI

- `luci_check.py URL OUTDIR [--label STATE]` signs in to LuCI on an emulated router (root, empty password) with Playwright and Chrome, opens **Services → Printer Bridge**, and checks the setup form: a USB-only model on a network connection is rejected, and the USB device and IP address fields follow the connection. With `--label` it checks the **Printer** status label instead (`connected`, `printing`, `unreachable`, `disconnected` or `unknown`). Screenshots go to OUTDIR.

## CI

- `ci_local.sh CHECKOUT` runs the build workflow's lint, build and test steps in a checkout, without publishing. Set `SDK`; set `APK_SIGN_KEY` (key contents) and `FEED_URL` to also build the signed feed, as CI does with its secrets.
- `local_setup.sh DIR` prepares a build without GitHub Actions: it downloads the SDK pinned in the workflow into DIR, checks its sha256, unpacks it (with `zstd`, or Python's `zstandard` module when `zstd` is missing) and prints the `SDK=` value. It also places the CUPS and brlaser archives in `build/`; when `codeload.github.com` is unreachable it makes them from a clone of the tag with `git archive`, which gives the same bytes, and `scripts/build` still checks their sha256.

## Clients

- `ppd_check.c` asks an IPP printer for its attributes and builds a driverless PPD from them the way CUPS does for `lpadmin -m everywhere`, then prints the PPD path or the reason CUPS would refuse the printer. Build instructions are at the top of the file. Run it against the router (`ppd_check ipp://ROUTER_LAN_IP:8631/ipp/print`) or a native build.

## Brother iPrint&Scan reference

These read an unpacked Android APK (`unzip app.apk -d app`) with [androguard](https://pypi.org/project/androguard/) (`pip install androguard`):

- `apk_find.py DIR [STRING...] [--dump CLASS...]` lists the methods that use a string constant and decompiles whole classes.
- `apk_xref.py DIR METHOD_REGEX [STRING_REGEX]` lists the callers of matching methods and the users of matching strings.
- `apk_ctor.py DIR CLASS` decompiles the methods that construct a class.

The margins in `src/rastertobrother.cc` and `files/printer.conf` follow the app's printable area for monochrome lasers. The app sends printers that report `HBP`, `PCL` or `XL2HB` in their IEEE 1284 command set, such as the HL-1210W, through its default PCL encoder, which scales each page to that area:

```sh
python3 tools/apk_ctor.py app 'Lcom/brother/sdk/print/pdl/f;'                       # encoder choice
python3 tools/apk_find.py app --dump 'Lcom/brother/sdk/common/device/printer/PrintMargin$1;' \
    'Lcom/brother/sdk/print/pdl/f;'                                                  # margins, encoder
```

`brother_models.py` writes `files/models` from the decompiled setup-device list (`SetupDeviceSearchUtil`) and brlaser's `brlaser.drv.in`.

`PrintMargin$1` stores the margin per side as an IEEE 754 double in a `long` literal; for `PRINT_LASER` it is 0.16811 in.
