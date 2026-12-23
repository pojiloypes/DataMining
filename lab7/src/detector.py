import json
from pathlib import Path
from urllib.parse import urlparse

BLOCK_MARKERS = ["captcha", "are you human", "access denied", "unusual traffic",
                 "доступ ограничен", "подтвердите, что вы не робот", "request blocked"]


def inspect_response(status, body, count=None):
    signals = [marker for marker in BLOCK_MARKERS if marker in body.lower()]
    if status in [403,429]: signals.append("status " + str(status))
    if len(body.encode()) < 200: signals.append("small body")
    if status == 200 and count == 0: signals.append("missing elements")
    # 429 без заглушки — ограничение скорости: ждём Retry-After, не обходим блокировку.
    blocked = status == 403 or any(marker in body.lower() for marker in BLOCK_MARKERS)
    return ("block" if blocked else "suspicion" if signals else "ok"), signals


def save_incident(log, url, status, body, headers, page=None):
    folder = Path(__file__).resolve().parents[1] / "logs/incidents" / log.run_id
    folder.mkdir(exist_ok=True)
    (folder / "body.html").write_text(body, encoding="utf-8")
    (folder / "headers.json").write_text(json.dumps(headers, indent=2), encoding="utf-8")
    if page is not None: page.screenshot(path=str(folder / "page.png"))
    log.event("incident", host=urlparse(url).hostname,
              url=url, status=status, error="block")
