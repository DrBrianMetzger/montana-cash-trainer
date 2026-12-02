"""Index/query PHH decisions without loading 10,000 hands into Streamlit memory."""
import gzip
import json
import random
import re
import tomllib
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

from poker_positions import SIX_MAX_POSTFLOP, canonical_position

RAW = 'https://raw.githubusercontent.com/uoftcprg/phh-dataset/main/data/pluribus/'
POSITIONS = SIX_MAX_POSTFLOP
STREETS = ('Preflop', 'Flop', 'Turn', 'River')


def position_map(hand):
    players = hand.get('players', [])
    blinds = hand.get('blinds_or_straddles', [])
    if len(players) != 6 or len(blinds) != 6:
        return None
    nonzero = [(i, float(x)) for i, x in enumerate(blinds) if float(x) > 0]
    if len(nonzero) != 2:
        return None
    sb, bb = sorted(nonzero, key=lambda v: v[1])
    if sb[1] >= bb[1] or (sb[0] + 1) % 6 != bb[0]:
        return None
    names = {}
    for shift, label in enumerate(POSITIONS):
        names[(sb[0] + shift) % 6] = label
    return names


def _player_action(action):
    m = re.fullmatch(r'p(\d+)\s+(f|cc|cbr)(?:\s+([\d.]+))?', action.strip())
    return (int(m[1])-1, m[2], m[3]) if m else None


def _hole(hand, seat):
    for a in hand['actions']:
        if a.startswith(f'd dh p{seat+1} '):
            cards = a.split()[-1]
            if re.fullmatch(r'[2-9TJQKA][shdc][2-9TJQKA][shdc]', cards):
                return cards
    return ''


def index_hand(hand, path):
    """One row per Pluribus decision; preserves full-hand path for replay."""
    players = hand.get('players', [])
    seats = [i for i, p in enumerate(players) if str(p).casefold() == 'pluribus']
    if len(seats) != 1 or not isinstance(hand.get('actions'), list):
        return []
    seat = seats[0]
    pos = position_map(hand)
    if not pos:
        return []  # Do not invent positions.
    blinds = hand.get('blinds_or_straddles', [])
    bb = max(float(x) for x in blinds)
    hole = _hole(hand, seat)
    if not hole or bb <= 0:
        return []
    rows = []
    street = 0
    aggressive = []
    live = set(range(len(players)))
    for idx, action in enumerate(hand['actions']):
        if action.startswith('d db '):
            street = min(street + 1, 3)
            aggressive = []
            continue
        parsed = _player_action(action)
        if parsed is None:
            continue
        actor, kind, value = parsed
        if actor == seat:
            if street == 0:
                if len(aggressive) == 0:
                    spot = 'Unopened pot'
                elif len(aggressive) == 1:
                    spot = 'Facing an open' if pos.get(aggressive[-1]) not in ('SB', 'BB') else 'Facing blind raise'
                elif len(aggressive) == 2:
                    spot = 'Facing a 3-bet'
                else:
                    spot = 'Facing a 4-bet+'
            else:
                spot = 'Facing a bet' if aggressive else 'No bet yet'
            rows.append({
                'id': f'{path}#{idx}', 'path': path, 'hand': hand.get('hand'),
                'action_index': idx, 'position': pos[seat], 'street': STREETS[street],
                'hole': hole, 'spot': spot,
                'opponent_position': pos.get(aggressive[-1], '') if aggressive else '',
                'multiway': len(live) > 2,
                'action': {'f':'Fold','cc':'Check / call','cbr':'Bet / raise'}[kind],
            })
        if kind == 'f':
            live.discard(actor)
        if kind == 'cbr':
            aggressive.append(actor)
    return rows


def load_index(path='data/pluribus_index.json.gz'):
    with gzip.open(path, 'rt', encoding='utf-8') as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError('Invalid index format')
    return data


def filter_rows(rows, position='Any', street='Any', spot='Any', opponent='Any', multiway='Any'):
    # This index contains decisions from six-handed tables only.
    position = canonical_position(position, 6)
    opponent = canonical_position(opponent, 6)
    return [r for r in rows if
            (position == 'Any' or canonical_position(r['position'], 6) == position) and
            (street == 'Any' or r['street'] == street) and
            (spot == 'Any' or r['spot'] == spot) and
            (opponent == 'Any' or canonical_position(r['opponent_position'], 6) == opponent) and
            (multiway == 'Any' or r['multiway'] == (multiway == 'Multiway'))]


def choose_row(rows, seen, rng=None):
    """Random without replacement within a training session; recycle after exhaustion."""
    rng = rng or random
    remaining = [r for r in rows if r['id'] not in seen]
    return rng.choice(remaining or rows) if rows else None


def fetch_hand(path):
    if not re.fullmatch(r'\d+/\d+\.phh', path):
        raise ValueError('Invalid Pluribus PHH path')
    req = Request(RAW + quote(path, safe='/'), headers={'User-Agent':'MCT-Pluribus/2.6'})
    with urlopen(req, timeout=20) as res:
        blob = res.read(100_001)
    if len(blob) > 100_000:
        raise ValueError('PHH file too large')
    h = tomllib.loads(blob.decode('utf-8'))
    if h.get('variant') != 'NT' or not isinstance(h.get('actions'), list):
        raise ValueError('Unsupported PHH hand')
    h['_name'] = 'Pluribus ' + path
    return h
