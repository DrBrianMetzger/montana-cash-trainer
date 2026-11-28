"""Montana Cash Game Trainer 1.1 — unified application."""
import json
from pathlib import Path
import streamlit as st
from training_db import TrainingDB, uid, now
from personas import DEFAULTS, default_profile, validate_profile, POSITIONS, RANGE_TYPES
from game_engine import Game
from table_ui import render_table
from table_experience import render_practice_shell
from cash_lessons import render_cash_lessons
from helena_course import render_helena_course
from adaptive_drills import render_adaptive_drills
from mastery_dashboard import render_mastery_dashboard
from solver_explorer import render_solver_explorer
from pluribus_trainer import render_pluribus_trainer
from pluribus_dashboard import render_pluribus_dashboard
from gto_library import render_gto_library, KEY as GTO_KEY

@st.cache_data
def load_high_stakes_seed(path):
    with path.open(encoding='utf-8') as source:
        return {hand['id']: hand for line in source if line.strip() if (hand := json.loads(line))}


def format_high_stakes_action(action):
    if 'player' not in action:
        count = action['count']
        return '1 player folds' if count == 1 else f'{count} players fold'
    verbs = {'fold': 'folds', 'check': 'checks', 'call': 'calls', 'bet': 'bets', 'raise': 'raises to'}
    label = f"{action['player']} {verbs[action['action']]}"
    if 'amount_bb' in action:
        label += f" {action['amount_bb']:.4f}".rstrip('0').rstrip('.') + ' BB'
    return label + (' (all-in)' if action.get('all_in') else '')


def render_high_stakes_room():
    from high_stakes.trainer import decisions, reveal

    st.header('High Stakes Decision Lab')
    seed = Path(__file__).resolve().parent / 'high_stakes' / 'seed' / 'hands.jsonl'
    try:
        hands = load_high_stakes_seed(seed)
    except (OSError, ValueError, KeyError) as exc:
        st.error(f'Could not load the High Stakes hand histories. {exc}')
        return
    players = sorted({name for hand in hands.values() for name in hand['drill_players']})
    if not players:
        st.info('No High Stakes hands are available.')
        return

    player_col, street_col, depth_col, size_col = st.columns(4)
    player = player_col.selectbox('Player', players, index=players.index('PR0DIGY') if 'PR0DIGY' in players else 0,
                                 key='hs_player')
    street = street_col.selectbox('Street', ['Any', 'Preflop', 'Flop', 'Turn', 'River'], key='hs_street')
    depth = depth_col.selectbox('Minimum effective stack', [0, 150, 200],
                                format_func=lambda bb: f'{bb}+ BB' if bb else 'Any', key='hs_depth')
    sizes = sorted({len(hand['seats']) for hand in hands.values()})
    size = size_col.selectbox('Players dealt in', [None, *sizes],
                              format_func=lambda count: str(count) if count else 'Any', key='hs_size')
    require_cards = st.checkbox('Only show spots with known hole cards', value=True, key='hs_known')
    spots = list(decisions(hands, player, depth, None if street == 'Any' else street.lower(), size, require_cards))
    if not spots:
        st.info('No decisions match these filters.')
        return

    filters = (player, street, depth, size, require_cards)
    state = st.session_state.get('hs_drill')
    if state is None or state['filters'] != filters:
        state = {'filters': filters, 'index': 0, 'guess': None}
        st.session_state['hs_drill'] = state

    previous, counter, following = st.columns([1, 2, 1])
    if previous.button('Previous', disabled=state['index'] == 0, key='hs_previous'):
        state.update(index=state['index'] - 1, guess=None)
    if following.button('Next', disabled=state['index'] == len(spots) - 1, key='hs_next'):
        state.update(index=state['index'] + 1, guess=None)
    counter.caption(f"Decision {state['index'] + 1} of {len(spots)}")
    spot = spots[state['index']]

    def cards_text(cards):
        suits = {'s': '♠', 'h': '♥', 'd': '♦', 'c': '♣'}
        return '  '.join(card[:-1].replace('T', '10') + suits[card[-1]] for card in cards)

    cards_col, board_col, pot_col = st.columns(3)
    cards_col.metric('Hole cards', cards_text(spot['hole_cards']) if spot['hole_cards'] else 'Unknown')
    board_col.metric('Board', cards_text(spot['board']) or 'Preflop')
    current = spot['history'][-1]
    pot_col.metric('Pot at start of street', f"{current['starting_pot_bb']:g} BB")
    st.caption(f"Postflop effective stack against deepest recorded opponent · {spot['effective_bb']:g} BB"
               if spot['effective_bb'] else 'Postflop effective stack unavailable for this spot.')
    st.table([{'Position': seat['position'], 'Player': seat['player'], 'Starting stack (BB)': seat['stack_bb']}
              for seat in spot['seats']])
    for entry in spot['history']:
        st.markdown(f"**{entry['street'].title()}**")
        if entry['actions']:
            st.text('\n'.join(map(format_high_stakes_action, entry['actions'])))
        else:
            st.caption('No prior action on this street.')

    if state['guess'] is None:
        with st.form('hs_prediction'):
            guess = st.radio(f"What did {player} do?", ['Fold', 'Check', 'Call', 'Bet', 'Raise'],
                             horizontal=True, index=None)
            if st.form_submit_button('Reveal action', type='primary'):
                if guess is None:
                    st.warning('Choose an action first.')
                else:
                    state['guess'] = guess.lower()
                    st.rerun()
    else:
        answer = reveal(hands, spot['decision_id'])
        recorded = format_high_stakes_action(answer['action'])
        if state['guess'] == answer['action']['action']:
            st.success(f'Correct. {recorded}.')
        else:
            st.info(f"You chose {state['guess']}. {recorded}.")
        for url in answer['source_urls']:
            st.markdown(f'[Two Plus Two hand history]({url})')


st.set_page_config(page_title='Montana Cash Game Trainer',page_icon='♠',layout='wide')
db=TrainingDB()

# Existing modules keep their own widget/session state; DB mirrors their durable records.
if 'pb_results' not in st.session_state: st.session_state.pb_results={}
if GTO_KEY not in st.session_state: st.session_state[GTO_KEY]=db.references()
if 'pb_session' not in st.session_state: st.session_state.pb_session=db.start_session('pluribus_prediction')
if 'gto_session' not in st.session_state: st.session_state.gto_session=db.start_session('gto_exact')
if 'practice_session' not in st.session_state: st.session_state.practice_session=db.start_session('montana_practice')

# Restore saved Pluribus predictions into the original module's session state.
if not st.session_state.get('pb_db_loaded'):
    for r in db.rows('pluribus_predictions'):
        st.session_state.pb_results[r['hand_key']]={'guess':r['guess'],'actual':r['actual'],'street':r['street'],'hand':r['hand_key'].split('|')[0]}
    st.session_state.pb_db_loaded=True

st.title('♠ Montana Cash Game Trainer')
st.caption('Version 1.8 · adaptive drills, Helena course, visual table, Pluribus and solver explorer')
sections=['Mastery & Hand Histories','Montana Practice Table','Cash Game Lessons','Helena Cash Course','Adaptive Drills','Pluribus Decision Lab','Pluribus Dashboard','High Stakes Decision Lab','GTO+ Strategy Library','Opponent Lab — coming next','Leak Finder — coming next','Study Academy — coming later']
with st.sidebar:
    st.header('Training rooms')
    page=st.radio('Navigate',sections,key='navigation')
    st.divider()
    st.caption('Local SQLite storage on Streamlit Community Cloud is temporary. Export backups regularly.')
    st.download_button('Download complete backup',db.backup(),file_name='montana_training_backup.json',mime='application/json')
    uploaded=st.file_uploader('Restore complete backup',type=['json'],key='full_restore')
    if uploaded and st.button('Restore shared database'):
        try:
            count=db.restore(uploaded.getvalue());st.session_state[GTO_KEY]=db.references()
            st.session_state.pb_db_loaded=False
            st.success(f'Merged {count} records; reload to refresh predictions.')
        except (ValueError,TypeError,KeyError,json.JSONDecodeError) as exc: st.error(str(exc))

if page=='Mastery & Hand Histories':
    render_mastery_dashboard()
elif page=='Montana Practice Table':
    render_practice_shell(db, render_table)
    if st.checkbox('Show legacy heads-up engine (developer testing)', value=False):
        st.subheader('Legacy heads-up engine · Version 1.1 (testing only)')
        if 'game' not in st.session_state: st.session_state.game=Game()
        if 'practice_hand_number' not in st.session_state: st.session_state.practice_hand_number=1
        if st.button('New practice hand', key='new_practice_hand'):
            st.session_state.game=Game()
            st.session_state.practice_session=db.start_session('montana_practice')
            st.session_state.practice_hand_number+=1
            st.rerun()
        game=st.session_state.game
        st.info(f'Practice hand #{st.session_state.practice_hand_number} · New hand resets the betting state. Hole cards and board dealing are not yet implemented.')
        a,b,c=st.columns(3);a.metric('Pot (gross)',f'${game.pot:.2f}');b.metric('Hero remaining',f'${game.hero_stack:.2f}');c.metric('To call',f'${game.amount_to_call():.2f}')
        st.write(f'**Street:** {game.street} · **Turn:** {game.to_act} · **Pot cap:** $800 gross, including rake')
        if game.ended: st.success(game.outcome)
        elif game.to_act=='hero':
            options=game.legal();choice=st.selectbox('Hero action',options)
            amount=None
            if choice in ('Bet','Raise'):
                minimum=2.0 if choice=='Bet' else game.villain_street+game.min_raise
                amount=st.number_input('Bet amount (bet: dollars; raise: total street contribution)',min_value=float(minimum),value=float(minimum),step=1.0)
            if st.button('Apply hero action',type='primary'):
                try:
                    before={'pot':game.pot,'to_call':game.amount_to_call(),'street':game.street}
                    game.act(choice,amount)
                    db.decision(st.session_state.practice_session,'montana_practice',before['street'],choice,dict(before,amount=amount,after_pot=game.pot),hand_id=None)
                    st.rerun()
                except ValueError as exc: st.error(str(exc))
        else:
            st.info('Select a scripted opponent response for engine testing. Personas do not yet act autonomously.')
            to_call=max(0,game.hero_street-game.villain_street)
            response=st.selectbox('Opponent response', ['Fold','Call'] if to_call>0 else ['Check','Bet'])
            opp_amount=st.number_input('Opponent bet ($)',min_value=2.0,value=2.0) if response=='Bet' else None
            if st.button('Apply opponent response'):
                try: game.opponent(response,opp_amount);st.rerun()
                except ValueError as exc: st.error(str(exc))
        st.code('\n'.join(game.history) or 'No actions yet',language=None)
        st.caption('No automatic board runout, rake deduction, multiway opponent logic, or cap-overflow handling is claimed in this foundation.')
elif page=='Cash Game Lessons':
    render_cash_lessons(db)
elif page=='Helena Cash Course':
    render_helena_course(db)
elif page=='Adaptive Drills':
    render_adaptive_drills(db)
elif page=='Pluribus Decision Lab':
    render_pluribus_trainer(db)
    # Original trainer writes session state on reveal; synchronize by stable hand/action key.
    for key,r in st.session_state.pb_results.items():
        db.save_prediction(st.session_state.pb_session,key,r['guess'],r['actual'],r['street'],{'hand':r.get('hand')})
elif page=='Pluribus Dashboard':
    render_pluribus_dashboard(db)
elif page=='High Stakes Decision Lab':
    render_high_stakes_room()
elif page=='GTO+ Strategy Library':
    mode=st.radio('GTO+ Training Tools',['Screenshot Library','Solver Explorer'],horizontal=True,key='gto_tool_mode')
    if mode=='Screenshot Library':
        render_gto_library()
        for item in st.session_state[GTO_KEY]: db.save_reference(item)
        st.caption('Screenshot references are not machine-readable solver solutions. GTO accuracy and EV require verified data.')
    else:
        render_solver_explorer()
elif page=='Opponent Lab — coming next':
    st.header('Opponent Lab · profile editor foundation')
    name=st.selectbox('Opponent',list(DEFAULTS))
    saved={r['id']:json.loads(r['profile']) for r in db.rows('personas')}
    profile=saved.get(name,default_profile(name))
    with st.form(f'profile_{name}'):
        description=st.text_input('Description',value=profile['description'])
        notes=st.text_area('Notes',value=profile.get('notes',''))
        pos=st.selectbox('Position',POSITIONS)
        ranges={kind:st.text_input(kind.replace('_',' ').title()+' range (text, not validated by solver)',value=profile['ranges'][pos][kind]) for kind in RANGE_TYPES}
        st.caption('Leave tendencies blank when not measured. Values are percentages, not GTO outputs.')
        tendencies={k:st.text_input(k.replace('_',' ').title()+' (%)',value='' if v is None else str(v)) for k,v in profile['tendencies'].items()}
        adapt=st.checkbox('Allow future adaptation',value=profile['adaptation']['enabled'])
        speed=st.slider('Future adaptation speed',0.0,1.0,float(profile['adaptation']['speed']),0.05)
        if st.form_submit_button('Save profile'):
            try:
                profile['description']=description;profile['notes']=notes;profile['ranges'][pos].update(ranges)
                profile['tendencies']={k:(float(v) if v.strip() else None) for k,v in tendencies.items()}
                profile['adaptation'].update(enabled=adapt,speed=speed)
                validate_profile(profile)
                db.insert('personas',{'id':name,'name':name,'profile':json.dumps(profile),'updated_utc':now()},replace=True)
                st.success('Profile saved in SQLite. Export a backup to preserve it across redeployments.')
            except (ValueError,TypeError,KeyError) as exc: st.error(str(exc))
    st.info('The 13×13 range grid and calibrated opponent behavior remain future work. The playable table uses explicit heuristic actions.')
elif page=='Leak Finder — coming next':
    st.header('Leak Finder · foundation')
    rows=db.rows('decisions')
    st.write(f'{len(rows)} decisions recorded in the shared database.')
    for source in ('montana_practice','pluribus_prediction','gto_exact','live_review'):
        st.metric(source.replace('_',' ').title(),sum(r['source']==source for r in rows))
    st.caption('Sources remain separate. Pluribus prediction accuracy is not poker EV; GTO frequency is not EV loss.')
else:
    st.header('Study Academy · coming later')
    st.info('The first three guided lessons are available under Cash Game Lessons. Expanded curriculum is future work.')
