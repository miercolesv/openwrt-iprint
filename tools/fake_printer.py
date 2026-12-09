"""Stand-in for the printer's raw TCP port: save every connection's bytes to OUTDIR/job-N.prn.

Usage: fake_printer.py PORT OUTDIR
"""
import socket
import sys
from pathlib import Path

port, outdir = int(sys.argv[1]), Path(sys.argv[2])
outdir.mkdir(parents=True, exist_ok=True)
with socket.create_server(("127.0.0.1", port)) as server:
    n = 0
    while True:
        conn, _ = server.accept()
        n += 1
        with conn:
            data = b"".join(iter(lambda: conn.recv(65536), b""))
        (outdir / f"job-{n}.prn").write_bytes(data)
        print(f"job-{n}.prn {len(data)} bytes", flush=True)
