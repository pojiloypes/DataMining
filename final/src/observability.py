import json
import time
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]

def now():
    return datetime.now(timezone.utc).isoformat()

def save(path, data):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)

def append(path, data):
    with path.open('a', encoding='utf-8') as file:
        file.write(json.dumps(data, ensure_ascii=False, default=str) + '\n')

class Log:

    def __init__(self):
        self.run_id = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_%f')
        self.path = ROOT / 'logs' / ('run_' + self.run_id + '.jsonl')
        self.started = time.monotonic()

    def event(self, event, **values):
        row = dict(ts=now(), run_id=self.run_id, event=event, host=None, url=None, status=None, ms=0, attempt=0, bytes=0, error=None)
        row.update(values)
        append(self.path, row)

    def report(self, **values):
        logs = pd.read_json(self.path, lines=True)
        requests = logs[logs.event == 'request']
        status = requests.status.fillna(0).astype(int)
        expected = requests.get('expected', pd.Series(False, index=requests.index)).fillna(False).astype(bool)
        errors = ((status >= 400) | (status == 0)) & ~expected
        result = dict(run_id=self.run_id, log=self.path.name, requests=len(requests), codes={str(k): int(v) for k, v in status.value_counts().items()}, error_percent=float(errors.mean() * 100) if len(requests) else 0, retries=int((requests.attempt > 1).sum()), median_ms=float(requests.ms.median()) if len(requests) else 0, p95_ms=float(requests.ms.quantile(0.95)) if len(requests) else 0, traffic=int(requests.bytes.sum()), not_modified=int((status == 304).sum()), breaker_activations=int((logs.event == 'breaker_open').sum()), seconds=time.monotonic() - self.started)
        result.update(values)
        alerts = []
        for field, threshold in [('error_percent', 5), ('p95_ms', 5000), ('reject_percent', 10), ('breaker_activations', 0), ('volume_change', 0.2)]:
            if result.get(field, 0) > threshold:
                alerts.append(field)
        if result.get('quality_status') == 'red':
            alerts.append('quality')
        result['alerts'] = alerts
        result['status'] = 'red' if alerts else 'green'
        if values.get('paused'):
            result['status'] = 'paused'
        save(ROOT / 'reports' / ('run_report_' + self.run_id + '.json'), result)
        return result
