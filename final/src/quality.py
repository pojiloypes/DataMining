def check(countries, observations, rejected, duplicates, previous, config):
    n = len(countries) + len(observations)
    codes = set(countries['code'])
    api_codes = set(observations['code'])
    metrics = dict(
        countries=len(countries), 
        observations=len(observations), 
        duplicates=duplicates, 
        missing=float((countries.isna().sum().sum() + observations.isna().sum().sum()) / max(1, countries.size + observations.size)), 
        rejects=rejected / max(1, n + rejected), 
        join_coverage=len(codes & api_codes) / max(1, len(codes)), 
        positive_values=float((observations['value'] > 0).mean()) if len(observations) else 0, 
        valid_years=float(observations['year'].between(2015, 2024).mean()) if len(observations) else 0, 
        volume_change=abs(len(observations) - previous) / previous if previous else 0
    )
    
    rules = dict(
        countries=metrics['countries'] >= config['min_countries'], 
        observations=metrics['observations'] >= config['min_observations'], 
        duplicates=duplicates <= config['max_duplicates'], 
        missing=metrics['missing'] <= config['max_missing'], 
        rejects=metrics['rejects'] <= config['max_rejects'], 
        join_coverage=metrics['join_coverage'] >= config['min_join_coverage'], 
        positive_values=metrics['positive_values'] == 1, valid_years=metrics['valid_years'] == 1, 
        volume_change=metrics['volume_change'] <= config['max_volume_change']
    )
    
    failures = [name for name, passed in rules.items() if not passed]
    return dict(status='red' if failures else 'green', metrics=metrics, checks=rules, failures=failures)
