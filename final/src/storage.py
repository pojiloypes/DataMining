import sqlite3
import pandas as pd
from observability import ROOT, now

def load(countries, observations):
    schema = (ROOT / 'db/schema.sql').read_text(encoding='utf-8')
    with sqlite3.connect(ROOT / 'db/warehouse.db') as connection:
        connection.executescript(schema)
        for table, frame, key in [('countries', countries, ['code']), ('observations', observations, ['code', 'year', 'indicator'])]:
            columns = list(frame.columns) + ['updated_at']
            updates = ','.join((name + '=excluded.' + name for name in columns if name not in key))
            query = 'INSERT INTO ' + table + '(' + ','.join(columns) + ') VALUES (' + ','.join(('?' for _ in columns)) + ')'
            query += ' ON CONFLICT(' + ','.join(key) + ') DO UPDATE SET ' + updates
            connection.executemany(query, [tuple(row) + (now(),) for row in frame.itertuples(index=False, name=None)])
        for view in ['country_year', 'year_summary']:
            pd.read_sql_query('SELECT * FROM ' + view, connection).to_parquet(ROOT / ('mart/' + view + '.parquet'), index=False)
        return dict(countries=connection.execute('SELECT count(*) FROM countries').fetchone()[0], observations=connection.execute('SELECT count(*) FROM observations').fetchone()[0])
