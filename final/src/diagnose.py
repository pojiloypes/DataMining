import json
from bs4 import BeautifulSoup
import requests
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from observability import ROOT, save


def main():
    url = 'https://www.scrapethissite.com/pages/simple/'
    response = requests.get(url, headers={'User-Agent': 'final-student/1.0 (educational use; contact: tyver9@gmail.com)'}, timeout=20)
    response.raise_for_status()
    source = BeautifulSoup(response.text, 'html.parser')
    result = dict(url=url, static_cards=len(source.select('.country')),
                  static_text='Andorra' in response.text, xhr=[])
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for enabled in [True, False]:
            context = browser.new_context(java_script_enabled=enabled,
                                          user_agent='final-student/1.0 (educational use; contact: tyver9@gmail.com)')
            page = context.new_page()
            page.on('request', lambda request: result['xhr'].append(urlsplit(request.url).netloc + urlsplit(request.url).path) if request.resource_type in ['xhr', 'fetch'] else None)
            page.goto(url, wait_until='networkidle')
            page.locator('.country').first.wait_for()
            result['browser_js' if enabled else 'browser_no_js'] = page.locator('.country').count()
            if enabled:
                page.screenshot(path=str(ROOT / 'reports/html_diagnosis.png'), full_page=False)
            context.close()
        browser.close()
    result['browser_needed'] = not (result['static_cards'] == result['browser_js'] == result['browser_no_js'])
    save(ROOT / 'reports/diagnosis.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
