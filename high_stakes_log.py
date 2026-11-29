"""Manual observations for watched high-stakes hands."""
import re
from urllib.parse import urlsplit
from uuid import uuid4

import streamlit as st

from helena_player_pool import PoolStore, clean_name


TABLE = 'mct_high_stakes_observations'
PLAYERS = ('PR0DIGY', 'Garrett Adelstein', 'Linus Loeliger')
STREET = re.compile(r'^(preflop|flop|turn|river)\b\s*:?\s*', re.I)
BOARD = re.compile(r'^((?:(?:10|[2-9TJQKA])[shdc♠♥♦♣]\s*){1,5})(?=\s|:|$)', re.I)
CARD = re.compile(r'(10|[2-9TJQKA])([shdc♠♥♦♣])', re.I)
VERBS = {
    'x': 'checks', 'check': 'checks', 'checks': 'checks',
    'f': 'folds', 'fold': 'folds', 'folds': 'folds',
    'c': 'calls', 'call': 'calls', 'calls': 'calls',
    'b': 'bets', 'bet': 'bets', 'bets': 'bets',
    'r': 'raises to', 'raise': 'raises to', 'raises': 'raises to',
    'open': 'opens to', 'opens': 'opens to', 'limp': 'limps', 'limps': 'limps',
    'jam': 'goes all-in', 'shove': 'goes all-in', 'all-in': 'goes all-in',
    **{alias: f'{n}-bets to' for n in range(3, 6) for alias in (f'{n}b', f'{n}-bet')},
}
ACTION = re.compile(
    r'(?P<actor>[\w .+\'-]+?)\s+(?P<verb>'
    + '|'.join(map(re.escape, VERBS)) +
    r')(?:\s+(?:to\s+)?(?P<size>[$€£]?\d[\d,.]*(?:\s*(?:bb|[km]))?))?',
    re.I,
)


def preview_rows(note):
    street = 'Preflop'
    rows = []
    for part in re.split(r'[;\n]|,(?!\d)', note):
        part = part.strip()
        if not part:
            continue
        heading = STREET.match(part)
        if heading:
            street = heading[1].title()
            part = part[heading.end():]
            board = BOARD.match(part)
            if board:
                suits = dict(s='♠', h='♥', d='♦', c='♣')
                cards = ' '.join(rank.upper() + suits.get(suit.lower(), suit)
                                 for rank, suit in CARD.findall(board[1]))
                rows.append({'street': street, 'board': cards})
                part = part[board.end():].lstrip(' :')
        if not part:
            continue
        action = ACTION.fullmatch(part)
        if action and len(action['actor'].split()) <= 3:
            actor, verb, size = action.group('actor', 'verb', 'size')
            label = VERBS[verb.lower()]
            if not size:
                label = label.removesuffix(' to')
            rows.append({'street': street, 'actor': actor, 'verb': verb.lower(),
                         'amount': size, 'text': ' '.join(filter(None, (actor, label, size)))})
        else:
            rows.append({'street': street, 'note': part})
    return rows


def show_preview(rows):
    for row in rows:
        value = row.get('board') or row.get('text')
        if value:
            st.text(f"{row['street']} · {value}")
        else:
            st.text(f"Original note · {row['note']}")


def render_log(store, players):
    player = st.selectbox('Player', list(dict.fromkeys((*PLAYERS, *sorted(players), 'Other player'))),
                          key='hs_log_player')
    alias = st.text_input('Player name or alias', key='hs_log_alias') if player == 'Other player' else player
    kind = st.radio('Record type', ('Specific hand', 'General tendency', 'Showdown'),
                    horizontal=True, key='hs_log_kind')
    if 'hs_log_id' not in st.session_state:
        st.session_state.hs_log_id = str(uuid4())
    with st.container():
        editor, preview = st.columns(2)
        note = editor.text_area('Poker shorthand or observation', height=165, max_chars=8000,
                                placeholder='CO opens 3bb, BTN 3b 10bb, CO calls\nFlop Qs8d4c: CO x, BTN b 7bb',
                                key='hs_log_note')
        rows = preview_rows(note)
        with preview:
            st.markdown('**Formatted preview**')
            if rows:
                show_preview(rows)
            else:
                st.caption('Enter a hand or a quick observation.')
    with st.expander('Source and revealed cards'):
        source = st.text_input('Source URL (optional)', max_chars=2048, key='hs_log_source')
        timestamp = st.text_input('Video timestamp (optional)', max_chars=80, key='hs_log_timestamp')
        cards = st.text_input('Player hole cards (if revealed)', max_chars=60, key='hs_log_cards')
    if st.button('Save observation', type='primary', key='hs_log_save'):
        try:
            if not note.strip():
                raise ValueError('Enter a hand or observation before saving.')
            source = source.strip()
            if source:
                parsed = urlsplit(source)
                if parsed.scheme not in ('https', 'http') or not parsed.hostname:
                    raise ValueError('Enter a valid http or https source URL.')
            record = dict(id=st.session_state.hs_log_id, player=clean_name(alias), kind=kind,
                          shorthand=note.strip(), parsed=rows, source_url=source,
                          source_timestamp=timestamp.strip(), shown_cards=cards.strip())
            store.request(TABLE, 'POST', params={'on_conflict': 'id'}, record=record,
                          prefer='resolution=ignore-duplicates,return=minimal')
        except (ValueError, RuntimeError) as exc:
            st.error(str(exc))
        else:
            st.session_state.hs_log_saved = True
            st.rerun()


def render_saved(store):
    player = st.text_input('Filter by exact player name (optional)', key='hs_log_filter').strip()
    params = {'order': 'created_at.desc,id.desc', 'limit': 50}
    page = int(st.number_input('Page', min_value=1, step=1, key='hs_log_page'))
    params['offset'] = (page - 1) * params['limit']
    if player:
        params['player'] = 'eq.' + player
    try:
        records = store.request(TABLE, params=params)
    except RuntimeError as exc:
        st.error(str(exc))
        return
    if not records:
        st.info('No saved observations on this page.')
    for record in records:
        with st.expander(f"{record['player']} · {record['kind']} · {record['created_at'][:10]}"):
            st.text(record['shorthand'])
            show_preview(record['parsed'])
            if record['shown_cards']:
                st.text(f"Revealed cards · {record['shown_cards']}")
            if record['source_url']:
                st.text(record['source_url'])
            if record['source_timestamp']:
                st.text(f"Video timestamp · {record['source_timestamp']}")
