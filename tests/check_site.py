"""Optional end-to-end checks. Build the site first and install Playwright Chromium."""
import csv
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parents[1] / 'site'


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(SITE), **kwargs)

    def log_message(self, *args):
        pass


def check(page, url):
    errors = []
    page.on('pageerror', lambda exc: errors.append(str(exc)))
    page.goto(url)
    get = page.locator
    get('#plot svg').wait_for()
    assert '3,943 of 8,021' in get('#scopeResult').inner_text()
    get('#scopeCut').fill('10')
    get('.scope a').click()
    get('#thresholds').wait_for()
    assert get('#thresholdSlider').input_value() == '0.1'
    assert '1,504 more cases' in get('#versus').inner_text()
    with page.expect_download() as file:
        get('#export').click()
    with file.value.path().open() as fp:
        original, selected = csv.DictReader(fp)
    assert int(selected['fp']) - int(original['fp']) == 8743
    assert selected['threshold'] == '0.1'
    get('[data-threshold="0.50"]').click()
    assert get('#scopeCut').input_value() == '50'
    get('.topbar nav a[href="#lab"]').click()
    get('[data-preset="strained"]').click()
    get('#saveScenario').click()
    initial = get('#predictionValue').inner_text()
    get('#vary').select_option('6')
    zero = get('#sweep button').first
    expected = zero.locator('strong').inner_text()
    zero.click()
    assert get('#NumberOfTimes90DaysLate').input_value() == '0'
    assert get('#predictionValue').text_content() == expected
    assert '90+ days late' in get('#comparison').inner_text()
    get('#restore').click()
    assert initial == get('#predictionValue').inner_text()
    get('#clear').click()
    assert get('#restore').is_hidden()
    get('[data-preset="unknown"]').click()
    assert 'blank' in get('#inputNotes').inner_text()
    get('#age').fill('9')
    assert get('#sensitivity').is_hidden()
    assert get('#saveScenario').is_disabled()
    get('[data-preset="steady"]').click()
    get('.topbar nav a[href="#benchmark"]').click()
    get('#researchBody').wait_for()
    assert get('#modelBoard tr').count() == 7
    assert get('#foldDiffs div').count() == 5
    assert get('#shapRanks div').count() == 8
    initial = get('#apGain').inner_text()
    get('#opponent').select_option('XGBoost base')
    assert get('#apGain').inner_text() != initial
    assert get('#curveKey').inner_text() == 'XGBoost base'
    for mode in ('roc', 'bins', 'pr'):
        get(f'[data-curve="{mode}"]').click()
        assert get('#benchPlot polyline').count() == 2
        if mode == 'bins':
            assert get('#benchPlot circle').count() > 2
    for width in (1360, 800, 390, 320):
        page.set_viewport_size({'width': width, 'height': 850})
        for name in ('overview', 'lab', 'thresholds', 'benchmark', 'results', 'data'):
            get(f'.topbar nav a[href="#{name}"]').click()
            get('#'+name).wait_for()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (name, width)
    get('footer a[href="#reproduce"]').click()
    get('#reproduce').wait_for()
    assert not errors, errors
    print('RiskLens interaction and responsive layout checks passed.')


if __name__ == '__main__':
    with ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'))
        try:
            page = browser.new_page(reduced_motion='reduce')
            page.set_default_timeout(60000)
            check(page, f'http://127.0.0.1:{server.server_port}/')
        finally:
            browser.close()
            server.shutdown()
