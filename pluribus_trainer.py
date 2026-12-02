"""Pluribus historical decision trainer. Import with render_pluribus_trainer().
No live Pluribus model, EV claims, or counterfactual continuation.
"""
import io
import random
import urllib.request
import urllib.error
import json
import html
import tomllib
import zipfile
import streamlit as st
from pluribus_table import render_pluribus_table, infer_positions
from pluribus_action_context import render_recap, reconstruct
from pluribus_coaching import legal_decision, render_coaching
from pluribus_library import load_index, filter_rows, choose_row, fetch_hand
from pluribus_adaptive import choose_adaptive, weakest_categories
from poker_positions import SIX_MAX_PREFLOP, canonical_position

SAMPLE = '''variant = 'NT'
ante_trimming_status = true
antes = [0, 0, 0, 0, 0, 0]
blinds_or_straddles = [50, 100, 0, 0, 0, 0]
min_bet = 100
starting_stacks = [10000, 10000, 10000, 10000, 10000, 10000]
actions = ['d dh p1 5c2c', 'd dh p2 Ac3s', 'd dh p3 Js8h', 'd dh p4 5h5s', 'd dh p5 As9s', 'd dh p6 JhJc', 'p3 f', 'p4 cbr 250', 'p5 cbr 775', 'p6 cc', 'p1 f', 'p2 f', 'p4 cc', 'd db KsKc5d', 'p4 cc', 'p5 cc', 'p6 cbr 750', 'p4 cbr 2737', 'p5 f', 'p6 f']
hand = 32
players = ['MrBlue', 'MrPink', 'Eddie', 'Pluribus', 'Bill', 'MrWhite']
finishing_stacks = [9950, 9900, 10000, 12450, 9225, 8475]
'''
SAMPLE2 = '''variant = 'NT'
ante_trimming_status = true
antes = [0, 0, 0, 0, 0, 0]
blinds_or_straddles = [50, 100, 0, 0, 0, 0]
min_bet = 100
starting_stacks = [10000, 10000, 10000, 10000, 10000, 10000]
actions = ['d dh p1 AsAc', 'd dh p2 Kh7c', 'd dh p3 Kc9s', 'd dh p4 4hQc', 'd dh p5 Qh2s', 'd dh p6 3d6h', 'p3 f', 'p4 f', 'p5 f', 'p6 f', 'p1 cbr 250', 'p2 cc', 'd db Kd6d7h', 'p1 cbr 375', 'p2 cbr 1312', 'p1 cc', 'd db Js', 'p1 cc', 'p2 cbr 2343', 'p1 cc', 'd db Qs', 'p1 cc', 'p2 cbr 6095', 'p1 f']
hand = 19
players = ['MrWhite', 'MrBlue', 'MrPink', 'Eddie', 'Pluribus', 'Bill']
finishing_stacks = [6095, 13905, 10000, 10000, 10000, 10000]
'''

def parse_hand(data, name):
    h = tomllib.loads(data)
    if h.get('variant') != 'NT' or not isinstance(h.get('actions'), list):
        raise ValueError('Expected a no-limit Texas hold’em .phh file with actions.')
    if not isinstance(h.get('players'), list) or not h['players']:
        raise ValueError('Missing player names.')
    if not isinstance(h.get('blinds_or_straddles'), list):
        raise ValueError('Missing blind information.')
    h['_name'] = name
    return h

def parse_uploads(upload):
    if upload is None:
        return []
    blob = upload.getvalue()
    if len(blob) > 15_000_000:
        raise ValueError('Maximum upload size is 15 MB.')
    if upload.name.lower().endswith('.zip'):
        hands=[]
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            entries=[i for i in z.infolist() if i.filename.lower().endswith('.phh') and not i.is_dir()]
            if len(entries)>1500:
                raise ValueError('Upload at most 1,500 PHH files at a time.')
            for i in entries:
                if i.file_size>100_000:
                    continue
                try: hands.append(parse_hand(z.read(i).decode('utf-8'), i.filename))
                except (ValueError,UnicodeDecodeError): continue
        if not hands: raise ValueError('No valid .phh hands found in ZIP.')
        return hands
    return [parse_hand(blob.decode('utf-8'),upload.name)]

def player_action(a):
    p=a.split()
    if len(p)<2 or not p[0].startswith('p') or not p[0][1:].isdigit(): return None
    return int(p[0][1:])-1,p[1],p[2] if len(p)>2 else None

def readable(a,bb):
    p=player_action(a)
    if p is None:return a
    _,kind,value=p
    if kind=='f':return 'Fold'
    if kind=='cc':return 'Check / call'
    if kind=='cbr':return f'Bet / raise to {int(value)/bb:g} BB' if value and value.isdigit() else 'Bet / raise'
    return a

def board_at(actions,idx):
    board=''
    for a in actions[:idx]:
        if a.startswith('d db '):board+=a[5:].strip()
    return ' '.join(board[i:i+2] for i in range(0,len(board),2)) or 'Preflop'

def hole_for(actions,seat):
    for a in actions:
        if a.startswith(f'd dh p{seat+1} '):
            s=a.split()[-1]
            return ' '.join(s[i:i+2] for i in range(0,len(s),2))
    return 'Not recorded'


BASE_URL = "https://raw.githubusercontent.com/uoftcprg/phh-dataset/main/data/pluribus"

@st.cache_data(ttl=86400, show_spinner=False)
def fetch_github_hand(relative_path):
    # Restrict fetching to the fixed, public dataset origin.
    import re
    if not re.fullmatch(r"[0-9]+/[0-9]+\.phh", relative_path):
        raise ValueError("Enter a path such as 97/32.phh")
    url = f"{BASE_URL}/{relative_path}"
    req = urllib.request.Request(url, headers={"User-Agent": "MontanaCashTrainer/2.2"})
    with urllib.request.urlopen(req, timeout=12) as response:
        data = response.read(100_001)
    if len(data)>100_000:
        raise ValueError("File exceeds the 100 KB limit")
    return parse_hand(data.decode("utf-8"), f"GitHub {relative_path}")

def action_class(action):
    p = player_action(action)
    return {"f":"Fold", "cc":"Check / call", "cbr":"Bet / raise"}.get(p[1], "Other") if p else "Other"

def street_at(actions, idx):
    n = sum(1 for a in actions[:idx] if a.startswith('d db '))
    return ["Preflop", "Flop", "Turn", "River"][min(n,3)]

def reasoning(h, at, actual, seat, bb):
    street=street_at(h['actions'],at)
    cls=action_class(actual)
    context={
      'Fold':'Folding avoids investing additional chips when the expected return from continuing may be inadequate.',
      'Check / call':'Checking or calling can preserve weaker hands in the opponent range, control pot size, or realize equity.',
      'Bet / raise':'Betting or raising can generate value, fold equity, or deny opponents the chance to realize their equity cheaply.'
    }.get(cls,'Review the action in its full betting context.')
    caveat=('Preflop position, prior raises, stack depth, and players remaining are important.' if street=='Preflop'
            else 'Board texture, range advantage, blockers, previous bets, and remaining opponents are important.')
    return f"**Possible strategic rationale (not Pluribus internal reasoning):** {context} {caveat} One observed action does not establish its strategy frequency or prove alternatives wrong."

def render_pluribus_trainer(db=None):
    st.header('♠ Pluribus Decision Lab · v2.9')
    st.caption('Predict recorded actions, review betting history, and measure agreement. This is not a GTO or EV solver.')
    if 'pb_hands' not in st.session_state:
        st.session_state.pb_hands=[parse_hand(SAMPLE,'Bundled example 1'),parse_hand(SAMPLE2,'Bundled example 2')]
    if 'pb_results' not in st.session_state: st.session_state.pb_results={}
    # An imported backup can restore adaptive evidence after a Streamlit restart.
    # Existing app.py may also restore pb_results from its TrainingDB.
    if 'pb_adaptive_history' not in st.session_state: st.session_state.pb_adaptive_history=[]
    if 'pb_index' not in st.session_state: st.session_state.pb_index=0
    if 'pb_cursor' not in st.session_state: st.session_state.pb_cursor=0
    if 'pb_answer' not in st.session_state: st.session_state.pb_answer=None
    if 'pb_confidence' not in st.session_state: st.session_state.pb_confidence=3
    # GitHub index contains metadata only; fetch a single selected PHH hand.
    if 'pb_seen' not in st.session_state: st.session_state.pb_seen=[]
    if 'pb_start_cursor' not in st.session_state: st.session_state.pb_start_cursor=0
    st.markdown('### Pluribus Library')
    try:
        catalog=load_index()
    except (OSError,ValueError,EOFError,json.JSONDecodeError):
        catalog=[]
    if catalog:
        st.caption(f'{len({r["path"] for r in catalog}):,} indexed hands · {len(catalog):,} decisions · fetched on demand')
        mode=st.radio('Training mode',['Random','Targeted','Adaptive'],horizontal=True,key='pb_mode_v26')
        col1,col2=st.columns(2)
        for filter_key in ('pb_position_v26', 'pb_opponent_v26'):
            if st.session_state.get(filter_key) == 'LJ':
                st.session_state[filter_key] = canonical_position(st.session_state[filter_key], 6)
        with col1:
            position=st.selectbox('Pluribus position',['Any', *SIX_MAX_PREFLOP],key='pb_position_v26')
            street_filter=st.selectbox('Street',['Any','Preflop','Flop','Turn','River'],key='pb_street_v26')
        with col2:
            spot=st.selectbox('Situation',['Any','Unopened pot','Facing an open','Facing blind raise','Facing a 3-bet','Facing a 4-bet+','No bet yet','Facing a bet'],key='pb_spot_v26')
            opponent=st.selectbox('Last aggressor position',['Any', *SIX_MAX_PREFLOP],key='pb_opponent_v26')
        multiway=st.selectbox('Players in hand',['Any','Heads-up','Multiway'],key='pb_multiway_v26')
        # Random uses the full index by default, with optional position/spot filters.
        eligible=filter_rows(catalog,position,street_filter,spot,opponent,multiway)
        # Adaptive uses observed mistakes across position, street, spot and opponent.
        # Previously saved session results can be restored via the backup uploader.
        adaptive_records = list(st.session_state.pb_results.values()) + st.session_state.pb_adaptive_history
        if mode == 'Adaptive':
            st.caption('Adaptive: weighted practice by position, street and situation, with 25% random exploration. Prediction agreement, not GTO or EV.')
            weak = weakest_categories(adaptive_records, limit=4)
            if weak:
                st.caption('Review priorities (at least 3 observations): ' + ' · '.join(
                    f'{field.replace("_", " ")}: {value} ({g["correct"]}/{g["n"]})'
                    for field, value, g in weak))
            else:
                st.caption('More completed decisions are needed to identify reliable review priorities.')
        with st.expander('Adaptive history backup / restore', expanded=False):
            st.caption('Streamlit Community Cloud may reset local storage. Download a backup and reimport it after a restart. Do not publish your scores in a public GitHub repository.')
            import datetime
            backup = {'format': 'mct-pluribus-adaptive-v1', 'records': adaptive_records}
            st.download_button('Download my adaptive history (JSON)', json.dumps(backup, indent=2),
                               file_name='mct_pluribus_adaptive_history.json', mime='application/json',
                               key='pb_adaptive_export')
            backup_file = st.file_uploader('Restore adaptive history JSON', type=['json'], key='pb_adaptive_restore_file')
            if backup_file is not None and st.button('Import history', key='pb_adaptive_import'):
                try:
                    if backup_file.size > 5_000_000:
                        raise ValueError('History backup exceeds 5 MB')
                    data = json.loads(backup_file.getvalue().decode('utf-8'))
                    if not isinstance(data, dict) or data.get('format') != 'mct-pluribus-adaptive-v1' or not isinstance(data.get('records'), list):
                        raise ValueError('Not an MCT adaptive history backup')
                    restored = [r for r in data['records'] if isinstance(r, dict) and all(k in r for k in ('guess', 'actual', 'street'))]
                    if len(restored) > 100_000:
                        raise ValueError('Too many history records')
                    # Deduplicate by hand key when available; preserve historical observations.
                    existing = {r.get('hand_key') for r in st.session_state.pb_results.values() if r.get('hand_key')}
                    unique = {r.get('hand_key'): r for r in st.session_state.pb_adaptive_history if r.get('hand_key')}
                    for record in restored:
                        k = record.get('hand_key')
                        if k and k not in existing:
                            unique[k] = record
                    st.session_state.pb_adaptive_history = list(unique.values())
                    st.success(f'Restored {len(st.session_state.pb_adaptive_history)} historical decisions.')
                    st.rerun()
                except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
                    st.error(f'Could not import history: {exc}')
        st.caption(f'{len(eligible):,} matching decision spots')
        if st.button('Deal random matching spot',type='primary',disabled=not eligible,key='pb_deal_library'):
            selected=(choose_adaptive(eligible, set(st.session_state.pb_seen), adaptive_records)
                      if mode == 'Adaptive' else choose_row(eligible, set(st.session_state.pb_seen)))
            if selected:
                try:
                    hand=fetch_hand(selected['path'])
                    # Replace the one-hand library slot; do not hold thousands of hands in memory.
                    hands=st.session_state.pb_hands
                    lib_idx=next((i for i,h in enumerate(hands) if h.get('_library_slot')),None)
                    hand['_library_slot']=True
                    if lib_idx is None:
                        hands.append(hand);lib_idx=len(hands)-1
                    else: hands[lib_idx]=hand
                    seat=hand['players'].index('Pluribus')
                    decisions=[i for i,a in enumerate(hand['actions']) if legal_decision(a) and (pa:=player_action(a)) is not None and pa[0]==seat]
                    if selected['action_index'] not in decisions:
                        raise ValueError('Indexed decision not found in source hand')
                    st.session_state.pb_index=lib_idx
                    st.session_state['pb_hand_select_v22']=lib_idx
                    st.session_state.pb_cursor=decisions.index(selected['action_index'])
                    st.session_state.pb_start_cursor=st.session_state.pb_cursor
                    st.session_state.pb_seen.append(selected['id'])
                    st.session_state.pb_answer=None
                    st.rerun()
                except (ValueError,KeyError,urllib.error.URLError,TimeoutError) as exc:
                    st.error(f'Unable to retrieve hand from GitHub: {exc}')
        if st.button('Reset recent-hand avoidance',key='pb_reset_seen'):
            st.session_state.pb_seen=[]
            st.rerun()
    else:
        st.warning('Library index not installed yet. Run the included GitHub Actions workflow once to build it; bundled examples and manual import remain available.')
    with st.expander('Load more historical hands from GitHub',expanded=False):
        st.write('The app fetches only the selected hand. No bulk download or GitHub account is required.')
        path=st.text_input('Dataset path',value='97/32.phh',help='Relative to data/pluribus, e.g. 97/19.phh')
        if st.button('Fetch hand from GitHub',key='pb_fetch'):
            try:
                hand=fetch_github_hand(path.strip())
                if not any(x['_name']==hand['_name'] for x in st.session_state.pb_hands):
                    st.session_state.pb_hands.append(hand)
                st.session_state.pb_index=next(i for i,x in enumerate(st.session_state.pb_hands) if x['_name']==hand['_name'])
                st.session_state['pb_hand_select_v22']=st.session_state.pb_index
                st.session_state.pb_cursor=0
                st.session_state.pb_answer=None
                st.success(f"Loaded {path}")
                st.rerun()
            except (ValueError,UnicodeDecodeError,urllib.error.URLError,TimeoutError) as exc:
                st.error(f'Could not load hand: {exc}')
        st.markdown('[Browse Pluribus dataset on GitHub](https://github.com/uoftcprg/phh-dataset/tree/main/data/pluribus)')
        uploaded=st.file_uploader('Or upload .phh / ZIP',type=['phh','zip'],key='pb_upload')
        if uploaded and st.button('Import uploaded hands',key='pb_import'):
            try:
                imported=parse_uploads(uploaded)
                st.session_state.pb_hands.extend(imported)
                st.session_state.pb_index=len(st.session_state.pb_hands)-len(imported)
                st.session_state['pb_hand_select_v22']=st.session_state.pb_index
                st.session_state.pb_cursor=0
                st.session_state.pb_answer=None
                st.success(f'Imported {len(imported)} hands into this session.')
                st.rerun()
            except (ValueError,UnicodeDecodeError,zipfile.BadZipFile) as exc: st.error(str(exc))
    hands=st.session_state.pb_hands
    if 'pb_hand_select_v22' not in st.session_state:
        st.session_state['pb_hand_select_v22']=min(st.session_state.pb_index,len(hands)-1)
    idx=st.selectbox('Choose historical hand',range(len(hands)),index=min(st.session_state.pb_index,len(hands)-1),format_func=lambda i:f'{hands[i]["_name"]} — hand {hands[i].get("hand","?")}',key='pb_hand_select_v22')
    if idx!=st.session_state.pb_index:
        st.session_state.pb_index=idx;st.session_state.pb_cursor=0;st.session_state.pb_start_cursor=0;st.session_state.pb_answer=None
    h=hands[idx]; players=h['players']
    # Indexed metadata provides the exact category for each decision in the hand.
    catalog_for_hand = {
        row['action_index']: dict(
            row,
            position=canonical_position(row.get('position', ''), len(players)),
            opponent_position=canonical_position(row.get('opponent_position', ''), len(players)),
        )
        for row in catalog if h.get('_name') == 'Pluribus ' + row['path']
    }
    seats=[i for i,name in enumerate(players) if name=='Pluribus']
    if not seats:
        st.warning('No Pluribus seat found. Select another hand for Pluribus prediction training.')
        return
    seat=seats[0]
    bb=max([float(x) for x in h['blinds_or_straddles'] if float(x)>0] or [100])
    decisions=[(i,a) for i,a in enumerate(h['actions']) if legal_decision(a) and (p:=player_action(a)) is not None and p[0]==seat]
    if not decisions: st.info('No Pluribus decisions in this hand.');return
    # The cursor may equal len(decisions): the hand is complete.
    cursor=min(st.session_state.pb_cursor,len(decisions))
    hand_prefix=f'{h["_name"]}|{h.get("hand","")}|{seat}|'
    if cursor == len(decisions):
        from pluribus_metrics import summarize, mistake_insight
        completed=[]
        for action_idx,_ in decisions[st.session_state.get("pb_start_cursor",0):]:
            k=f'{hand_prefix}{action_idx}'
            if k in st.session_state.pb_results:
                completed.append(st.session_state.pb_results[k])
        summary=summarize(completed)
        overall=summary['overall']
        st.subheader('Hand complete · Pluribus scorecard')
        a,b,c=st.columns(3)
        a.metric('Decisions',overall['n'])
        b.metric('Matched',overall['hits'])
        c.metric('Agreement',f'{overall["accuracy"]}%' if overall['accuracy'] is not None else '—')
        st.caption('Agreement with recorded actions, not GTO optimality or EV.')
        st.markdown('**Decision review**')
        for i,(action_idx,recorded) in enumerate(decisions[st.session_state.get("pb_start_cursor",0):],1):
            k=f'{hand_prefix}{action_idx}'
            r=st.session_state.pb_results.get(k)
            if r is None: continue
            correct = r['guess'] == r['actual']
            bg = '#123c2c' if correct else '#472026'
            border = '#36d781' if correct else '#ff666d'
            symbol = '✓' if correct else '✕'
            heading = 'CORRECT' if correct else 'MISSED'
            st.markdown(
                f'<div style="background:{bg};border-left:5px solid {border};'
                f'border-radius:10px;padding:12px 14px;margin:8px 0;color:#f7f7f7">'
                f'<div style="font-weight:850;color:{border};font-size:19px">'
                f'{symbol} &nbsp; {heading} · Decision {i} · {html.escape(str(r["street"]))}</div>'
                f'<div style="margin-top:5px;font-size:14px">You: <b>{html.escape(str(r["guess"]))}</b>'
                f' &nbsp; | &nbsp; Pluribus: <b>{html.escape(str(r["actual"]))}</b></div>'
                f'<div style="color:#c8d5d0;font-size:12px">Confidence: {int(r["confidence"])}/5</div>'
                f'</div>',unsafe_allow_html=True)
        st.info(mistake_insight(completed))
        st.caption('Adaptive records position/spot when indexed metadata is available. Your score measures agreement with Pluribus, not decision EV.')
        with st.expander('Review strategic context',expanded=False):
            for i,(action_idx,recorded) in enumerate(decisions[st.session_state.get("pb_start_cursor",0):],1):
                st.markdown(f'**Decision {i}** · {street_at(h["actions"],action_idx)}')
                st.write(reasoning(h,action_idx,recorded,seat,bb))
                if st.button(f'♠ Open coaching · Decision {i}',key=f'pb_coach_open_{idx}_{action_idx}'):
                    st.session_state.pb_coach_open = action_idx
                if st.session_state.get('pb_coach_open') == action_idx:
                    result=st.session_state.pb_results.get(f'{hand_prefix}{action_idx}',{})
                    meta=catalog_for_hand.get(action_idx,{})
                    render_coaching(h,seat,action_idx,bb,result.get('guess'),action_class(recorded),meta.get('position'),key=f'pb_coach_{action_idx}')
        c1,c2=st.columns(2)
        with c1:
            if st.button('Replay this hand',key='pb_replay_completed'):
                st.session_state.pb_cursor=0
                st.session_state.pb_answer=None
                st.rerun()
        with c2:
            if st.button('Next hand',key='pb_next_hand_completed',disabled=idx+1>=len(hands)):
                st.session_state.pb_index=idx+1
                st.session_state['pb_hand_select_v22']=idx+1
                st.session_state.pb_cursor=0
                st.session_state.pb_answer=None
                st.rerun()
        st.caption('To study a different hand, use the hand selector above.')
        return

    at,actual=decisions[cursor]
    street=street_at(h['actions'],at)
    meta = catalog_for_hand.get(at, {})
    st.markdown(f'**{street} · Decision {cursor+1}/{len(decisions)}**')
    if meta:
        st.caption(f'Position: {meta.get("position", "?")} · Spot: {meta.get("spot", "?")} · Last aggressor: {meta.get("opponent_position") or "None"}')
    render_recap(h,seat,at,bb,infer_positions(h))
    render_pluribus_table(h,seat,at,bb,True,True)
    previous=[]
    for action in h['actions'][:at]:
        p=player_action(action)
        if p is not None and 0<=p[0]<len(players): previous.append(f'{players[p[0]]}: {readable(action,bb)}')
        elif action.startswith('d db '):previous.append(f'Board dealt: {action[5:]}')
    key=f'{hand_prefix}{at}'
    st.markdown('**What will Pluribus do?**')
    answer=st.radio('Choose action',['Fold','Check / call','Bet / raise'],
                    key=f'pb_pred_{idx}_{seat}_{cursor}',horizontal=True,
                    label_visibility='collapsed')
    confidence=st.radio('Confidence (1 = guessing, 5 = very sure)',options=[1,2,3,4,5],index=2,
                        horizontal=True,key=f'pb_conf_{idx}_{seat}_{cursor}')
    if st.button('Lock prediction & continue' if cursor+1<len(decisions) else 'Finish hand & show score',
                 key=f'pb_submit_{idx}_{cursor}',type='primary'):
        # Save the prediction but do not reveal the recorded action until hand end.
        # Replaying an already scored decision does not overwrite its first answer.
        if key not in st.session_state.pb_results:
            st.session_state.pb_results[key]={
                'guess':answer,'actual':action_class(actual),'street':street,
                'hand':h['_name'],'confidence':confidence,'hand_key':key,
                'action_index':at,'path':h.get('_name','').removeprefix('Pluribus '),
                'position':meta.get('position',''),'spot':meta.get('spot',''),
                'opponent_position':meta.get('opponent_position','')
            }
            if db is not None and key not in st.session_state.get('pb_saved_keys',set()):
                try:
                    session_id=st.session_state.get('pb_session')
                    if session_id is None:
                        session_id=db.start_session('pluribus_prediction')
                        st.session_state.pb_session=session_id
                    db.save_prediction(session_id,key,answer,action_class(actual),street,
                                       {'hand':h['_name'],'confidence':confidence,'source':'PHH historical action',
                                        'position':meta.get('position',''),'spot':meta.get('spot',''),
                                        'opponent_position':meta.get('opponent_position',''),
                                        'action_index':at,'path':h.get('_name','').removeprefix('Pluribus ')})
                    st.session_state.setdefault('pb_saved_keys',set()).add(key)
                except (AttributeError,ValueError,TypeError,RuntimeError) as exc:
                    st.warning(f'Prediction recorded in this session, but database save failed: {exc}')
        st.session_state.pb_cursor=cursor+1
        st.session_state.pb_answer=None
        st.rerun()
    with st.expander('Hand history, replay & technical details',expanded=False):
        st.caption('Six-max positions are inferred from blind seats and preflop action order when consistent. Other players’ hole cards are hidden.')
        st.write(f'Pluribus cards: {hole_for(h["actions"],seat)} · Board: {board_at(h["actions"],at)}')
        st.write(f'Starting stack: {float(h["starting_stacks"][seat])/bb:g} BB · Players at start: {len(players)}')
        detailed=reconstruct(h,at,bb)['records']
        st.code('\n'.join(f'{street}: {event["player"]} {event["label"]}' for street,events in detailed.items() for event in events) or 'No player actions yet',language=None)
        replay=[a for a in h['actions'][:at] if player_action(a) is not None or a.startswith('d db ')]
        if replay:
            step=st.slider('Replay earlier actions',0,len(replay),len(replay),key=f'pb_replay_{idx}_{cursor}')
            if step:
                a=replay[step-1]; parsed=player_action(a)
                st.write(f'{players[parsed[0]]}: {readable(a,bb)}' if parsed and parsed[0]<len(players) else f'Board dealt: {a[5:]}')
        st.caption('PHH uses cc for both check and call, and cbr for bet and raise. These answer categories are historical predictions, not guaranteed legal alternatives at every decision. A recorded action does not establish GTO optimality.')
    st.divider()
    with st.expander('Session statistics and export',expanded=False):
        from pluribus_metrics import summarize
        results=list(st.session_state.pb_results.values())
        if results:
            m=summarize(results)['overall']
            a,b,c=st.columns(3)
            a.metric('Predictions',m['n']);b.metric('Correct',m['hits']);c.metric('Agreement',f'{m["accuracy"]}%')
            st.download_button('Download session predictions (JSON)',data=json.dumps(results,indent=2),file_name='pluribus_predictions.json',mime='application/json')
        else:
            st.caption('Make your first prediction to begin tracking.')
