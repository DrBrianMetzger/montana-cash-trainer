"""Exact-head HandLogger Revision 2 browser evidence, using isolated SQLite."""

from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3

import pytest
from playwright.sync_api import expect

from browser_acceptance import IsolatedServer, assert_startup, browser, choose_player, git, stable, viewport


ROOMS = {
    "LiveHighStakes": ("Garrett Adelstein", "Mariano"),
    "Helena": ("Ada QA", "Bo QA"),
}
BASELINE = os.environ.get("MCT007_BASELINE") == "1"
FELT = ".mct-hl-felt"
SAVE = "Save hand → Next hand"


@pytest.fixture
def mct007_server(tmp_path, viewport, room):
    candidate = git("rev-parse", "HEAD")
    assert candidate == os.environ.get("MCT_BROWSER_CANDIDATE_SHA", candidate)
    output = Path(os.environ.get("MCT_BROWSER_ARTIFACT_DIR", "reports/browser")).resolve()
    output.mkdir(parents=True, exist_ok=True)
    stem = f"{room}-{viewport[0]}x{viewport[1]}"
    server = IsolatedServer(candidate, tmp_path / "data", output / f"{stem}-server.log")
    server.start()
    try:
        yield server, candidate, output, stem
    finally:
        server.stop()


def _context(browser, viewport, server):
    width, height = viewport
    context = browser.new_context(
        viewport={"width": width, "height": height}, is_mobile=width < 600,
        has_touch=width < 600, device_scale_factor=1,
    )
    context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(server.url + "/")
                  else route.abort())
    return context


def _select_room(page, room):
    control = page.get_by_role("combobox", name="Room", exact=True)
    control.click()
    page.get_by_role("option", name=room, exact=True).click()
    indicator = {"LiveHighStakes": "Garrett", "OnlineHighStakes": "Linus", "Helena": "ME"}[room]
    if page.get_by_role("button", name="Start Logging").is_visible():
        expect(_button(page, indicator).or_(_button(page, "✎ Seats"))).to_be_visible()
    stable(page)


def _set_seat(page, n, name):
    picker = page.get_by_role("combobox", name="Find / select player")
    picker.click()
    picker.fill(name)
    page.get_by_role("option", name=name, exact=True).click()
    expect(picker).to_have_value(name)
    stable(page)
    group = page.get_by_role("radiogroup", name="Seat", exact=True)
    group.get_by_text(f"S{n}", exact=True).click()
    badge = page.locator(f"{FELT} .mct-hl-seat b").filter(has_text=re.compile(rf"^S{n} "))
    expect(badge).not_to_have_text(f"S{n} Empty")
    stable(page)


def _scroll_anchor(anchor):
    anchor.evaluate("""node => {
        node.scrollIntoView({block: 'start', behavior: 'instant'});
        const main = document.querySelector('main');
        const header = document.querySelector('[data-testid=stHeader]');
        const top = Math.max(0, header?.getBoundingClientRect().bottom || 0);
        if (main.scrollTop > 0) main.scrollTop -= top;
        else if (window.scrollY > 0) window.scrollBy(0, -top);
    }""")


def _geometry(page, anchor, controls_start, controls_end, save):
    _scroll_anchor(anchor)
    return page.evaluate("""([controlsStart, controlsEnd, save]) => {
        const main = document.querySelector('main');
        const box = element => {
            const r = element.getBoundingClientRect();
            return {left:r.left, right:r.right, top:r.top, bottom:r.bottom, width:r.width, height:r.height};
        };
        const visibleTop = Math.max(0,
            document.querySelector('[data-testid=stHeader]')?.getBoundingClientRect().bottom || 0);
        const visibleBottom = Math.min(window.innerHeight, main.getBoundingClientRect().bottom);
        const table = document.querySelector('.mct-hl-felt');
        const t = table ? box(table) : null;
        const first = box(controlsStart);
        const last = box(controlsEnd);
        const controls = {...first, bottom: last.bottom, height: last.bottom - first.top};
        const saveButton = box(save);
        const overlap = Math.max(0, Math.min(controls.bottom, visibleBottom)
            - Math.max(controls.top, visibleTop));
        const scrollPosition = () => main.scrollTop || window.scrollY;
        const scrolled = scrollPosition();
        save.scrollIntoView({block:'nearest', behavior:'instant'});
        const saveScroll = Math.max(0, scrollPosition() - scrolled);
        controlsStart.scrollIntoView({block:'start', behavior:'instant'});
        if (main.scrollTop > 0) main.scrollTop -= visibleTop;
        else if (window.scrollY > 0) window.scrollBy(0, -visibleTop);
        const actionStart = scrollPosition();
        save.scrollIntoView({block:'nearest', behavior:'instant'});
        const actionSaveScroll = Math.max(0, scrollPosition() - actionStart);
        return {
            viewport: [window.innerWidth, window.innerHeight],
            horizontal_overflow_px: Math.max(document.documentElement.scrollWidth - innerWidth,
                                             main.scrollWidth - main.clientWidth),
            anchor: table ? 'felt' : 'primary action group fallback',
            felt: t, primary_controls: controls, save_button: saveButton,
            felt_background: table ? getComputedStyle(table).backgroundImage : null,
            actionable_top: visibleTop, actionable_bottom: visibleBottom,
            action_gap_px: t ? controls.top - t.bottom : null,
            visible_action_height_px: overlap,
            action_fraction_visible: controls.height ? overlap / controls.height : 0,
            fully_simultaneous: !!t && t.top >= visibleTop - 1 && t.bottom <= visibleBottom + 1
                && controls.top >= visibleTop - 1 && controls.bottom <= visibleBottom + 1,
            residual_action_scroll_px: Math.max(0, controls.bottom - visibleBottom),
            save_scroll_from_anchor_px: saveScroll,
            save_scroll_from_action_start_px: actionSaveScroll,
            seat_boxes: table ? [...table.querySelectorAll('.mct-hl-seat')].map(box) : [],
        };
    }""", [controls_start.element_handle(), controls_end.element_handle(), save.element_handle()])


def _rows(controls):
    boxes = controls.evaluate_all("""nodes => nodes.map(node => {
        const bounds = node.getBoundingClientRect();
        return {left: bounds.left, top: bounds.top, width: bounds.width, height: bounds.height,
                text: node.textContent.trim(), color: getComputedStyle(node).color};
    })""")
    return {"row_count": len({round(box["top"]) for box in boxes}), "items": boxes}


def _shot(page, output, stem, stage, anchor):
    _scroll_anchor(anchor)
    path = output / f"{stem}-{stage}.png"
    page.screenshot(path=path, animations="disabled")
    return path.name


@pytest.mark.parametrize("room", ROOMS)
def test_baseline_handlogger_measurements(browser, viewport, room, mct007_server):
    if not BASELINE:
        pytest.skip("Before-only evidence uses the unchanged dbcdf52 checkout.")
    server, candidate, output, stem = mct007_server
    context = _context(browser, viewport, server)
    page = context.new_page()
    try:
        page.goto(server.url)
        assert_startup(page, candidate)
        _select_room(page, room)
        for n, name in enumerate(ROOMS[room], 1):
            _set_seat(page, n, name)
        setup = _shot(page, output, stem, "setup", page.locator(FELT))
        page.get_by_role("button", name="Start Logging").click()
        expect(page.get_by_role("button", name="✎ Seats")).to_be_visible()
        expect(page.locator(FELT)).to_have_count(0)
        stable(page)
        action = page.get_by_text("Action", exact=True)
        next_street = page.get_by_role("button", name="Next street →")
        save = page.get_by_role("button", name=SAVE)
        expect(next_street).to_be_visible()
        measurements = _geometry(page, action, action, next_street, save)
        assert measurements["primary_controls"]["height"] > 0
        action_shot = _shot(page, output, stem, "action", action)
        page.get_by_role("button", name="＋", exact=True).first.click()
        ranks = page.get_by_role("radiogroup", name="Rank")
        ranks.get_by_text("A", exact=True).click()
        stable(page)
        rank_geometry = _rows(ranks.get_by_role("radio"))
        suits = page.get_by_role("button", name=re.compile(r"^[♠♥♣♦]$"))
        suit_geometry = _rows(suits)
        picker = _shot(page, output, stem, "picker", ranks)
        suits.first.click()
        expect(_button(page, "A♠")).to_be_visible()
        _button(page, "R").first.click()
        expect(page.locator(".hl37-row")).to_have_count(1)
        _button(page, "C").first.click()
        expect(page.locator(".hl37-row")).to_have_count(2)
        notes = page.get_by_role("textbox", name="Showdown, context or shorthand")
        notes.fill(NOTE)
        notes.press("Tab")
        stable(page)
        expect(save).to_be_enabled()
        save_geometry = _geometry(page, action, action, next_street, save)
        save_shot = _shot(page, output, stem, "save", save)
        (output / f"{stem}.json").write_text(json.dumps({
            "sha": candidate, "room": room, "geometry": measurements,
            "save_ready_geometry": save_geometry,
            "rank_geometry": rank_geometry, "suit_geometry": suit_geometry,
            "screenshots": [setup, action_shot, picker, save_shot],
        }, indent=2) + "\n")
    finally:
        context.close()


SUITS = {"♠": ("Spades", "s"), "♥": ("Hearts", "h"), "♣": ("Clubs", "c"), "♦": ("Diamonds", "d")}
NOTE = "Synthetic Revision 2 HandLogger QA hand with custom user-authored notes."
BETTING = ".st-key-handlogger-betting"


def _seat_rows(server, room):
    db = server.data_dir / "handlogger.sqlite3"
    with closing(sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True)) as connection:
        return connection.execute("""
            SELECT seat.seat, player.id, player.name, seat.stack_estimate, seat.active
            FROM seats seat JOIN sessions session ON seat.session_id=session.id
            LEFT JOIN players player ON player.id=seat.player_id
            WHERE session.room=? AND session.closed_at IS NULL ORDER BY seat.seat
        """, (room,)).fetchall()


def _button(page_or_group, name):
    return page_or_group.get_by_role("button", name=name, exact=True)


def _street(page, name):
    page.get_by_role("radiogroup", name="Street").get_by_text(name, exact=True).click()
    expect(page.get_by_role("radio", name=name, exact=True)).to_be_checked()
    stable(page)


def _rank(page, rank):
    ranks = page.get_by_role("radiogroup", name="Rank", exact=True)
    ranks.get_by_text(rank, exact=True).click()
    expect(ranks.get_by_role("radio", name=rank, exact=True)).to_be_checked()
    return ranks


def _suit(page, rank, suit):
    return _button(page, f"{rank}{suit} {SUITS[suit][0]}")


def _board_slots(page):
    return page.locator('[class*="_slot_"]:not([class*="_hole_slot_"])').get_by_role(
        "button", name=re.compile(r"^(?:＋|[AKQJT2-9][♠♥♣♦])$")
    )


def _pick(page, slot, rank, suit):
    slot.click()
    ranks = _rank(page, rank)
    _suit(page, rank, suit).click()
    expect(ranks).to_have_count(0)
    stable(page)


def _anchor_metrics(page, save):
    felt = page.locator(FELT)
    group = page.locator(BETTING)
    layout = _geometry(page, felt, group, group, save)
    return layout


def _assert_layout(layout, viewport):
    assert layout["horizontal_overflow_px"] <= 1, layout
    assert 0 <= layout["action_gap_px"] <= 80, layout
    assert layout["felt"]["height"] <= 180, layout
    assert "gradient" in layout["felt_background"], layout
    assert 0 < layout["action_fraction_visible"] <= 1, layout
    if viewport[0] >= 600:
        assert layout["fully_simultaneous"], layout
    else:
        assert layout["felt"]["height"] + layout["visible_action_height_px"] <= viewport[1]
    assert len(layout["seat_boxes"]) in (8, 9)


def _picker_geometry(ranks, suits):
    rank_geometry = _rows(ranks.get_by_role("radio"))
    suit_geometry = _rows(suits)
    suit_colors = suits.evaluate_all("""buttons => buttons.map(button => {
        const child = button.querySelector('[style*="color"]');
        const color = getComputedStyle(child || button).color;
        const caption = button.querySelector('[data-testid="stMarkdownContainer"] p');
        const range = document.createRange();
        range.selectNodeContents(caption);
        const outer = button.getBoundingClientRect();
        const available = caption.getBoundingClientRect();
        const inside = [...range.getClientRects()].every(rect =>
            rect.left >= Math.max(outer.left, available.left) - 1 &&
            rect.right <= Math.min(outer.right, available.right) + 1 &&
            rect.top >= outer.top - 1 && rect.bottom <= outer.bottom + 1);
        return {label: button.innerText, color, caption_within_button: inside,
                caption_overflow_px: caption.scrollWidth - caption.clientWidth};
    })""")
    return {"ranks": rank_geometry, "suits": suit_geometry, "suit_colors": suit_colors}


def _visible_heading(heading):
    return heading.evaluate("""node => {
        const range = document.createRange();
        range.selectNodeContents(node);
        const bounds = range.getBoundingClientRect();
        const x = (bounds.left + bounds.right) / 2;
        return [.25, .5, .65, .8, .9].map(fraction => {
            const top = document.elementFromPoint(x, bounds.top + bounds.height * fraction);
            return {fraction, unobscured: node.contains(top),
                    foreground: top?.closest('[data-testid]')?.getAttribute('data-testid')};
        });
    }""")


def _visible_recap(page):
    return page.locator(".hl37-row").evaluate_all("""rows => rows.map(row => {
        const rect = row.getBoundingClientRect();
        const parts = [...row.querySelectorAll('.hl37-name, .hl37-chip')];
        return { text: row.innerText, parts: parts.map(part => {
            const bounds = part.getBoundingClientRect();
            return { text: part.innerText, overflow: part.scrollWidth - part.clientWidth,
                     contained: bounds.left >= rect.left - 1 && bounds.right <= rect.right + 1 };
        })};
    })""")


def _save_overlap(page, save):
    _scroll_anchor(save)
    return save.evaluate("""button => {
        const rect = button.getBoundingClientRect();
        const point = document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2);
        const intersect = [...document.querySelectorAll('main button')].filter(other => {
            if (other === button || !other.getClientRects().length) return false;
            const b = other.getBoundingClientRect();
            return Math.min(rect.right, b.right) - Math.max(rect.left, b.left) > 1
                && Math.min(rect.bottom, b.bottom) - Math.max(rect.top, b.top) > 1;
        });
        return {center_reachable: button.contains(point), overlaps: intersect.map(item => item.innerText)};
    }""")


def _backup(page, room):
    stable(page)
    summary = page.locator("summary").get_by_text("Hand Library · Backup · New session", exact=True)
    download = _button(page, "Download HandLogger JSON backup")
    if not download.is_visible():
        summary.click()
    with page.expect_download() as event:
        download.click()
    backup = json.loads(event.value.path().read_text())
    legacy = next(row for row in backup["tables"]["hands"] if row["id"] == "mct-staging-zebra-hand")
    assert "hole_card_observations" not in json.loads(legacy["parsed_json"])
    hands = [row for row in backup["tables"]["hands"] if row["raw_text"] == NOTE]
    assert len(hands) == 1
    hand = hands[0]
    assert any(row["id"] == hand["session_id"] and row["room"] == room
               for row in backup["tables"]["sessions"])
    return hand


def _fresh_page(browser, viewport, server):
    context = _context(browser, viewport, server)
    page = context.new_page()
    page.set_default_timeout(8000)
    page.goto(server.url)
    return context, page


@pytest.mark.skipif(BASELINE, reason="Revision 2 checks require its implementation.")
@pytest.mark.parametrize("room", ROOMS)
def test_revision2_handlogger_modes(browser, viewport, room, mct007_server):
    run_revision2_handlogger_mode(browser, viewport, room, mct007_server)


def run_revision2_handlogger_mode(browser, viewport, room, execution):
    server, candidate, output, stem = execution
    context, page = _fresh_page(browser, viewport, server)
    evidence = {"sha": candidate, "room": room, "browser": browser.version,
                "viewport": viewport, "screenshots": {}, "criteria": {}}
    proof = evidence["criteria"]
    shots = evidence["screenshots"]
    try:
        assert_startup(page, candidate)
        _select_room(page, room)
        first, second = ROOMS[room]
        for n, name in enumerate((first, second), 1):
            _set_seat(page, n, name)
            picker = page.get_by_role("combobox", name="Find / select player")
            assert picker.input_value() != name, "Active selection remained after successful assignment"
        occupied = _seat_rows(server, room)
        assert [row[2] for row in occupied[:2]] == [first, second]
        choose_player(page, first)
        page.get_by_role("radiogroup", name="Seat").get_by_text("S2", exact=True).click()
        expect(page.get_by_text(re.compile(r"already (?:assigned|seated|in|occupies)"), exact=False)).to_be_visible()
        stable(page)
        assert _seat_rows(server, room) == occupied
        proof["AC-01"] = "Two distinct identities, cleared active picker, rejected duplicate without moving players."
        shots["setup"] = _shot(page, output, stem, "setup", page.locator(FELT))

        _button(page, "Start Logging").click()
        expect(_button(page, "✎ Seats")).to_be_visible()
        stable(page)
        felt = page.locator(FELT)
        betting = page.locator(BETTING)
        save = _button(page, SAVE)
        expect(felt).to_be_visible()
        expect(_board_slots(page)).to_have_count(0)
        evidence["layout"] = _anchor_metrics(page, save)
        shots["action"] = _shot(page, output, stem, "action", felt)
        _assert_layout(evidence["layout"], viewport)
        expect(betting.get_by_text(re.compile("Preflop"), exact=False).first).to_be_visible()
        preflop_heading = betting.get_by_role("heading", name="Preflop action", exact=True)
        evidence["preflop_heading"] = _visible_heading(preflop_heading)
        assert all(probe["unobscured"] for probe in evidence["preflop_heading"]), evidence["preflop_heading"]
        expect(betting.get_by_role("combobox", name="Acting player")).to_be_visible()
        raise_button = _button(betting, "Raise")
        _button(betting, "All in").focus()
        page.keyboard.press("Tab")
        expect(raise_button).to_be_focused()
        assert raise_button.evaluate("button => getComputedStyle(button).outlineStyle != 'none'")
        assert raise_button.evaluate("button => Number.parseFloat(getComputedStyle(button).fontSize) >= 12")
        raise_button.press("Enter")
        expect(page.locator(".hl37-row")).to_have_count(1)
        stable(page)
        _button(betting, "Call").click()
        expect(page.locator(".hl37-row")).to_have_count(2)
        stable(page)
        evidence["recap"] = _visible_recap(page)
        assert all(part["overflow"] <= 1 and part["contained"]
                   for row in evidence["recap"] for part in row["parts"]), evidence["recap"]
        notes = page.get_by_role("textbox", name="Showdown, context or shorthand")
        notes.fill(NOTE)
        notes.press("Tab")
        amounts = page.locator("summary").get_by_text(re.compile("Wager amounts"))
        amounts.click()
        raise_to = page.get_by_role("textbox", name=re.compile("raise TO", re.I))
        raise_to.fill("12")
        raise_to.press("Tab")
        stable(page)
        _button(page, "Next street →").click()
        expect(page.get_by_role("radio", name="Flop", exact=True)).to_be_checked()
        slots = _board_slots(page)
        expect(slots).to_have_count(3)
        board_heading = page.get_by_role("heading", name="Board", exact=True)
        _scroll_anchor(board_heading)
        evidence["board_heading"] = _visible_heading(board_heading)
        assert all(probe["unobscured"] for probe in evidence["board_heading"]), evidence["board_heading"]
        slots.first.click()
        ranks = _rank(page, "A")
        suits = page.get_by_role("button", name=re.compile(r"^A[♠♥♣♦] (Spades|Hearts|Clubs|Diamonds)$"))
        expect(suits).to_have_count(4)
        evidence["picker"] = _picker_geometry(ranks, suits)
        shots["picker"] = _shot(page, output, stem, "picker", ranks)
        assert len(evidence["picker"]["ranks"]["items"]) == 13
        assert evidence["picker"]["ranks"]["row_count"] <= (1 if viewport[0] >= 600 else 2)
        assert evidence["picker"]["suits"]["row_count"] == 1
        for item in evidence["picker"]["suit_colors"]:
            assert item["caption_within_button"] and item["caption_overflow_px"] <= 1, item
            rgb = [int(value) for value in re.findall(r"\d+", item["color"])][:3]
            if any(suit in item["label"] for suit in ("Hearts", "Diamonds")):
                assert rgb[0] > rgb[1] + 50 and rgb[0] > rgb[2] + 50, item
            else:
                assert max(rgb) <= 80, item
        _suit(page, "A", "♠").click()
        expect(slots.nth(0)).to_have_text("A♠")
        evidence["matched_save_layout"] = _anchor_metrics(page, save)
        _pick(page, slots.nth(1), "K", "♦")
        _pick(page, slots.nth(2), "2", "♥")
        expect(slots).to_have_text(["A♠", "K♦", "2♥"])
        _street(page, "Turn")
        expect(slots).to_have_count(4)
        _pick(page, slots.nth(3), "3", "♣")
        _street(page, "River")
        expect(slots).to_have_count(5)
        _pick(page, slots.nth(4), "4", "♥")
        expect(slots).to_have_text(["A♠", "K♦", "2♥", "3♣", "4♥"])
        expect(notes).to_have_value(NOTE)
        proof["AC-04"] = "Zero preflop slots, progressive 3/4/5, ordered board and notes retained."
        _hole_cards(page, first)
        proof["AC-03"] = "One shared compact picker, named and colored suit row, full-deck alternative and cross-slot exclusion."
        proof["AC-05"] = "Keyboard Enter activated the named Raise; Call followed, both recaps readable, earlier actions retained."
        evidence["save_ready_layout"] = _anchor_metrics(page, save)
        evidence["save_overlap"] = _save_overlap(page, save)
        assert evidence["save_overlap"] == {"center_reachable": True, "overlaps": []}
        shots["save"] = _shot(page, output, stem, "save", save)
        _button(page, "Preview hand").click()
        recap = page.locator(".st-key-handlogger-recap")
        expect(recap.get_by_text(f"S1 · {first}: raise $12", exact=True)).to_be_visible()
        expect(recap.get_by_text("Board: As Kd 2h", exact=True)).to_be_visible()
        assert recap.get_by_role("paragraph").evaluate_all("""nodes => nodes.every(node =>
            node.scrollWidth <= node.clientWidth + 1 && node.scrollHeight <= node.clientHeight + 1)""")
        proof["AC-06"] = "Recorded geometry, action visibility, residual scroll, Save overlap, and keyboard activation."

        save.click()
        expect(page.get_by_text(re.compile(r"Saved hand .* to local SQLite"))).to_be_visible()
        first_backup = _backup(page, room)
        saved = json.loads(first_backup["parsed_json"])
        assert saved["supplemental_notes"] == NOTE
        assert [event["cards"] for event in saved["events"] if event["type"] == "board"] == [
            ["As", "Kd", "2h"], ["3c"], ["4h"],
        ]
        actions = [event for event in saved["events"] if event["type"] == "action"]
        assert [(event["player"], event["action"], event["amount"]) for event in actions[:2]] == [
            (first, "raise", 12), (second, "call", None),
        ]
        expected_observations = {"version": 1, "seats": [
            {"seat": 1, "player_id": saved["table_snapshot"]["1"]["player_id"],
             "cards": [{"status": "observed", "card": "Qs"}, {"status": "inferred", "inferred_card": "9d"}]},
            {"seat": 2, "player_id": saved["table_snapshot"]["2"]["player_id"],
             "cards": [{"status": "unknown"}, {"status": "unknown"}]},
        ]}
        assert saved["hole_card_observations"] == expected_observations

        fresh, fresh_page = _fresh_page(browser, viewport, server)
        try:
            _select_room(fresh_page, room)
            assert _backup(fresh_page, room) == first_backup
        finally:
            fresh.close()
        context.close()
        server.stop()
        server.start()
        restarted, reopen = _fresh_page(browser, viewport, server)
        try:
            _select_room(reopen, room)
            assert _backup(reopen, room) == first_backup
            summary = reopen.locator("summary").get_by_text(re.compile("Synthetic Revision 2 HandLogger QA hand"))
            summary.click()
            expect(reopen.get_by_text(NOTE, exact=True)).to_be_visible()
            shots["reopened"] = _shot(reopen, output, stem, "reopened", summary)
        finally:
            restarted.close()
        proof["AC-07"] = "Stable hand and player IDs, ordered cards/actions, amount and notes through JSON backup, fresh connection and process restart."
    except Exception as exc:
        evidence["failure"] = str(exc)
        try:
            shots["failure"] = f"{stem}-failure.png"
            page.screenshot(path=output / shots["failure"], animations="disabled", timeout=3000)
        except Exception:
            pass
        raise
    finally:
        context.close()
        (output / f"{stem}.json").write_text(json.dumps(evidence, indent=2) + "\n")


def _hole_cards(page, first):
    slots = _board_slots(page)
    slots.nth(4).click()
    picker = page.get_by_role("radiogroup", name="Card picker", exact=True)
    picker.get_by_text("GTO+ · 52-card grid", exact=True).click()
    expect(picker.get_by_role("radio", name=re.compile(r"52-card grid"))).to_be_checked()
    stable(page)
    expect(_suit(page, "A", "♠")).to_be_disabled()
    _button(page, "× Close picker").click()
    expect(page.get_by_role("radio", name=re.compile(r"52-card grid"))).to_have_count(0)

    panel = page.locator("summary").get_by_text("Hole cards", exact=True)
    panel.click()
    _select_option(page, "Player to record", f"S1 · {first}")

    hole_one = page.get_by_role("button", name=re.compile(r"^Hole card 1 ·"))
    hole_two = page.get_by_role("button", name=re.compile(r"^Hole card 2 ·"))
    expect(hole_one).to_have_text("Hole card 1 · Unknown")
    hole_one.click()
    ranks = page.get_by_role("radiogroup", name="Rank")
    _rank(page, "A")
    duplicate = _suit(page, "A", "♠")
    if duplicate.is_enabled():
        duplicate.click()
        expect(page.get_by_text(re.compile(r"already (?:used|on|entered|recorded)"), exact=False)).to_be_visible()
    expect(hole_one).to_have_text("Hole card 1 · Unknown")
    _rank(page, "Q")
    _suit(page, "Q", "♠").click()
    expect(ranks).to_have_count(0)
    expect(hole_one).to_contain_text("Q♠")
    hole_one.click()
    _button(page, "Clear selected card").click()
    expect(hole_one).to_have_text("Hole card 1 · Unknown")
    _pick(page, hole_one, "Q", "♠")
    expect(hole_two).to_have_text("Hole card 2 · Unknown")
    hole_two.click()
    page.get_by_text("Inferred card", exact=True).click()
    expect(page.get_by_role("switch", name="Inferred card")).to_be_checked()
    _rank(page, "9")
    _suit(page, "9", "♦").click()
    expect(ranks).to_have_count(0)
    expect(hole_two).to_contain_text("9♦")


def _select_option(page, label, option):
    dropdown = page.get_by_role("combobox", name=label, exact=True)
    expect(dropdown).to_be_visible()
    selected = dropdown.input_value()
    if (option.search(selected) if isinstance(option, re.Pattern) else selected == option):
        return
    dropdown.click()
    page.get_by_role("option", name=option, exact=isinstance(option, str)).click()
    stable(page)


@pytest.mark.skipif(BASELINE, reason="Revision 2 checks require its implementation.")
@pytest.mark.parametrize("viewport", [(1440, 900)], ids=["1440x900"])
@pytest.mark.parametrize("room", ["OnlineHighStakes"])
def test_revision2_online_roster(browser, viewport, room, mct007_server):
    server, candidate, output, stem = mct007_server
    context, page = _fresh_page(browser, viewport, server)
    try:
        assert_startup(page, candidate)
        _select_room(page, room)
        for n, name in enumerate(("Linus Loeliger", "PrOdigy"), 1):
            _set_seat(page, n, name)
            assert page.get_by_role("combobox", name="Find / select player").input_value() != name
        before = _seat_rows(server, room)
        assert [row[2] for row in before[:2]] == ["Linus Loeliger", "PrOdigy"]
        choose_player(page, "Linus Loeliger")
        page.get_by_role("radiogroup", name="Seat").get_by_text("S2", exact=True).click()
        expect(page.get_by_text(re.compile(r"already (?:assigned|seated|in|occupies)"), exact=False)).to_be_visible()
        assert _seat_rows(server, room) == before
        _shot(page, output, stem, "duplicate-rejected", page.locator(FELT))
    finally:
        context.close()


@pytest.mark.skipif(BASELINE, reason="Revision 2 checks require its implementation.")
@pytest.mark.parametrize("viewport", [(1440, 900)], ids=["1440x900"])
@pytest.mark.parametrize("room", ["Helena"])
def test_revision2_npc_fill_and_seat_management(browser, viewport, room, mct007_server):
    server, candidate, output, stem = mct007_server
    context, page = _fresh_page(browser, viewport, server)
    try:
        assert_startup(page, candidate)
        _set_seat(page, 1, "Ada QA")
        _set_seat(page, 2, "Bo QA")
        group = page.get_by_role("radiogroup", name="Seat")
        _button(page, "Empty").click()
        expect(page.get_by_text(re.compile("Empty mode", re.I))).to_be_visible()
        group.get_by_text("S2", exact=True).click()
        expect(page.locator(FELT).get_by_text("S2 Empty", exact=True)).to_be_visible()
        _set_seat(page, 2, "Cy QA")
        group.get_by_text("S1", exact=True).click()
        stack = page.get_by_role("spinbutton", name="Estimated stack ($)")
        expect(stack).to_be_visible()
        stack.fill("475")
        stack.press("Tab")
        _button(page, "Save stack").click()
        expect(page.locator(FELT).get_by_text("$475", exact=True)).to_be_visible()

        configured = _seat_rows(server, room)
        _button(page, "Fill NPCs").click()
        expect(page.locator(f"{FELT} .mct-hl-seat b").filter(has_text="Empty")).to_have_count(0)
        eight = _seat_rows(server, room)
        assert eight[:2] == configured[:2]
        assert len({row[1] for row in eight[:8]}) == 8
        assert all(re.fullmatch(r"NPC\d+", row[2]) for row in eight[2:8])
        assert eight[8][1] is None
        _button(page, "Fill NPCs").click()
        stable(page)
        assert _seat_rows(server, room) == eight

        page.get_by_text("Rare 9-seat layout", exact=True).click()
        expect(page.get_by_role("switch", name="Rare 9-seat layout")).to_be_checked()
        expect(page.locator(FELT).get_by_text("S9 Empty", exact=True)).to_be_visible()
        _button(page, "Fill NPCs").click()
        expect(page.locator(FELT).get_by_text(re.compile(r"^S9 NPC\d+$"))).to_be_visible()
        nine = _seat_rows(server, room)
        assert nine[:8] == eight[:8]
        assert len({row[1] for row in nine}) == 9
        _button(page, "Fill NPCs").click()
        stable(page)
        assert _seat_rows(server, room) == nine
        _shot(page, output, stem, "npc-nine", page.locator(FELT))
    finally:
        context.close()


@pytest.mark.skipif(BASELINE, reason="Revision 2 checks require its implementation.")
@pytest.mark.parametrize("viewport", [(1440, 900)], ids=["1440x900"])
@pytest.mark.parametrize("room", ["Helena"])
def test_revision2_replays_corrections_before_confirming_loss(browser, viewport, room, mct007_server):
    server, candidate, output, stem = mct007_server
    context, page = _fresh_page(browser, viewport, server)
    try:
        assert_startup(page, candidate)
        _set_seat(page, 1, "Ada QA")
        _set_seat(page, 2, "Bo QA")
        _button(page, "Start Logging").click()
        betting = page.locator(BETTING)
        _street(page, "Flop")
        _button(betting, "Bet").click()
        stable(page)
        _button(betting, "Call").click()
        rows = page.locator(".hl37-row")
        expect(rows).to_have_count(2)
        stable(page)
        correction = page.locator("summary").get_by_text("Correct an action", exact=True)
        correction.click()
        _select_option(page, "Recorded action", re.compile("Ada QA"))
        _select_option(page, "Corrected action", "All in")
        _button(page, "Review correction").click()
        expect(page.get_by_text("The corrected sequence keeps every later action.", exact=True)).to_be_visible()
        _button(page, "Confirm correction").click()
        expect(rows.first.locator(".hl37-A")).to_be_visible()
        expect(rows).to_have_count(2)
        expect(rows.nth(1)).to_contain_text("Bo QA")
        expect(rows.nth(1)).to_contain_text("call")
        stable(page)
        snapshot = rows.all_inner_texts()

        if not page.get_by_role("combobox", name="Corrected action").is_visible():
            correction.click()
        _select_option(page, "Corrected action", "Check")
        _button(page, "Review correction").click()
        expect(_button(page, "Confirm correction")).to_be_visible()
        invalidated = page.locator('ol[start="2"] li').get_by_text("Flop · S2 Bo QA · Call", exact=True)
        expect(invalidated).to_be_visible()
        assert rows.all_inner_texts() == snapshot
        _shot(page, output, stem, "correction-preview", _button(page, "Confirm correction"))
        _button(page, "Cancel correction").click()
        expect(_button(page, "Confirm correction")).to_have_count(0)
        assert rows.all_inner_texts() == snapshot

        if not page.get_by_role("combobox", name="Corrected action").is_visible():
            correction.click()
        _select_option(page, "Corrected action", "Check")
        _button(page, "Review correction").click()
        expect(invalidated).to_be_visible()
        _button(page, "Confirm correction").click()
        expect(rows).to_have_count(1)
        expect(rows.first).to_contain_text("check")
    finally:
        context.close()
