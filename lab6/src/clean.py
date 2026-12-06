import json
from pathlib import Path
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import pandas as pd


def clean_text(value):
    if not isinstance(value, str):
        return value
    value = unicodedata.normalize("NFKC", value).replace("\xa0", " ")
    for symbol in ["\u200b", "\u200c", "\u200d", "\ufeff"]:
        value = value.replace(symbol, "")
    return " ".join(value.split()) or None


def strip_tracking(value):
    url = urlsplit(value)
    query = [(k, v) for k, v in parse_qsl(url.query) if not k.startswith("utm_") and k not in ["gclid", "fbclid"]]
    return urlunsplit((url.scheme, url.netloc, url.path, urlencode(query), ""))


log = []
rejects = []
rules = []

def step(name, before, changed=0, note=""):
    log.append({"source": source_name, "step": name, "before": before, "after": len(df),
                "changed": int(changed), "removed": before - len(df), "note": note})


# HTML
source_name = "HTML"
rows = [json.loads(line) for line in Path("raw/locations.jsonl").read_text(encoding="utf-8").splitlines()]
df = pd.DataFrame(rows)
old = df.copy()
for column in df.columns:
    df[column] = df[column].map(clean_text)
step('1. text', len(df), (df.fillna('') != old.fillna('')).any(axis=1).sum(), 'NFKC, NBSP, zero-width, пробелы')
df['location_id'] = df['location_id_raw'].str.strip().str.lower()
key = 'location_id'
df['source_url'] = df['_source_url'].map(strip_tracking)
step('2. key', len(df), len(df), 'ID станции; для погоды — станция + дата UTC')
df['source'] = df['_source']
df['parser_version'] = df['_parser_version']
df['collected_at'] = pd.to_datetime(df['_collected_at'], utc=True, errors='coerce')
df['name'] = df['name_raw']
for column, negative in [('latitude', 'S'), ('longitude', 'W')]:
    text = df[column + '_raw']
    df[column] = pd.to_numeric(text.str.split().str[0], errors='coerce')
    df.loc[text.str.endswith(negative, na=False), column] *= -1
required = ['location_id', 'name', 'latitude', 'longitude']
required += ['source', 'source_url', 'parser_version', 'collected_at']
step('3. types', len(df), len(df), 'Числа, даты UTC; -999 NASA означает пропуск')
before = len(df)
missing = df[required].isna().any(axis=1)
for index in df.index[missing]:
    rejects.append({'field': ','.join(required), 'reason': 'Пропуск обязательного поля или ошибка типизации', 'demo': False, 'payload': rows[index]})
df = df[~missing].copy()
step('4. missing', before, note='Необязательные пропуски остаются NULL')
before = len(df)
exact = int(df.duplicated().sum())
df = df.sort_values('collected_at')
duplicates = df.duplicated(key, keep='last')
for index in df.index[duplicates]:
    rejects.append({'field': key, 'reason': 'Дубль: сохранена последней версии', 'demo': False, 'payload': rows[index]})
df = df[~duplicates].copy()
step('5. duplicates', before, note=f'Полных: {exact}; по ключу: {before - len(df)}; почти-дубли учитывают нормализацию текста и URL')
rule_masks = {'latitude': df['latitude'].between(-90, 90), 'longitude': df['longitude'].between(-180, 180)}
rules += [{'rule': name, 'checked': len(df), 'failed': int((~mask).sum())} for name, mask in rule_masks.items()]
before = len(df)
for index in df.index:
    failed = [name for name, mask in rule_masks.items() if not mask.loc[index]]
    if failed:
        rejects.append({'field': ','.join(failed), 'reason': 'Нарушение бизнес-правила', 'demo': False, 'payload': rows[index]})
df = df[pd.concat(rule_masks.values(), axis=1).all(axis=1)].copy()
step('6. rules', before, note='Диапазоны, порядок температур, время и справочник локаций')
locations = df.copy()


# API
source_name = "API"
rows = [json.loads(line) for line in Path("raw/weather.jsonl").read_text(encoding="utf-8").splitlines()]
location_ids = set(locations["location_id"])
df = pd.DataFrame(rows)
old = df.copy()
for column in df.columns:
    df[column] = df[column].map(clean_text)
step('1. text', len(df), (df.fillna('') != old.fillna('')).any(axis=1).sum(), 'NFKC, NBSP, zero-width, пробелы')
df['location_id'] = df['location_id_raw'].str.strip().str.lower()
key = 'observation_id'
df[key] = df['location_id'] + '_' + df['date_raw'].astype(str)
df['source_url'] = df['_source_url'].map(strip_tracking)
step('2. key', len(df), len(df), 'ID станции; для погоды — станция + дата UTC')
df['source'] = df['_source']
df['parser_version'] = df['_parser_version']
df['collected_at'] = pd.to_datetime(df['_collected_at'], utc=True, errors='coerce')
df['observed_at'] = pd.to_datetime(df['date_raw'], format='%Y%m%d', utc=True, errors='coerce')
for column in ['temperature_max', 'temperature_min', 'precipitation', 'humidity']:
    df[column] = pd.to_numeric(df[column + '_raw'], errors='coerce').replace(-999, float('nan'))
required = ['observation_id', 'location_id', 'observed_at', 'temperature_max', 'temperature_min']
required += ['source', 'source_url', 'parser_version', 'collected_at']
step('3. types', len(df), len(df), 'Числа, даты UTC; -999 NASA означает пропуск')
before = len(df)
missing = df[required].isna().any(axis=1)
for index in df.index[missing]:
    rejects.append({'field': ','.join(required), 'reason': 'Пропуск обязательного поля или ошибка типизации', 'demo': False, 'payload': rows[index]})
df = df[~missing].copy()
step('4. missing', before, note='Необязательные пропуски остаются NULL')
before = len(df)
exact = int(df.duplicated().sum())
df = df.sort_values('collected_at')
duplicates = df.duplicated(key, keep='last')
for index in df.index[duplicates]:
    rejects.append({'field': key, 'reason': 'Дубль: сохранена последней версии', 'demo': False, 'payload': rows[index]})
df = df[~duplicates].copy()
step('5. duplicates', before, note=f'Полных: {exact}; по ключу: {before - len(df)}; почти-дубли учитывают нормализацию текста и URL')
rule_masks = {'temperature_max': df['temperature_max'].between(-90, 60), 'temperature_min': df['temperature_min'].between(-90, 60), 'max >= min': df['temperature_max'] >= df['temperature_min'], 'precipitation': df['precipitation'].isna() | (df['precipitation'] >= 0), 'humidity': df['humidity'].isna() | df['humidity'].between(0, 100), 'observed_at': df['observed_at'] <= df['collected_at'], 'location_id': df['location_id'].isin(location_ids)}
rules += [{'rule': name, 'checked': len(df), 'failed': int((~mask).sum())} for name, mask in rule_masks.items()]
before = len(df)
for index in df.index:
    failed = [name for name, mask in rule_masks.items() if not mask.loc[index]]
    if failed:
        rejects.append({'field': ','.join(failed), 'reason': 'Нарушение бизнес-правила', 'demo': False, 'payload': rows[index]})
df = df[pd.concat(rule_masks.values(), axis=1).all(axis=1)].copy()
step('6. rules', before, note='Диапазоны, порядок температур, время и справочник локаций')
weather = df.copy()
