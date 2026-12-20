"""Chạy bản web trên máy: python web/tools/chay_web.py  (rồi mở http://localhost:8506)

Giống `python -m http.server`, nhưng bảo trình duyệt không giữ bản cũ của file (Cache-Control: no-store),
để sửa CSS / JS xong tải lại trang là thấy ngay.
"""

import argparse
import functools
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WEB_DIR = Path(__file__).resolve().parent.parent


class NoCacheHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def main():
    parser = argparse.ArgumentParser(description="Chạy bản web Hand Magic trên máy")
    parser.add_argument("--port", type=int, default=8506)
    args = parser.parse_args()
    handler = functools.partial(NoCacheHandler, directory=str(WEB_DIR))
    server = ThreadingHTTPServer(("127.0.0.1", args.port), handler)
    print(f"Mở http://localhost:{args.port}  (Ctrl+C để dừng)")
    server.serve_forever()


if __name__ == "__main__":
    main()
