"""Submit matching Letter pages to a real IPP endpoint and capture TCP output."""
import argparse
import os
from pathlib import Path
import re
import shlex
import socket
import subprocess
import tempfile
import time

fixtures = Path(__file__).resolve().parent
parser = argparse.ArgumentParser()
parser.add_argument("root", type=Path, help="native build root or extracted APK")
parser.add_argument("--ipptool", default="ipptool")
parser.add_argument("--emulator", help="e.g. 'qemu-aarch64 -L /path/to/musl/sysroot'")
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


def submit(kind):
    reply = check(f"""OPERATION Print-Job
{common}
ATTR mimeMediaType document-format $filetype
FILE $filename
STATUS successful-ok
EXPECT job-id""", "submit", ["-d", f"filetype={mimes[kind]}", "-f", fixtures / ("square." + kind)])
    return int(re.search(r"job-id \(integer\) = (\d+)", reply).group(1))


def state(job, expected):
    check(f"""OPERATION Get-Job-Attributes
{common}
ATTR integer job-id {job}
STATUS successful-ok
EXPECT job-state WITH-VALUE {expected} REPEAT-NO-MATCH
REPEAT-LIMIT 10""", "state")


mimes = {"urf": "image/urf", "pwg": "image/pwg-raster"}
with tempfile.TemporaryDirectory() as location, socket.create_server(("127.0.0.1", 0)) as sink:
    tmp = Path(location)
    sink.settimeout(8)
    with socket.socket() as port_finder:
        port_finder.bind(("127.0.0.1", 0))
        port = port_finder.getsockname()[1]
    uri = f"ipp://127.0.0.1:{port}/ipp/print"
    renderer = binaries / "hl1210w"
    if emulator:
        wrapper = tmp / "render"
        wrapper.write_text("#!/bin/sh\nexec " + shlex.join([*emulator, str(renderer)]) + ' "$@"\n')
        wrapper.chmod(0o755)
        renderer = wrapper
    spool = tmp / "spool"
    spool.mkdir()
    proc = subprocess.Popen([*emulator, binaries / "server", "-n", "127.0.0.1", "-p", str(port),
                             "-r", "off", "--no-web-forms", "-a", root / "usr/share/iprint/hl1210w.conf",
                             "-d", spool, "-c", renderer, "-D", f"socket://127.0.0.1:{sink.getsockname()[1]}",
                             "Test HL-1210W"],
                            env=dict(os.environ, IPRINT_UUID="46d79a20-3288-45df-af6c-edb6ad47e7fa"))
    try:
        for i in range(100):
            if proc.poll() is not None:
                raise RuntimeError("Server exited during startup")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=.1):
                    break
            except OSError:
                time.sleep(.05)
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
        sink.close()
        state(submit("pwg"), 8)  # aborted
        assert not list(spool.iterdir()), "Job files leaked"
        print(f"PASS: URF/PWG ({len(pages[0])} identical bytes), media selection, offline failure, spool cleanup")
    finally:
        proc.terminate()
        proc.wait(timeout=5)
