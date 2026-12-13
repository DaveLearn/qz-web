#!/usr/bin/env python3
"""Development server for build/web.

Like `python -m http.server`, but sends Cache-Control: no-cache so a rebuilt
engine or page is never served stale, and makes sure .wasm goes out as
application/wasm (needed for streaming compilation). Production hosting:
see web/README.md.
"""
import functools
import http.server
import sys

class Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                      ".wasm": "application/wasm", ".js": "text/javascript", ".mjs": "text/javascript", ".pk3": "application/octet-stream",
                      ".wad": "application/octet-stream"}

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    root = sys.argv[2] if len(sys.argv) > 2 else "build/web"
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=root))
    print(f"Serving {root} on http://localhost:{port}/")
    server.serve_forever()
