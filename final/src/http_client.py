import gzip
import json
import time
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser
import requests
from limiter import RateLimiter, AdaptiveThrottle
from breaker import CircuitBreaker
from retry import classify, retry_delay
from observability import ROOT, save

class Client:

    def __init__(self, config, log):
        self.config, self.log = (config, log)
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': config['user_agent'], 'Accept-Encoding': 'gzip'})
        self.domains = {}
        path = ROOT / 'state/etags.json'
        if path.exists():
            self.cache = json.loads(path.read_text(encoding='utf-8'))  
        else:
            self.cache = {}

    def domain(self, url):
        host = urlparse(url).hostname
        if host not in self.domains:
            c = self.config
            self.domains[host] = dict(limiter=RateLimiter(c['rate'], c['jitter']), throttle=AdaptiveThrottle(), breaker=CircuitBreaker(c['breaker_threshold'], c['breaker_pause']), delay=0, stopped=False)
        return (host, self.domains[host])

    def get(self, url, robots=False):
        c = self.config
        host, domain = self.domain(url)
        entry = self.cache.get(url, {})
        headers = {}
        if entry.get('etag'):
            headers['If-None-Match'] = entry['etag']
        if entry.get('modified'):
            headers['If-Modified-Since'] = entry['modified']
            
        for attempt in range(1, c['attempts'] + 1):
            if domain['stopped'] or not domain['breaker'].allow():
                self.log.event('source_isolated', host=host, url=url, error='domain stopped / circuit open')
                raise RuntimeError('Источник изолирован: ' + host)
            
            domain['limiter'].acquire(min_interval=max(domain['delay'], domain['throttle'].delay))
            started = time.monotonic()
            response, error, size = (None, None, 0)
            
            try:
                response = self.session.get(url, headers=headers, stream=True, timeout=c['timeout'])
                raw = response.raw.read(decode_content=False)
                size = len(raw)
                body = gzip.decompress(raw) if response.headers.get('Content-Encoding') == 'gzip' else raw
                response._content = body
                response.encoding = 'utf-8'
                category, retry = classify(response.status_code)
            except requests.RequestException as exc:
                error = type(exc).__name__
                category, retry = classify(None, exc)
                
            ms = (time.monotonic() - started) * 1000
            status = response.status_code if response is not None else None
            domain['throttle'].observe(ms / 1000, status)
            before = domain['breaker'].state
            domain['breaker'].record(status is not None and status < 500 and (status != 429))
            
            if before != 'open' and domain['breaker'].state == 'open':
                self.log.event('breaker_open', host=host, url=url, status=status)
                
            delay, source = retry_delay(response, attempt - 1) if retry else (0, 'none')
            again = retry and attempt < c['attempts']
            
            self.log.event('request', host=host, url=url, status=status, ms=ms, attempt=attempt, bytes=size, error=error, category=category, delay=delay if again else 0, delay_source=source, expected=robots and status == 404)
            
            if status == 403:
                domain['stopped'] = True
                self.log.event('incident', host=host, url=url, status=status, error='403: stop domain')
            if again:
                time.sleep(delay)
                continue
            if robots and status == 404:
                return ('', 404)
            if status == 304 and entry:
                return (entry['body'], 304)
            if status == 200:
                text = response.text
                if '<html' in text.lower() and any((x in text.lower() for x in ['access denied', 'captcha', 'request blocked'])):
                    domain['stopped'] = True
                    self.log.event('incident', host=host, url=url, status=status, error='block page')
                    raise RuntimeError('Страница-заглушка: ' + url)
                self.cache[url] = dict(etag=response.headers.get('ETag'), modified=response.headers.get('Last-Modified'), body=text)
                save(ROOT / 'state/etags.json', self.cache)
                return (text, status)
            raise RuntimeError('Запрос не выполнен: ' + url + ' / ' + str(status or error))
        raise RuntimeError('Исчерпаны попытки запроса: ' + url)

    def robots(self, url):
        parsed = urlparse(url)
        base = parsed.scheme + '://' + parsed.netloc
        body, status = self.get(base + '/robots.txt', robots=True)
        parser = RobotFileParser()
        parser.parse(body.splitlines())
        rate = parser.request_rate(self.config['user_agent'])
        delay = parser.crawl_delay(self.config['user_agent']) or 0
        if rate:
            delay = max(delay, rate.seconds / rate.requests)
        _, domain = self.domain(url)
        domain['delay'] = delay
        allowed = parser.can_fetch(self.config['user_agent'], url)
        result = dict(url=base + '/robots.txt', status=status, can_fetch=allowed, crawl_delay=delay, request_rate=None if rate is None else list(rate), sitemaps=parser.site_maps() or [])
        self.log.event('robots', host=parsed.hostname, url=url, details=result)
        if not allowed:
            raise RuntimeError('Запрещено robots.txt: ' + url)
        return result
