"""Check that the IPP server survives clients that hang up in the middle of a reply.

Starts the server from a native build or extracted package, sends many pipelined
Get-Printer-Attributes requests without reading the replies until the socket buffers
are full, then resets the connection so the server's next send fails with EPIPE.
The server must keep running: libcups ignores SIGPIPE in httpInitialize().

Usage: python3 tools/sigpipe_check.py build/native [--rounds N] [--pipeline N]
"""
import argparse
import os
import random
import signal
import socket
import struct
import subprocess
import tempfile
import time

parser = argparse.ArgumentParser()
parser.add_argument("root", help="native build root or extracted APK")
parser.add_argument("--rounds", type=int, default=3)
parser.add_argument("--pipeline", type=int, default=5000, help="requests sent per connection")
args = parser.parse_args()

port = random.randint(20000, 40000)
root = os.path.abspath(args.root)
binaries = f"{root}/usr/libexec/iprint"
server = subprocess.Popen(
    [f"{binaries}/iprint-server", "-n", "127.0.0.1", "-p", str(port), "-r", "off", "--no-web-forms",
     "-a", f"{root}/usr/share/iprint/printer.conf", "-d", tempfile.mkdtemp(),
     "-c", f"{binaries}/rastertobrother", "-D", "socket://127.0.0.1:9", "Test"],
    env=dict(os.environ, IPRINT_UUID="46d79a20-3288-45df-af6c-edb6ad47e7fa"),
    stderr=subprocess.DEVNULL,
    # Start with the default SIGPIPE action, as procd does; Python itself ignores it.
    preexec_fn=lambda: signal.signal(signal.SIGPIPE, signal.SIG_DFL))
time.sleep(0.5)


def attr(tag, name, value):
    return struct.pack(">BH", tag, len(name)) + name + struct.pack(">H", len(value)) + value


uri = f"ipp://127.0.0.1:{port}/ipp/print".encode()
body = (b"\x02\x00\x00\x0b" + struct.pack(">I", 1) + b"\x01"
        + attr(0x47, b"attributes-charset", b"utf-8")
        + attr(0x48, b"attributes-natural-language", b"en")
        + attr(0x45, b"printer-uri", uri) + b"\x03")
request = (f"POST /ipp/print HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n"
           f"Content-Type: application/ipp\r\nContent-Length: {len(body)}\r\n\r\n").encode() + body
try:
    for i in range(args.rounds):
        client = socket.socket()
        client.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 256)
        client.connect(("127.0.0.1", port))
        client.sendall(request * args.pipeline)
        time.sleep(1.5)  # let the server fill both socket buffers
        client.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
        client.close()  # reset: the server's next send fails
        time.sleep(0.2)
        if server.poll() is not None:
            raise SystemExit(f"FAIL: server exited with {server.returncode} after {i + 1} resets")
    print(f"PASS: server survived {args.rounds} connection resets during replies")
finally:
    if server.poll() is None:
        server.terminate()
        server.wait(timeout=5)
