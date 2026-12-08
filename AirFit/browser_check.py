"""Optional end-to-end checks. Start runserver first; install requirements-dev.txt."""
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

def run():
    base_url = os.environ.get('AIRFIT_URL', 'http://127.0.0.1:8000')
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='chrome', headless=True)
        page = browser.new_page(viewport={'width': 1440, 'height': 1100})
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        # Hold the request so the loading state and independent history are observable.
        page.route('**/api/forecast/**', lambda route: route.fulfill(status=503, content_type='application/json', body=json.dumps({'error': 'Simulated unavailable forecast'})))
        page.goto(base_url + '/')
        page.locator('#retry').wait_for()
        assert 'Simulated unavailable' in page.locator('#forecast-status').inner_text()
        page.locator('#history-chart circle').first.wait_for()
        assert page.locator('#history-chart circle').count() == 30
        page.unroute('**/api/forecast/**')
        page.locator('#retry').click()
        page.locator('#forecast-result:not([hidden])').wait_for()
        assert page.locator('.spinner').count() == 0
        for days in [14, 90, 30]:
            page.locator(f'[data-days="{days}"]').click()
            page.wait_for_function('(n) => document.querySelectorAll("#history-chart circle").length === n', arg=days)
        page.locator('#history-chart circle').first.focus()
        assert 'AQI' in page.locator('#history-tooltip').inner_text()
        page.select_option('#profile', 'Sensitive')
        page.wait_for_function('document.querySelector("#profile").value === "Sensitive" && document.querySelector("#activity .decision-answer") !== null')
        assert page.locator('#comparison-chart circle').count() > 100
        page.screenshot(path='desktop-preview.png', full_page=True)
        page.set_viewport_size({'width': 390, 'height': 844})
        assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        page.screenshot(path='mobile-preview.png', full_page=True)
        # A hanging request exercises spinner, independent history and the real timeout.
        held = []
        page.route('**/api/forecast/**', lambda route: held.append(route))
        page.reload()
        page.locator('.spinner').wait_for()
        page.locator('#history-chart circle').first.wait_for()
        assert 'Fetching AQI prediction' in page.locator('#forecast-status').inner_text()
        page.locator('#retry').wait_for(timeout=25000)
        assert 'timed out' in page.locator('#forecast-status').inner_text()
        page.unroute('**/api/forecast/**')
        page.locator('#retry').click()
        page.locator('#forecast-result:not([hidden])').wait_for()
        assert not errors, errors
        print('PASS: desktop/mobile, periods, focus tooltip, success, error/retry, spinner, independent history, timeout/retry, profile, comparison; no JavaScript errors.')
        browser.close()

if __name__ == '__main__':
    run()
