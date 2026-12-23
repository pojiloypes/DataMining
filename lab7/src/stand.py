"""Локальное зеркало 12 товаров ЛР4 и подготовленные отказы. Не новый источник данных."""
import csv
import gzip
import hashlib
import json
import threading
import time
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs


def start():
    path = Path(__file__).resolve().parents[2] / "lab4/no_code/no_code_res.com.csv"
    with path.open(encoding="utf-8-sig") as file:
        products = [dict(name=r["name"], price=r["price"], link=r["url"], image=r["Image"]) for r in csv.DictReader(file)]
    counters = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def do_GET(self):
            path = urlparse(self.path).path
            query = parse_qs(urlparse(self.path).query)
            headers, status = {}, 200
            time.sleep(.03)
            if path == "/robots.txt":
                body = "User-agent: *\nCrawl-delay: 1\nDisallow: /private\nSitemap: /sitemap.json\n"
            elif path == "/sitemap.json":
                body = json.dumps([{"path": "/catalog?page="+str(i), "lastmod":"2026-01-01"} for i in [1,2,3]])
            elif path == "/api":
                body = json.dumps(products)
                headers["Content-Type"] = "application/json"
            elif path == "/catalog":
                number = int(query.get("page",[1])[0])
                part = products[(number-1)*4:number*4]
                body = "<html><body>" + "".join(
                    '<div class="product-item"><span class="product-name">'+p['name']+'</span>'
                    '<span class="product-price">'+p['price']+'</span><a class="product-link" href="'+p['link']+'">item</a>'
                    '<img class="product-image" data-src="'+p['image']+'"></div>' for p in part) + "</body></html>"
            elif path == "/missing":
                body = '<html><body><h1>Loading products</h1>' + ' ' * 300 + '</body></html>'
            elif path == "/blocked":
                body = "<html><body>Access denied. CAPTCHA</body></html>"
            elif path in ["/flaky", "/circuit"]:
                counters[path] = counters.get(path,0) + 1
                status = 503 if counters[path] <= 2 else 200
                body = "Temporary failure" if status == 503 else "Recovered " + "x"*300
            elif path in ["/ra-number", "/ra-date", "/ra-none"]:
                counters[path] = counters.get(path,0)+1
                status = 429 if counters[path] == 1 else 200
                body = "Slow down" if status==429 else "Recovered " + "x"*300
                if status==429 and path!="/ra-none":
                    headers["Retry-After"] = "1" if path=="/ra-number" else format_datetime(datetime.now(timezone.utc)+timedelta(seconds=2),usegmt=True)
            elif path in ["/401","/403","/404"]:
                status=int(path[1:]); body="Authentication required" if status==401 else "Forbidden" if status==403 else "Not found"
            else:
                body = "Healthy " + "x"*300
            data = body.encode()
            if path=="/catalog":
                etag = '"'+hashlib.sha256(data).hexdigest()+'"'
                headers.update(ETag=etag, **{"Last-Modified":"Thu, 01 Jan 2026 00:00:00 GMT"})
                if self.headers.get("If-None-Match")==etag or self.headers.get("If-Modified-Since")==headers["Last-Modified"]:
                    status=304;data=b""
            if data and "gzip" in self.headers.get("Accept-Encoding",""):
                data=gzip.compress(data); headers["Content-Encoding"]="gzip"
            self.send_response(status)
            self.send_header("Content-Type",headers.pop("Content-Type","text/html; charset=utf-8"))
            self.send_header("Content-Length",str(len(data)))
            for k,v in headers.items(): self.send_header(k,v)
            self.end_headers(); self.wfile.write(data)

    server = ThreadingHTTPServer(("127.0.0.1",0),Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, "http://127.0.0.1:"+str(server.server_port)
