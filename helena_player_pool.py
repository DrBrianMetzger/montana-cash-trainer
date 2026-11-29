"""Private, evidence-first Helena opponent notebook. Supabase REST server-side only."""
import json
import uuid
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import streamlit as st

ROSTER = ('Adam','Joanne','Iggy','Steve','Kyle','Russell','Sara','David','Trevor','Diana','Vince','Noa','AlexCummings')
STYLES = ('Unclassified','Tight aggressive (TAG)','Loose aggressive (LAG)','Loose passive','Tight passive','Mixed / changing')
POSITIONS = ('Unknown','UTG','UTG+1','LJ','HJ','CO','BTN','SB','BB')
ACTIONS = ('Limp','Open raise','Call','3-bet','4-bet','Check','Bet','Raise','Check-raise','Fold','Showdown','Other')
ADAM = ('Tight-aggressive; understands tournament play; rarely gets out of line; bluffs less in cash; '
        'may fold against large raises when assigning opponents strong hands. User qualitative observations; not measured frequencies.')


def clean_name(name):
    name = ' '.join(name.strip().split())
    if not 1 <= len(name) <= 60 or any(ord(c) < 32 for c in name):
        raise ValueError('Enter a player alias between 1 and 60 characters.')
    return name


def card_text(value):
    """Keep cards as observed; normalize obvious spacing only."""
    return (value or '').strip()[:60]


class PoolStore:
    def __init__(self, cloud):
        self.cloud = cloud
        self.base = cloud.url.split('/rest/v1/')[0] + '/rest/v1/' if cloud else None
        self.key = cloud.key if cloud else None

    def request(self, table, method='GET', params=None, record=None, prefer='return=representation'):
        if not self.cloud:
            raise RuntimeError('Supabase is not configured. Profile changes cannot be saved persistently.')
        url = self.base + table + ('?' + urlencode(params) if params else '')
        headers = {'apikey':self.key,'Authorization':'Bearer '+self.key,'Content-Type':'application/json',
                   'Accept':'application/json','Prefer':prefer}
        data = json.dumps(record).encode() if record is not None else None
        try:
            with urlopen(Request(url,data=data,headers=headers,method=method),timeout=12) as res:
                body=res.read()
                return json.loads(body) if body else []
        except HTTPError as exc:
            detail=exc.read().decode('utf-8',errors='replace')[:400]
            raise RuntimeError(f'Cloud storage HTTP {exc.code}: {detail}') from exc
        except URLError as exc:
            raise RuntimeError(f'Cloud connection failed: {exc.reason}') from exc

    def profiles(self):
        return self.request('mct_helena_players',params={'select':'*','order':'alias.asc','limit':'1000'})

    def observations(self, player_id):
        return self.request('mct_helena_observations',params={'select':'*','player_id':'eq.'+str(player_id),
                                                             'order':'created_at.desc','limit':'1000'})

    def create(self, alias, style, notes):
        return self.request('mct_helena_players','POST',record={'alias':clean_name(alias),'style':style,'notes':notes})

    def update(self, player_id, style, notes):
        return self.request('mct_helena_players','PATCH',params={'id':'eq.'+str(player_id)},
                            record={'style':style,'notes':notes,'updated_at':datetime.now(timezone.utc).isoformat()})

    def add_observation(self, record):
        return self.request('mct_helena_observations','POST',record=record)


def _profile_label(row):
    return row['alias'] + ' · ' + row.get('style','Unclassified')


def render_player_pool(db):
    st.subheader('Helena Player Pool')
    st.caption('Private opponent notebook · Observations are evidence, not verified population statistics.')
    store=PoolStore(getattr(db,'cloud',None))
    if not store.cloud:
        st.error('Supabase is not configured. Connect SUPABASE_URL and SUPABASE_KEY before adding player records.')
        return
    try:
        players=store.profiles()
    except RuntimeError as exc:
        st.error(str(exc))
        st.info('Run HELENA_PLAYER_POOL_SETUP.sql in the Supabase SQL Editor once, then reload this page.')
        return

    overview,add,record=st.tabs(['Player profiles','Add player','Log hand / observation'])
    with add:
        with st.form('hl_new_player',clear_on_submit=True):
            alias=st.text_input('Player name or alias',placeholder='Tina')
            style=st.selectbox('Initial playing style',STYLES,key='hl_new_style')
            notes=st.text_area('Initial qualitative read (optional)',placeholder='What have you actually observed?')
            if st.form_submit_button('Create player',type='primary'):
                try:
                    if any(p['alias'].casefold()==clean_name(alias).casefold() for p in players):
                        st.warning('That alias already exists. Select it under Player profiles.')
                    else:
                        store.create(alias,style,notes)
                        st.success('Player saved to Supabase.');st.rerun()
                except (ValueError,RuntimeError) as exc:st.error(str(exc))
    with overview:
        st.metric('Players',len(players))
        if not players:
            st.info('No players saved yet. Use Add player to create your first profile.')
        else:
            selected=st.selectbox('Select a player',players,format_func=_profile_label,key='hl_edit_player')
            pid=selected['id']
            with st.form('hl_edit_profile_'+str(pid)):
                style=st.selectbox('Playing style',STYLES,index=STYLES.index(selected['style']) if selected.get('style') in STYLES else 0)
                notes=st.text_area('Current qualitative assessment',value=selected.get('notes') or '',height=130)
                if st.form_submit_button('Save profile changes'):
                    try:store.update(pid,style,notes);st.success('Profile updated in Supabase.');st.rerun()
                    except RuntimeError as exc:st.error(str(exc))
            try:observations=store.observations(pid)
            except RuntimeError as exc:st.error(str(exc));observations=[]
            st.write(f'**Recorded observations: {len(observations)}**')
            if observations:
                for o in observations[:50]:
                    headline=' · '.join(x for x in [o.get('kind'),o.get('position'),o.get('action'),o.get('cards')] if x and x!='Unknown')
                    with st.expander(headline or 'Observation'):
                        st.write(o.get('description') or '')
                        if o.get('board'):st.write('Board:',o['board'])
                        if o.get('bet_size') is not None:st.write('Bet size:',o['bet_size'])
                        st.caption(('Showdown verified' if o.get('showdown_verified') else 'Not showdown verified')+' · '+str(o.get('created_at','')))
            st.caption('A few observations cannot establish reliable VPIP/PFR or bluff frequencies. Missing actions are not inferred.')
    with record:
        if not players:
            st.info('Create a player first.')
        else:
            chosen=st.selectbox('Player',players,format_func=lambda p:p['alias'],key='hl_log_player')
            with st.form('hl_log_hand',clear_on_submit=True):
                kind=st.radio('Record type',['Specific hand','General tendency','Showdown'],horizontal=True)
                a,b,c=st.columns(3)
                pos=a.selectbox('Position',POSITIONS)
                action=b.selectbox('Observed action',ACTIONS)
                cards=c.text_input('Cards, if known',placeholder='98o')
                a,b=st.columns(2)
                board=a.text_input('Board, if relevant',placeholder='Qh 8c 4s')
                bet=b.number_input('Bet / raise amount ($, optional)',min_value=0.0,value=0.0,step=1.0)
                description=st.text_area('What happened?',placeholder='Tina limped with 98o from HJ. Cards confirmed at showdown.',height=100)
                verified=st.checkbox('Hole cards confirmed at showdown or explicitly shown')
                if st.form_submit_button('Save observation',type='primary'):
                    if not description.strip():st.warning('Describe the observation before saving.')
                    else:
                        payload={'player_id':chosen['id'],'kind':kind,'position':pos,'action':action,
                                 'cards':card_text(cards),'board':board.strip()[:120],
                                 'bet_size':bet if bet>0 else None,'description':description.strip(),
                                 'showdown_verified':verified}
                        try:store.add_observation(payload);st.success('Observation saved to Supabase.')
                        except RuntimeError as exc:st.error(str(exc))
            st.caption('For example, 98o means 9-8 offsuit. Only mark cards as confirmed when they were actually revealed. Do not record private personal details.')
