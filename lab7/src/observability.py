import json
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


class Log:
    def __init__(self, label):
        self.run_id = label + "_" + uuid.uuid4().hex[:8]
        self.file = ROOT / "logs" / ("run_" + self.run_id + ".jsonl")
        self.started = time.monotonic()

    def event(self, event, **values):
        row = dict(ts=datetime.now(timezone.utc).isoformat(), run_id=self.run_id, event=event,
                   host=None, url=None, status=None, ms=0, attempt=0, bytes=0, error=None)
        row.update(values)
        with self.file.open("a", encoding="utf-8") as file:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")

    def report(self, records=0, dropped=0, history=None):
        logs = pd.read_json(self.file, lines=True)
        requests = logs[logs.event == "request"]
        statuses = requests.status.fillna(0).astype(int)
        latency = requests.ms
        result = {
            "run_id": self.run_id, "log": self.file.name, "requests": len(requests),
            "codes": {str(k): int(v) for k,v in statuses.value_counts().items()},
            "error_percent": float(((statuses >= 400) | (statuses == 0)).mean() * 100),
            "deny_percent": float(statuses.isin([429,403]).mean() * 100),
            "retries": int((requests.attempt > 1).sum()), "median_ms": float(latency.median()),
            "p95_ms": float(latency.quantile(.95)), "traffic": int(requests.bytes.sum()),
            "not_modified": int((statuses == 304).sum()),
            "breaker_activations": int((logs.event == "breaker_open").sum()),
            "incidents": int((logs.event == "incident").sum()),
            "records": records, "dropped": dropped, "seconds": time.monotonic() - self.started,
            "avg_bytes": float(requests.bytes.mean()),
        }
        alerts = []
        for field, threshold in [("error_percent",5), ("deny_percent",0), ("p95_ms",5000),
                                 ("breaker_activations",0), ("dropped",0), ("incidents",0)]:
            if result[field] > threshold: alerts.append(field)
        if history:
            for field, threshold in [("records",.2), ("avg_bytes",.3)]:
                median = pd.Series([r[field] for r in history]).median()
                if median and abs(result[field] / median - 1) > threshold:
                    alerts.append("history_" + field)
        result["alerts"] = alerts
        result["status"] = "red" if alerts else "green"
        return result
