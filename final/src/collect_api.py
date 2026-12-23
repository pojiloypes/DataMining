import json
from observability import ROOT, append, now, save

def collect_api(client, config, state, stop_after=0):
    sources = [('country', config['base'] + '/country/all?format=json&per_page=400')]
    for name, indicator in config['indicators'].items():
        url = config['base'] + '/country/all/indicator/' + indicator
        sources.append((name, url + '?format=json&date=' + config['years'] + '&per_page=' + str(config['per_page'])))
        
    completed = 0
    for name, base_url in sources:
        progress = state['api'].setdefault(name, dict(page=1, complete=False))
        while not progress['complete']:
            url = base_url + '&page=' + str(progress['page'])
            body, status = client.get(url)
            data = json.loads(body)
            
            if not isinstance(data, list) or len(data) != 2 or (not isinstance(data[1], list)):
                raise ValueError('Неожиданный ответ World Bank: ' + url)
            
            append(ROOT / 'raw/worldbank.jsonl', dict(batch_id=state['batch_id'], source='worldbank', dataset=name, url=url, collected_at=now(), parser_version='2', status=status, data=data))
            progress['complete'] = progress['page'] >= int(data[0]['pages'])
            progress['page'] += 1
            save(ROOT / 'state/watermark.json', state)
            client.log.event('api_page', url=url, dataset=name, records=len(data[1]))
            completed += 1
            if stop_after and completed >= stop_after:
                return False
    return True
