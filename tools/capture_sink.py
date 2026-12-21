#!/usr/bin/env python3
"""Fake raw (port 9100 / "JetDirect") printer that saves every job to disk.

Point the Canon Windows driver in the VM at a "Standard TCP/IP Port", RAW,
host 10.0.2.2, port 9100 (QEMU user networking maps 10.0.2.2 to this host's
loopback). Every print job lands in captures/inbox/ and nothing is printed.

  uv run tools/capture_sink.py [--port 9100] [--outdir captures/inbox]

Each job is saved as <UTC timestamp>.prn plus a .json sidecar. Fill in the
sidecar's settings and test_image, then move the pair out of the inbox as
described in docs/captures/README.md. Standard library only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import socketserver
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        chunks = []
        while True:
            b = self.request.recv(1 << 16)
            if not b:
                break
            chunks.append(b)
        data = b"".join(chunks)
        if not data:
            return
        now = dt.datetime.now(dt.UTC)
        stem = now.strftime("%Y%m%dT%H%M%S_%fZ")
        out: Path = self.server.outdir  # type: ignore[attr-defined]
        (out / f"{stem}.prn").write_bytes(data)
        meta = {
            "received_utc": now.isoformat(),
            "peer": self.client_address[0],
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "source": "canon-windows-driver",
            "settings": {},
            "test_image": None,
            "notes": "",
        }
        (out / f"{stem}.json").write_text(json.dumps(meta, indent=2) + "\n")
        print(f"[{now:%H:%M:%S}] saved {stem}.prn ({len(data):,} bytes) from {meta['peer']}",
              flush=True)


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=9100)
    ap.add_argument("--outdir", type=Path, default=ROOT / "captures" / "inbox")
    ns = ap.parse_args()
    ns.outdir.mkdir(parents=True, exist_ok=True)
    with Server((ns.bind, ns.port), Handler) as srv:
        srv.outdir = ns.outdir  # type: ignore[attr-defined]
        print(f"capture sink listening on {ns.bind}:{ns.port}, saving to {ns.outdir}", flush=True)
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
