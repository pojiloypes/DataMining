PRAGMA foreign_keys=ON;
CREATE TABLE IF NOT EXISTS countries (
    code TEXT PRIMARY KEY NOT NULL CHECK(length(code)=2), 
    name TEXT NOT NULL, capital TEXT NOT NULL,
    area_km2 REAL NOT NULL CHECK(area_km2>0), 
    html_population INTEGER NOT NULL CHECK(html_population>=0),
    source TEXT NOT NULL, 
    collected_at TEXT NOT NULL, 
    parser_version TEXT NOT NULL, 
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS observations (
    code TEXT NOT NULL CHECK(length(code)=2), 
    year INTEGER NOT NULL CHECK(year BETWEEN 2015 AND 2024),
    indicator TEXT NOT NULL CHECK(indicator IN ('population','gdp_per_capita')),
    value REAL NOT NULL CHECK(value>0),
    source TEXT NOT NULL, 
    collected_at TEXT NOT NULL, 
    parser_version TEXT NOT NULL, 
    updated_at TEXT NOT NULL,
    PRIMARY KEY(code,year,indicator)
);

CREATE INDEX IF NOT EXISTS idx_observations_year ON observations(year,indicator);
CREATE INDEX IF NOT EXISTS idx_countries_source ON countries(source);

CREATE VIEW IF NOT EXISTS country_year AS
    SELECT 
        c.code,
        c.name,
        c.area_km2,
        p.year,
        p.value AS population,
        g.value AS gdp_per_capita,
        p.value / c.area_km2 AS density
    FROM countries c JOIN observations p ON p.code=c.code AND p.indicator='population'
    JOIN observations g ON g.code=c.code AND g.year=p.year AND g.indicator='gdp_per_capita';

CREATE VIEW IF NOT EXISTS year_summary AS
    SELECT 
        year,
        count(*) AS countries,
        avg(gdp_per_capita) AS mean_gdp_per_capita,
        sum(population) AS population 
    FROM country_year 
    GROUP BY year;
