from bs4 import BeautifulSoup
from observability import ROOT, append, now, save

def collect_html(client, config, state):
    if state['html_done']:
        return
    body, status = client.get(config['url'])
    if not BeautifulSoup(body, 'html.parser').select('.country'):
        raise ValueError('Нет стран в HTML')
    append(ROOT / 'raw/countries.jsonl', dict(batch_id=state['batch_id'], source='scrapethissite', url=config['url'], collected_at=now(), parser_version='2', status=status, data=body))
    state['html_done'] = True
    save(ROOT / 'state/watermark.json', state)
    client.log.event('html_complete', url=config['url'])
