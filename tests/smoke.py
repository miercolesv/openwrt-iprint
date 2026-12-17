"""Submit matching Letter pages to a real IPP endpoint and capture TCP output."""
import argparse
import os
from pathlib import Path
import re
import shlex
import socket
import struct
import subprocess
import tempfile
import time
import urllib.request

fixtures = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("root", type=Path, help="native build root or extracted APK")
parser.add_argument("--ipptool", default="ipptool")
parser.add_argument("--emulator", help="e.g. 'qemu-aarch64 -L /path/to/musl/sysroot'")
parser.add_argument("--brdecode", type=Path, default=fixtures.parent / "build/brdecode",
                    help="brdecode built by scripts/build native")
args = parser.parse_args()
root = args.root.resolve()
binaries = root / "usr/libexec/iprint"
emulator = shlex.split(args.emulator or "")


def check(test, name, extra=()):
    desc = tmp / (name + ".test")
    desc.write_text("{\n" + test + "\n}\n")
    return subprocess.check_output(
        [args.ipptool, "-tv", *extra, uri, desc], text=True, timeout=15
    )


common = """GROUP operation-attributes-tag
ATTR charset attributes-charset utf-8
ATTR naturalLanguage attributes-natural-language en
ATTR uri printer-uri $uri"""


def submit(kind, path=None):
    reply = check(f"""OPERATION Print-Job
{common}
ATTR mimeMediaType document-format $filetype
FILE $filename
STATUS successful-ok
EXPECT job-id""", "submit", ["-d", f"filetype={mimes[kind]}", "-f", path or fixtures / ("square." + kind)])
    return int(re.search(r"job-id \(integer\) = (\d+)", reply).group(1))


def state(job, expected):
    try:
        wait_state(job, expected)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        raise AssertionError(f"Job {job} did not reach job-state {expected}") from None


def wait_state(job, expected):
    check(f"""OPERATION Get-Job-Attributes
{common}
ATTR integer job-id {job}
STATUS successful-ok
EXPECT job-state WITH-VALUE {expected} REPEAT-NO-MATCH
REPEAT-LIMIT 10""", "state")


def make_pwg(path, width, height, box):
    """Write a one-page 600 dpi sGray PWG raster, white with box (x0, y0, x1, y1) black."""
    header = bytearray((fixtures / "square.pwg").read_bytes()[:1800])
    struct.pack_into(">2I", header, 356, width * 72 // 600, height * 72 // 600)
    struct.pack_into(">2I", header, 376, width, height)
    struct.pack_into(">I", header, 396, width)

    def runs(value, count):
        out = bytearray()
        while count:
            n = min(count, 128)
            out += bytes([n - 1, value])
            count -= n
        return out

    x0, y0, x1, y1 = box
    inked = runs(0xff, x0) + runs(0, x1 - x0 + 1) + b"\x80"
    body = bytearray()
    for first, last, line in [(0, y0 - 1, b"\x80"), (y0, y1, inked), (y1 + 1, height - 1, b"\x80")]:
        count = last - first + 1
        while count > 0:
            n = min(count, 256)
            body += bytes([n - 1]) + line
            count -= n
    path.write_bytes(bytes(header) + body)


def pwg_ink(path):
    """Return the sheet size and ink bounding box of a one-page 8-bit sGray PWG raster."""
    data = path.read_bytes()
    assert data[:4] == b"RaS2"
    width, height, _, _, bpp = struct.unpack(">5I", data[376:396])
    assert bpp == 8
    pos, y, box = 1800, 0, None
    while y < height:
        repeat = data[pos] + 1
        pos += 1
        row = bytearray()
        while len(row) < width:
            n = data[pos]
            pos += 1
            if n == 128:
                row.extend(b"\xff" * (width - len(row)))
            elif n > 128:
                row.extend(data[pos:pos + 257 - n])
                pos += 257 - n
            else:
                row.extend(data[pos:pos + 1] * (n + 1))
                pos += 1
        ink = [x for x, v in enumerate(row) if v < 248]  # darkest dither threshold
        if ink:
            x0, x1 = min(ink), max(ink)
            box = (x0, y, x1, y + repeat - 1) if box is None else (
                min(box[0], x0), box[1], max(box[2], x1), y + repeat - 1)
        y += repeat
    return width, height, box


def pbm_ink(path):
    """Return the size and ink bounding box of a P4 image (most significant bit leftmost)."""
    magic, width, height, pixels = path.read_bytes().split(maxsplit=3)
    assert magic == b"P4"
    width, height = int(width), int(height)
    stride = (width + 7) // 8
    rows = [pixels[y * stride:(y + 1) * stride] for y in range(height)]
    inked = [y for y, row in enumerate(rows) if any(row)]
    x0 = min(8 * i + 8 - b.bit_length()
             for y in inked for i, b in enumerate(rows[y]) if b)
    x1 = max(8 * i + 8 - (b & -b).bit_length()
             for y in inked for i, b in enumerate(rows[y]) if b)
    return width, height, (x0, inked[0], x1, inked[-1])


def margins():
    """Return the advertised default margins in 600 dpi dots."""
    reply = check(f"""OPERATION Get-Printer-Attributes
{common}
ATTR keyword requested-attributes media-col-default
STATUS successful-ok""", "margins")
    return {side: round(int(re.search(rf"media-{side}-margin=(\d+)", reply).group(1)) * 600 / 2540)
            for side in ("top", "bottom", "left", "right")}


def placement(data, m):
    """Check that the printer data is the sheet cropped to the advertised margins."""
    (tmp / "page.prn").write_bytes(data)
    subprocess.run([args.brdecode, tmp / "page.prn", tmp / "page"], check=True,
                   stderr=subprocess.DEVNULL)
    sheet_w, sheet_h, sheet_box = pwg_ink(fixtures / "square.pwg")
    width, height, box = pbm_ink(tmp / "page-1.pbm")
    assert height == sheet_h - m["top"] - m["bottom"], f"{height} rows printed"
    assert width == (sheet_w - m["left"] - m["right"] + 7) // 8 * 8, f"{width} columns printed"
    expected = (sheet_box[0] - m["left"], sheet_box[1] - m["top"],
                sheet_box[2] - m["left"], sheet_box[3] - m["top"])
    # Ordered dithering can leave up to three edge dots of a gray area blank.
    assert all(abs(a - b) <= 3 for a, b in zip(box, expected)), \
        f"Square printed at {box}, expected {expected}"


def start_server(device_uri):
    """Start the IPP server on a free port, sending print data to device_uri."""
    global port, uri
    with socket.socket() as port_finder:
        port_finder.bind(("127.0.0.1", 0))
        port = port_finder.getsockname()[1]
    uri = f"ipp://127.0.0.1:{port}/ipp/print"
    server = subprocess.Popen([*emulator, binaries / "iprint-server", "-n", "127.0.0.1", "-p", str(port),
                               "-r", "off", "--no-web-forms", "-a", conf, "-d", spool, "-c", renderer,
                               "-S", root / "usr/share/iprint/en.strings",
                               "-D", device_uri, "Test HL-1210W"],
                              env=dict(os.environ, IPRINT_UUID="46d79a20-3288-45df-af6c-edb6ad47e7fa"))
    for i in range(100):
        if server.poll() is not None:
            raise RuntimeError("Server exited during startup")
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=.1):
                return server
        except OSError:
            time.sleep(.05)
    raise RuntimeError("Server did not start")


def stop_server(server):
    server.terminate()
    server.wait(timeout=5)


mimes = {"urf": "image/urf", "pwg": "image/pwg-raster"}
with tempfile.TemporaryDirectory() as location, socket.create_server(("127.0.0.1", 0)) as sink:
    tmp = Path(location)
    sink.settimeout(8)
    # The init script fills in the configured model the same way.
    conf = tmp / "printer.conf"
    conf.write_text((root / "usr/share/iprint/printer.conf").read_text().replace("@MODEL@", "HL-1210W"))
    renderer = binaries / "rastertobrother"
    if emulator:
        wrapper = tmp / "render"
        wrapper.write_text("#!/bin/sh\nexec " + shlex.join([*emulator, str(renderer)]) + ' "$@"\n')
        wrapper.chmod(0o755)
        renderer = wrapper
    spool = tmp / "spool"
    spool.mkdir()
    # Without its attribute file the server would answer clients with an empty
    # printer, so it must refuse to start.
    (tmp / "empty.conf").write_text("")
    for bad in (tmp / "missing.conf", tmp / "empty.conf"):
        refused = subprocess.run([*emulator, binaries / "iprint-server", "-n", "127.0.0.1", "-p", "1",
                                  "-a", bad, "-d", spool, "-D", "file:///dev/null", "Test"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=30, text=True)
        assert refused.returncode != 0, f"Server started with {bad.name}"
        assert bad.name in refused.stderr, refused.stderr
    proc = start_server(f"socket://127.0.0.1:{sink.getsockname()[1]}")
    try:
        reply = check(f"""OPERATION Get-Printer-Attributes
{common}
ATTR keyword requested-attributes printer-make-and-model
STATUS successful-ok""", "model")
        assert "Brother HL-1210W (OpenWrt)" in reply, "Model not filled in"
        reply = check(f"""OPERATION Get-Printer-Attributes
{common}
ATTR keyword requested-attributes document-format-supported,media-supported,printer-resolution-supported
STATUS successful-ok
EXPECT document-format-supported WITH-VALUE image/pwg-raster
EXPECT media-supported
EXPECT printer-resolution-supported""", "capabilities")
        # Apple clients fetch printer-strings-uri before printing.
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/en.strings", timeout=5) as page:
            assert b'"media-type.stationery"' in page.read(), "Strings file not served"
        for width, height in [(21000, 29700), (21590, 27940)]:
            check(f"""OPERATION Validate-Job
{common}
ATTR mimeMediaType document-format image/urf
ATTR boolean ipp-attribute-fidelity true
GROUP job-attributes-tag
ATTR collection media-col {{
 MEMBER collection media-size {{
  MEMBER integer x-dimension {width}
  MEMBER integer y-dimension {height}
 }}
}}
STATUS successful-ok""", "validate")
        pages = []
        for kind in mimes:
            job = submit(kind)
            conn, _ = sink.accept()
            with conn:
                conn.settimeout(8)
                data = b"".join(iter(lambda: conn.recv(65536), b""))
            state(job, 9)  # completed
            assert b"@PJL SET PAPER = LETTER" in data and b"\x1b*b1030m" in data and b"@PJL EOJ" in data
            pages.append(data)
        assert pages[0] == pages[1], "Different printer bytes for identical source pages"
        placement(pages[0], margins())
        # Android's print service rounds the page down a few dots (A4 as
        # 4960x7012); it must still print on A4 at the same position.
        android = tmp / "android.pwg"
        make_pwg(android, 4960, 7012, (1000, 1500, 1999, 2499))
        job = submit("pwg", android)
        conn, _ = sink.accept()
        with conn:
            conn.settimeout(8)
            data = b"".join(iter(lambda: conn.recv(65536), b""))
        state(job, 9)  # completed
        assert b"@PJL SET PAPER = A4" in data, "Short A4 page not printed as A4"
        (tmp / "android.prn").write_bytes(data)
        subprocess.run([args.brdecode, tmp / "android.prn", tmp / "android"], check=True,
                       stderr=subprocess.DEVNULL)
        width, height, box = pbm_ink(tmp / "android-1.pbm")
        m = margins()
        assert height == 7016 - m["top"] - m["bottom"], f"{height} rows printed for A4"
        expected = (1000 - m["left"], 1500 - m["top"], 1999 - m["left"], 2499 - m["top"])
        assert all(abs(a - b) <= 3 for a, b in zip(box, expected)), \
            f"Square printed at {box}, expected {expected}"
        sink.close()
        state(submit("pwg"), 8)  # aborted
        assert not list(spool.iterdir()), "Job files leaked"
        stop_server(proc)

        # USB printers: the device must be an existing character device.
        proc = start_server("file:///dev/null")
        state(submit("pwg"), 9)  # completed
        stop_server(proc)
        missing = tmp / "lp0"
        proc = start_server(f"file://{missing}")
        state(submit("pwg"), 8)  # aborted
        assert not missing.exists(), "Created a file in place of a missing printer device"
        assert not list(spool.iterdir()), "Job files leaked"
        print(f"PASS: URF/PWG ({len(pages[0])} identical bytes), media selection, margins and placement, short Android A4 page, "
              "offline failure, spool cleanup, USB device handling")
    finally:
        stop_server(proc)
