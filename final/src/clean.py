import json
import unicodedata
from bs4 import BeautifulSoup
import pandas as pd
from contract import Country, Observation
from observability import ROOT, append

def clean(batch_id, log):
    countries = {}
    observations = {}
    catalog = {}
    rejected = 0
    duplicates = 0

    def reject(record, error):
        nonlocal rejected
        rejected += 1
        append(ROOT / 'clean/rejects.jsonl', dict(batch_id=batch_id, record=record, reason=str(error)))
        
    envelopes = []
    for name in ['countries', 'worldbank']:
        file = ROOT / ('raw/' + name + '.jsonl')
        if file.exists():
            with file.open(encoding='utf-8') as stream:
                for line in stream:
                    item = json.loads(line)
                    if item['batch_id'] == batch_id:
                        envelopes.append(item)
                        
    for envelope in envelopes:
        if envelope.get('dataset') == 'country':
            for item in envelope['data'][1]:
                if item['region']['id'] != 'NA':
                    catalog[item['iso2Code']] = item
                    
    for envelope in envelopes:
        metadata = {k: envelope[k] for k in ['source', 'collected_at', 'parser_version']}
        
        if envelope['source'] == 'scrapethissite':
            soup = BeautifulSoup(envelope['data'], 'html.parser')
            for card in soup.select('.country'):
                record = {'html': card.get_text(' ', strip=True)}
                try:
                    flag = card.select_one('.country-name i')
                    code = next((x.removeprefix('flag-icon-').upper() for x in flag['class'] if x.startswith('flag-icon-')))
                    record = dict(
                        code=code,
                        name=unicodedata.normalize('NFKC', card.select_one('.country-name').get_text(' ', strip=True)), 
                        capital=card.select_one('.country-capital').get_text(strip=True), 
                        area_km2=card.select_one('.country-area').get_text(strip=True), 
                        html_population=card.select_one('.country-population').get_text(strip=True), 
                        **metadata
                    )
                    
                    value = Country.model_validate(record).model_dump(mode='json')
                    duplicates += code in countries
                    countries[code] = value
                except Exception as error:
                    reject(record, error)
                    
        elif envelope['dataset'] != 'country':
            for item in envelope['data'][1]:
                code = item['country']['id']
                if code not in catalog:
                    continue
                record = dict(
                    code=code, 
                    year=item['date'], 
                    indicator=envelope['dataset'], 
                    value=item['value'], 
                    **metadata
                )
                try:
                    value = Observation.model_validate(record).model_dump(mode='json')
                    key = (code, value['year'], value['indicator'])
                    duplicates += key in observations
                    observations[key] = value
                except Exception as error:
                    reject(record, error)
                    
    country_df = pd.DataFrame(list(countries.values()), columns=Country.model_fields)
    observation_df = pd.DataFrame(list(observations.values()), columns=Observation.model_fields)
    
    country_df.to_parquet(ROOT / 'clean/countries.parquet', index=False)
    observation_df.to_parquet(ROOT / 'clean/observations.parquet', index=False)
    
    log.event('cleaned', countries=len(country_df), observations=len(observation_df), rejected=rejected, duplicates=duplicates)
    return (country_df, observation_df, rejected, duplicates)
