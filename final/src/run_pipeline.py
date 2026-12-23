import argparse
import json
import yaml
from observability import ROOT, Log, save
from http_client import Client
from collect_html import collect_html
from collect_api import collect_api
from clean import clean
from quality import check
from storage import load

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--stop-after', type=int, default=0)
    parser.add_argument('--fail-api', action='store_true')
    args = parser.parse_args()
    
    for name in ['raw', 'clean', 'mart', 'logs', 'reports', 'state', 'db']:
        (ROOT / name).mkdir(exist_ok=True)
        
    (ROOT / 'clean/rejects.jsonl').touch(exist_ok=True)
    
    config = yaml.safe_load((ROOT / 'config.yaml').read_text(encoding='utf-8'))
    
    log = Log()
    client = Client(config['http'], log)
    
    watermark = ROOT / 'state/watermark.json'
    if watermark.exists():
        state = json.loads(watermark.read_text(encoding='utf-8'))
    else:
        state = {}

    resumed = bool(state) and (not state.get('complete'))
    
    if not resumed:
        state = dict(batch_id=log.run_id, html_done=False, api={}, complete=False)
        
    save(watermark, state)
    log.event('start', batch_id=state['batch_id'], resumed=resumed)
    
    failures = []
    robots = []
    
    try:
        try:
            robots.append(client.robots(config['html']['url']))
            collect_html(client, config['html'], state)
        except Exception as error:
            failures.append('html: ' + str(error))
            log.event('incident', source='html', error=str(error))
        try:
            robots.append(client.robots(config['api']['base'] + '/country/all'))
            if args.fail_api:
                client.robots('https://httpbin.org/status/503')
                client.get('https://httpbin.org/status/503')
                raise RuntimeError('Тестовый источник неожиданно доступен')
            
            api_executed = collect_api(client, config['api'], state, args.stop_after)
            if not api_executed:
                log.event('paused', progress=state['api'])
                report = log.report(paused=True, batch_id=state['batch_id'], progress=state['api'])
                print(json.dumps(report, ensure_ascii=False, indent=2))
                return 2   
        except Exception as error:
            failures.append('api: ' + str(error))
            log.event('incident', source='api', error=str(error))
            
        save(ROOT / 'reports/robots.json', robots)
        
        countries, observations, rejected, duplicates = clean(state['batch_id'], log)
        
        previous_path = ROOT / 'state/last_success.json'
        if previous_path.exists():
            previous = json.loads(previous_path.read_text(encoding='utf-8'))
        else:
            previous = {}
            
        quality = check(countries, observations, rejected, duplicates, previous.get('observations', 0), config['quality'])
        quality['failures'] += failures
        
        if failures:
            quality['status'] = 'red'
            
        save(ROOT / ('reports/quality_' + log.run_id + '.json'), quality)
        
        database = None
        if quality['status'] == 'green':
            database = load(countries, observations)
            state['complete'] = True
            save(watermark, state)
            save(previous_path, dict(observations=len(observations), run_id=log.run_id))
            log.event('loaded', **database)
        else:
            log.event('mart_skipped', failures=quality['failures'])
            
        report = log.report(
            batch_id=state['batch_id'], 
            countries=len(countries), 
            observations=len(observations), 
            collected=len(countries) + len(observations), 
            rejected=rejected, 
            reject_percent=quality['metrics']['rejects'] * 100, 
            duplicates=duplicates, 
            quality_status=quality['status'], 
            volume_change=quality['metrics']['volume_change'], 
            database=database, 
            resumed=resumed, 
            failures=failures, 
            mart_updated=database is not None
        )
        
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if quality['status'] == 'green' and report['status'] == 'green':
            return 0
        else:
            return 1

    finally:
        client.session.close()
if __name__ == '__main__':
    raise SystemExit(main())
