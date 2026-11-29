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
# The parser lives in its own module so capture and promotion use identical rules.
from high_stakes_parser import parse_hand, preview_rows, extract_metadata
from high_stakes_pot import add_street_pots

POSITIONS = {'UTG', 'UTG1', 'UTG2', 'LJ', 'HJ', 'CO', 'BTN', 'SB', 'BB', 'MP', 'EP'}
SUITS = {'s': 's', 'h': 'h', 'd': 'd', 'c': 'c', '♠': 's', '♥': 'h', '♦': 'd', '♣': 'c'}
CARD = re.compile(r'(10|[2-9TJQKA])([shdc♠♥♦♣])', re.I)


def cards(text):
    if isinstance(text, list):
        text = ' '.join(text)
    return [('T' if rank.upper() == '10' else rank.upper()) + SUITS[suit.lower()]
            for rank, suit in CARD.findall(text or '')]


def show_preview(rows):
    for row in rows or []:
        street = row.get('street', '?')
        if 'board' in row:
            board = row['board']
            st.text(f"{street} board · {' '.join(board) if isinstance(board, list) else board}")
        elif 'actor' in row:
            verb = row.get('action') or row.get('verb') or '?'
            st.text(f"{street} · {row['actor']} {verb} {row.get('amount') or ''}".strip())
        else:
            st.text(f"Context / unparsed ({street}) · {row.get('note', '')}")


def show_validation(note):
    result = parse_hand(note)
    v = result['validation']
    st.caption(f"Parsed: {v['verified_actions']} actions · {v['boards']} board transitions · "
               f"{v['unparsed_fragments']} context/unparsed fragments")
    if v['unparsed_fragments']:
        st.warning('Review contextual or unparsed text before promoting. These lines are not counted as actions.')
    return result


def _hero_actor(actor, player):
    actor = re.sub(r'(?i)\s+in\s+(?:UTG\d?|LJ|HJ|CO|BTN|SB|BB|MP|EP)$', '', actor).strip()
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


def _canonical_actor(name, player):
    """Normalize named player + position without changing positional-only actors."""
    name = re.sub(r'(?i)\s+in\s+(?:UTG[12]?|LJ|HJ|CO|BTN|BUTTON|SB|BB|MP|EP)$', '', name).strip()
    name = re.sub(r'(?i)\s+(?:UTG[12]?|LJ|HJ|CO|BTN|BUTTON|SB|BB|MP|EP)$', '', name).strip() if name.upper() not in POSITIONS else name
    return _hero_actor(name, player)


def build_promoted_hand(record):
    """Return (hand, errors). Unknown information stays null; no invented seats or stacks."""
    player = record['player']
    rows = preview_rows(record.get('shorthand') or '')
    errors = []
    streets = {s: dict(street=s, cards=[], pot_bb=None, actions=[])
               for s in ('preflop', 'flop', 'turn', 'river')}
    meta = extract_metadata(record.get('shorthand') or '')
    blind = meta['big_blind'] or _blind_amount(record.get('shorthand') or '')
    actors, positions = set(), {}
    text = record.get('shorthand') or ''
    for actor_name, pos in meta['positions'].items():
        positions[_canonical_actor(actor_name, player)] = pos
    for pos in POSITIONS:
        # Only explicit positions are assigned, not inferred from action order.
        for match in re.finditer(r'(?i)\b([A-Za-z][\w .-]{0,40}?)\s+in\s+'+pos+r'\b', text):
            positions[_hero_actor(match.group(1).strip(), player)] = pos
    for row in rows:
        street = row['street'].lower()
        if 'board' in row:
            streets[street]['cards'] = cards(row['board'])
        if 'actor' not in row:
            continue
        actor = _canonical_actor(row['actor'], player)
        actors.add(actor)
        action = dict(player=actor, action=row.get('action') or row['verb'])
        amount = _bb_amount(row.get('amount'), blind)
        if amount is not None:
            action['amount_bb'] = amount
        if row.get('all_in'):
            action['all_in'] = True
        streets[street]['actions'].append(action)
    if any(row.get('action') == 'all-in' for row in rows if 'actor' in row):
        errors.append('All-in actions need explicit bet/call classification before promotion.')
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
    action_sources = {(r.get('street'), r.get('source')) for r in rows if 'actor' in r}
    if any('note' in r and (r.get('street'), r.get('note')) not in action_sources
           and re.search(r'\b(?:bets?|raises?|calls?|checks?|folds?|opens?|jams?|shoves?|3-bets?)\b', r['note'], re.I) for r in rows):
        errors.append('Unparsed text appears to contain poker actions; correct the transcription before promotion.')
    revealed_by_player = {_canonical_actor(name, player): cards(raw) for name, raw in meta['hole_cards'].items()}
    shown = cards(record.get('shown_cards') or '') or revealed_by_player.get(player, [])
    if not shown:
        # Accept explicit 'with AsQd' in original shorthand, not an inferred holding.
        for m in re.finditer(r'(?i)\b(?:'+re.escape(player.split()[0])+r')\b[^\n.]*?\bwith\s+((?:(?:10|[2-9TJQKA])[shdc♠♥♦♣]\s*){2})', text):
            shown = cards(m.group(1))[:2]
            break
    if shown and len(shown) != 2:
        errors.append('Hero hole cards must contain exactly two cards.')
    stacks = {_canonical_actor(name, player): amount for name, amount in meta['stacks'].items()}
    seats = [dict(player=a, position=positions.get(a) or ('BTN' if a.lower() == 'button' else a.upper() if a.upper() in POSITIONS else None), stack_bb=(stacks[a] / blind if blind and a in stacks else None)) for a in sorted(actors)]
    effective = {opponent: min(stacks[player], stacks[opponent]) / blind for opponent in actors if opponent != player and player in stacks and opponent in stacks and blind}
    pot_warnings = add_street_pots(active, seats, blind, meta['small_blind'], meta['ante'], text)
    # Pot uncertainty is nonfatal: unknown pot values remain null.
    # One-BB rake is an explicit training assumption, not deducted mid-hand.
    hand = dict(id='obs-'+str(record['id']), drill_players=[player], seats=seats,
                shown_cards={**{a: cs for a, cs in revealed_by_player.items() if len(cs) == 2}, **({player: shown} if shown else {})},
                effective_stack_bb_by_postflop_opponent={player: effective}, streets=active,
                small_blind=meta['small_blind'], big_blind=blind, ante=meta['ante'],
                assumed_rake_bb=1.0, rake_is_assumption=True,
                source_urls=[record['source_url']] if record.get('source_url') else [],
                observation_id=str(record['id']))
    return hand, errors



def merge_verified_hand(existing, replacement):
    """Preserve verified fields absent from a repaired transcription.

    Explicit values in replacement win. Unknown values never overwrite known
    values, and effective stacks are recomputed from the merged seat stacks.
    """
    from copy import deepcopy
    merged = deepcopy(replacement)
    old_seats = {seat.get('player'): seat for seat in existing.get('seats', [])}
    for seat in merged.get('seats', []):
        old = old_seats.get(seat.get('player'), {})
        for field in ('stack_bb', 'position'):
            if seat.get(field) is None and old.get(field) is not None:
                seat[field] = old[field]
    for field in ('small_blind', 'big_blind', 'ante'):
        if merged.get(field) is None and existing.get(field) is not None:
            merged[field] = existing[field]
    shown = dict(existing.get('shown_cards') or {})
    shown.update(merged.get('shown_cards') or {})
    merged['shown_cards'] = shown
    for new_street in merged.get('streets', []):
        old_street = next((s for s in existing.get('streets', [])
                           if s.get('street') == new_street.get('street')), {})
        if not new_street.get('cards') and old_street.get('cards'):
            new_street['cards'] = deepcopy(old_street['cards'])
        if new_street.get('pot_bb') is None and old_street.get('pot_bb') is not None:
            new_street['pot_bb'] = old_street['pot_bb']
    seats = {seat.get('player'): seat for seat in merged.get('seats', [])}
    for hero in merged.get('drill_players', []):
        hero_stack = (seats.get(hero) or {}).get('stack_bb')
        effective = {}
        if hero_stack is not None:
            for name, seat in seats.items():
                other_stack = seat.get('stack_bb')
                if name != hero and other_stack is not None:
                    effective[name] = min(hero_stack, other_stack)
        merged.setdefault('effective_stack_bb_by_postflop_opponent', {})[hero] = effective
    return merged


def verify_repair_preserves_data(existing, merged):
    """Block destructive repairs even when the new transcription parses."""
    issues = []
    old_seats = {s.get('player'): s for s in existing.get('seats', [])}
    new_seats = {s.get('player'): s for s in merged.get('seats', [])}
    for name, old in old_seats.items():
        new = new_seats.get(name)
        if new is None:
            issues.append(f'Previously recorded player {name} is missing.')
            continue
        if old.get('stack_bb') is not None and new.get('stack_bb') is None:
            issues.append(f'Previously recorded stack for {name} would be lost.')
    for hero in merged.get('drill_players', []):
        if (merged.get('effective_stack_bb_by_postflop_opponent') or {}).get(hero) == {}:
            issues.append('Effective stack is unknown: enter both player stacks before updating.')
    return issues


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
        if note:
            show_preview(preview_rows(note))
            show_validation(note)
        else:
            st.caption('Enter a hand or quick observation.')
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
        promoted = store.request(PROMOTED, params={'select': 'observation_id,hand', 'limit': 1000})
        promoted_ids = {str(p['observation_id']) for p in promoted}
        promoted_by_id = {str(p['observation_id']): p for p in promoted}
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
                with st.expander('Repair promoted training data (original observation preserved)'):
                    existing = promoted_by_id[str(record['id'])].get('hand') or {}
                    original = record.get('shorthand') or ''
                    correction = st.text_area('Verified complete transcription', value=original,
                                              height=240, key='hs_repair_text_'+str(record['id']))
                    proposed = dict(record, shorthand=correction)
                    replacement, issues = build_promoted_hand(proposed)
                    replacement = merge_verified_hand(existing, replacement)
                    issues.extend(verify_repair_preserves_data(existing, replacement))
                    if issues:
                        st.error('; '.join(issues))
                    else:
                        st.caption('New stacks (BB): ' + str({x['player']: x['stack_bb'] for x in replacement['seats']}))
                        st.caption('Blinds: ' + str(replacement.get('small_blind')) + '/' + str(replacement.get('big_blind')))
                        st.caption('Street-start pots (BB): ' + str({x['street']: x.get('pot_bb') for x in replacement['streets']}))
                        st.caption('Assumed rake: 1 BB, applied at settlement only.')
                    approved = st.checkbox('I verified this transcription against the source',
                                           key='hs_repair_verify_'+str(record['id']))
                    if st.button('Update promoted hand in Supabase', disabled=bool(issues) or not approved,
                                 key='hs_repair_'+str(record['id'])):
                        try:
                            store.request(PROMOTED, 'PATCH', params={'id': 'eq.'+str(existing.get('id') or replacement['id'])},
                                          record={'hand': replacement}, prefer='return=minimal')
                        except RuntimeError as exc:
                            st.error(str(exc))
                        else:
                            st.success('Promoted training hand updated. Open Decision training to see corrected stacks.')
                            st.rerun()
                continue
            # Corrections are used only for the proposed drill. The original
            # Supabase observation remains unchanged and available for audit.
            with st.expander('Review / correct transcription before promotion'):
                corrected = st.text_area(
                    'Corrected hand transcription (original observation is preserved)',
                    value=record.get('shorthand') or '', height=230,
                    key='hs_correct_'+str(record['id']))
                st.markdown('**Re-parsed action sequence**')
                meta = extract_metadata(corrected)
                st.caption('Blinds: ' + str(meta['small_blind']) + '/' + str(meta['big_blind']) + ' · Ante: ' + str(meta['ante']))
                st.caption('Stacks: ' + str(meta['stacks']) + ' · Hole cards: ' + str(meta['hole_cards']))
                show_preview(preview_rows(corrected))
                show_validation(corrected)
                acknowledged = st.checkbox(
                    'I verified the action order, street transitions, board and revealed cards against the source.',
                    key='hs_verified_'+str(record['id']))
                proposed = dict(record, shorthand=corrected)
                hand, errors = build_promoted_hand(proposed)
                # Unknown cards, stacks and pots stay unknown. Requiring
                # explicit acknowledgement avoids promoting parser guesses.
                if errors:
                    st.error('Not ready for a drill: ' + '; '.join(errors))
                else:
                    n = sum(len(s['actions']) for s in hand['streets'])
                    st.info(f'{n} parsed actions. Explicit stacks and revealed cards are retained; missing values remain unknown.')
                if st.button('Promote verified hand to training',
                             disabled=bool(errors) or not acknowledged,
                             key='hs_promote_'+str(record['id'])):
                    try:
                        store.request(PROMOTED, 'POST', params={'on_conflict': 'id'},
                                      record=dict(id=hand['id'], observation_id=record['id'], hand=hand),
                                      prefer='resolution=ignore-duplicates,return=minimal')
                    except RuntimeError as exc:
                        st.error(str(exc))
                    else:
                        st.success('Promoted. Open Decision training to practice this hand.')
                        st.rerun()