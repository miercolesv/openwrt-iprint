# Advanced setup and troubleshooting

## How it works

The router exposes an IPP 2.0 printer at `ipp://ROUTER_LAN_IP:8631/ipp/print`. Phones render pages as Apple Raster (URF) or PWG Raster. The router converts the raster to the Brother print language and sends it to the printer over the network on TCP port 9100, or to a printer on the router's USB port. Phones find the printer through multicast DNS on the host name `iprint-XXXXXXXX.local`, which resolves only to the router's IPv4 address on the selected network.

## Network and security

- The service accepts unauthenticated, unencrypted IPP on the selected network's IPv4 address. Choose a trusted LAN: anyone on it can print.
- The router and the clients should share that LAN with multicast enabled. Guest networks and client isolation block discovery.
- Avahi publishes on the interfaces enabled in its own configuration. If Avahi also serves other networks, scope it to the LAN.
- A network printer needs a stable IPv4 address, for example a DHCP reservation.

## Install details

Before installing, you can check the board and the free overlay storage:

```sh
ubus call system board
df -h /overlay
```

The publisher uses the D-Bus variant of Avahi. If the router already runs the conflicting no-D-Bus variant, review its existing services before switching. Installing the bridge reloads the D-Bus configuration so that Avahi can register even when D-Bus was installed in the same session. In a clean package database, the dependencies take about 4.5 MiB installed; a running router already has some of them. If the bridge is already installed, the LuCI add-on can be installed by itself.

A USB printer appears as `/dev/usb/lp0` after `apk add kmod-usb-printer`; check with `ls /dev/usb/`.

After an update, `apk list -I iprint luci-app-iprint` shows the installed versions. apk only replaces a package with a newer version. When a release changes the default `/etc/config/iprint`, apk keeps yours and saves the new default next to it as `/etc/config/iprint.apk-new`, which you can delete. If LuCI was open, sign out and back in to load the new page.

## The LuCI page

**Printer** is green with **Connected** when the bridge can open the printer's TCP port 9100, or when the USB device exists, and shows **Printing** while a job runs. It is red with **Not reachable** or **Not connected** otherwise, for example when the printer is off, and grey while the bridge is stopped. The page refreshes every five seconds.

- **Waiting for the Avahi daemon** means the publisher is ready but Avahi is not running; check the system log for `avahi-daemon`.
- **Start**, **Stop** and **Restart** act on the bridge immediately. **Enable and start at boot** also enables D-Bus and Avahi at startup; **Disable startup** changes only the boot setting.
- **View log** shows bridge messages from the most recent 250 system log entries.
- The displayed IPP address is for clients set up by hand.
- Existing UCI settings appear in the form on first use.

## Command-line setup

Set the model as listed in `/usr/share/iprint/models` and enter the printer's IPv4 address. For a network other than the UCI network `lan`, also set `iprint.main.interface`.

```sh
uci set iprint.main.model='HL-1210W'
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

For a printer on the router's USB port, set the connection instead of the address before `uci commit`:

```sh
uci set iprint.main.connection='usb'
uci set iprint.main.device='/dev/usb/lp0'
```

## Troubleshooting

- **Check the bridge from a Linux computer:** `ipptool -tv ipp://ROUTER_LAN_IP:8631/ipp/print get-printer-attributes.test`. The answer should list paper sizes, resolution and `image/pwg-raster`. Test with a one-page document before a longer job.
- **The IPP query works but phones can't find the printer:** check Avahi, client isolation and multicast DNS (UDP 5353).
- **The printer appears but a job aborts:** check that **Printer** shows **Connected**, open **View log**, and check the printer IP and port or the USB device.
- **The IPP server keeps restarting:** run `logread -e iprint-server`. The server refuses to start when it cannot read its printer attributes from `/var/run/iprint/printer.conf`, rather than answering clients with an empty printer.
- **A client finds the printer but never sends a job** (the log shows only `Get-Printer-Attributes`): turn on full logging, print again and read `logread -e iprint-server`. Level `1` logs connections and the renderer's job messages; level `2` logs every IPP request and response. Set it back to `0` afterwards.

  ```sh
  uci set iprint.main.verbose='2'
  uci commit iprint
  /etc/init.d/iprint restart
  ```

- **A Linux computer sends the job in the printer's own language** (the log shows a `1B252D…` header and the renderer fails): the computer's queue uses a Brother driver. Remove that queue and use the driverless one, for example `lpadmin -p NAME -E -v ipp://iprint-XXXXXXXX.local:8631/ipp/print -m everywhere`.

## What the bridge supports

- Monochrome, one-sided, 600 dpi, one copy, A4 and US Letter, with a 4.27 mm unprintable margin on every side, the printable area Brother uses for its monochrome lasers. Duplex models also print one-sided.
- Apple Raster and PWG Raster. A PDF must be rendered by the client first.
- One job at a time, up to 24 MiB per document, spooled in RAM.
- "Completed" means the data was delivered to the printer over TCP or to the USB device. The bridge doesn't read the printer's paper, toner or jam status.
- No scanning.

The server's routine messages are logged at `daemon.info`. It also serves `/usr/share/iprint/en.strings` as its `printer-strings-uri`, which Apple clients and CUPS fetch before printing.

## Supported models

The list contains the Brother models that the Brother iPrint&Scan app lists, that the brlaser driver supports, and that don't report AirPrint (Apple Raster) support. All of them use the same print language and margins. `tools/brother_models.py` regenerates `files/models`.
