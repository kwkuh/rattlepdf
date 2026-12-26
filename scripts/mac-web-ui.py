#!/usr/bin/env python3
"""
Localhost Web UI wrapper for macOS Apple Silicon.
Serves src/assets/index.html on http://127.0.0.1:7070 and delegates every PDF operation
to the native macOS arm64 Rattle binary (~/.local/bin/rattlepdf).
(On Linux x86-64, ./rattlepdf serves the Web UI directly with zero external runtime.)
"""
import http.server
import os
import subprocess
import sys
import tempfile
import urllib.parse

REPO_DIR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
HTML_PATH = os.path.join(REPO_DIR, "src", "assets", "index.html")
RATTLEPDF_BIN = os.environ.get("RATTLEPDF_BIN", os.path.expanduser("~/.local/bin/rattlepdf"))
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 7070


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        sys.stderr.write(f"[rattlepdf-ui] {self.address_string()} - {fmt % args}\n")

    def _send(self, code: int, ctype: str, body: bytes, receipt=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if receipt:
            clean = receipt.replace("\r", " ").replace("\n", " | ").strip()
            self.send_header("X-Rattle-Receipt", clean)
        self.end_headers()
        self.wfile.write(body)

    def do_HEAD(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            size = os.path.getsize(HTML_PATH)
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(size))
            self.end_headers()
            return
        self.send_response(404)
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            with open(HTML_PATH, "rb") as f:
                self._send(200, "text/html; charset=utf-8", f.read())
            return
        if parsed.path == "/api/health":
            self._send(200, "application/json", b'{"status":"ok","engine":"rattlepdf-macos-arm64","version":"0.1.0"}')
            return
        self._send(404, "text/plain; charset=utf-8", b"Not Found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 64 * 1024 * 1024:
            self._send(400, "text/plain; charset=utf-8", b"Invalid body size")
            return
        body = self.rfile.read(length)

        with tempfile.TemporaryDirectory() as td:
            in_pdf = os.path.join(td, "in.pdf")
            out_pdf = os.path.join(td, "out.pdf")

            if parsed.path == "/api/inspect":
                with open(in_pdf, "wb") as f:
                    f.write(body)
                res = subprocess.run([RATTLEPDF_BIN, "info", in_pdf], capture_output=True)
                if res.returncode != 0:
                    self._send(400, "text/plain; charset=utf-8", res.stderr or res.stdout)
                else:
                    self._send(200, "text/plain; charset=utf-8", res.stdout)
                return

            if parsed.path == "/api/redact":
                raw_terms = qs.get("terms", [""])[0]
                terms = [t.strip() for t in raw_terms.splitlines() if t.strip()]
                if not terms:
                    self._send(400, "text/plain; charset=utf-8", b"Provide at least one term")
                    return
                with open(in_pdf, "wb") as f:
                    f.write(body)
                res = subprocess.run([RATTLEPDF_BIN, "redact", in_pdf, out_pdf, *terms], capture_output=True)
                if res.returncode != 0:
                    self._send(400, "text/plain; charset=utf-8", res.stderr or res.stdout)
                else:
                    self._send(200, "application/pdf", open(out_pdf, "rb").read(), res.stdout.decode(errors="replace"))
                return

            if parsed.path == "/api/sanitize":
                with open(in_pdf, "wb") as f:
                    f.write(body)
                res = subprocess.run([RATTLEPDF_BIN, "sanitize", in_pdf, out_pdf], capture_output=True)
                if res.returncode != 0:
                    self._send(400, "text/plain; charset=utf-8", res.stderr or res.stdout)
                else:
                    self._send(200, "application/pdf", open(out_pdf, "rb").read(), res.stdout.decode(errors="replace"))
                return

            if parsed.path == "/api/split":
                pages = qs.get("pages", ["1"])[0]
                with open(in_pdf, "wb") as f:
                    f.write(body)
                res = subprocess.run([RATTLEPDF_BIN, "split", in_pdf, pages, out_pdf], capture_output=True)
                if res.returncode != 0:
                    self._send(400, "text/plain; charset=utf-8", res.stderr or res.stdout)
                else:
                    self._send(200, "application/pdf", open(out_pdf, "rb").read(), res.stdout.decode(errors="replace"))
                return

            if parsed.path == "/api/rotate":
                deg = qs.get("deg", ["90"])[0]
                pages = qs.get("pages", ["all"])[0]
                with open(in_pdf, "wb") as f:
                    f.write(body)
                res = subprocess.run([RATTLEPDF_BIN, "rotate", in_pdf, deg, out_pdf, pages], capture_output=True)
                if res.returncode != 0:
                    self._send(400, "text/plain; charset=utf-8", res.stderr or res.stdout)
                else:
                    self._send(200, "application/pdf", open(out_pdf, "rb").read(), res.stdout.decode(errors="replace"))
                return

            if parsed.path == "/api/merge":
                sizes_hdr = self.headers.get("X-File-Sizes", "")
                sizes = [int(x.strip()) for x in sizes_hdr.split(",") if x.strip().isdigit()]
                if len(sizes) < 2 or sum(sizes) != len(body):
                    self._send(400, "text/plain; charset=utf-8", b"Need >= 2 PDF files with matching X-File-Sizes")
                    return
                paths = []
                off = 0
                for idx, sz in enumerate(sizes):
                    p = os.path.join(td, f"part_{idx}.pdf")
                    with open(p, "wb") as f:
                        f.write(body[off : off + sz])
                    paths.append(p)
                    off += sz
                res = subprocess.run([RATTLEPDF_BIN, "merge", out_pdf, *paths], capture_output=True)
                if res.returncode != 0:
                    self._send(400, "text/plain; charset=utf-8", res.stderr or res.stdout)
                else:
                    self._send(200, "application/pdf", open(out_pdf, "rb").read(), res.stdout.decode(errors="replace"))
                return

        self._send(404, "text/plain; charset=utf-8", b"Unknown API route")


if __name__ == "__main__":
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"RattlePDF offline Web UI listening at http://127.0.0.1:{PORT}", flush=True)
    print(f"Engine: {RATTLEPDF_BIN} (native macOS arm64)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
