"""Capture, review and selectively promote observed High Stakes hands."""
import re
from urllib.parse import urlsplit
from uuid import uuid4

import streamlit as st
from helena_player_pool import clean_name

TABLE = 'mct_high_stakes_observations'
PROMOTED = 'mct_high_stakes_promoted_hands'
PLAYERS = ('PR0DIGY', 'LLinusLLove', 'Linus Loeliger', 'Garrett Adelstein',
           'Andrew Robl', 'Matt Berkey', 'Biluzin')
CARD = re.compile(r'(10|[2-9TJQKA])([shdc♠♥♦♣])', re.I)
STREET = re.compile(r'\b(preflop|flop|turn|river)\b\s*:?', re.I)
VERB = re.compile(r'\b(3-bets?|4-bets?|5-bets?|opened|opens?|raised|raises?|bets?|checks?|calls?|folds?|limps?|jams?|shoves?|all-in|x|f|c|b|r)\b', re.I)
AMOUNT = re.compile(r'\s*(?:to\s+)?([$€£]?\d[\d,.]*\s*(?:bb|[km])?)', re.I)
POSITIONS = {'UTG', 'UTG1', 'UTG2', 'LJ', 'HJ', 'CO', 'BTN', 'SB', 'BB', 'MP', 'EP'}
SUITS = {'s': 's', 'h': 'h', 'd': 'd', 'c': 'c', '♠': 's', '♥': 'h', '♦': 'd', '♣': 'c'}


def cards(text):
    return [(('T' if r == '10' else r.upper()) + SUITS[s.lower() if s.lower() in SUITS else s])
            for r, s in CARD.findall(text or '')]


def _split(text):
    """Split clauses at street headings, sentences and commas; never split numeric commas."""
    text = re.sub(r'(?i)\b((?:10|[2-9TJQKA])[shdc♠♥♦♣])\s+on\s+(the\s+)?(turn|river|flop)\b', lambda m: m.group(3).title()+' '+m.group(1), text)
    text = re.sub(r'(?i)\b((?:UTG\d?|LJ|HJ|CO|BTN|Button|SB|BB)(?:\s*,\s*(?:UTG\d?|LJ|HJ|CO|BTN|Button|SB|BB))+?)\s+folds?\b', lambda m: '; '.join(x.strip()+' folds' for x in m.group(1).split(',')), text)
    text = re.sub(r'(?i)\b(Flop|Turn|River|Preflop)\b', r'|\1', text)
    text = re.sub(r'(?<=[.!?])\s+(?=[A-Za-z])', '|', text)
    text = re.sub(r'[;\n]|,(?!\d)', '|', text)
    return [x.strip(' |.\t') for x in text.split('|') if x.strip(' |.\t')]


def _action(segment, street):
    m = VERB.search(segment)
    if not m:
        return None
    actor = segment[:m.start()].strip(' .,:')
    actor = re.sub(r'(?i)\s+in\s+(?:UTG\d?|LJ|HJ|CO|BTN|SB|BB|MP|EP)$', '', actor).strip()
    if not actor or len(actor.split()) > 4 or actor.lower().startswith(('pot ', 'game ', 'ante ')):
        return None
    verb = m.group(1).lower()
    verb_map = {'x': 'check', 'f': 'fold', 'c': 'call', 'b': 'bet', 'r': 'raise'}
    action = verb_map.get(verb, verb.rstrip('s'))
    if action.startswith(('3-bet', '4-bet', '5-bet')):
        action = 'raise'
    elif action in ('open', 'opene', 'opened', 'raise', 'raised'):
        action = 'raise'
    elif action in ('jam', 'shove', 'all-in'):
        action = 'raise'  # action class only; size/all-in information retained separately
    elif action == 'limp':
        action = 'call'
    if action not in ('fold', 'check', 'call', 'bet', 'raise'):
        return None
    tail = segment[m.end():]
    size = AMOUNT.match(tail)
    amount = size.group(1).strip() if size else None
    return dict(street=street, actor=actor, verb=action, amount=amount,
                all_in=verb in ('jam', 'jams', 'shove', 'shoves', 'all-in'),
                text=segment)


def preview_rows(note):
    street, rows = 'Preflop', []
    for part in _split(note):
        heading = STREET.match(part)
        if heading:
            street = heading.group(1).title()
            part = part[heading.end():].strip(' :')
            if street != 'Preflop':
                found = cards(part)
                needed = 3 if street == 'Flop' else 1
                if len(found) >= needed:
                    found = found[:needed]
                    rows.append(dict(street=street, board=found))
                    # Remove only the leading board tokens.
                    start = re.match(r'\s*(?:(?:10|[2-9TJQKA])[shdc♠♥♦♣]\s*){'+str(needed)+r'}', part, re.I)
                    if start:
                        part = part[start.end():].strip(' :')
            if not part:
                continue
        row = _action(part, street)
        rows.append(row if row else dict(street=street, note=part))
    return rows


def show_preview(rows):
    for row in rows or []:
        if 'board' in row:
            st.text(f"{row['street']} board · {' '.join(row['board'])}")
        elif 'actor' in row:
            st.text(f"{row['street']} · {row['actor']} {row['verb']} {row.get('amount') or ''}".strip())
        else:
            st.text(f"Unparsed ({row.get('street', '?')}) · {row.get('note', '')}")


def _hero_actor(actor, player):
    if actor.casefold() == player.casefold():
        return player
    first = player.split()[0].casefold()
    return player if actor.casefold() == first else actor


def _blind_amount(note):
    m = re.search(r'(?i)\b(?:game\s+)?\d+\s+([\d,]+)(?:\s+\d+\s+ante)?\b', note)
    return float(m.group(1).replace(',', '')) if m else None


def _bb_amount(raw, blind):
    if not raw:
        return None
    text = raw.lower().replace(',', '').replace('$', '').strip()
    multiplier = 1000 if text.endswith('k') else 1000000 if text.endswith('m') else 1
    text = re.sub(r'(bb|[km])$', '', text).strip()
    try:
        amount = float(text) * multiplier
        return amount if raw.lower().strip().endswith('bb') else (amount / blind if blind else None)
    except ValueError:
        return None


def build_promoted_hand(record):
    """Return (hand, errors). Unknown information stays null; no invented seats or stacks."""
    player = record['player']
    rows = preview_rows(record.get('shorthand') or '')
    errors = []
    streets = {s: dict(street=s, cards=[], pot_bb=None, actions=[])
               for s in ('preflop', 'flop', 'turn', 'river')}
    blind = _blind_amount(record.get('shorthand') or '')
    actors, positions = set(), {}
    text = record.get('shorthand') or ''
    for pos in POSITIONS:
        # Only explicit positions are assigned, not inferred from action order.
        for match in re.finditer(r'(?i)\b([A-Za-z][\w .-]{0,40}?)\s+in\s+'+pos+r'\b', text):
            positions[_hero_actor(match.group(1).strip(), player)] = pos
    for row in rows:
        street = row['street'].lower()
        if 'board' in row:
            streets[street]['cards'] = row['board']
        if 'actor' not in row:
            continue
        actor = _hero_actor(row['actor'], player)
        actors.add(actor)
        action = dict(player=actor, action=row['verb'])
        amount = _bb_amount(row.get('amount'), blind)
        if amount is not None:
            action['amount_bb'] = amount
        if row.get('all_in'):
            action['all_in'] = True
        streets[street]['actions'].append(action)
    if player not in actors:
        errors.append('No recognized decision by the selected player.')
    if len(actors) < 2:
        errors.append('At least two named participants with recognized actions are required.')
    if not streets['preflop']['actions']:
        errors.append('Preflop action is required to establish the hand sequence.')
    active = [streets[s] for s in ('preflop', 'flop', 'turn', 'river') if streets[s]['actions'] or streets[s]['cards']]
    for street in active:
        if street['street'] != 'preflop' and len(street['cards']) != (3 if street['street'] == 'flop' else 1):
            errors.append(f"{street['street'].title()} actions need an explicit board card or cards.")
    if any('note' in r and re.search(r'\b(?:bets?|raises?|calls?|checks?|folds?)\b', r['note'], re.I) for r in rows):
        errors.append('Some action lines are unparsed; edit the observation before promotion.')
    shown = cards(record.get('shown_cards') or '')
    if not shown:
        # Accept explicit 'with AsQd' in original shorthand, not an inferred holding.
        for m in re.finditer(r'(?i)\b(?:'+re.escape(player.split()[0])+r')\b[^\n.]*?\bwith\s+((?:(?:10|[2-9TJQKA])[shdc♠♥♦♣]\s*){2})', text):
            shown = cards(m.group(1))[:2]
            break
    if shown and len(shown) != 2:
        errors.append('Hero hole cards must contain exactly two cards.')
    seats = [dict(player=a, position=positions.get(a) or ('BTN' if a.lower() == 'button' else a.upper() if a.upper() in POSITIONS else None), stack_bb=None) for a in sorted(actors)]
    hand = dict(id='obs-'+str(record['id']), drill_players=[player], seats=seats,
                shown_cards={player: shown} if shown else {},
                effective_stack_bb_by_postflop_opponent={player: {}}, streets=active,
                source_urls=[record['source_url']] if record.get('source_url') else [],
                observation_id=str(record['id']))
    return hand, errors


def render_log(store, players):
    player = st.selectbox('Player', list(dict.fromkeys((*PLAYERS, *sorted(players), 'Other player'))), key='hs_log_player')
    alias = st.text_input('Player name or alias', key='hs_log_alias') if player == 'Other player' else player
    kind = st.radio('Record type', ('Specific hand', 'General tendency', 'Showdown'), horizontal=True, key='hs_log_kind')
    if 'hs_log_id' not in st.session_state:
        st.session_state.hs_log_id = str(uuid4())
    editor, preview = st.columns(2)
    note = editor.text_area('Poker shorthand or observation', height=165, max_chars=8000,
                            placeholder='HJ opens $600; Garrett in BB raises to $2500\nFlop 6h 8h 7s: Garrett checks; HJ bets $2000; Garrett calls',
                            key='hs_log_note')
    with preview:
        st.markdown('**Formatted preview**')
        show_preview(preview_rows(note)) if note else st.caption('Enter a hand or quick observation.')
    with st.expander('Source and revealed cards'):
        source = st.text_input('Source URL (optional)', max_chars=2048, key='hs_log_source')
        timestamp = st.text_input('Video timestamp (optional)', max_chars=80, key='hs_log_timestamp')
        revealed = st.text_input('Player hole cards (if revealed)', max_chars=60, key='hs_log_cards')
    if st.button('Save observation', type='primary', key='hs_log_save'):
        try:
            if not note.strip():
                raise ValueError('Enter a hand or observation before saving.')
            if source.strip():
                url = urlsplit(source.strip())
                if url.scheme not in ('https', 'http') or not url.hostname:
                    raise ValueError('Enter a valid http or https source URL.')
            record = dict(id=st.session_state.hs_log_id, player=clean_name(alias), kind=kind,
                          shorthand=note.strip(), parsed=preview_rows(note), source_url=source.strip(),
                          source_timestamp=timestamp.strip(), shown_cards=revealed.strip())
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
        promoted = store.request(PROMOTED, params={'select': 'observation_id', 'limit': 1000})
        promoted_ids = {str(p['observation_id']) for p in promoted}
    except RuntimeError as exc:
        st.error(str(exc))
        return
    if not records:
        st.info('No saved observations on this page.')
    for record in records:
        with st.expander(f"{record['player']} · {record['kind']} · {record['created_at'][:10]}"):
            st.text(record['shorthand'])
            show_preview(record.get('parsed') or [])
            if record.get('shown_cards'):
                st.text(f"Revealed cards · {record['shown_cards']}")
            if record.get('source_url'):
                st.write(record['source_url'])
            if record.get('source_timestamp'):
                st.text(f"Video timestamp · {record['source_timestamp']}")
            if record['kind'] != 'Specific hand':
                st.caption('General reads and showdowns remain observations, not drills.')
                continue
            if str(record['id']) in promoted_ids:
                st.success('Promoted to Decision training')
                continue
            hand, errors = build_promoted_hand(record)
            if errors:
                st.caption('Not ready for a drill: ' + '; '.join(errors))
                continue
            st.caption(f"Ready: {sum(len(s['actions']) for s in hand['streets'] if s['street'])} recorded actions; unknown stacks and pots remain unknown.")
            if st.button('Review & promote to training', key='hs_promote_'+str(record['id'])):
                try:
                    store.request(PROMOTED, 'POST', params={'on_conflict': 'id'},
                                  record=dict(id=hand['id'], observation_id=record['id'], hand=hand),
                                  prefer='resolution=ignore-duplicates,return=minimal')
                except RuntimeError as exc:
                    st.error(str(exc))
                else:
                    st.success('Promoted. Open Decision training to practice this hand.')
                    st.rerun()
