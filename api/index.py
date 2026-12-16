import os
import sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import engine  # noqa: E402
import services as S  # noqa: E402
import web  # noqa: E402

PAGES = {"karthik": web.karthik, "family": web.family, "anand": web.anand, "": web.home}


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0].strip("/").removeprefix("api/index").strip("/")
        try:
            if path == "api/tick" or self.path.startswith("/api/tick"):
                body, ctype = engine.tick(), "text/plain"
            elif path == "health":
                body, ctype = "ok", "text/plain"
            elif path in PAGES:
                S.init_db(); body, ctype = PAGES[path](), "text/html"
            else:
                self.send_response(404); self.end_headers(); return
            code = 200
        except Exception as ex:  # surface the error instead of a blank 500
            S.log("request failed: %s" % ex)
            body, ctype, code = "error", "text/plain", 500
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body.encode())
