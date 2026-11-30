"""Rev 4.0 pure action-sequence engine. No Streamlit dependencies."""
STREETS=('preflop','flop','turn','river')

def actor_order(seat_map, button, street):
    """Clockwise action order, occupied physical seats, 2–9 handed."""
    occupied=sorted(seat_map)
    if not occupied:return []
    if button not in occupied:return occupied
    i=occupied.index(button)
    clockwise=occupied[i+1:]+occupied[:i+1]
    if len(occupied)==2:
        return [button,clockwise[0]] if street=='preflop' else [clockwise[0],button]
    if street!='preflop':return clockwise
    # Clockwise: SB, BB, UTG ... BTN. First actor after BB.
    return clockwise[2:]+clockwise[:2]

def status(events, order, street):
    """Return actionable players, pending folds and last aggressor.

    An unmarked player is inferred folded only when an action farther along the
    current cycle is recorded. A raise starts a fresh response cycle; previous
    callers/raisers must react, and no previously folded player returns.
    """
    live=set(order); inferred=set(); acted=set(); last_raiser=None
    cycle=[]; current=order[:]
    for event in [e for e in events if e.get('street')==street]:
        seat=event['seat']; action=event['action']
        if seat not in live:continue
        if seat in current:
            for skipped in current[:current.index(seat)]:
                inferred.add(skipped);live.discard(skipped)
            current=current[current.index(seat)+1:]
        elif seat in acted and action not in ('fold',):
            # Invalid out-of-sequence legacy input; do not infer other folds.
            pass
        acted.add(seat)
        if action=='fold':live.discard(seat)
        if action in ('bet','raise','all_in'):
            last_raiser=seat
            # All-in actors never need to act again, but still need responses.
            current=[s for s in order[order.index(seat)+1:]+order[:order.index(seat)] if s in live and s!=seat and s not in inferred]
        cycle.append(event)
    return {'pending':[s for s in current if s in live], 'inferred_folds':sorted(inferred),
            'last_raiser':last_raiser,'live':sorted(live),'cycle':cycle}

def append_action(events, order, street, seat, action, player_id, player, position=None):
    state=status(events,order,street)
    if seat not in state['pending']:raise ValueError('Player is not next in the action sequence')
    prior=[e for e in events if e.get('street')==street and e.get('action') in ('bet','raise','all_in')]
    if action=='R':kind='raise' if prior or street=='preflop' else 'bet'
    elif action=='C':kind='call' if prior or street=='preflop' else 'check'
    elif action=='A':kind='all_in'
    elif action=='X':kind='check'
    elif action=='F':kind='fold'
    else:raise ValueError('Unknown action')
    if kind=='check' and prior:raise ValueError('Cannot check facing a wager')
    item={'type':'action','street':street,'seat':seat,'player_id':player_id,
          'player':player,'position':position,'action':kind,'amount':None,
          'amount_observed':False,'capture_version':'4.0'}
    return events+[item]
