import json
from pathlib import Path
import pandas as pd
from pydantic import ValidationError
from contract import Observation

Path("clean").mkdir(exist_ok=True)
path = Path("clean/dataset.parquet")
previous_count = len(pd.read_parquet(path)) if path.exists() else None
exec(Path("src/clean.py").read_text(encoding="utf-8"))
raw_count = len(rows)
weather = weather.merge(locations[["location_id", "name", "latitude", "longitude"]], on="location_id")
valid = []
for _, row in weather.iterrows():
    payload = {field: None if pd.isna(row[field]) else row[field] for field in Observation.model_fields}
    try:
        valid.append(Observation(**payload).model_dump(mode='json'))
    except ValidationError as error:
        first = error.errors()[0]
        rejects.append({'field': '.'.join(map(str, first['loc'])), 'reason': first['msg'], 'demo': False, 'payload': row.to_dict()})
df = pd.DataFrame(valid)
df['observed_at'] = pd.to_datetime(df['observed_at'], utc=True)
df['collected_at'] = pd.to_datetime(df['collected_at'], utc=True)
columns = ['location_id', 'name', 'latitude', 'longitude', 'source', 'source_url', 'parser_version', 'collected_at']
locations = locations[columns]
locations.to_parquet('clean/locations.parquet', index=False)
df.to_parquet(path, index=False)
Path('clean/rejects.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False, default=str) + '\n' for row in rejects)), encoding='utf-8')
protocol = pd.DataFrame(log)
protocol.to_csv('clean/protocol.csv', index=False)
print("Наблюдений:",len(df))
