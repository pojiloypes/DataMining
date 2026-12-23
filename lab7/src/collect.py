import argparse
import gzip
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

from limiter import RateLimiter, AdaptiveThrottle
from retry import classify, retry_delay
from breaker import CircuitBreaker
from detector import inspect_response, save_incident
from observability import Log, ROOT

UA = "lab7-student/1.0 (educational use; contact: tyver9@gmail.com)"
URL = "https://www.scrapingcourse.com/javascript-rendering"
API = "https://www.scrapingcourse.com/ajax/products/json"
ROBOT_DELAYS = {}
EXTRACT = """els => els.map(el => {
    const name = el.querySelector('.product-name');
    const price = el.querySelector('.product-price');
    const link = el.querySelector('a.product-link');
    const image = el.querySelector('img.product-image');
    return {name: name ? name.textContent.trim() : '', price: price ? price.textContent.trim() : '',
            link: link ? link.href : '', image: image ? image.src : ''};
})"""


class Client:
    def __init__(self, label, polite=True, compressed=False):
        self.log = Log(label)
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": UA, "Accept-Encoding": "gzip" if compressed else "identity"})
        self.polite = polite
        self.domains = {}
        self.blocked = set()

    def domain(self, url):
        host = urlparse(url).hostname
        if host not in self.domains:
            self.domains[host] = dict(limiter=RateLimiter(2,1,.25), throttle=AdaptiveThrottle(),
                                      breaker=CircuitBreaker(2,2), delay=ROBOT_DELAYS.get(host,0), last=0)
        return host, self.domains[host]

    def pace(self, url, deadline):
        host,d = self.domain(url)
        if host in self.blocked:
            self.log.event("blocked_skip",host=host,url=url,error="domain stopped")
            return False
        before = d["breaker"].state
        if self.polite and not d["breaker"].allow():
            self.log.event("breaker_skip",host=host,url=url,state="open")
            return False
        if before != d["breaker"].state:
            self.log.event("breaker_probe",host=host,url=url,state="half-open")
        if self.polite:
            d["limiter"].acquire()
            wait=max(d["delay"],d["throttle"].delay)-(time.monotonic()-d["last"])
            if time.monotonic()+max(0,wait)>deadline: return False
            if wait>0: time.sleep(wait)
        if time.monotonic()>=deadline: return False
        d["last"]=time.monotonic()
        return True

    def result(self,url,status,ms):
        host,d=self.domain(url)
        if self.polite:
            d["throttle"].observe(ms/1000,status)
            previous=d["breaker"].state
            d["breaker"].record(status is not None and status < 500 and status!=429)
            if d["breaker"].state=="open" and previous!="open":
                self.log.event("breaker_open",host=host,url=url,status=status,state="open")

    def get(self,url,headers=None,budget=15,attempts=3):
        deadline=time.monotonic()+budget
        attempts=attempts if self.polite else 1
        for attempt in range(1,attempts+1):
            if not self.pace(url,deadline): return None
            host,_=self.domain(url)
            started=time.monotonic()
            response,error=None,None
            try:
                response=self.session.get(url,headers=headers,timeout=max(.05,min(8,deadline-time.monotonic())),stream=True)
                raw=response.raw.read(decode_content=False)
                response._content=gzip.decompress(raw) if response.headers.get("Content-Encoding")=="gzip" else raw
                response.encoding="utf-8"
                size=len(raw)
                category,retryable=classify(response.status_code)
            except requests.RequestException as exc:
                error=type(exc).__name__;size=0
                category,retryable=classify(None,exc)
                retryable=isinstance(exc,(requests.Timeout,requests.ConnectionError))
            ms=(time.monotonic()-started)*1000
            status=response.status_code if response is not None else None
            self.result(url,status,ms)
            wait,source=retry_delay(response,attempt-1) if retryable else (0,"none")
            will_retry=retryable and attempt<attempts and self.polite
            if will_retry and time.monotonic()+wait>=deadline:
                will_retry=False;source="budget_exhausted"
            self.log.event("request",host=host,url=url,status=status,ms=ms,attempt=attempt,bytes=size,
                           error=error,category=category,delay=wait if will_retry else 0,delay_source=source)
            if response is not None and status!=304 and (status==403 or "text/html" in response.headers.get("Content-Type","")):
                verdict,signals=inspect_response(status,response.text)
                if verdict=="block":
                    self.blocked.add(host)
                    save_incident(self.log,url,status,response.text,dict(response.headers))
                    return response
            if not will_retry: return response
            time.sleep(wait)  # Retry-After не сокращается; если не хватает бюджета — повтор отменяется.
        return response

    def robots(self,base,paths):
        response=self.get(base+"/robots.txt")
        parser=RobotFileParser()
        status=response.status_code if response is not None else None
        if status==200: parser.parse(response.text.splitlines())
        elif status==404: parser.parse([])
        else: raise RuntimeError("Не удалось проверить robots.txt: "+base)
        rate=parser.request_rate(UA)
        delay=parser.crawl_delay(UA) or 0
        if rate: delay=max(delay,rate.seconds/rate.requests)
        _,domain=self.domain(base)
        domain["delay"]=delay
        ROBOT_DELAYS[urlparse(base).hostname]=delay
        allowed={path:parser.can_fetch(UA,base+path) for path in paths}
        report=dict(base=base,status=status,can_fetch=allowed,crawl_delay=parser.crawl_delay(UA),
                    request_rate=None if rate is None else dict(requests=rate.requests,seconds=rate.seconds),sitemaps=parser.site_maps() or [])
        self.log.event("robots",host=urlparse(base).hostname,url=base+"/robots.txt",status=status,details=report)
        if not all(allowed.values()): raise RuntimeError("Путь запрещён robots.txt")
        return report


def browser_collect(client,url=URL,endpoint=API,selector=".product-item .product-name",timeout=5000):
    records=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        page=browser.new_page(user_agent=UA)
        deadline=time.monotonic()+45
        starts={}
        def route_request(route):
            if client.pace(route.request.url,deadline):
                starts[route.request.url]=time.monotonic()
                route.continue_()
            else: route.abort()
        page.route("**/*",route_request)
        def finished(request):
            response=request.response()
            ms=(time.monotonic()-starts.get(request.url,time.monotonic()))*1000
            timing=request.timing
            if timing["responseEnd"] >= 0 and timing["requestStart"] >= 0:
                ms=timing["responseEnd"]-timing["requestStart"]
            status=response.status if response else None
            client.result(request.url,status,ms)
            client.log.event("request",host=urlparse(request.url).hostname,url=request.url,status=status,ms=ms,
                             attempt=1,bytes=request.sizes()["responseBodySize"],transport="browser")
        page.on("requestfinished",finished)
        page.on("requestfailed",lambda request:client.log.event("request",host=urlparse(request.url).hostname,
            url=request.url,status=None,attempt=1,error=request.failure,bytes=0,ms=0))
        try:
            response=page.goto(url,wait_until="domcontentloaded",timeout=40000)
            try:
                page.wait_for_selector(selector,timeout=timeout)
            except PlaywrightTimeout:
                client.log.event("selector_timeout",host=urlparse(url).hostname,url=url,error="TimeoutError")
            records=page.eval_on_selector_all(".product-item",EXTRACT)
            records=[row for row in records if row["name"] and row["price"] and row["link"]]
            text=page.locator("body").inner_text()
            verdict,signals=inspect_response(response.status,text,len(records))
            client.log.event("detector",host=urlparse(url).hostname,url=url,status=response.status,verdict=verdict,signals=signals)
            if verdict=="block":
                client.blocked.add(urlparse(url).hostname)
                save_incident(client.log,url,response.status,page.content(),response.all_headers(),page)
                return [],2
            if not records:
                client.log.event("fallback",host=urlparse(url).hostname,url=endpoint)
                result=client.get(endpoint)
                if result is not None and result.status_code==200 and urlparse(endpoint).hostname not in client.blocked:
                    products=result.json()
                    for product in products:
                        if "link" in product: records.append(product)
                        else:
                            name=product["name"]
                            records.append(dict(name=name,price=product["regular_price"],
                                link="https://scrapingcourse.com/ecommerce/product/"+name.lower().replace(" ","-"),
                                image=product["images"].split(",")[0]))
        finally:
            browser.close()
    kept={row["link"]:row for row in records if row.get("name") and row.get("price") and row.get("link")}
    return list(kept.values()),0 if kept else 1


def worker(urls):
    # Одна партия на домен → один процесс владеет всеми его лимитами и предохранителем.
    client=Client("worker")
    first=urlparse(urls[0])
    client.robots(first.scheme+"://"+first.netloc,[urlparse(url).path for url in urls])
    for url in urls: client.get(url)
    client.log.event("worker",host=urlparse(urls[0]).hostname,pid=os.getpid())
    return client.log.report()


def experiments():
    import subprocess
    import sys
    from stand import start
    server,base=start()
    reports=[]
    savings=[]
    cache_file=ROOT/"state/etags.json"
    watermark_file=ROOT/"state/watermark.json"
    cache={}
    try:
        for label in ["A","B","C"]:
            client=Client(label,polite=label!="A",compressed=label=="C")
            robots=client.robots(base,["/catalog","/api"])
            (ROOT/"reports/robots_stand.json").write_text(json.dumps(robots,indent=2),encoding="utf-8")
            manifest=client.get(base+"/sitemap.json").json()
            if label=="C":
                cache=json.loads(cache_file.read_text())
                watermark=json.loads(watermark_file.read_text())
            records=[]
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True)
                page=browser.new_page(user_agent=UA)
                def mirror_request(route):
                    request_url=route.request.url
                    path=request_url[len(base):]
                    headers={}
                    if label=="C":
                        headers={"If-None-Match":cache[path]["etag"],"If-Modified-Since":cache[path]["modified"]}
                    response=client.get(request_url,headers)
                    body=cache[path]["body"] if response.status_code==304 else response.text
                    cache[path]=dict(body=body,etag=response.headers.get("ETag"),modified=response.headers.get("Last-Modified"))
                    route.fulfill(status=200,content_type="text/html",body=body)
                # Playwright разбирает DOM; единый HTTP-клиент обеспечивает лимиты, повторы и кэш.
                page.route("**/*",mirror_request)
                for index,item in enumerate(manifest):
                    path=item["path"]
                    if label=="C" and index>0 and item["lastmod"]<=watermark[path]:
                        page.set_content(cache[path]["body"])
                        client.log.event("incremental_skip",host=urlparse(base).hostname,url=base+path)
                    else:
                        page.goto(base+path,wait_until="domcontentloaded")
                    page.wait_for_selector(".product-name")
                    records.extend(page.eval_on_selector_all(".product-item",EXTRACT))
                browser.close()
            cache_file.write_text(json.dumps(cache,indent=2),encoding="utf-8")
            watermark_file.write_text(json.dumps({row["path"]:row["lastmod"] for row in manifest},indent=2),encoding="utf-8")
            previous=ROOT/"reports"/("run_report_"+label+".json")
            history=[json.loads(previous.read_text())] if previous.exists() else None
            report=client.log.report(len(records),history=history)
            (ROOT/"reports"/("run_report_"+label+".json")).write_text(json.dumps(report,indent=2),encoding="utf-8")
            reports.append(report)

        # Отдельные парные измерения эффектов, тело считается до распаковки gzip.
        for mechanism in ["conditional","gzip","incremental"]:
            before=Client(mechanism+"_before")
            after=Client(mechanism+"_after",compressed=mechanism=="gzip")
            for row in manifest: before.get(base+row["path"])
            if mechanism=="incremental":
                newer=after.get(base+"/sitemap.json").json()
                for row in newer:
                    if row["lastmod"]>json.loads(watermark_file.read_text())[row["path"]]: after.get(base+row["path"])
            else:
                for row in manifest:
                    headers={"If-None-Match":cache[row["path"]]["etag"]} if mechanism=="conditional" else None
                    after.get(base+row["path"],headers)
            b,a=before.log.report(),after.log.report()
            savings.append(dict(mechanism=mechanism,requests_before=b["requests"],requests_after=a["requests"],
                bytes_before=b["traffic"],bytes_after=a["traffic"],saving_percent=100*(1-a["traffic"]/b["traffic"])))
        (ROOT/"reports/savings.json").write_text(json.dumps(savings,indent=2),encoding="utf-8")

        # Изоляция отказа: один процесс на каждый домен, пул допускает четыре процесса.
        healthy=base.replace("127.0.0.1","localhost")
        with ProcessPoolExecutor(max_workers=4) as pool:
            isolated=list(pool.map(worker,[[base+"/flaky"]*3,[healthy+"/healthy"]*4]))
        circuit=Client("circuit")
        circuit.get(base+"/circuit")
        circuit.get(base+"/circuit")  # Предохранитель открыт, запрос не отправляется.
        time.sleep(2)
        circuit.get(base+"/circuit")  # half-open: успешный пробный запрос.
        _,d=circuit.domain(base)
        assert d["breaker"].state=="closed"
        circuit.log.event("breaker_closed",host=urlparse(base).hostname,url=base+"/circuit",state="closed")
        isolated.append(circuit.log.report())
        (ROOT/"reports/isolation.json").write_text(json.dumps(isolated,indent=2),encoding="utf-8")

        retry_client=Client("retries")
        for path in ["/ra-number","/ra-date","/ra-none","/401","/404","/403","/healthy"]:
            retry_client.get(base+path)
        (ROOT/"reports/retries.json").write_text(json.dumps(retry_client.log.report(),indent=2),encoding="utf-8")
        fallback=Client("fallback")
        records,code=browser_collect(fallback,base+"/missing",base+"/api",timeout=500)
        assert code==0 and len(records)==12
        (ROOT/"reports/fallback.json").write_text(json.dumps(fallback.log.report(len(records)),indent=2),encoding="utf-8")
        result=subprocess.run([sys.executable,str(ROOT/"src/collect.py"),"--blocked",base+"/blocked"],capture_output=True,text=True)
        assert result.returncode==2,result.stderr
        (ROOT/"reports/blocked_exit.json").write_text(json.dumps({"returncode":result.returncode}),encoding="utf-8")
        comparison="| Run | Seconds | Requests | Bytes | Error % | Retries | Records |\n|---|---:|---:|---:|---:|---:|---:|\n"
        for label,report in zip(["A","B","C"],reports):
            comparison+="| "+" | ".join(str(v) for v in [label,round(report["seconds"],3),report["requests"],report["traffic"],report["error_percent"],report["retries"],report["records"]])+" |\n"
        (ROOT/"reports/comparison.md").write_text(comparison,encoding="utf-8")
        print(comparison)
    finally:
        server.shutdown()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--blocked")
    parser.add_argument("--experiments",action="store_true")
    args=parser.parse_args()
    if args.experiments:
        experiments()
        raise SystemExit(0)
    client=Client("blocked" if args.blocked else "real",compressed=True)
    if args.blocked:
        records,code=browser_collect(client,args.blocked,args.blocked.rsplit("/",1)[0]+"/api",timeout=500)
    else:
        robots=client.robots("https://www.scrapingcourse.com",["/javascript-rendering","/ajax/products/json"])
        (ROOT/"reports/robots_real.json").write_text(json.dumps(robots,indent=2),encoding="utf-8")
        records,code=browser_collect(client)
        (ROOT/"reports/data.json").write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding="utf-8")
    baseline=ROOT/"reports"/("run_report_A.json" if args.blocked else "real.json")
    history=[json.loads(baseline.read_text())] if baseline.exists() else None
    report=client.log.report(len(records),history=history)
    (ROOT/"reports"/("blocked.json" if args.blocked else "real.json")).write_text(json.dumps(report,indent=2),encoding="utf-8")
    raise SystemExit(code)
