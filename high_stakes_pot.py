"""Conservative street-start pot reconstruction for promoted high-stakes hands.

Amounts in actions are BB. A raise amount is the total street contribution;
a bet amount is the additional wager. Never infer an ante type.
"""
import re


def add_street_pots(streets, seats, big_blind, small_blind, ante, transcription):
    """Mutate street pot_bb fields only if the forced bets are unambiguous.

    Returns a list of warnings. On uncertainty, leave later pots unknown.
    """
    warnings = []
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
    if len(sb) != 1 or len(bb) != 1:
        return ['SB and BB must be identified to calculate the pot.']
    # Starting pot includes the small blind, big blind and a single big-blind ante.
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
            if verb == 'call':
                target = max(contributions.values(), default=0.0)
                additional = max(0.0, target - previous)
                # A call is limited by stack size; if not known, assume full call
                # only when the source does not mark an all-in call.
                if action.get('all_in'):
                    warnings.append('All-in call amount uncertain; later pot sizes unknown.')
                    return warnings
                contributions[actor] = previous + additional
            elif verb in ('raise', 'bet'):
                amount = action.get('amount_bb')
                if amount is None or amount < 0:
                    warnings.append(f'Missing amount for {actor} {verb}; later pot sizes unknown.')
                    return warnings
                if verb == 'raise':
                    additional = amount - previous
                    if additional < 0:
                        warnings.append('Raise-to amount is smaller than previous contribution.')
                        return warnings
                    contributions[actor] = amount
                else:
                    additional = amount
                    contributions[actor] = previous + amount
            elif verb == 'limp':
                target = max(contributions.values(), default=0.0)
                additional = max(0.0, target - previous)
                contributions[actor] = previous + additional
            else:
                warnings.append(f'Unsupported action {verb}; later pot sizes unknown.')
                return warnings
            pot += additional
    return warnings
