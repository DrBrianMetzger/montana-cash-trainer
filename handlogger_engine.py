"""Rev 4.0 pure action-sequence engine. No Streamlit dependencies."""
STREETS=('preflop','flop','turn','river')
AGGRESSIVE_ACTIONS = {'bet', 'raise', 'all_in'}
ACTION_LABELS = {'bet': 'Bet', 'raise': 'Raise', 'all_in': 'All in',
                 'call': 'Call', 'check': 'Check', 'fold': 'Fold'}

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
    live=set(order); inferred=set(); acted=set(); all_in=set(); last_raiser=None
    cycle=[]; current=order[:]
    for event in [e for e in events if e.get('street')==street]:
        seat=event['seat']; action=event['action']
        if seat not in live or seat in all_in:continue
        if seat in current:
            for skipped in current[:current.index(seat)]:
                inferred.add(skipped);live.discard(skipped)
            current=current[current.index(seat)+1:]
        elif seat in acted and action not in ('fold',):
            # Invalid out-of-sequence legacy input; do not infer other folds.
            pass
        acted.add(seat)
        if action=='fold':live.discard(seat)
        if action=='all_in':all_in.add(seat)
        if action in AGGRESSIVE_ACTIONS:
            last_raiser=seat
            # All-in actors never need to act again, but still need responses.
            current=[s for s in order[order.index(seat)+1:]+order[:order.index(seat)]
                     if s in live and s!=seat and s not in all_in]
        cycle.append(event)
    return {'pending':[s for s in current if s in live], 'inferred_folds':sorted(inferred),
            'last_raiser':last_raiser,'live':sorted(live),'cycle':cycle}


def street_status(events, seat_map, button, street):
    """Preserve the physical dealer order while excluding unavailable actors."""
    unavailable = set()
    for previous in STREETS:
        if previous == street:
            break
        order = [seat for seat in actor_order(seat_map, button, previous) if seat not in unavailable]
        previous_state = status(events, order, previous)
        unavailable.update(previous_state['inferred_folds'])
        unavailable.update(event['seat'] for event in events
                           if event['street'] == previous and event['action'] in {'fold', 'all_in'})
    order = [seat for seat in actor_order(seat_map, button, street) if seat not in unavailable]
    return order, status(events, order, street)


def action_choices(events, street):
    """Return descriptive actions for the established capture shortcuts."""
    facing_wager = any(event['street'] == street and event['action'] in AGGRESSIVE_ACTIONS
                       for event in events)
    wager = facing_wager or street == 'preflop'
    return {'A': 'all_in', 'R': 'raise' if wager else 'bet',
            'C': 'call' if wager else 'check', 'F': 'fold',
            **({'X': 'check'} if not facing_wager else {})}


def append_action(events, order, street, seat, action, player_id, player, position=None):
    state=status(events,order,street)
    if seat not in state['pending']:raise ValueError('Player is not next in the action sequence')
    kind = action_choices(events, street).get(action)
    if kind is None:
        raise ValueError('Cannot check facing a wager' if action == 'X' else 'Unknown action')
    item={'type':'action','street':street,'seat':seat,'player_id':player_id,
          'player':player,'position':position,'action':kind,'amount':None,
          'amount_observed':False,'capture_version':'4.0'}
    return events+[item]


def _timeline(events):
    return sorted(enumerate(events), key=lambda pair: (STREETS.index(pair[1]['street']), pair[0]))


def correction_choices(events, index):
    """Label the possible replacements in their original betting context."""
    street = events[index]['street']
    prior = [event for event in events[:index] if event['street'] == street]
    return {kind: shortcut for shortcut, kind in action_choices(prior, street).items()}


def replay_correction(events, seat_map, button, index, replacement):
    """Return an edited draft and the later entries that can no longer replay."""
    corrected = events[index]
    accepted, replayed, discarded = {}, [], []
    after_correction = False
    for ordinal, event in _timeline(events):
        if ordinal == index:
            after_correction = True
            order, _ = street_status(replayed, seat_map, button, event['street'])
            if seat_map.get(event['seat']) != event['player_id']:
                raise ValueError('The corrected player no longer occupies the captured seat.')
            shortcut = correction_choices(events, index).get(replacement)
            if shortcut is None:
                raise ValueError('The corrected action is unavailable in this betting sequence.')
            changed = append_action(replayed, order, event['street'], event['seat'], shortcut,
                                    event['player_id'], event['player'], event.get('position'))[-1]
            if replacement in AGGRESSIVE_ACTIONS and corrected['action'] in AGGRESSIVE_ACTIONS:
                for key in ('amount', 'amount_observed'):
                    if key in corrected:
                        changed[key] = corrected[key]
            event = changed
        elif after_correction:
            _, state = street_status(replayed, seat_map, button, event['street'])
            compatible = action_choices(replayed, event['street']).values()
            if (seat_map.get(event['seat']) != event['player_id']
                    or event['seat'] not in state['pending'] or event['action'] not in compatible):
                discarded.append((ordinal, event))
                continue
        replayed.append(event)
        accepted[ordinal] = event
    return [accepted[ordinal] for ordinal in sorted(accepted)], discarded
