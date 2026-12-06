import pandas as pd

real_rejects = [row for row in rejects if not row['demo']]
required = ['observation_id', 'location_id', 'name', 'latitude', 'longitude', 'observed_at', 'temperature_max', 'temperature_min', 'source', 'source_url', 'parser_version', 'collected_at']
metrics = {'required_fullness': df[required].notna().all(axis=1).mean() * 100, 'optional_fullness': df[['precipitation', 'humidity']].notna().mean().mean() * 100, 'unique_keys': df['observation_id'].nunique() / len(df) * 100, 'validity': len(df) / raw_count * 100, 'reject_rate': len(real_rejects) / raw_count * 100, 'business_rules': (1 - sum((row['failed'] for row in rules)) / sum((row['checked'] for row in rules))) * 100, 'age_hours': (pd.Timestamp.now(tz='UTC') - df['collected_at'].min()).total_seconds() / 3600, 'volume_change': None if previous_count is None else abs(len(df) - previous_count) / max(previous_count, 1) * 100}
thresholds = {'required_fullness': (100, 99), 'optional_fullness': (90, 70), 'unique_keys': (100, 99), 'validity': (95, 85), 'reject_rate': (5, 15), 'business_rules': (99, 95), 'age_hours': (24, 168), 'volume_change': (5, 20)}
rows = []
for name, value in metrics.items():
    good, warn = thresholds[name]
    lower = name in ['reject_rate', 'age_hours', 'volume_change']
    if value is None:
        status = 'yellow'
    elif lower:
        status = 'green' if value <= good else 'yellow' if value <= warn else 'red'
    else:
        status = 'green' if value >= good else 'yellow' if value >= warn else 'red'
    rows.append({'metric': name, 'value': None if value is None else round(value, 3), 'green': good, 'yellow': warn, 'direction': '<=' if lower else '>=', 'status': status})
metrics = pd.DataFrame(rows)

def allow_mart(metrics):
    failed = metrics.loc[metrics["status"] == "red", "metric"].tolist()
    if failed:
        raise RuntimeError("Mart остановлен: " + ", ".join(failed))
