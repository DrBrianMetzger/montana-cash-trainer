"""Conservative street-start pot reconstruction for promoted high-stakes hands.

Amounts in actions are BB. Raises are *to* totals for the current street;
bets are additional wagers. Rake is not removed from in-hand pot sizes.
"""
import re


def add_street_pots(streets, seats, big_blind, small_blind, ante, transcription):
    """Populate pot_bb only when forced bets and contributions are unambiguous."""
    text = transcription or ''
    if not big_blind or not small_blind or big_blind <= 0 or small_blind <= 0:
        return ['Cannot calculate pots without explicit small and big blinds.']
    if ante is None:
        return ['Ante structure unspecified; pot left unknown.']
    if ante and not re.search(r'(?i)\b(?:big[ -]?blind|bb)\s*ante\b|\bante\s*(?:paid\s*)?(?:by\s*)?(?:the\s*)?(?:big[ -]?blind|bb)\b', text):
        return ['Ante payer unspecified; add "BB ante 200" to the transcription.']

    pos = {s['player']: s.get('position') for s in seats}
    sb = [p for p, v in pos.items() if v == 'SB']
    bb = [p for p, v in pos.items() if v == 'BB']
    if len(bb) != 1:
        return ['BB must be identified to calculate the pot.']
    if len(sb) > 1:
        return ['Multiple SB seats; pot left unknown.']
    # A folded small blind may appear in the action log without a seat record.
    # It has still contributed the known small blind. Do not fabricate a seat.
    preflop = next((s for s in streets if s['street'] == 'preflop'), None)
    if not sb and preflop and any(a['player'].upper() == 'SB' for a in preflop.get('actions', [])):
        sb = ['SB']
    if not sb:
        return ['SB position not identified; pot left unknown.']
    if sb[0] == bb[0]:
        return ['SB and BB cannot be the same player.']

    pot = (small_blind + big_blind + ante) / big_blind
    contributions = {sb[0]: small_blind / big_blind, bb[0]: 1.0}
    for street in streets:
        street['pot_bb'] = round(pot, 6)
        if street['street'] != 'preflop':
            contributions = {}
        for action in street.get('actions', []):
            actor = action['player']
            verb = action['action'].lower()
            previous = contributions.get(actor, 0.0)
            if verb in ('fold', 'check'):
                continue
            if verb in ('call', 'limp'):
                target = max(contributions.values(), default=0.0)
                additional = max(0.0, target - previous)
                if action.get('all_in'):
                    return ['All-in call amount uncertain; later pot sizes unknown.']
                contributions[actor] = previous + additional
            elif verb in ('raise', 'bet'):
                amount = action.get('amount_bb')
                if amount is None or amount < 0:
                    return [f'Missing amount for {actor} {verb}; later pot sizes unknown.']
                if verb == 'raise':
                    additional = amount - previous
                    if additional < 0:
                        return ['Raise-to amount is smaller than previous contribution.']
                    contributions[actor] = amount
                else:
                    additional = amount
                    contributions[actor] = previous + amount
            else:
                return [f'Unsupported action {verb}; later pot sizes unknown.']
            pot += additional
    return []
