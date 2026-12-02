"""Explicit Playwright suite for isolated MCT visual QA."""

import io
from contextlib import closing
from hashlib import sha256
import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
from pathlib import Path
from time import monotonic, sleep
from urllib.parse import urlsplit
from urllib.request import urlopen

import pytest
from PIL import Image, ImageChops
from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
VIEWPORTS = ((1440, 900), (390, 844), (360, 800))
CRITERIA = {
    'B-01': 'Startup identifies the isolated staging candidate and renders HandLogger.',
    'B-02': 'Sidebar opens and navigates to Adaptive Drills and back to HandLogger.',
    'B-03': 'HandLogger searches and selects a synthetic player.',
    'B-04': 'The reset seat control allows replacing the same occupied seat.',
    'B-05': 'The three flop cards appear in their entered order.',
    'B-06': 'Current betting controls record a raise and call for the expected seats.',
    'B-07': 'One saved hand reopens after process restart with the same identity, seats, actions and board.',
    'B-08': 'High Stakes Decision Lab opens and displays its local training controls.',
    'B-09': 'Pluribus conceals answers before submission and reveals the deterministic score at hand end.',
}


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


@pytest.fixture(scope='session')
def evidence():
    candidate = git('rev-parse', 'HEAD')
    expected = os.environ.get('MCT_BROWSER_CANDIDATE_SHA', candidate)
    assert expected == candidate, 'Browser candidate does not match the checked-out commit'
    dirty = bool(git('status', '--porcelain', '--untracked-files=no')
                 or git('ls-files', '--others', '--exclude-standard', '--',
                        'tests/browser_acceptance.py', 'mct_staging.py', 'staging_app.py', 'staging'))
    output = Path(os.environ.get('MCT_BROWSER_ARTIFACT_DIR', 'reports/browser')).resolve()
    output.mkdir(parents=True, exist_ok=True)
    fixture_files = {
        path.name: sha256(path.read_bytes()).hexdigest()
        for path in sorted((ROOT / 'staging' / 'fixtures').iterdir()) if path.is_file()
    }
    entries = {}
    manifest = Path(os.environ['MCT_BROWSER_APPROVED_REFERENCE_DIR']).resolve() if os.environ.get(
        'MCT_BROWSER_APPROVED_REFERENCE_DIR'
    ) else None
    assert manifest != output, 'Approved reference and evidence directories must be separate'
    references = json.loads((manifest / 'approved-references.json').read_text()) if manifest else {}

    def write_results():
        (output / 'visual-results.json').write_text(json.dumps(
            {'candidate_sha': candidate, 'tracked_worktree_dirty': dirty,
             'fixture_sha256': fixture_files,
             'reference_mode': 'approved' if manifest else 'evidence-only',
             'scenarios': sorted(entries.values(), key=lambda entry: (entry['criterion'], entry['viewport']))},
            indent=2,
        ) + '\n')

    return candidate, output, entries, write_results, manifest, references


@pytest.fixture(scope='session')
def browser():
    with sync_playwright() as playwright:
        binary = os.environ.get('MCT_BROWSER_CHROMIUM_EXECUTABLE') or None
        instance = playwright.chromium.launch(executable_path=binary)
        yield instance
        instance.close()


class IsolatedServer:
    def __init__(self, candidate, data_dir, log):
        self.candidate = candidate
        self.data_dir = data_dir
        self.log = log
        self.process = None

    def start(self):
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            port = listener.getsockname()[1]
        self.url = f'http://127.0.0.1:{port}'
        home = self.data_dir.parent / 'home'
        home.mkdir(exist_ok=True)
        env = {
            'PATH': os.defpath, 'HOME': str(home), 'LANG': 'C.UTF-8',
            'PYTHONDONTWRITEBYTECODE': '1',
        }
        cmd = [sys.executable, '-m', 'mct_staging', '--data-dir', str(self.data_dir),
               '--port', str(port), '--candidate', self.candidate]
        with self.log.open('ab') as logs:
            self.process = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=logs, stderr=subprocess.STDOUT)
        deadline = monotonic() + 30
        while monotonic() < deadline and self.process.poll() is None:
            try:
                with urlopen(self.url + '/_stcore/health', timeout=1) as response:
                    if response.status == 200:
                        return
            except OSError:
                sleep(0.1)
        raise RuntimeError(f'Isolated Streamlit did not start. See {self.log.name}.')

    def stop(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()


@pytest.fixture
def server(request, tmp_path, evidence, viewport):
    candidate, output, *_ = evidence
    width, height = viewport
    flow = request.node.originalname.removeprefix('test_')
    if 'room' in request.fixturenames:
        flow += '-' + request.getfixturevalue('room')
    instance = IsolatedServer(candidate, tmp_path / 'data', output / f'{flow}-{width}x{height}-server.log')
    instance.log.write_text('')
    try:
        instance.start()
        yield instance
    finally:
        instance.stop()


@pytest.fixture(params=VIEWPORTS, ids=lambda size: f'{size[0]}x{size[1]}')
def viewport(request):
    return request.param


@pytest.fixture
def test_page(browser, viewport, server):
    width, height = viewport
    context = browser.new_context(
        viewport={'width': width, 'height': height}, is_mobile=width < 600, has_touch=width < 600,
        device_scale_factor=1,
    )
    diagnostics = {'page_errors': [], 'console_errors': [], 'blocked_origins': [], 'local_http_errors': []}

    def route_request(route):
        target = urlsplit(route.request.url)
        if target.hostname == '127.0.0.1':
            route.continue_()
        else:
            diagnostics['blocked_origins'].append(f'{target.scheme}://{target.hostname}')
            route.abort()

    context.route('**/*', route_request)
    page = context.new_page()
    page.on('pageerror', lambda error: diagnostics['page_errors'].append(str(error)))
    page.on('console', lambda message: diagnostics['console_errors'].append(message.text)
            if message.type == 'error' else None)
    page.on('response', lambda response: diagnostics['local_http_errors'].append(
        {'status': response.status, 'path': urlsplit(response.url).path}
    ) if response.status >= 400 and urlsplit(response.url).hostname == '127.0.0.1' else None)
    try:
        page.goto(server.url)
        yield page, diagnostics
    finally:
        context.close()


def stable(page):
    expect(page.locator('[data-test-script-state]')).to_have_attribute('data-test-script-state', 'notRunning')
    expect(page.locator('[data-testid="stSkeleton"]')).to_have_count(0)
    expect(page.locator('[data-testid="stException"]')).to_have_count(0)
    expect(page.locator('[data-testid="stAlertContentError"]')).to_have_count(0)


def select_room(page, name):
    expand = page.get_by_role('button', name='Expand sidebar')
    if expand.is_visible():
        expand.click()
    page.locator('[data-testid="stSidebar"]').get_by_text(name, exact=True).click()
    if page.viewport_size['width'] < 600:
        page.get_by_role('button', name='Collapse sidebar').click()


def reference_diff(screenshot, path, viewport, browser_version, reference_dir, references):
    name = path.name
    if reference_dir is None or name not in references:
        return None
    approved = references[name]
    assert approved['approved_by'].strip(), f'{name} needs a reviewer'
    assert re.fullmatch('[0-9a-f]{40}', approved['source_sha']), f'{name} needs its source SHA'
    assert approved['viewport'] == list(viewport), f'{name} viewport differs from approval'
    assert approved['browser_version'] == browser_version, f'{name} browser version differs from approval'
    assert approved['fixture_revision'].strip(), f'{name} needs its fixture revision'
    assert approved['theme'].strip(), f'{name} needs its recorded theme'
    threshold = approved['max_changed_pixel_fraction']
    assert 0 <= threshold < 1, f'{name} needs a fractional tolerance below 1'
    actual = Image.open(io.BytesIO(screenshot)).convert('RGB')
    reference = Image.open(reference_dir / name).convert('RGB')
    assert actual.size == reference.size, f'{name} dimensions differ from approved reference'
    differences = ImageChops.difference(actual, reference)
    if differences.getbbox() is None:
        return {'fraction': 0, 'threshold': threshold}
    difference_channels = differences.split()
    mask = ImageChops.lighter(ImageChops.lighter(*difference_channels[:2]), difference_channels[2])
    fraction = (actual.width * actual.height - mask.histogram()[0]) / (actual.width * actual.height)
    diff_image = path.with_name(f'{path.stem}-reference-diff.png')
    differences.save(diff_image)
    return {'fraction': fraction, 'threshold': threshold, 'image': diff_image.name}


class VisualReport:
    def __init__(self, evidence, viewport, page, diagnostics, criteria, reproduction):
        self.candidate, self.output, self.entries, self.write, self.reference_dir, self.references = evidence
        self.viewport = viewport
        self.page = page
        self.diagnostics = diagnostics
        self.reproduction = reproduction
        self.criteria = criteria
        self.browser_version = page.context.browser.version

    def record(self, criterion, actual, anchor=None, status='pass', defects=()):
        width, height = self.viewport
        filename = f'{criterion}-{width}x{height}.png'
        entry = {
            'criterion': criterion, 'candidate_sha': self.candidate, 'viewport': [width, height],
            'browser_version': self.browser_version,
            'expected': CRITERIA[criterion], 'actual': actual, 'result': status,
            'screenshot': None, 'layout_defects': list(defects), 'diagnostics': self.diagnostics,
            'reproduce': self.reproduction,
        }
        self.entries[criterion, width, height] = entry
        try:
            if status == 'pass':
                stable(self.page)
                if anchor is not None:
                    anchor.scroll_into_view_if_needed()
                assert not self.diagnostics['page_errors'], self.diagnostics['page_errors']
                assert not self.diagnostics['local_http_errors'], self.diagnostics['local_http_errors']
                entry['layout'] = self.page.evaluate("""() => {
                    const main = document.querySelector('main');
                    const table = document.querySelector('.mct-hl-felt, .pb-felt, .hs-felt');
                    const bounds = element => {
                        if (!element) return null;
                        const rect = element.getBoundingClientRect();
                        return { x: rect.x, y: rect.y, width: rect.width, height: rect.height };
                    };
                    return {
                        css_viewport_width: window.innerWidth,
                        document_width: document.documentElement.scrollWidth,
                        main_width: main.clientWidth,
                        main_scroll_width: main.scrollWidth,
                        main_scroll_top: main.scrollTop,
                        felt: bounds(table),
                    };
                }""")
                sizes = entry['layout']
                if (sizes['document_width'] > sizes['css_viewport_width'] + 1
                        or sizes['main_scroll_width'] > sizes['main_width'] + 1):
                    entry['layout_defects'].append('Horizontal content overflow exceeds one CSS pixel.')
            screenshot = self.page.screenshot(path=self.output / filename, animations='disabled', timeout=5000)
            entry['screenshot'] = filename
            if status == 'pass':
                diff = reference_diff(screenshot, self.output / filename, self.viewport, self.browser_version,
                                      self.reference_dir, self.references)
                if diff is not None:
                    entry['approved_reference_diff'] = diff
                    assert diff['fraction'] <= diff['threshold'], f'{criterion} visual difference exceeds approved tolerance'
        except Exception as error:
            entry.update(result='fail', actual=f'{actual} Screenshot or diagnostic check failed. {error}')
            if status == 'pass':
                raise
        finally:
            self.write()

    def complete(self, error):
        missing = [criterion for criterion in self.criteria if (criterion, *self.viewport) not in self.entries]
        if not missing:
            return
        if error is not None:
            self.record(missing.pop(0), str(error), status='fail')
        for criterion in missing:
            width, height = self.viewport
            self.entries[criterion, width, height] = {
                'criterion': criterion, 'candidate_sha': self.candidate, 'viewport': [width, height],
                'browser_version': self.browser_version,
                'expected': CRITERIA[criterion], 'actual': 'An earlier checkpoint did not complete.',
                'result': 'blocked', 'screenshot': None, 'layout_defects': [], 'diagnostics': self.diagnostics,
                'reproduce': self.reproduction,
            }
        self.write()


def report_for(request, evidence, viewport, test_page, criteria):
    page, diagnostics = test_page
    return VisualReport(evidence, viewport, page, diagnostics, criteria, f'python -m pytest -q {request.node.nodeid}')


def assert_startup(page, candidate):
    expect(page.get_by_role('heading', name='♠ Montana Cash Game Trainer')).to_be_visible()
    expect(page.get_by_role('button', name='Start Logging')).to_be_visible()
    expect(page.get_by_text(f'MCT staging · local · candidate {candidate}', exact=True)).to_be_visible()
    stable(page)


def test_navigation(request, evidence, viewport, test_page):
    page, _ = test_page
    report = report_for(request, evidence, viewport, test_page, ('B-01', 'B-02', 'B-08'))
    try:
        assert_startup(page, report.candidate)
        expect(page.get_by_text('HandLogger storage is local SQLite.', exact=False)).to_be_visible()
        banner = page.get_by_text(f'MCT staging · local · candidate {report.candidate}', exact=True)
        title = page.get_by_role('heading', name='♠ Montana Cash Game Trainer')
        for identity in (title, banner):
            assert identity.evaluate("""node => {
                const box = node.getBoundingClientRect();
                const headerBottom = document.querySelector('[data-testid="stHeader"]')
                    ?.getBoundingClientRect().bottom ?? 0;
                const center = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
                return box.x >= -1 && box.top >= headerBottom - 1 && box.right <= innerWidth + 1
                    && box.bottom <= innerHeight + 1 && node.contains(center);
            }"""), 'Staging title or candidate banner is clipped or covered by the toolbar'
        report.record('B-01', 'The unobscured staging banner matched the candidate SHA and HandLogger startup rendered.',
                      banner)
        select_room(page, 'Adaptive Drills')
        heading = page.get_by_role('heading', name=re.compile('Adaptive Drills'))
        expect(heading).to_be_visible()
        select_room(page, 'HandLogger')
        expect(page.get_by_role('button', name='Start Logging')).to_be_visible()
        report.record('B-02', 'Sidebar reached Adaptive Drills and returned to HandLogger.',
                      page.get_by_role('combobox', name='Room'))
        select_room(page, 'High Stakes Decision Lab')
        high = page.get_by_role('heading', name='High Stakes Decision Lab')
        expect(high).to_be_visible()
        expect(page.get_by_text('Decision training', exact=True)).to_be_visible()
        expect(page.get_by_role('button', name='Lock prediction & reveal')).to_be_visible()
        report.record('B-08', 'High Stakes rendered the bundled decision-training controls.', high)
    except Exception as error:
        report.complete(error)
        raise


def choose_player(page, name):
    player = page.get_by_role('combobox', name='Find / select player')
    player.fill(name)
    page.get_by_role('option', name=name, exact=True).click()
    expect(player).to_have_value(name)
    stable(page)
    return player


def set_seat(page, seat, player):
    control = page.get_by_role('radiogroup', name='Seat')
    control.get_by_text(f'S{seat}', exact=True).click()
    expect(page.locator('.mct-hl-seat b').get_by_text(f'S{seat} {player}', exact=True)).to_be_visible()
    expect(control.get_by_role('radio', name=f'S{seat}', exact=True)).not_to_be_checked()
    stable(page)


def enter_card(page, rank, suit):
    page.get_by_role('button', name='＋', exact=True).first.click()
    ranks = page.get_by_role('radiogroup', name='Rank')
    ranks.get_by_text(rank, exact=True).click()
    expect(ranks.get_by_role('radio', name=rank, exact=True)).to_be_checked()
    stable(page)
    suit_name = {'♠': 'Spades', '♥': 'Hearts', '♣': 'Clubs', '♦': 'Diamonds'}[suit]
    page.get_by_role('button', name=f'{rank}{suit} {suit_name}', exact=True).click()
    expect(page.get_by_role('button', name=rank + suit, exact=True)).to_be_visible()
    stable(page)


def saved_hand_backup(page):
    stable(page)
    summary = page.locator('summary').get_by_text('Hand Library · Backup · New session', exact=True)
    download_button = page.get_by_role('button', name='Download HandLogger JSON backup')
    if not download_button.is_visible():
        summary.click()
    with page.expect_download() as download_info:
        download_button.click()
    path = download_info.value.path()
    backup = json.loads(path.read_text())
    synthetic = [row for row in backup['tables']['hands'] if row['raw_text'] == 'Synthetic visual QA hand']
    assert len(synthetic) == 1
    hand = synthetic[0]
    changes = [row for row in backup['tables']['seat_changes'] if row['session_id'] == hand['session_id']]
    assert sorted(row['seat'] for row in changes) == [1, 1, 2]
    return hand


def test_handlogger(request, evidence, viewport, test_page, server):
    page, _ = test_page
    report = report_for(request, evidence, viewport, test_page, ('B-03', 'B-04', 'B-05', 'B-06', 'B-07'))
    try:
        assert_startup(page, report.candidate)
        player = choose_player(page, 'Ada QA')
        report.record('B-03', 'Search selected Ada QA and preserved the input across the rerun.', player)
        set_seat(page, 1, 'Ada QA')
        choose_player(page, 'Bo QA')
        expect(page.locator('.mct-hl-seat b').get_by_text('S1 Ada QA', exact=True)).to_be_visible()
        set_seat(page, 1, 'Bo QA')
        choose_player(page, 'Cy QA')
        set_seat(page, 2, 'Cy QA')
        felt = page.locator('.mct-hl-felt')
        report.record('B-04', 'S1 was reassigned from Ada QA to Bo QA after reset; S2 accepted Cy QA.', felt)
        page.get_by_role('button', name='Start Logging').click()
        expect(page.get_by_role('button', name='✎ Seats')).to_be_visible()
        betting = page.locator('.st-key-handlogger-betting')
        raise_button = betting.get_by_role('button', name='Raise', exact=True)
        call_button = betting.get_by_role('button', name='Call', exact=True)
        expect(raise_button).to_be_enabled()
        raise_button.click()
        expect(page.locator('.hl37-row')).to_have_count(1)
        stable(page)
        call_button.click()
        recorded = page.locator('.hl37-row')
        expect(recorded).to_have_count(2)
        expect(recorded.nth(0)).to_contain_text('Bo QA')
        expect(recorded.nth(0)).to_contain_text('2-bet')
        expect(recorded.nth(1)).to_contain_text('Cy QA')
        expect(recorded.nth(1)).to_contain_text('call')
        stable(page)
        page.get_by_role('button', name='Next street →').click()
        expect(page.get_by_role('radio', name='Flop', exact=True)).to_be_checked()
        for rank, suit in [('A', '♠'), ('K', '♦'), ('2', '♥')]:
            enter_card(page, rank, suit)
        cards = page.get_by_role('button', name=re.compile(r'^(A♠|K♦|2♥)$'))
        expect(cards).to_have_text(['A♠', 'K♦', '2♥'])
        report.record('B-05', 'A♠, K♦ and 2♥ appeared in the three ordered board slots.', cards.first)

        page.get_by_role('button', name='Preview hand').click()
        expect(page.get_by_text('S1 · Bo QA: raise', exact=True)).to_be_visible()
        expect(page.get_by_text('S2 · Cy QA: call', exact=True)).to_be_visible()
        report.record('B-06', 'Raise and Call recorded both actions before the street advanced to Flop. Preview retained them.',
                      page.get_by_text('S1 · Bo QA: raise', exact=True))

        notes = page.get_by_role('textbox', name='Showdown, context or shorthand')
        notes.fill('Synthetic visual QA hand')
        notes.press('Tab')
        page.get_by_role('button', name='Save hand → Next hand').click()
        expect(page.get_by_text(re.compile(r'Saved hand .* to local SQLite'))).to_be_visible()
        saved = saved_hand_backup(page)
        page.goto('about:blank')
        server.stop()
        server.start()
        page.goto(server.url)
        expect(page.get_by_role('button', name='✎ Seats')).to_be_visible()
        restored = saved_hand_backup(page)
        assert restored == saved
        parsed = json.loads(restored['parsed_json'])
        assert parsed['table_snapshot']['1']['name'] == 'Bo QA'
        assert parsed['table_snapshot']['2']['name'] == 'Cy QA'
        assert [event['action'] for event in parsed['events'] if event['type'] == 'action'] == ['raise', 'call']
        assert [event['cards'] for event in parsed['events'] if event['type'] == 'board'] == [['As', 'Kd', '2h']]
        summary = page.locator('summary').get_by_text(re.compile('Synthetic visual QA hand'))
        expect(summary).to_be_visible()
        summary.click()
        entry = page.get_by_text('Synthetic visual QA hand', exact=True)
        expect(entry).to_be_visible()
        report.record('B-07', 'A Streamlit process restart retained the sole exported hand and its ID, seats, actions and ordered flop.', entry)
    except Exception as error:
        report.complete(error)
        raise


def test_pluribus(request, evidence, viewport, test_page, server):
    page, _ = test_page
    report = report_for(request, evidence, viewport, test_page, ('B-09',))
    try:
        assert_startup(page, report.candidate)
        select_room(page, 'Pluribus Decision Lab')
        expect(page.get_by_role('heading', name=re.compile('Pluribus Decision Lab'))).to_be_visible()
        score = page.get_by_role('heading', name='Hand complete · Pluribus scorecard')
        expect(page.get_by_text('Preflop · Decision 1/2', exact=True)).to_be_visible()
        expect(score).to_have_count(0)
        expect(page.get_by_text('What will Pluribus do?', exact=True)).to_be_visible()
        before = report.output / f'B-09-before-{viewport[0]}x{viewport[1]}.png'
        table = page.locator('.pb-felt')
        table.scroll_into_view_if_needed()
        page.screenshot(path=before, animations='disabled')
        page.get_by_text('Check / call', exact=True).click()
        page.get_by_role('button', name='Lock prediction & continue').click()
        expect(page.get_by_text('Flop · Decision 2/2', exact=True)).to_be_visible()
        expect(score).to_have_count(0)
        expect(page.get_by_text('CORRECT · Decision', exact=False)).to_have_count(0)
        page.get_by_text('Fold', exact=True).click()
        page.get_by_role('button', name='Finish hand & show score').click()
        expect(score).to_be_visible()
        stable(page)
        agreement = page.locator('[data-testid="stMetric"]').filter(
            has=page.get_by_text('Agreement', exact=True)
        )
        expect(agreement).to_have_count(1)
        value = agreement.get_by_test_id('stMetricValue')
        expect(value).to_have_count(1)
        expect(value).to_have_text('100.0%')
        expect(value).to_be_visible()
        db = (server.data_dir / 'trainer.sqlite3').as_uri()
        with closing(sqlite3.connect(db + '?mode=ro', uri=True)) as connection:
            assert connection.execute(
                'SELECT hand_key, guess, actual FROM pluribus_predictions ORDER BY guess'
            ).fetchall() == [
                ('Synthetic staging hand|9001|0|2', 'Check / call', 'Check / call'),
                ('Synthetic staging hand|9001|0|6', 'Fold', 'Fold'),
            ]
        report.record('B-09', f'Synthetic two-decision hand revealed 100% agreement only after the final submission and persisted two unique rows. Pre-reveal evidence is {before.name}.', score)
    except Exception as error:
        report.complete(error)
        raise


@pytest.mark.parametrize('room', ('LiveHighStakes', 'Helena'))
def test_handlogger_revision2(browser, viewport, room, server, evidence):
    """Publish the two-mode Revision 2 screenshot and layout matrix in browser CI."""
    from browser_handlogger_revision2 import run_revision2_handlogger_mode

    candidate, output, *_ = evidence
    stem = f'{room}-{viewport[0]}x{viewport[1]}'
    run_revision2_handlogger_mode(browser, viewport, room, (server, candidate, output, stem))
