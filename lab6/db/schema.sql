PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS locations (
    location_id TEXT PRIMARY KEY NOT NULL,
    name TEXT NOT NULL CHECK(length(trim(name)) > 0),
    latitude REAL NOT NULL CHECK(latitude BETWEEN -90 AND 90),
    longitude REAL NOT NULL CHECK(longitude BETWEEN -180 AND 180),
    source TEXT NOT NULL, source_url TEXT NOT NULL, parser_version TEXT NOT NULL,
    collected_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS observations (
    observation_id TEXT PRIMARY KEY NOT NULL,
    location_id TEXT NOT NULL REFERENCES locations(location_id),
    observed_at TEXT NOT NULL,
    temperature_max REAL NOT NULL CHECK(temperature_max BETWEEN -90 AND 60),
    temperature_min REAL NOT NULL CHECK(temperature_min BETWEEN -90 AND 60),
    precipitation REAL CHECK(precipitation IS NULL OR precipitation >= 0),
    humidity REAL CHECK(humidity IS NULL OR humidity BETWEEN 0 AND 100),
    source TEXT NOT NULL, source_url TEXT NOT NULL, parser_version TEXT NOT NULL,
    collected_at TEXT NOT NULL, updated_at TEXT NOT NULL,
    UNIQUE(location_id, observed_at),
    CHECK(temperature_max >= temperature_min), CHECK(observed_at <= collected_at)
);
CREATE TABLE IF NOT EXISTS history (
    observation_id TEXT NOT NULL,
    saved_at TEXT NOT NULL,
    temperature_max REAL NOT NULL,
    temperature_min REAL NOT NULL,
    precipitation REAL,
    humidity REAL,
    PRIMARY KEY(observation_id, saved_at)
);
CREATE TABLE IF NOT EXISTS rejects (
    id INTEGER PRIMARY KEY,
    payload TEXT NOT NULL, field TEXT NOT NULL, reason TEXT NOT NULL, demo INTEGER NOT NULL,
    seen_at TEXT NOT NULL,
    UNIQUE(payload, field, reason, demo)
);
