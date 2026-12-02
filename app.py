from helena_bot import HelenaLimpCaller
"""Montana Cash Game Trainer 1.1 — unified application."""
import json
import os
import sqlite3
from pathlib import Path
import streamlit as st
from training_db import TrainingDB, uid, now
from mct_staging import FIXTURES, active_config
from leak_exploit_finder import render_leak_exploit_finder
from handlogger import render_handlogger
from personas import DEFAULTS, default_profile, validate_profile, POSITIONS, RANGE_TYPES
from game_engine import Game
from table_ui import render_table
from simulation_lab import render_simulation_lab
from table_experience import render_practice_shell
from cash_lessons import render_cash_lessons
from helena_course import render_helena_course
from helena_cash_lab import render_helena_cash_lab
from adaptive_drills import render_adaptive_drills
from mastery_dashboard import render_mastery_dashboard
from solver_explorer import render_solver_explorer
from pluribus_trainer import parse_hand, render_pluribus_trainer
from pluribus_dashboard import render_pluribus_dashboard
from gto_library import render_gto_library, KEY as GTO_KEY

@st.cache_data
def load_high_stakes_seed(path):
    with path.open(encoding='utf-8') as source:
        return {hand['id']: hand for line in source if line.strip() if (hand := json.loads(line))}


def render_high_stakes_room(db):
    # Isolated High Stakes UI; Pluribus state and scoring are untouched.
    from high_stakes_visual import render_high_stakes_room as render_visual_room
    render_visual_room(load_high_stakes_seed, db)


st.set_page_config(page_title='Montana Cash Game Trainer',page_icon='♠',layout='wide')
staging = active_config()
if staging is None and (
    os.environ.get('MCT_DEPLOYMENT_ENV') == 'staging'
    or 'MCT_STAGING_MODE' in os.environ
    or os.environ.get('MCT_HANDLOGGER_STORAGE') == 'staging-snapshot'
):
    st.error('Start staging through staging_app.py so its environment can be validated.')
    st.stop()
if staging:
    db = TrainingDB(staging.data_dir / 'trainer.sqlite3', cloud_enabled=False)
    if 'pb_hands' not in st.session_state:
        source = (FIXTURES / 'pluribus.phh').read_text(encoding='utf-8')
        st.session_state.pb_hands = [parse_hand(source, 'Synthetic staging hand')]
else:
    db = TrainingDB()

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

if staging:
    # HandLogger's compact layout reduces top padding below the fixed toolbar.
    st.html('<style>div[data-testid="stMainBlockContainer"] { padding-top: 4rem !important; }</style>')
st.title('♠ Montana Cash Game Trainer')
st.caption('Version 1.8 · adaptive drills, Helena course, visual table, Pluribus and solver explorer')
if staging:
    st.info(f'MCT staging · {staging.mode} · candidate {staging.candidate_sha}')
sections=['HandLogger','LeakExploitFinder 1.1','Helena Cash Lab','Pluribus Decision Lab','High Stakes Decision Lab','Montana Practice Table','MCT Poker Simulation Lab','Adaptive Drills','GTO+ Strategy Library','Mastery & Hand Histories','Cash Game Lessons','Pluribus Dashboard','Opponent Lab — coming next','Study Academy — coming later']
with st.sidebar:
    st.header('Training rooms')
    page=st.radio('Navigate',sections,key='navigation')
    st.divider()
    if db.cloud:
        if db.cloud_error:
            st.error('Supabase unavailable: ' + db.cloud_error)
        else:
            st.success('Supabase configured for Pluribus predictions')
        if st.button('Sync local Pluribus history to Supabase', key='sync_pluribus_cloud'):
            try:
                n = db.sync_local_predictions()
                st.success(f'Checked {n} local predictions against Supabase.')
            except RuntimeError as exc:
                st.error(str(exc))
    else:
        st.warning('Supabase not configured; Pluribus results are local only.')
    st.caption('This backup covers only the local training database. Export HandLogger, mastery evidence and solver solutions separately. Supabase records need a separate operator backup.')
    st.download_button('Download local training backup',db.backup(),file_name='montana_training_backup.json',mime='application/json')
    uploaded=st.file_uploader('Load local training backup',type=['json'],key='full_restore')
    if uploaded and st.button('Merge local training backup'):
        try:
            count = db.restore(uploaded.getvalue())
        except (ValueError, TypeError, KeyError) as exc:
            st.error(str(exc))
        except sqlite3.Error:
            st.error('Local training restore failed. No records were imported.')
        else:
            st.session_state[GTO_KEY] = db.references()
            st.session_state.pb_db_loaded = False
            st.success(f'Added {count} local records. Matching records were kept.')

if page=='HandLogger':
    if staging and staging.store is not None:
        render_handlogger(store=staging.store)
    else:
        render_handlogger()
elif page=='Mastery & Hand Histories':
    render_mastery_dashboard()
elif page=='MCT Poker Simulation Lab':
    render_simulation_lab()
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
            auto=st.checkbox('Helena limp-caller bot (assumed frequencies)',key='mct_helena_auto')
            variant=st.selectbox('Bot variant',['tighter','baseline','stickier'],key='mct_helena_variant') if auto else 'baseline'
            response=st.selectbox('Opponent response', ['Fold','Call'] if to_call>0 else ['Check','Bet']) if not auto else None
            opp_amount=st.number_input('Opponent bet ($)',min_value=2.0,value=2.0) if response=='Bet' else None
            if st.button('Apply opponent response'):
                try:
                    if auto:
                        import random
                        bot=HelenaLimpCaller(variant)
                        legal=['Fold','Call'] if to_call>0 else ['Check','Bet']
                        situation='facing_isolation' if to_call>0 else 'postflop_first_action'
                        response=bot.decide({'legal_actions':legal,'situation':situation,'raise_to':game.hero_street,'top_pair':False,'rng':random.Random()})['action']
                        opp_amount=2.0 if response=='Bet' else None
                    game.opponent(response,opp_amount);st.rerun()
                except ValueError as exc: st.error(str(exc))
        st.code('\n'.join(game.history) or 'No actions yet',language=None)
        st.caption('No automatic board runout, rake deduction, multiway opponent logic, or cap-overflow handling is claimed in this foundation.')
elif page=='Cash Game Lessons':
    render_cash_lessons(db)
elif page=='Helena Cash Lab':
    render_helena_cash_lab(db)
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
    render_high_stakes_room(db)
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
elif page=='LeakExploitFinder 1.1':
    render_leak_exploit_finder(db)
else:
    st.header('Study Academy · coming later')
    st.info('The first three guided lessons are available under Cash Game Lessons. Expanded curriculum is future work.')
