#!/usr/bin/env python3
"""Tiny preview server so the finished promo can be watched and downloaded
straight from the browser.

Serves /home/user/Google-Video/promo with a landing page at "/" that embeds the
master video and offers a one-click download. Supports HTTP range requests so
the player can seek.
"""
from __future__ import annotations

import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path("/home/user/Google-Video/promo")
VIDEO = "The_Educators_Abdali_Campus_Cricket_2026_Promo.mp4"
PORT = 8000

INDEX = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Educators Abdali Campus — Cricket Tournament 2026 promo</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body { margin: 0; background: #08090c; color: #f4f5f7;
         font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }
  main { max-width: 1100px; margin: 0 auto; padding: 28px 20px 60px; }
  h1 { font-size: 20px; letter-spacing: .14em; text-transform: uppercase; color: #f0c862; margin: 0 0 6px; }
  p.sub { margin: 0 0 22px; color: #9aa2ad; font-size: 14px; }
  video { width: 100%; border-radius: 14px; background: #000; box-shadow: 0 24px 60px rgba(0,0,0,.6); }
  .row { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin-top: 20px; }
  a.btn { display: inline-block; padding: 13px 22px; border-radius: 999px; text-decoration: none;
          font-weight: 700; letter-spacing: .06em; text-transform: uppercase; font-size: 13px; }
  a.primary { background: linear-gradient(135deg,#ffe38a,#e0a92c); color: #221701; }
  a.ghost { border: 1px solid #2b3038; color: #dfe4ea; }
  a.btn:hover { filter: brightness(1.08); }
  dl { display: grid; grid-template-columns: max-content 1fr; gap: 6px 18px; margin: 26px 0 0;
       font-size: 13.5px; color: #b9c0ca; }
  dt { color: #6f7783; }
</style>
</head>
<body>
<main>
  <h1>The Educators Abdali Campus</h1>
  <p class="sub">Inter-House Cricket Tournament 2026 — 60-second cinematic promo</p>
  <video src="/__VIDEO__" controls autoplay playsinline preload="metadata"></video>
  <div class="row">
    <a class="btn primary" href="/__VIDEO__?download=1" download>Download MP4 (43 MB)</a>
    <a class="btn ghost" href="/__VIDEO__" target="_blank" rel="noopener">Open raw file</a>
    <a class="btn ghost" href="/poster.jpg" target="_blank" rel="noopener">Poster / thumbnail</a>
  </div>
  <dl>
    <dt>Duration</dt><dd>00:60.00 exactly</dd>
    <dt>Frame</dt><dd>1920 × 1080, 16:9, 30 fps</dd>
    <dt>Video</dt><dd>H.264 High, 5.6 Mb/s, yuv420p, BT.709</dd>
    <dt>Audio</dt><dd>AAC 320 kb/s, 48 kHz stereo, −14.8 dB RMS</dd>
    <dt>Files</dt><dd>/promo/__VIDEO__ &nbsp;·&nbsp; /promo/poster.jpg</dd>
  </dl>
</main>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # quieter logs
        pass

    def _send(self, code: int, ctype: str, body: bytes, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Accept-Ranges", "bytes")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            body = INDEX.replace("__VIDEO__", VIDEO).encode()
            self._send(200, "text/html; charset=utf-8", body)
            return

        name = path.lstrip("/")
        target = (ROOT / name).resolve()
        if not str(target).startswith(str(ROOT)) or not target.is_file():
            self._send(404, "text/plain; charset=utf-8", b"not found")
            return

        size = target.stat().st_size
        ctype = "video/mp4" if target.suffix == ".mp4" else "image/jpeg" if target.suffix in (".jpg", ".jpeg") else "application/octet-stream"
        extra = {}
        if target.suffix == ".mp4":
            extra["Content-Disposition"] = f'attachment; filename="{target.name}"' if "download=1" in self.path else f'inline; filename="{target.name}"'

        rng = self.headers.get("Range")
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)", rng)
            if m:
                start = int(m.group(1)) if m.group(1) else 0
                end = int(m.group(2)) if m.group(2) else size - 1
                end = min(end, size - 1)
                length = max(end - start + 1, 0)
                with open(target, "rb") as fh:
                    fh.seek(start)
                    chunk = fh.read(length)
                self.send_response(206)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(len(chunk)))
                self.send_header("Accept-Ranges", "bytes")
                for k, v in extra.items():
                    self.send_header(k, v)
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(chunk)
                return

        with open(target, "rb") as fh:
            data = fh.read()
        self._send(200, ctype, data, extra)


if __name__ == "__main__":
    os.chdir(ROOT)
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"serving {ROOT} on http://0.0.0.0:{PORT}", flush=True)
    srv.serve_forever()
