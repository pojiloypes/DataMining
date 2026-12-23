import random
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import requests

def classify(status, exc=None):
    if exc is not None:
        temporary = isinstance(exc, (requests.Timeout, requests.ConnectionError))
        return ('временная сетевая ошибка' if temporary else 'ошибка запроса', temporary)
    if 200 <= status < 300:
        return ('успех', False)
    if status == 304:
        return ('не изменилось (кэш)', False)
    if status == 429:
        return ('ограничение скорости', True)
    if status in (500, 502, 503, 504):
        return ('сбой сервера', True)
    if status in (401, 403):
        return ('нет доступа / возможная блокировка', False)
    if 400 <= status < 500:
        return ('ошибка клиента', False)
    return ('прочее', False)

def backoff_delay(attempt, base=0.5, cap=20.0, mode='full_jitter'):
    raw = min(cap, base * 2 ** attempt)
    if mode == 'full_jitter':
        return random.uniform(0, raw)
    if mode == 'equal_jitter':
        return raw / 2 + random.uniform(0, raw / 2)
    return raw

def retry_delay(response, attempt):
    value = response.headers.get('Retry-After') if response is not None else None
    if value:
        try:
            return (max(0, float(value)), 'Retry-After')
        except ValueError:
            try:
                date = parsedate_to_datetime(value)
                return (max(0, (date - datetime.now(timezone.utc)).total_seconds()), 'Retry-After')
            except (TypeError, ValueError, OverflowError):
                pass
    return (backoff_delay(attempt, base=0.25, cap=2), 'backoff')
