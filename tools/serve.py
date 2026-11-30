#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地媒体服务：只在本机验证时用。

卡里 QS_ART_BASES 的第一项指向 http://127.0.0.1:8791/<slug>/...，
图还没推 GitHub 时，用这个服务把 media-repo 目录发出去，链路就能完整跑通。

    python tools/serve.py --port 8791

浏览器直接打开 http://127.0.0.1:8791/qunxing-zhixia/manifest.json 可以自查。
"""

import argparse
import os
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

sys.stdout.reconfigure(encoding="utf-8")


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".webp": "image/webp",
        ".json": "application/json; charset=utf-8",
    }

    def end_headers(self):
        # 卡跑在酒馆的沙盒 iframe 里，跨源取图必须带 CORS 头
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.address_string(), fmt % args))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8791)
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    print(f"serving {root} at http://127.0.0.1:{a.port}/")
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), partial(Handler, directory=root))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    print("stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
