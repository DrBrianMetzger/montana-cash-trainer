"""Structured HandLogger card observations and the shared card picker."""

import streamlit as st


RANKS = 'AKQJT98765432'
SUITS = {'s': ('♠', 'Spades'), 'h': ('♥', 'Hearts'), 'c': ('♣', 'Clubs'), 'd': ('♦', 'Diamonds')}
DECK = {rank + suit for rank in RANKS for suit in SUITS}
BOARD_LABELS = ('Flop card 1', 'Flop card 2', 'Flop card 3', 'Turn card', 'River card')
BOARD_COUNT = {None: 0, 'preflop': 0, 'flop': 3, 'turn': 4, 'river': 5}
OBSERVATIONS_KEY = 'hole_card_observations'


def hole_observations(seat_map, cards):
    """Capture the seat and its current player as a pair, even for unknown cards."""
    return {
        'version': 1,
        'seats': [
            {
                'seat': seat, 'player_id': player_id,
                'cards': [cards.get(('hole', seat, player_id, index), {'status': 'unknown'})
                          for index in range(2)],
            }
            for seat, player_id in sorted(seat_map.items())
        ],
    }


def observation_card(observation):
    if observation['status'] == 'inferred':
        return observation['inferred_card']
    return observation.get('card')


def _validate_card(card, used):
    if not isinstance(card, str) or card not in DECK:
        raise ValueError('Invalid card in the structured hand.')
    if card in used:
        raise ValueError(f'{card} is already recorded in this hand.')
    used.add(card)


def validate_hand_cards(parsed):
    """Validate new structured hands while permitting legacy and unverified note records."""
    if OBSERVATIONS_KEY not in parsed:
        return
    observations = parsed[OBSERVATIONS_KEY]
    if (not isinstance(observations, dict) or type(observations.get('version')) is not int
            or observations['version'] != 1 or not isinstance(observations.get('seats'), list)):
        raise ValueError('Unsupported hole-card observations.')

    used = set()
    if not parsed.get('unverified'):
        for event in parsed['events']:
            if event['type'] == 'board':
                for card in event['cards']:
                    _validate_card(card, used)
    participants = parsed.get('table_snapshot', {})
    seats = set()
    players = set()
    for row in observations['seats']:
        if not isinstance(row, dict):
            raise ValueError('Invalid hole-card seat observation.')
        seat, player, cards = row.get('seat'), row.get('player_id'), row.get('cards')
        participant = participants.get(str(seat), {})
        if (type(seat) is not int or not 1 <= seat <= 9 or seat in seats
                or not isinstance(player, str) or not player or player in players
                or participant.get('player_id') != player or participant.get('dealt_in') is not True
                or not isinstance(cards, list) or len(cards) != 2):
            raise ValueError('Hole-card observations must match the captured seat and player.')
        seats.add(seat)
        players.add(player)
        for observation in cards:
            if not isinstance(observation, dict):
                raise ValueError('Invalid hole-card observation.')
            status = observation.get('status')
            if status == 'unknown' and observation.keys() == {'status'}:
                continue
            if status == 'observed' and observation.keys() == {'status', 'card'}:
                _validate_card(observation['card'], used)
            elif status == 'inferred' and observation.keys() == {'status', 'inferred_card'}:
                _validate_card(observation['inferred_card'], used)
            else:
                raise ValueError('Invalid hole-card observation.')


def card_label(card):
    return f'{card[0]}{SUITS[card[1]][0]}' if card else '＋'


def _choice_label(rank, suit):
    symbol, name = SUITS[suit]
    return f':gray[{rank}{symbol}] {name}'


PICKER_STYLE = """
<style>
[class*="_card_picker"] [data-testid="stButtonGroup"] button {
    min-width: 1.5rem; padding-inline: .2rem;
}
[class*="_card_picker"] [data-testid="stButtonGroup"] [role="radiogroup"] {
    gap: .2rem;
}
[class*="_card_suits"] [data-testid="stHorizontalBlock"] {
    display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .2rem;
}
[class*="_card_suits"] [data-testid="stColumn"] {width: auto; min-width: 0;}
div[data-testid="stMainBlockContainer"] [class*="_card_suits"] [data-testid="stButton"] button {
    width: 100%; min-height: 2.65rem;
}
[class*="_card_suits"] button [data-testid="stMarkdownContainer"],
[class*="_card_suits"] button p {
    min-width: 0; overflow: visible; text-overflow: clip; white-space: normal;
}
[class*="_card_suits"] button .stMarkdownColoredText {
    color: #171717 !important;
    background: #fafafa;
    border-radius: 2px;
    padding-inline: 1px;
    display: block;
    width: max-content;
    margin-inline: auto;
}
[class*="_card_suits"] [data-testid="stColumn"]:nth-child(even) button .stMarkdownColoredText {
    color: #b71c1c !important;
}
[class*="_card_picker"] button:focus-visible,
[class*="_card_picker"] [role="radio"]:focus-visible {
    outline: 2px solid #1d9a7b; outline-offset: 2px;
}
</style>
"""


def _card_picker(prefix, target, current_card, blocked, allow_grid, inferred_value, commit, close):
    """Render rank and suit for either card target, or the alternate full board deck."""
    with st.container(key=prefix+'card_picker'):
        st.markdown(PICKER_STYLE, unsafe_allow_html=True)
        st.caption(f'Select {target}')
        full_deck = allow_grid and st.radio(
            'Card picker', ('PokerCruncher · compact', 'GTO+ · 52-card grid'),
            horizontal=True, key=prefix+'picker',
        ).startswith('GTO+')
        if full_deck:
            for rank in RANKS:
                with st.container(key=prefix+f'card_suits_grid_{rank}'):
                    for col, suit in zip(st.columns(4, gap='small'), SUITS):
                        candidate = rank+suit
                        with col:
                            if st.button(_choice_label(rank, suit), key=prefix+'grid_'+candidate,
                                         disabled=candidate in blocked, width='stretch'):
                                commit(candidate, False)
        else:
            rank = st.pills('Rank', tuple(RANKS), key=prefix+'rank')
            inferred = False if allow_grid else st.toggle(
                'Inferred card', value=inferred_value, key=prefix+'inferred_card',
                help='Use only when the card was inferred rather than seen.',
            )
            if rank:
                with st.container(key=prefix+'card_suits'):
                    for col, suit in zip(st.columns(4, gap='small'), SUITS):
                        candidate = rank+suit
                        with col:
                            if st.button(_choice_label(rank, suit), key=prefix+'suit_'+suit,
                                         disabled=candidate in blocked, width='stretch'):
                                commit(candidate, inferred)
        if current_card and st.button('Clear selected card', key=prefix+'clear_card'):
            commit(None, False)
        if st.button('× Close picker', key=prefix+'close_picker'):
            close()


def render_hand_cards(prefix, stage, seat_map, players):
    """Return ordered board cards and hole observations from the current draft."""
    state = st.session_state
    board_key, holes_key = prefix+'board', prefix+'hole_cards'
    target_key = prefix+'card_target'
    board = list(state.get(board_key, ['']*5))
    holes = dict(state.get(holes_key, {}))
    count = BOARD_COUNT[stage]

    def close():
        state.pop(target_key, None)
        st.rerun()

    def select(target):
        state[target_key] = target
        state[prefix+'card_selection_changed'] = True
        st.rerun()

    def commit(card, inferred):
        if card in blocked:
            st.warning('That card is already recorded in this hand.')
            return
        if target[0] == 'board':
            board[target[1]] = card or ''
            state[board_key] = board
        else:
            if card is None:
                holes.pop(target, None)
            else:
                holes[target] = ({'status': 'inferred', 'inferred_card': card} if inferred
                                 else {'status': 'observed', 'card': card})
            state[holes_key] = holes
        close()

    hole_pair = None
    if count:
        st.markdown('<h3 class="mct-hl-section-heading">Board</h3>', unsafe_allow_html=True)
        for index, col in enumerate(st.columns(count, gap='small')):
            with col:
                if st.button(card_label(board[index]), key=prefix+f'slot_{index}',
                             help=BOARD_LABELS[index], width='stretch'):
                    select(('board', index))
        if any(board[:count]) and st.button('Clear board', key=prefix+'clear_board'):
            state[board_key] = ['']*5
            close()
    if seat_map:
        with st.expander('Hole cards', key=prefix+'hole_cards_panel', on_change='rerun') as panel:
            if panel.open:
                hole_pair = st.selectbox(
                    'Player to record', sorted(seat_map.items()),
                    format_func=lambda pair: f'S{pair[0]} · {players[pair[1]]["name"]}',
                    key=prefix+'hole_seat',
                )
                for index, col in enumerate(st.columns(2, gap='small')):
                    slot = ('hole', *hole_pair, index)
                    observation = holes.get(slot, {'status': 'unknown'})
                    card = observation_card(observation)
                    suffix = ' · inferred' if observation['status'] == 'inferred' else ''
                    with col:
                        label = f'Hole card {index+1} · {card_label(card) if card else "Unknown"}{suffix}'
                        if st.button(label, key=prefix+f'hole_slot_{index}', width='stretch'):
                            select(slot)

    target = state.get(target_key)
    if target and ((target[0] == 'board' and target[1] >= count)
                   or (target[0] == 'hole' and target[1:3] != hole_pair)):
        state.pop(target_key)
        target = None
    if target:
        if state.pop(prefix+'card_selection_changed', False):
            state.pop(prefix+'rank', None)
            state.pop(prefix+'inferred_card', None)
        is_board = target[0] == 'board'
        observation = holes.get(target, {'status': 'unknown'})
        current = board[target[1]] if is_board else observation_card(observation)
        blocked = {card for index, card in enumerate(board) if card and target != ('board', index)}
        blocked.update(observation_card(value) for slot, value in holes.items()
                       if slot != target and seat_map.get(slot[1]) == slot[2])
        label = BOARD_LABELS[target[1]] if is_board else f'Hole card {target[3]+1} · S{target[1]}'
        _card_picker(prefix, label, current, blocked, is_board, observation['status'] == 'inferred',
                     commit, close)
    return board, hole_observations(seat_map, holes)
