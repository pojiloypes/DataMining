import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


LOCATION_SQL = """
INSERT INTO locations VALUES (:location_id,:name,:latitude,:longitude,:source,:source_url,
 :parser_version,:collected_at,:updated_at)
ON CONFLICT(location_id) DO UPDATE SET
 name=excluded.name,latitude=excluded.latitude,longitude=excluded.longitude,
 source=excluded.source,source_url=excluded.source_url,parser_version=excluded.parser_version,
 collected_at=excluded.collected_at,updated_at=excluded.updated_at
WHERE locations.name IS NOT excluded.name OR locations.latitude IS NOT excluded.latitude
 OR locations.longitude IS NOT excluded.longitude OR locations.source IS NOT excluded.source
 OR locations.source_url IS NOT excluded.source_url OR locations.parser_version IS NOT excluded.parser_version
"""
OBSERVATION_SQL = """
INSERT INTO observations VALUES (:observation_id,:location_id,:observed_at,:temperature_max,
 :temperature_min,:precipitation,:humidity,:source,:source_url,:parser_version,:collected_at,:updated_at)
ON CONFLICT(observation_id) DO UPDATE SET
 temperature_max=excluded.temperature_max,temperature_min=excluded.temperature_min,
 precipitation=excluded.precipitation,humidity=excluded.humidity,source=excluded.source,
 source_url=excluded.source_url,parser_version=excluded.parser_version,
 collected_at=excluded.collected_at,updated_at=excluded.updated_at
WHERE observations.temperature_max IS NOT excluded.temperature_max
 OR observations.temperature_min IS NOT excluded.temperature_min
 OR observations.precipitation IS NOT excluded.precipitation OR observations.humidity IS NOT excluded.humidity
 OR observations.source IS NOT excluded.source OR observations.source_url IS NOT excluded.source_url
 OR observations.parser_version IS NOT excluded.parser_version
"""


def load(df, locations, rejects):
    conn = sqlite3.connect("db/data.db")
    try:
        conn.executescript(Path("db/schema.sql").read_text(encoding="utf-8"))
        when = datetime.now(timezone.utc).isoformat()
        locs = locations.to_dict("records")
        records = df.to_dict("records")
        for row in locs + records:
            for field, value in row.items():
                if isinstance(value, datetime):
                    row[field] = value.isoformat()
                elif value != value:
                    row[field] = None
            row["updated_at"] = when
        conn.executemany(LOCATION_SQL, locs)
        count = conn.executemany(OBSERVATION_SQL, records).rowcount
        conn.execute("""INSERT INTO history SELECT observation_id,updated_at,
                     temperature_max,temperature_min,precipitation,humidity
                     FROM observations WHERE updated_at=?""", (when,))
        conn.executemany("""INSERT INTO rejects(payload,field,reason,demo,seen_at) VALUES (?,?,?,?,?)
            ON CONFLICT(payload,field,reason,demo) DO NOTHING""", [
            (json.dumps(row["payload"], ensure_ascii=False, sort_keys=True, default=str), row["field"],
             row["reason"], int(row["demo"]), when) for row in rejects])
        conn.commit()
        return {"when": when, "records": conn.execute("SELECT count(*) FROM observations").fetchone()[0],
                "changed": count, "history": conn.execute("SELECT count(*) FROM history").fetchone()[0]}
    finally:
        conn.close()
