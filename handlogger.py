"""MCT HandLogger 1.0: Streamlit UI, deterministic poker parser, portable storage."""
from __future__ import annotations
import html
import json, os, re, sqlite3, uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import streamlit as st
from handlogger_cards import (
    OBSERVATIONS_KEY, card_label, observation_card, render_hand_cards, validate_hand_cards,
)
from handlogger_engine import (
    ACTION_LABELS, action_choices, append_action, correction_choices, replay_correction, street_status,
)
from mct_staging import database_path
from mct_handlogger_supabase import (
    SyncConflictError, SyncError, SyncedConnection, configured_staging_store,
)
from poker_positions import SIX_MAX_PREFLOP, canonical_position

ROOMS = ["Helena", "Cat's Paw", "Zebra", "High Stakes"]
DB_PATH = Path('data/handlogger.sqlite3')
SEED = [('Trevor',['Helena',"Cat's Paw"]),('Kyle Wilson',[]),('Andrew McDonald',[]),('Brian Metzger',[])]
POSITION_ORDER = {3:['BTN','SB','BB'],4:['CO','BTN','SB','BB'],5:['HJ','CO','BTN','SB','BB'],6:list(SIX_MAX_PREFLOP),7:['UTG','LJ','HJ','CO','BTN','SB','BB'],8:['UTG','UTG1','LJ','HJ','CO','BTN','SB','BB'],9:['UTG','UTG1','UTG2','LJ','HJ','CO','BTN','SB','BB']}
ALIAS = {'UTG+1':'UTG1','UTG+2':'UTG2','BU':'BTN','BUTTON':'BTN','CUT OFF':'CO','CUTOFF':'CO','HIJACK':'HJ','LOJACK':'LJ'}
CARD = r'(?:[2-9TJQKA][cdhsCDHS])'


def connect(path=None):
    path = Path(path if path is not None else database_path("handlogger.sqlite3", DB_PATH)); path.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(str(path)); c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    c.executescript('''CREATE TABLE IF NOT EXISTS players(id TEXT PRIMARY KEY,name TEXT NOT NULL,hero INTEGER NOT NULL DEFAULT 0,created_at TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS player_rooms(player_id TEXT NOT NULL,room TEXT NOT NULL,PRIMARY KEY(player_id,room),FOREIGN KEY(player_id) REFERENCES players(id));
    CREATE TABLE IF NOT EXISTS sessions(id TEXT PRIMARY KEY,room TEXT NOT NULL,created_at TEXT NOT NULL,closed_at TEXT);
    CREATE TABLE IF NOT EXISTS seats(session_id TEXT NOT NULL,seat INTEGER NOT NULL,player_id TEXT,active INTEGER NOT NULL DEFAULT 1,PRIMARY KEY(session_id,seat),FOREIGN KEY(session_id) REFERENCES sessions(id));
    CREATE TABLE IF NOT EXISTS hands(id TEXT PRIMARY KEY,session_id TEXT NOT NULL,raw_text TEXT NOT NULL,parsed_json TEXT NOT NULL,created_at TEXT NOT NULL,source TEXT NOT NULL,reviewed INTEGER NOT NULL DEFAULT 0,FOREIGN KEY(session_id) REFERENCES sessions(id));''')
    if not c.execute('SELECT 1 FROM players LIMIT 1').fetchone():
        for name,rooms in SEED:
            pid=uuid.uuid4().hex
            c.execute('INSERT INTO players VALUES (?,?,?,?)',(pid,name,int(name=='Brian Metzger'),utc()))
            for room in rooms:c.execute('INSERT OR IGNORE INTO player_rooms VALUES (?,?)',(pid,room))
    c.commit(); return c

def utc():return datetime.now(timezone.utc).isoformat()

def players(c):return [dict(x) for x in c.execute('SELECT * FROM players ORDER BY name COLLATE NOCASE')]

def new_player(c,name,room,hero=False):
    name=name.strip()
    if not name:raise ValueError('Enter a player name')
    if len(name)>100:raise ValueError('Name too long')
    exact=c.execute('SELECT id FROM players WHERE lower(name)=lower(?)',(name,)).fetchall()
    if exact:raise ValueError('Name already exists. Select the existing player or give this person a distinct alias.')
    pid=uuid.uuid4().hex;c.execute('INSERT INTO players VALUES (?,?,?,?)',(pid,name,int(hero),utc()))
    c.execute('INSERT INTO player_rooms VALUES (?,?)',(pid,room));c.commit();return pid

def add_room(c,pid,room):
    c.execute('INSERT OR IGNORE INTO player_rooms VALUES (?,?)',(pid,room));c.commit()

def start_session(c,room):
    sid=uuid.uuid4().hex;c.execute('INSERT INTO sessions(id,room,created_at,closed_at) VALUES (?,?,?,NULL)',(sid,room,utc()))
    c.executemany('INSERT INTO seats(session_id,seat,player_id,active) VALUES (?,?,NULL,1)',[(sid,i) for i in range(1,10)])
    c.commit();return sid

def current_session(c,room):
    r=c.execute('SELECT id FROM sessions WHERE room=? AND closed_at IS NULL ORDER BY created_at DESC LIMIT 1',(room,)).fetchone()
    return r['id'] if r else start_session(c,room)

def lineup(c,sid):return {r['seat']:r['player_id'] for r in c.execute('SELECT seat,player_id FROM seats WHERE session_id=?',(sid,))}

def assign(c,sid,seat,pid):
    if seat not in range(1,10):raise ValueError('Seat must be 1-9')
    if pid and not c.execute('SELECT 1 FROM players WHERE id=?',(pid,)).fetchone():raise ValueError('Unknown player')
    if pid:c.execute('UPDATE seats SET player_id=NULL WHERE session_id=? AND player_id=?',(sid,pid))
    c.execute('UPDATE seats SET player_id=? WHERE session_id=? AND seat=?',(pid,sid,seat));c.commit()

def positions(lineup,button_seat):
    occupied=sorted(s for s,p in lineup.items() if p)
    n=len(occupied)
    if n<2 or button_seat not in occupied:return {},'Choose an occupied dealer-button seat.'
    if n==2:
        other=next(s for s in occupied if s!=button_seat)
        return {lineup[button_seat]:'BTN/SB',lineup[other]:'BB'},None
    # Button, SB, BB, UTG... rotate clockwise through occupied physical seats.
    idx=occupied.index(button_seat); cycle=occupied[idx+1:]+occupied[:idx+1]
    labels=POSITION_ORDER[n]
    # labels ordered UTG through BB, while cycle starts SB; rotate accordingly.
    clockwise=['SB','BB']+labels[:-2]
    return {lineup[s]:clockwise[i] for i,s in enumerate(cycle)},None

def parse(text,known_names,position_by_id=None):
    """Conservative regex parser: no invented actions, ambiguous cases flagged."""
    position_by_id=position_by_id or {}
    names=sorted([(p['name'],p['id']) for p in known_names],key=lambda x:-len(x[0]))
    found=[]; warnings=[]; text=text.strip()
    # Street/board recognized in the order mentioned.
    street_re=re.compile(r'\b(flop|turn|river)\s*[:\-]?\s*('+CARD+r'(?:\s*'+CARD+r'){0,2})',re.I)
    street_events=[]
    for m in street_re.finditer(text):
        cards=re.findall(CARD,m.group(2),re.I)
        expected={'flop':3,'turn':1,'river':1}[m.group(1).lower()]
        if len(cards)!=expected:warnings.append(f'{m.group(1)} needs {expected} card(s).')
        street_events.append({'offset':m.start(),'type':'board','street':m.group(1).lower(),'cards':[x.upper()[0]+x[1].lower() for x in cards]})
    # Action phrases. Explicit name is required for bet/raise/call/fold; 'check' may be inferred only if unambiguous.
    acts=re.compile(r'\b(open(?:ed|s)?(?:\s+to)?|raise(?:d|s)?(?:\s+to)?|(?:3|three)[- ]?bet(?:s|\s+to)?|(?:4|four)[- ]?bet(?:s|\s+to)?|bet(?:s)?|call(?:ed|s)?|flat(?:s|ted)?|fold(?:ed|s)?|check(?:ed|s)?|jam(?:s|med)?|shove(?:s|d)?)\b(?:\s+(?:to|for))?\s*\$?([\d,]+(?:\.\d+)?)?',re.I)
    spans=[]
    for name,pid in names:
        for m in re.finditer(r'(?<!\w)'+re.escape(name)+r'(?!\w)',text,re.I):spans.append((m.start(),m.end(),name,pid))
    spans.sort()
    for idx,(start,end,name,pid) in enumerate(spans):
        next_start=spans[idx+1][0] if idx+1<len(spans) else len(text)
        chunk=text[end:next_start]
        # A position may be immediately before the verb or after the verb.
        pos=re.search(r'\b(UTG\+?[12]?|LJ|HJ|CO|BTN|BUTTON|BU|SB|BB)\b',chunk,re.I)
        position=ALIAS.get(pos.group(1).upper(),pos.group(1).upper()) if pos else position_by_id.get(pid)
        if pos and position_by_id.get(pid) and position!=position_by_id[pid]:
            warnings.append(f'{name}: stated {position} conflicts with saved table position {position_by_id[pid]}.')
        # Stop at a new street or a new sentence if that sentence begins with a different subject.
        matches=list(acts.finditer(chunk))
        for a in matches:
            verb=a.group(1).lower(); amount=a.group(2)
            action=('open' if verb.startswith('open') else 'three_bet' if '3' in verb or 'three' in verb else 'four_bet' if '4' in verb or 'four' in verb else 'raise' if verb.startswith('rais') else 'bet' if verb.startswith('bet') else 'call' if verb.startswith(('call','flat')) else 'fold' if verb.startswith('fold') else 'check' if verb.startswith('check') else 'all_in')
            # Never treat board words as action; no guessing omitted amount.
            offset=end+a.start()
            found.append({'offset':offset,'type':'action','player_id':pid,'player':name,'position':position,'action':action,'amount':float(amount.replace(',','')) if amount else None})
    # Standalone 'check' before a named action: preserve as unknown actor, not a made-up check.
    for m in re.finditer(r'(?<!\w)check(?:ed)?(?!\w)',text,re.I):
        if not any(e['type']=='action' and e['action']=='check' and abs(e['offset']-m.start())<20 for e in found):
            found.append({'offset':m.start(),'type':'action','player_id':None,'player':'Unknown','position':None,'action':'check','amount':None})
            warnings.append('Unattributed check: select the player before using this action in statistics.')
    events=sorted(found+street_events,key=lambda x:x['offset'])
    if not events:warnings.append('No supported actions or board cards recognized; raw text is still saved.')
    # Remove internal text offsets from exported records.
    for e in events:e.pop('offset',None)
    return {'events':events,'warnings':list(dict.fromkeys(warnings)),'parser_version':'1.0-conservative','complete':False}

def save_hand(c,sid,text,parsed,source,reviewed=False):
    hid=uuid.uuid4().hex
    c.execute('INSERT INTO hands(id,session_id,raw_text,parsed_json,created_at,source,reviewed) VALUES (?,?,?,?,?,?,?)',(hid,sid,text,json.dumps(parsed),utc(),source,int(reviewed)))
    c.commit();return hid

def export_data(c):
    tables=['players','player_rooms','sessions','seats','hands']
    return json.dumps({'schema':'mct-handlogger-v1','tables':{t:[dict(x) for x in c.execute('SELECT * FROM '+t)] for t in tables}},indent=2)

def render_handlogger():
    st.header('📝 HandLogger · Rev 1.0')
    st.caption('Nine-seat live table · player registry · shorthand hand capture · structured export')
    c=connect()
    room=st.selectbox('Poker room / source',ROOMS,key='hl_room')
    sid=current_session(c,room)
    allplayers=players(c); byid={p['id']:p for p in allplayers}
    st.subheader('1 · Build your table')
    seats=lineup(c,sid)
    count=sum(bool(p) for p in seats.values())
    st.caption(f'{room} · {count} seated / 9 available')
    cols=st.columns(3)
    for s in range(1,10):
        with cols[(s-1)%3]:
            pid=seats[s]
            st.markdown(f'**Seat {s}** · {byid[pid]["name"] if pid else "Empty"}')
    roomids={r['player_id'] for r in c.execute('SELECT player_id FROM player_rooms WHERE room=?',(room,))}
    ordered=sorted(allplayers,key=lambda p:(p['id'] not in roomids,p['name'].lower()))
    label={p['id']:p['name']+(' · other room' if p['id'] not in roomids else '') for p in ordered}
    with st.form('hl_assign'):
        seat=st.selectbox('Seat number',range(1,10))
        choice=st.selectbox('Player', ['(Empty seat)']+[p['id'] for p in ordered],format_func=lambda x:'(Empty seat)' if x=='(Empty seat)' else label[x])
        if st.form_submit_button('Assign player to seat',use_container_width=True):
            assign(c,sid,seat,None if choice=='(Empty seat)' else choice)
            if choice!='(Empty seat)':add_room(c,choice,room)
            st.rerun()
    with st.expander('➕ Add a new player',expanded=False):
        with st.form('hl_new_player'):
            name=st.text_input('Player name or temporary nickname')
            hero=st.checkbox('This is Hero / app owner',value=False)
            if st.form_submit_button('Create player'):
                try:
                    new_player(c,name,room,hero);st.success('Player created. Assign their seat above.');st.rerun()
                except ValueError as exc:st.error(str(exc))
    with st.expander('Session controls'):
        if st.button('End session and clear table'):
            c.execute('UPDATE sessions SET closed_at=? WHERE id=?',(utc(),sid));c.commit();st.rerun()
    st.subheader('2 · Enter a hand')
    occupied=[s for s,p in seats.items() if p]
    button=st.selectbox('Dealer button (optional for position inference)',[None]+occupied,format_func=lambda s:'Unknown' if s is None else f'Seat {s}: {byid[seats[s]]["name"]}')
    position_by_id={};pos_warning=None
    if button:position_by_id,pos_warning=positions(seats,button)
    if pos_warning:st.info(pos_warning)
    st.caption('Example: Trevor opened to 12 in LJ. Iggy raised to 35. Diana called. Flop Js 8h 2c.')
    raw=st.text_area('Type or dictate poker shorthand',height=120,key='hl_raw')
    source=st.selectbox('Observation source',['Live observation','Historical recollection','Livestream/video','Imported text'])
    if room=='High Stakes':
        video=st.text_input('Video URL / timestamp (optional)')
    else:video=''
    if st.button('Parse hand',type='primary',disabled=not raw.strip()):
        parsed=parse(raw,allplayers,position_by_id)
        if video:parsed['video_reference']=video
        parsed['table_snapshot']={str(s):{'player_id':pid,'name':byid[pid]['name']} for s,pid in seats.items() if pid}
        parsed['button_seat']=button;parsed['room']=room
        st.session_state.hl_preview={'text':raw,'parsed':parsed,'sid':sid,'source':source}
    preview=st.session_state.get('hl_preview')
    if preview and preview['sid']==sid:
        st.subheader('3 · Review and save')
        if preview['text']!=raw:st.warning('The text has changed since parsing. Click Parse hand again before saving.')
        else:
            st.dataframe(preview['parsed']['events'],use_container_width=True)
            for w in preview['parsed']['warnings']:st.warning(w)
            st.caption('Incomplete or unobserved actions are never counted as folds. This version does not calculate reliable VPIP/PFR denominators.')
            reviewed=st.checkbox('I reviewed the parsed actions',key='hl_reviewed')
            if st.button('Save hand',type='primary'):
                hid=save_hand(c,sid,raw,preview['parsed'],source,reviewed)
                st.session_state.pop('hl_preview',None);st.session_state.hl_raw='';st.success(f'Hand saved: {hid[:8]}');st.rerun()
    st.subheader('Saved hands')
    saved=[dict(x) for x in c.execute('SELECT h.id,h.created_at,h.raw_text,h.parsed_json,h.reviewed,s.room FROM hands h JOIN sessions s ON s.id=h.session_id ORDER BY h.created_at DESC LIMIT 30')]
    for hand in saved[:10]:
        with st.expander(f'{hand["room"]} · {hand["created_at"][:16]} · {hand["raw_text"][:65]}'):
            st.write(hand['raw_text']);st.json(json.loads(hand['parsed_json']))
    st.download_button('Download all HandLogger data (JSON)',export_data(c),file_name='mct_handlogger_export.json',mime='application/json')
    st.warning('Persistence: Rev 1.0 uses local SQLite. Streamlit Community Cloud may reset local files on restart. Download backups regularly; configure durable cloud storage before relying on it for live-session history.')
    c.close()

# Rev 2.0 enhancements are defined below; the public render function is intentionally
# replaced without changing the import used by the existing MCT app.py.

HIGH_STAKES_SEED = [
    'Garrett Adelstein', 'Andrew Robl', 'Linus Loeliger', 'PrOdigy',
    'Matt Berkey', 'DavyJones', 'NikAirBall', 'Bill Klein', 'AndyStacks',
    'TaxHere', 'Biluzin', 'Mariano', 'Wesley', 'Vertucci', 'EWass',
    'JRB', 'Patrick Antonius', 'Limitless', 'Berri Sweet',
    'Daniel Cates', 'Tom Dwan',
]
CATSPAW_SEED = [
    'Lisa Bolles', 'Vincent Nguyen', 'Santi Poggi', 'Alex Armstrong',
    'Henry', 'Evan', 'Alan', 'GregWeber', 'Nobu', 'MoleculeMike',
    'SidtheKid', 'MildBill', 'Andy', 'PhilCox', 'KevinC',
    'Gru', 'Fru', 'Justin', 'Magic', 'Dallin', 'CodyTyler',
    'WyattD', 'JoeHockey', 'Toddfather', 'Mulligan', 'Ildar',
    'Logan','Ty','Jason','Rod','Dar','Peter','Penn',
]
# Aliases resolve to the same canonical player ID; they are never new players.
PLAYER_ALIASES = {
    'Andrew Robl': ['Robl'],
    'Linus Loeliger': ['Linus', 'LinusLlove', 'LLinusLLove'],
    'PrOdigy': ['Prodigy'],
    'Matt Berkey': ['MattBerkey', 'Berkey'],
    'Patrick Antonius': ['PatrickAntonius', 'Patrik Antonius'],
    'Garrett Adelstein': ['Garrett', 'Garrett A'],
    'Stanley Tang': ['StanleyTang', 'Stanley'],
}

LIVE_HIGH_STAKES = [
    'Garrett Adelstein','Andrew Robl','Mariano','Wesley','Matt Berkey',
    'EWass','Bill Klein','JRB','Vertucci','NikAirBall','PeterWang',
    'AndyStacks','Rampage','TexasMike','Stanley Tang','Patrick Antonius','Tom Dwan',
    'Daniel Cates',
]
ONLINE_HIGH_STAKES = ['PrOdigy','Linus Loeliger','DavyJones','Biluzin',
    'Limitless','TaxHere','Berri Sweet']
ZEBRA_SEED = ['Rio','TyRoderick']
ROOMS_V3 = ['Helena', "Cat's Paw", 'Zebra', 'LiveHighStakes', 'OnlineHighStakes']
HIGH_STAKES_ROOMS = ('High Stakes','LiveHighStakes','OnlineHighStakes')

def canonical_player_name(name):
    name = name.strip()
    for canonical, aliases in PLAYER_ALIASES.items():
        if name.casefold() in {canonical.casefold(), *(a.casefold() for a in aliases)}:
            return canonical
    return name

def seed_player(c, name, room):
    canonical = canonical_player_name(name)
    row = c.execute('SELECT id FROM players WHERE lower(name)=lower(?)', (canonical,)).fetchone()
    if row:
        pid = row['id']
    else:
        # Reuse pre-existing old canonical names, so upgrading doesn't split stats.
        candidates = [canonical] + PLAYER_ALIASES.get(canonical, [])
        row = next((r for candidate in candidates
                    if (r := c.execute('SELECT id FROM players WHERE lower(name)=lower(?)', (candidate,)).fetchone())), None)
        if row:
            pid = row['id']
            c.execute('UPDATE players SET name=? WHERE id=?', (canonical, pid))
        else:
            pid = uuid.uuid4().hex
            c.execute('INSERT INTO players VALUES (?,?,0,?)', (pid, canonical, utc()))
    c.execute('INSERT OR IGNORE INTO player_rooms VALUES (?,?)', (pid, room))
    return pid


def upgrade(c):
    """Additive migrations only. Never delete prior hand or player records."""
    cols = {r['name'] for r in c.execute('PRAGMA table_info(sessions)')}
    if 'label' not in cols:
        c.execute('ALTER TABLE sessions ADD COLUMN label TEXT')
    if 'video_url' not in cols:
        c.execute('ALTER TABLE sessions ADD COLUMN video_url TEXT')
    if 'button_seat' not in cols:
        c.execute('ALTER TABLE sessions ADD COLUMN button_seat INTEGER')
    if 'mode' not in cols:
        c.execute('ALTER TABLE sessions ADD COLUMN mode TEXT')
    cols = {r['name'] for r in c.execute('PRAGMA table_info(hands)')}
    if 'video_timestamp' not in cols:
        c.execute('ALTER TABLE hands ADD COLUMN video_timestamp TEXT')
    if 'study_ready' not in cols:
        c.execute('ALTER TABLE hands ADD COLUMN study_ready INTEGER NOT NULL DEFAULT 1')
    c.execute('''CREATE TABLE IF NOT EXISTS hand_decisions (
        id TEXT PRIMARY KEY, hand_id TEXT NOT NULL, ordinal INTEGER NOT NULL,
        player_id TEXT, street TEXT, action TEXT NOT NULL,
        decision_json TEXT NOT NULL, created_at TEXT NOT NULL,
        UNIQUE(hand_id, ordinal), FOREIGN KEY(hand_id) REFERENCES hands(id))''')
    for name in HIGH_STAKES_SEED:
        seed_player(c, name, 'High Stakes')
    for name in CATSPAW_SEED:
        seed_player(c, name, "Cat's Paw")
    for name in ZEBRA_SEED:
        seed_player(c,name,'Zebra')
    for name in LIVE_HIGH_STAKES:
        seed_player(c,name,'LiveHighStakes')
    for name in ONLINE_HIGH_STAKES:
        seed_player(c,name,'OnlineHighStakes')
    # Existing legacy high-stakes hands and player records are retained.

    # Existing original seed players have explicit Montana identities, not high-stakes.
    for name in ('Kyle Wilson', 'Andrew McDonald', 'Brian Metzger'):
        row=c.execute('SELECT id FROM players WHERE lower(name)=lower(?)',(name,)).fetchone()
        if row:
            c.execute('INSERT OR IGNORE INTO player_rooms VALUES (?,?)',(row['id'],'Helena'))
    c.commit()


def room_roster(c,room,query=''):
    if room in ('LiveHighStakes','OnlineHighStakes'):
        sql = """SELECT p.*,1 AS home FROM players p JOIN player_rooms pr
                 ON pr.player_id=p.id WHERE pr.room=? AND lower(p.name) LIKE ?
                 ORDER BY p.name COLLATE NOCASE"""
        args=(room,'%'+query.lower()+'%')
    elif room=='High Stakes':
        sql = """SELECT DISTINCT p.*,1 AS home FROM players p JOIN player_rooms pr
                 ON pr.player_id=p.id WHERE pr.room IN ('High Stakes','LiveHighStakes','OnlineHighStakes')
                 AND lower(p.name) LIKE ? ORDER BY p.name COLLATE NOCASE"""
        args=('%'+query.lower()+'%',)
    else:
        sql = """SELECT p.*,1 AS home FROM players p JOIN player_rooms pr
                 ON pr.player_id=p.id WHERE pr.room=? AND lower(p.name) LIKE ?
                 AND NOT EXISTS(SELECT 1 FROM player_rooms hs WHERE hs.player_id=p.id
                     AND hs.room IN ('High Stakes','LiveHighStakes','OnlineHighStakes'))
                 ORDER BY p.name COLLATE NOCASE"""
        args=(room,'%'+query.lower()+'%')
    return [dict(r) for r in c.execute(sql,args)]


def seat_status(c,sid):
    return {r['seat']:dict(r) for r in c.execute('SELECT * FROM seats WHERE session_id=?',(sid,))}


def toggle_dealt(c,sid,seat):
    c.execute('UPDATE seats SET active=1-active WHERE session_id=? AND seat=?',(sid,seat));c.commit()


def position_map_for_anchor(seated,anchor_pid,anchor_pos):
    """Infer button from one named position, if there is a unique matching button.
    Does not assume any action from players whose actions were not observed.
    """
    matches=[]
    occupied = [seat for seat, player in seated.items() if player]
    anchor_pos = canonical_position(anchor_pos, len(occupied))
    for button in occupied:
        pos,error=positions(seated,button)
        if not error and pos.get(anchor_pid)==anchor_pos:matches.append((button,pos))
    if len(matches)==1:return matches[0][0],matches[0][1],None
    if not matches:return None,{},'Stated position is inconsistent with the current dealt-in lineup.'
    return None,{},'More than one button position fits this anchor; choose the button.'


def parse_v2(raw,known,seat_map,button=None):
    """Order-preserving, conservative parser for named actions and street cards.
    Unnamed checks and unknown prior actions are retained as uncertainty.
    """
    name_matches=[]
    # Recognize unique first names and surnames as video commentary aliases.
    # Never resolve an ambiguous alias silently.
    alias_owners={}
    for p in known:
        variants={p['name'], *PLAYER_ALIASES.get(p['name'], [])}
        parts=p['name'].split()
        if len(parts)>1:variants.update((parts[0],parts[-1]))
        for alias in variants:alias_owners.setdefault(alias.casefold(),set()).add(p['id'])
    for p in known:
        parts=p['name'].split()
        variants={p['name'], *PLAYER_ALIASES.get(p['name'], [])}
        if len(parts)>1:variants.update((parts[0],parts[-1]))
        for alias in variants:
            if len(alias_owners[alias.casefold()])!=1:continue
            for m in re.finditer(r'(?<![\w])'+re.escape(alias)+r'(?![\w])',raw,re.I):
                name_matches.append((m.start(),m.end(),p))
    name_matches.sort(key=lambda x:(x[0],-(x[1]-x[0])))
    filtered=[];last_end=-1
    for item in name_matches:
        if item[0]>=last_end:filtered.append(item);last_end=item[1]
    name_matches=filtered
    explicit={};warnings=[]
    pos_pat=re.compile(r'\b(UTG\+?[12]?|UTG1|UTG2|LJ|HJ|CO|BTN|BUTTON|BU|SB|BB)\b',re.I)
    action_pat=re.compile(r'\b(open(?:ed|s)?|rais(?:e|ed|es)|(?:3|three)[- ]?bet(?:s)?|(?:4|four)[- ]?bet(?:s)?|bets?|calls?|called|flats?|folds?|folded|checks?|checked|jams?|shoves?)\b(?:\s+(?:to|for))?\s*\$?([\d,]+(?:\.\d+)?)?',re.I)
    boards=[]
    board_pat=re.compile(r'\b(flop|turn|river)\s*[:\-]?\s*('+CARD+r'(?:[\s,/-]*'+CARD+r'){0,2})',re.I)
    for m in board_pat.finditer(raw):
        cards=re.findall(CARD,m.group(2),re.I)
        required={'flop':3,'turn':1,'river':1}[m.group(1).lower()]
        if len(cards)!=required:warnings.append(f'{m.group(1)} needs {required} cards.')
        boards.append({'offset':m.start(),'type':'board','street':m.group(1).lower(), 'cards':[v[0].upper()+v[1].lower() for v in cards]})
    for i,(start,end,p) in enumerate(name_matches):
        limit=name_matches[i+1][0] if i+1<len(name_matches) else len(raw)
        chunk=raw[end:limit]
        # A new street marker ends attribution to the previous named player.
        street_boundary=re.search(r'\b(?:flop|turn|river)\b',chunk,re.I)
        if street_boundary:chunk=chunk[:street_boundary.start()]
        pos=pos_pat.search(chunk)
        if pos:explicit[p['id']]=ALIAS.get(pos.group().upper(),pos.group().upper())
    live_map={s:pid for s,pid in seat_map.items() if pid}
    if button is not None:
        inferred,err=positions(live_map,button)
        if err:warnings.append(err)
    else:
        inferred={}
        for pid,pos in explicit.items():
            inferred_button,inferred_pos,err=position_map_for_anchor(live_map,pid,pos)
            if inferred_pos:
                button=inferred_button;inferred=inferred_pos;break
        if explicit and not inferred:warnings.append('Cannot infer dealer button from the stated position and lineup.')
    for pid,pos in explicit.items():
        if inferred.get(pid) and inferred[pid] != canonical_position(pos, len(live_map)):
            warnings.append('Position conflict for '+next((p['name'] for p in known if p['id']==pid),pid)+f': said {pos}, table says {inferred[pid]}.')
    actions=[]
    for i,(start,end,p) in enumerate(name_matches):
        limit=name_matches[i+1][0] if i+1<len(name_matches) else len(raw)
        chunk=raw[end:limit]
        boundary=re.search(r'\b(?:flop|turn|river)\b',chunk,re.I)
        if boundary:chunk=chunk[:boundary.start()]
        for m in action_pat.finditer(chunk):
            verb=m.group(1).lower();amt=m.group(2)
            action=('open' if verb.startswith('open') else 'three_bet' if verb.startswith(('3','three')) else 'four_bet' if verb.startswith(('4','four')) else 'raise' if verb.startswith('rais') else 'bet' if verb.startswith('bet') else 'call' if verb.startswith(('call','flat')) else 'fold' if verb.startswith('fold') else 'check' if verb.startswith('check') else 'all_in')
            actions.append({'offset':end+m.start(),'type':'action','player_id':p['id'],'player':p['name'],'position':explicit.get(p['id'],inferred.get(p['id'])),'action':action,'amount':float(amt.replace(',','')) if amt else None})
    # Preserve unattributed checks, e.g. "Flop Js 8h 2c. Check Trevor bet 10".
    for m in re.finditer(r'\bchecks?\b',raw,re.I):
        if not any(a['action']=='check' and abs(a['offset']-m.start())<=12 for a in actions):
            actions.append({'offset':m.start(),'type':'action','player_id':None,'player':'Unknown','position':None,'action':'check','amount':None})
            warnings.append('A check has no identified player; it will not count toward player statistics.')
    events=sorted(boards+actions,key=lambda e:e['offset'])
    street='preflop';last_raise=None;raised_count=0
    for e in events:
        if e['type']=='board':
            street=e['street'];last_raise=None;raised_count=0
        else:
            e['street']=street
            if street=='preflop':
                if e['action'] in ('open','raise','three_bet','four_bet'):
                    raised_count+=1
                    if e['action']=='raise':e['action']='open' if raised_count==1 else 'three_bet' if raised_count==2 else 'four_bet' if raised_count==3 else 'raise'
                    if e['action']=='open' and raised_count>1:warnings.append('An open is described after another preflop raise; verify action order.')
                if e['action']=='call' and raised_count>=2:e['action']='cold_call_or_call_3bet'
            elif e['action']=='raise' and last_raise=='check':
                # Check-raise requires the same actor to check earlier this street.
                pass
            if e['action'] in ('open','raise','three_bet','four_bet','bet'):last_raise=e['action']
        e.pop('offset',None)
    if not events:warnings.append('No supported actions or board cards recognized. Original text can still be saved.')
    if not name_matches:warnings.append('No player names recognized from the current registry.')
    if not boards:warnings.append('No board cards entered; preflop-only or partial hand is fine.')
    return {'events':events,'warnings':list(dict.fromkeys(warnings)),'parser_version':'2.0-beta','complete':False,'inferred_button':button,'positions':inferred}


def make_decisions(c,hid,parsed,*,commit=True):
    """Every observed player action is indexed for future lab replay; not a solver verdict."""
    street='preflop';n=0;board=[]
    for event in parsed['events']:
        if event['type']=='board':
            street=event['street'];board.extend(event['cards']);continue
        if not event.get('player_id') or re.fullmatch(r'NPC\d+',str(event.get('player',''))):continue
        n+=1
        item={'hand_id':hid,'ordinal':n,'player_id':event['player_id'],
              'player':event['player'],'street':street,'action':event['action'],
              'amount':event.get('amount'),'board':list(board),'ready_for_replay':False,
              'reason':'Stack sizes, pot, hole cards and prior action may be incomplete'}
        c.execute('''INSERT OR IGNORE INTO hand_decisions
            (id,hand_id,ordinal,player_id,street,action,decision_json,created_at)
            VALUES (?,?,?,?,?,?,?,?)''',(uuid.uuid4().hex,hid,n,event['player_id'],street,event['action'],json.dumps(item),utc()))
    if commit:
        c.commit()
    return n


def export_v2(c):
    tables=['players','player_rooms','sessions','seats','hands','hand_decisions']
    return json.dumps({'schema':'mct-handlogger-v2','tables':{t:[dict(x) for x in c.execute('SELECT * FROM '+t)] for t in tables}},indent=2)


def ensure_npcs(c,room,count=9):
    """NPCs are per-room seating placeholders, not population-stat identities."""
    for i in range(1,count+1):
        seed_player(c,f'NPC{i}',room)
    c.commit()


# Rev 3.1: mobile-first persistent table and optional Montana stack snapshots.
def upgrade_31(c):
    upgrade(c)
    cols={r['name'] for r in c.execute('PRAGMA table_info(seats)')}
    if 'stack_estimate' not in cols:
        c.execute('ALTER TABLE seats ADD COLUMN stack_estimate REAL')
    c.execute("""CREATE TABLE IF NOT EXISTS seat_changes (
        id TEXT PRIMARY KEY, session_id TEXT NOT NULL, seat INTEGER NOT NULL,
        player_id TEXT, event TEXT NOT NULL, old_stack REAL, new_stack REAL,
        created_at TEXT NOT NULL)""")
    c.commit()


def record_seat_change(c,sid,seat,event,new_player=None,new_stack=None,*,reject_duplicate=False):
    try:
        if reject_duplicate and not c.in_transaction:
            c.execute('BEGIN IMMEDIATE')
        _record_seat_change(c,sid,seat,event,new_player,new_stack,reject_duplicate=reject_duplicate)
        c.commit()
    except Exception:
        c.rollback()
        raise


def _record_seat_change(c,sid,seat,event,new_player=None,new_stack=None,*,reject_duplicate=False):
    old=c.execute('SELECT player_id,stack_estimate FROM seats WHERE session_id=? AND seat=?',(sid,seat)).fetchone()
    if old is None:raise ValueError('Seat does not exist')
    if new_stack is not None and (not 0 <= float(new_stack) <= 100000000):
        raise ValueError('Stack must be between 0 and 100,000,000')
    if event=='stack':
        c.execute('UPDATE seats SET stack_estimate=? WHERE session_id=? AND seat=?',(new_stack,sid,seat))
    elif event in ('assign','replace','empty'):
        pid=None if event=='empty' else new_player
        if pid and not c.execute('SELECT 1 FROM players WHERE id=?',(pid,)).fetchone():raise ValueError('Unknown player')
        if pid:
            prior=c.execute('SELECT seat FROM seats WHERE session_id=? AND player_id=?',(sid,pid)).fetchone()
            if prior and reject_duplicate and prior['seat']==seat:
                return
            if prior and prior['seat']!=seat:
                if reject_duplicate:
                    raise ValueError(f'This player already occupies S{prior["seat"]}. Empty that seat before reassigning.')
                # Legacy callers explicitly support moving an assigned player.
                _record_seat_change(c,sid,prior['seat'],'empty')
        c.execute('UPDATE seats SET player_id=?,stack_estimate=?,active=1 WHERE session_id=? AND seat=?',
                  (pid,new_stack,sid,seat))
    else:raise ValueError('Unknown seat event')
    c.execute('INSERT INTO seat_changes VALUES (?,?,?,?,?,?,?,?)',
              (uuid.uuid4().hex,sid,seat,old['player_id'],event,old['stack_estimate'],new_stack,utc()))


def fill_empty_npcs(c, sid, enabled_seats):
    """Fill enabled vacancies from the room roster in one transaction."""
    try:
        if not c.in_transaction:
            c.execute('BEGIN IMMEDIATE')
        session = c.execute('SELECT room FROM sessions WHERE id=?', (sid,)).fetchone()
        if session is None:
            raise ValueError('Table session does not exist')
        seats = seat_status(c, sid)
        used = {record['player_id'] for record in seats.values()}
        vacancies = (seat for seat in sorted(set(enabled_seats))
                     if seat in seats and seats[seat]['active'] and not seats[seat]['player_id'])
        npcs = (player['id'] for player in room_roster(c, session['room'])
                if player['id'] not in used and re.fullmatch(r'NPC\d+', player['name']))
        for seat, player_id in zip(vacancies, npcs):
            _record_seat_change(c, sid, seat, 'assign', player_id, reject_duplicate=True)
        c.commit()
    except Exception:
        c.rollback()
        raise


def export_31(c):
    obj=json.loads(export_v2(c))
    obj['schema']='mct-handlogger-v3.1'
    obj['tables']['seat_changes']=[dict(x) for x in c.execute('SELECT * FROM seat_changes')]
    return json.dumps(obj,indent=2)


def save_logged_hand(c, hand_id, sid, text, parsed, source):
    """Commit a reviewed hand and its decision rows as one idempotent operation."""
    try:
        validate_hand_cards(parsed)
        result = c.execute(
            'INSERT INTO hands(id,session_id,raw_text,parsed_json,created_at,source,reviewed) '
            'VALUES (?,?,?,?,?,?,1) ON CONFLICT(id) DO NOTHING',
            (hand_id, sid, text, json.dumps(parsed), utc(), source),
        )
        if result.rowcount:
            count = 0 if parsed.get('unverified') else make_decisions(c, hand_id, parsed, commit=False)
        else:
            saved = c.execute(
                'SELECT session_id,raw_text,parsed_json,source,reviewed FROM hands WHERE id=?',
                (hand_id,),
            ).fetchone()
            if (saved['session_id'], saved['raw_text'], json.loads(saved['parsed_json']),
                    saved['source'], saved['reviewed']) != (sid, text, parsed, source, 1):
                raise ValueError('This draft ID already belongs to a different saved hand.')
            count = c.execute(
                'SELECT COUNT(*) FROM hand_decisions WHERE hand_id=?', (hand_id,)
            ).fetchone()[0]
        c.commit()
    except Exception:
        c.rollback()
        raise
    return count


def open_handlogger(store=None):
    """Prepare the local database, or hydrate a fresh remote-only working copy."""
    connection = connect() if store is None else connect(':memory:')
    try:
        upgrade_31(connection)
        return connection if store is None else SyncedConnection(connection, store)
    except Exception:
        connection.close()
        raise


def compact_position_reference(n):
    """Floptimal-style preflop action order, for reference only."""
    return POSITION_ORDER.get(n, [])


def seat_cycle_for_room(c, sid, include_ninth):
    """Physical seats, clockwise from bottom-left, skipping unoccupied seats."""
    return {n:r['player_id'] for n,r in seat_status(c,sid).items()
            if (include_ninth or n!=9) and r['player_id'] and r['active']}


def parse_with_seat_anchor(raw, known, seat_map):
    """Infer positions afresh per hand; no moving-button session state."""
    return parse_v2(raw, known, seat_map, button=None)


def render_handlogger(store=None):
    st.markdown('**♠ HandLogger · 4.2**')
    try:
        if store is None:
            store = configured_staging_store(
                os.environ, lambda: st.secrets.get('MCT_HANDLOGGER_STAGING_KEY')
            )
        mode = 'local SQLite' if store is None else 'staging snapshot'
        if store is None:
            st.info('HandLogger storage is local SQLite. Save a JSON backup before changing hosts or deployments.')
        else:
            st.info('HandLogger storage uses the isolated staging snapshot.')
        with closing(open_handlogger(store)) as connection:
            _render_handlogger(connection, mode)
    except SyncConflictError:
        st.warning('HandLogger changed in another session. Refresh to review current data before retrying.')
    except SyncError as exc:
        st.error(f'HandLogger staging storage could not be confirmed. {exc}')
    except sqlite3.Error:
        st.error('HandLogger storage operation failed. Verify storage is available before retrying.')


def _render_handlogger(c, mode):
    st.markdown("""<style>
    /* HandLogger 4.1 mobile density: Streamlit native controls remain functional. */
    div[data-testid="stMainBlockContainer"] {padding-top:.55rem}
    div[data-testid="stMainBlockContainer"] div[data-testid="stVerticalBlock"] {gap:.35rem}
    div[data-testid="stMainBlockContainer"] div[data-testid="stButton"] button {min-height:1.85rem;height:auto;padding:.15rem .28rem;border-radius:5px;font-size:.8rem;line-height:1.2}
    div[data-testid="stMainBlockContainer"] div[data-testid="stHorizontalBlock"] {gap:.24rem}
    div[data-testid="stMainBlockContainer"] div[data-testid="stSelectbox"] {margin-bottom:0}
    div[data-testid="stMainBlockContainer"] div[data-testid="stSelectbox"] [data-baseweb="select"]>div {min-height:1.9rem}
    div[data-testid="stMainBlockContainer"] div[data-testid="stMarkdownContainer"] p {margin:0}
    div[data-testid="stMainBlockContainer"] h4 {margin:.15rem 0}
    div[data-testid="stMainBlockContainer"] .mct-hl-section-heading {
        margin:0;padding:0 0 1rem;font-size:1rem;line-height:1.35
    }
    .st-key-handlogger-betting [data-testid="stHorizontalBlock"] {flex-wrap:nowrap;gap:.25rem}
    .st-key-handlogger-betting [data-testid="stColumn"] {min-width:0;width:auto;flex:1 1 0}
    .st-key-handlogger-betting div[data-testid="stButton"] button {min-height:2.15rem;font-size:.86rem}
    div[data-testid="stMainBlockContainer"] :is(button:focus-visible,input:focus-visible,textarea:focus-visible,label:has(input:focus-visible)) {outline:2px solid #66b6ff;outline-offset:2px}
    </style>""",unsafe_allow_html=True)
    room=st.selectbox('Room', ROOMS_V3, key='hl32_room',label_visibility='collapsed')
    high=room in ('LiveHighStakes','OnlineHighStakes')
    if not any(re.fullmatch(r'NPC\d+',player['name']) for player in room_roster(c,room)):
        ensure_npcs(c,room)
    if not high:
        seed_player(c,'Brian Metzger',room)
        c.commit()
    sid=current_session(c,room)
    byid={p['id']:p for p in players(c)}
    eligible=room_roster(c,room)
    setup_key=f'hl32_setup_{sid}'
    selected_key=f'hl32_selected_{room}'
    picker_key=f'hl41_player_picker_{room}'
    quick_key=f'hl40_quick_mode_{sid}'
    if st.session_state.pop(f'hl42_reset_player_{sid}',False):
        st.session_state[picker_key]=None
        st.session_state[selected_key]=None
        st.session_state[quick_key]=None
    if selected_new := st.session_state.pop(f'hl42_select_new_{sid}',None):
        st.session_state[picker_key]=selected_new
    ss=seat_status(c,sid)
    if setup_key not in st.session_state:
        st.session_state[setup_key]=not any(r['player_id'] for r in ss.values())
    setup=st.session_state[setup_key]
    selected=st.session_state.get(selected_key)
    if selected not in {p['id'] for p in eligible}:selected=None
    nine_key=f'hl32_nine_{sid}'
    if nine_key not in st.session_state:
        st.session_state[nine_key]=bool(ss[9]['player_id'])
    nine=st.session_state[nine_key]

    # The Pluribus table uses a single HTML/CSS oval rather than Streamlit
    # columns.  Reuse that responsive approach for HandLogger's compact map.
    st.markdown("""<style>
    .mct-hl-felt{position:relative;width:100%;max-width:420px;height:165px;
      margin:4px auto 7px;border:5px solid #293a3d;border-radius:48% / 44%;
      background:radial-gradient(ellipse,#27815a,#155c40 72%,#0e4737);
      box-shadow:inset 0 0 0 2px #9cb9a4;box-sizing:border-box;color:#fff}
    .mct-hl-seat{position:absolute;transform:translate(-50%,-50%);
      width:21%;max-width:82px;min-width:0;box-sizing:border-box;
      text-align:center;background:#182d31f2;border:1px solid #91b1a5;
      border-radius:7px;padding:2px 2px;font-size:9px;line-height:1.2;
      overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
    .mct-hl-seat b{display:block;font-size:10px;overflow:hidden;text-overflow:ellipsis}
    .mct-hl-seat i{font-style:normal;color:#d5e7dd;font-size:9px}
    .mct-hl-center{position:absolute;top:47%;left:50%;transform:translate(-50%,-50%);
      font-size:11px;font-weight:700;color:#cce4d7}
    .mct-hl-dealer{text-align:center;font-size:10px;color:#c7c9c8;margin:-4px auto 4px}
    @media(max-width:420px){.mct-hl-felt{height:150px;border-width:4px}
      .mct-hl-seat{font-size:8px;padding:2px 1px}.mct-hl-seat b{font-size:9px}}
    </style>""",unsafe_allow_html=True)

    # Setup controls disappear when logging. Only show roster when explicitly editing.
    if setup:
        st.caption('Select → seat')
        # High-frequency identities: shortcut label only, canonical database ID.
        shortcuts=([('ME','Brian Metzger')] if not high else
                   [('Garrett','Garrett Adelstein')] if room=='LiveHighStakes' else
                   [('Linus','Linus Loeliger'),('PrOdigy','PrOdigy')])
        quick=st.columns(len(shortcuts)+2,gap='small')
        for col,(label,name) in zip(quick,shortcuts):
            with col:
                if st.button(label,key=f'hl40_quick_{sid}_{label}',use_container_width=True):
                    row=c.execute('SELECT id FROM players WHERE lower(name)=lower(?)',(name,)).fetchone()
                    if row:
                        st.session_state[selected_key]=row['id']
                        st.session_state[quick_key]=row['id']
                        st.session_state[picker_key]=row['id']
                        st.rerun()
                    else:st.error(f'Player not found: {name}')
        with quick[-2]:
            if st.button('Player',key=f'hl40_player_{sid}',use_container_width=True):
                st.session_state[quick_key]=None
                st.session_state[selected_key]=None
                st.session_state[picker_key]=None
                st.rerun()
        with quick[-1]:
            if st.button('Empty',key=f'hl40_empty_{sid}',use_container_width=True):
                st.session_state[quick_key]='EMPTY'
                st.session_state[selected_key]=None
                st.session_state[picker_key]=None
                st.rerun()
        selected_mode=st.session_state.get(quick_key)
        if selected_mode=='EMPTY':st.caption('Empty mode: tap a seat to clear it.')
        elif selected_mode:st.caption('Shortcut selected: tap the physical seat to assign.')
        def choose_roster_player():
            st.session_state[selected_key]=st.session_state[picker_key]
            st.session_state[quick_key]=None

        options=[None]+[p['id'] for p in eligible]
        if picker_key not in st.session_state and selected is not None:
            st.session_state[picker_key]=selected
        st.selectbox('Find / select player',options,
            format_func=lambda pid:'Find / select player…' if pid is None else byid[pid]['name'],
            key=picker_key,label_visibility='collapsed', on_change=choose_roster_player,
            help='Tap and type a name (e.g. Stanley or StanleyTang), then tap a seat.')
    else:
        if st.button('✎ Seats',key=f'hl32_edit_{sid}'):
            st.session_state[setup_key]=True;st.rerun()

    # Cat's Paw defaults to 8 seats, with 9 only by deliberate selection.
    if setup:
        nine=st.toggle('Rare 9-seat layout',value=nine,key=f'hl32_toggle_{sid}')
        st.session_state[nine_key]=nine
    def short_name(name):
        return {'Garrett Adelstein':'Garrett','Andrew Robl':'Robl',
            'Linus Loeliger':'Linus','Matt Berkey':'Berkey',
            'Patrick Antonius':'Antonius'}.get(name,name)[:10]

    # The shared Pluribus visual language: a single responsive felt/rail and
    # absolutely positioned seat badges. No st.columns() inside the diagram.
    # Physical seats are clockwise, with S1 bottom-left and the fixed live
    # dealer at bottom center. The seat selector below is native Streamlit,
    # deliberately separate from the HTML to guarantee click handling on mobile.
    def seat_diagram():
        coords8={1:(23,82),2:(9,59),3:(19,24),4:(40,11),
                 5:(62,11),6:(83,24),7:(91,59),8:(78,82)}
        coords9={1:(21,82),2:(8,58),3:(17,24),4:(36,11),
                 5:(62,11),6:(83,24),7:(92,58),8:(80,82),9:(50,88)}
        coords=coords9 if nine else coords8
        badges=[]
        for n,(x,y) in coords.items():
            r=ss[n];pid=r['player_id']
            name=short_name(byid[pid]['name']) if pid in byid else 'Empty'
            estimate=r.get('stack_estimate')
            stack='' if high or estimate is None else f'${estimate:,.0f}'
            badges.append(f'<div class="mct-hl-seat" style="left:{x}%;top:{y}%">'
                          f'<b>S{n} {html.escape(name)}</b><i>{html.escape(stack)}</i></div>')
        felt='<div class="mct-hl-felt">'+''.join(badges)+ '<div class="mct-hl-center">MCT</div></div>'
        dealer='<div class="mct-hl-dealer">♟ LIVE DEALER · FIXED</div>' if not high else ''
        st.markdown(felt+dealer,unsafe_allow_html=True)

    # Native control is intentionally outside the visual: st.pills wraps on
    # narrow phones and avoids the huge/overflowing st.columns seat buttons.
    visible=list(range(1,10 if nine else 9))
    if st.session_state.pop(f'hl42_reset_pick_{sid}',False):
        # Write an explicit null before rendering so Streamlit clears the browser's pill value too.
        st.session_state[f'hl33_pick_{sid}']=None
        st.session_state.pop(f'hl33_last_pick_{sid}',None)
    if setup:st.caption('Assign seat · tap S1–S9 directly below the player selector')
    seat_choice=(st.pills('Seat',
                         options=visible,format_func=lambda n:f'S{n}',
                         selection_mode='single',key=f'hl33_pick_{sid}',label_visibility='collapsed')
                 if setup else None)
    pick_key=f'hl33_last_pick_{sid}'
    if seat_choice is None:
        st.session_state[pick_key]=None
    elif seat_choice!=st.session_state.get(pick_key):
        st.session_state[pick_key]=seat_choice
        quick_mode=st.session_state.get(quick_key)
        if setup and quick_mode=='EMPTY':
            record_seat_change(c,sid,seat_choice,'empty')
            st.session_state[f'hl42_reset_pick_{sid}']=True
            st.rerun()
        elif setup and (quick_mode or selected):
            try:
                record_seat_change(c,sid,seat_choice,'assign',quick_mode or selected,reject_duplicate=True)
            except ValueError as exc:
                st.session_state[f'hl42_seat_notice_{sid}']=str(exc)
            else:
                st.session_state[f'hl42_reset_player_{sid}']=True
                st.session_state.pop(f'hl32_manage_{sid}',None)
            st.session_state[f'hl42_reset_pick_{sid}']=True
            st.rerun()
        else:
            st.session_state[f'hl32_manage_{sid}']=seat_choice
            st.rerun()

    if notice := st.session_state.pop(f'hl42_seat_notice_{sid}',None):
        st.warning(notice)
    seat_diagram()
    if setup:
        with st.expander('Add new player',expanded=False):
            with st.form(f'hl32_new_{room}'):
                name=st.text_input('Player name or nickname')
                if st.form_submit_button('Add player'):
                    try:
                        pid=new_player(c,canonical_player_name(name),room)
                        st.session_state[selected_key]=pid
                        st.session_state[quick_key]=None
                        st.session_state[f'hl42_select_new_{sid}']=pid
                        st.rerun()
                    except ValueError as exc:st.error(str(exc))
        if st.button('Fill NPCs',key=f'hl32_npcs_{sid}'):
            fill_empty_npcs(c,sid,visible)
            st.rerun()
    managed=st.session_state.get(f'hl32_manage_{sid}')
    if setup and managed in range(1,10) and (nine or managed!=9):
        r=ss[managed];pid=r['player_id']
        with st.expander(f'Seat {managed}: {byid[pid]["name"] if pid in byid else "Empty"} · edit',expanded=True):
            if not high and pid:
                stack=st.number_input('Estimated stack ($)',min_value=0.0,max_value=100000000.0,
                    value=float(r.get('stack_estimate') or 0),step=25.0,
                    key=f'hl32_stack_{sid}_{managed}_{pid}')
                a,b=st.columns(2)
                with a:
                    if st.button('Save stack',key=f'hl32_save_{sid}_{managed}',use_container_width=True):
                        record_seat_change(c,sid,managed,'stack',new_stack=stack)
                        st.session_state.pop(f'hl32_manage_{sid}',None);st.rerun()
                with b:
                    if st.button('Busted · $0',key=f'hl32_bust_{sid}_{managed}',use_container_width=True):
                        record_seat_change(c,sid,managed,'stack',new_stack=0)
                        st.session_state.pop(f'hl32_manage_{sid}',None);st.rerun()
            if st.button('Empty seat / player left',key=f'hl32_empty_{sid}_{managed}'):
                record_seat_change(c,sid,managed,'empty')
                st.session_state.pop(f'hl32_manage_{sid}',None);st.rerun()
            st.caption('To replace: Edit table → select new player → tap seat.')
            if st.button('Close',key=f'hl32_close_{sid}_{managed}'):
                st.session_state.pop(f'hl32_manage_{sid}',None);st.rerun()

    if setup:
        if st.button('Start Logging',type='primary',use_container_width=True,key=f'hl32_start_{sid}'):
            st.session_state[setup_key]=False
            st.session_state.pop(f'hl32_manage_{sid}',None)
            st.rerun()

    # Structured entries are authoritative. Free text is optional supplementary evidence.
    # Widget values are never overwritten after rendering; reset keys on the NEXT rerun.
    prefix=f'hl34_{sid}_'
    if st.session_state.pop(prefix+'reset_pending',False):
        for k in list(st.session_state):
            if k.startswith(prefix) and k not in (prefix+'saved_notice',):
                st.session_state.pop(k,None)
    if st.session_state.get(prefix+'saved_notice'):
        st.success(st.session_state.pop(prefix+'saved_notice'))

    st.markdown("""<style>
    div[data-testid="stButton"] button {min-height:2.1rem;}
    div[data-testid="stHorizontalBlock"] div[data-testid="stColumn"]:has(button[kind="secondary"]) button {font-weight:700}
    .hl37-row{display:flex;align-items:center;gap:7px;padding:5px 7px;border-bottom:1px solid #46514c;font-size:13px}
    .hl37-pos{min-width:36px;font-weight:700}.hl37-name{flex:1;min-width:0;overflow-wrap:anywhere}
    .hl37-chip{max-width:55%;padding:3px 7px;border-radius:6px;color:white;font-weight:750;overflow-wrap:anywhere}
    .hl37-R{background:#149b82}.hl37-C{background:#227bd7}.hl37-A{background:#d6b63c;color:#171717}
    .hl37-F,.hl37-X{background:#59616a}.hl37-round{color:#9aafac;font-size:12px;padding:6px 2px}
    </style>""",unsafe_allow_html=True)
    if st.session_state.pop(prefix+'clear_amount_next',False):
        st.session_state.pop(prefix+'amount_txt',None)
    if st.session_state.pop(prefix+'reset_wager_widgets', False):
        for key in list(st.session_state):
            if key.startswith(prefix+'wager_'):
                st.session_state.pop(key)
    seat_map={n:r['player_id'] for n,r in ss.items() if (nine or n!=9) and r['active'] and r['player_id']}
    events_key=prefix+'actions'
    if events_key not in st.session_state:st.session_state[events_key]=[]
    action_log=st.session_state[events_key]
    button_hint=st.session_state.get(prefix+'button_hint')
    position_by_id={}
    if button_hint is not None and len(seat_map)>=2:
        position_by_id,_=positions(seat_map,button_hint)
    if prefix+'next_stage' in st.session_state:
        st.session_state[prefix+'street']=st.session_state.pop(prefix+'next_stage')
    if prefix+'street' not in st.session_state:
        st.session_state[prefix+'street']='preflop'
    stage=st.session_state.get(prefix+'street') or 'preflop'
    order,current=street_status(action_log,seat_map,button_hint,stage)
    street_actions=[e for e in action_log if e['street']==stage]
    with st.container(key='handlogger-betting'):
        st.markdown(f'<h3 class="mct-hl-section-heading">{stage.title()} action</h3>',unsafe_allow_html=True)
        if current['pending']:
            acting=st.selectbox('Acting player',current['pending'],
                format_func=lambda n:f'{byid[seat_map[n]]["name"]} · S{n}',
                key=prefix+f'acting_{stage}_{len(street_actions)}',label_visibility='collapsed',
                help='Choose the next actor. Selecting a later player infers folds for skipped seats.')
            pid=seat_map[acting]
            choices=action_choices(action_log,stage)
            for col,action in zip(st.columns(4,gap='small'),('A','R','C','F')):
                with col:
                    if st.button(ACTION_LABELS[choices[action]],
                                 key=prefix+f'fast_{stage}_{len(street_actions)}_{acting}_{action}',
                                 use_container_width=True):
                        try:
                            st.session_state[events_key]=append_action(
                                action_log,order,stage,acting,action,pid,byid[pid]['name'],position_by_id.get(pid))
                            st.rerun()
                        except ValueError as exc:
                            st.warning(str(exc))
        else:
            st.caption('Street complete' if seat_map else 'Assign players to record actions.')
        x1,x2=st.columns(2,gap='small')
        with x1:
            if st.button('↶ Undo',key=prefix+'undo',disabled=not action_log,use_container_width=True):
                st.session_state[events_key]=action_log[:-1]
                st.session_state[prefix+'reset_wager_widgets']=True
                st.rerun()
        with x2:
            if st.button('Next street →',key=prefix+f'close_{stage}',use_container_width=True):
                # Skipped players remain inferred rather than observed folds.
                inferred=[]
                for n in current['pending']:
                    pid=seat_map[n]
                    inferred.append({'type':'action','street':stage,'seat':n,'player_id':pid,
                        'player':byid[pid]['name'],'position':position_by_id.get(pid),'action':'fold',
                        'amount':None,'inferred':True,'capture_version':'4.2'})
                st.session_state[events_key]=action_log+inferred
                next_street={'preflop':'flop','flop':'turn','turn':'river'}.get(stage)
                if next_street:st.session_state[prefix+'next_stage']=next_street
                st.rerun()
    st.segmented_control('Street',['preflop','flop','turn','river'],
        key=prefix+'street',format_func=lambda x:x.title())
    with st.expander('Dealer / positions',expanded=False):
        st.selectbox('Dealer button',[None]+list(seat_map),
            format_func=lambda n:'Unknown' if n is None else f'Seat {n}',
            key=prefix+'button_hint',label_visibility='collapsed')
        if button_hint is None:st.caption('Dealer unknown · seat order provisional')
    if street_actions:
        for idx,a in enumerate(street_actions):
            code={'bet':'R','raise':'R','call':'C','all_in':'A','fold':'F','check':'X'}.get(a['action'],'X')
            raise_number=sum(x['action'] in ('bet','raise','all_in') for x in street_actions[:idx])+1
            title=(f'{raise_number+1}-bet' if stage=='preflop' else f'Bet {raise_number}') if code in ('R','A') else a['action']
            amt=f' ${a["amount"]:,}' if a.get('amount') is not None else ''
            st.markdown(f'<div class="hl37-row"><span class="hl37-pos">{html.escape(str(a.get("position") or "S"+str(a["seat"])))}</span><span class="hl37-name">{html.escape(a["player"])}</span><span class="hl37-chip hl37-{code}">{code} {html.escape(title)}{amt}</span></div>',unsafe_allow_html=True)
    if current['inferred_folds']:
        st.caption('Inferred folds: '+', '.join(byid[seat_map[n]]['name'] for n in current['inferred_folds'] if n in seat_map))
    correction_key=prefix+'correction'
    if action_log:
        def recorded_label(number,event):
            amount=f' · ${event["amount"]:,}' if event.get('amount') is not None else ''
            inferred=' (inferred)' if event.get('inferred') else ''
            return (f'{number+1}. {event["street"].title()} · S{event["seat"]} {event["player"]} · '
                    f'{ACTION_LABELS[event["action"]]}{amount}{inferred}')

        with st.expander('Correct an action'):
            proposal=st.session_state.get(correction_key)
            index=st.selectbox('Recorded action',list(range(len(action_log))),
                format_func=lambda i:recorded_label(i,action_log[i]),key=prefix+'correction_index',
                disabled=proposal is not None)
            replacement=st.selectbox('Corrected action',list(correction_choices(action_log,index)),
                format_func=ACTION_LABELS.__getitem__,key=prefix+f'corrected_kind_{index}',
                disabled=proposal is not None)
            if proposal is None:
                if st.button('Review correction',key=prefix+'review_correction'):
                    try:
                        repaired,discarded=replay_correction(action_log,seat_map,button_hint,index,replacement)
                    except ValueError as exc:
                        st.warning(str(exc))
                    else:
                        st.session_state[correction_key]=(list(map(dict,action_log)),seat_map.copy(),
                            button_hint,repaired,discarded)
                        st.rerun()
            else:
                before,original_seats,original_button,repaired,discarded=proposal
                if discarded:
                    st.warning('The corrected sequence would discard these later actions:')
                    for number,event in discarded:
                        st.write(recorded_label(number,event))
                else:
                    st.caption('The corrected sequence keeps every later action.')
                if st.button('Confirm correction',key=prefix+'confirm_correction'):
                    if (before,original_seats,original_button)==(action_log,seat_map,button_hint):
                        st.session_state[events_key]=repaired
                        st.session_state[prefix+'reset_wager_widgets']=True
                        st.session_state.pop(correction_key)
                        st.rerun()
                    st.warning('The draft changed. Cancel and review the correction again.')
                if st.button('Cancel correction',key=prefix+'cancel_correction'):
                    st.session_state.pop(correction_key)
                    st.rerun()
    board, hole_cards = render_hand_cards(prefix, stage, seat_map, byid)
    has_hole_cards = any(
        observation_card(card) for seat in hole_cards['seats'] for card in seat['cards']
    )


    # Deferred amount entry: only wagers, never callers. No mandatory sizes.
    wagers=[(i,e) for i,e in enumerate(action_log) if e['action'] in ('bet','raise','all_in')]
    if wagers:
        with st.expander(f'Wager amounts · {len(wagers)} optional fields',expanded=False):
            st.caption('Raise-to $ · whole dollars')
            for number,(i,e) in enumerate(wagers,1):
                key=prefix+f'wager_{i}'
                current_amt=e.get('amount')
                raw=st.text_input(f'{number}. {e["player"]} · {e["street"]} · raise TO $',
                    value=str(current_amt) if current_amt is not None else '',key=key,placeholder='Unknown')
                normalized=raw.replace(',','').strip()
                if normalized and (not normalized.isascii() or not normalized.isdecimal()):
                    st.warning('Whole-dollar amounts only.')
                else:
                    amount=int(normalized) if normalized else None
                    if amount!=current_amt:
                        action_log[i]['amount']=amount
                        action_log[i]['amount_observed']=amount is not None
                        st.session_state[events_key]=action_log
    st.markdown('**Notes**')
    # Streamlit text_area applies on blur on Android; structured entries do not depend on it.
    notes_key = prefix+'draft_notes'
    raw_key = prefix+'raw'
    if raw_key not in st.session_state:
        st.session_state[raw_key] = st.session_state.get(notes_key, '')
    raw=st.text_area('Showdown, context or shorthand',height=68,key=raw_key,
        placeholder='SB wins with Q6; S6 shows AK. Or record the whole hand in shorthand.')
    st.session_state[notes_key] = raw


    def build_parsed():
        board_events=[]
        for street,indices in [('flop',[0,1,2]),('turn',[3]),('river',[4])]:
            cs=[board[i] for i in indices if board[i]]
            if cs:board_events.append({'type':'board','street':street,'cards':cs})
        warnings=[]
        if any(board[3:]) and not all(board[:3]):warnings.append('Turn/river entered without a complete flop.')
        if board[4] and not board[3]:warnings.append('River entered without a turn.')
        inferred_events=[]
        for street in ('preflop','flop','turn','river'):
            _,state=street_status(action_log,seat_map,button_hint,street)
            for n in state['inferred_folds']:
                inferred_events.append({'type':'action','street':street,'seat':n,'player_id':seat_map[n],
                    'player':byid[seat_map[n]]['name'],'action':'fold','amount':None,'inferred':True})
        parsed={'events':[e for street in ('preflop','flop','turn','river') for e in ([b for b in board_events if b['street']==street]+[dict(a) for a in action_log if a['street']==street]+[dict(a) for a in inferred_events if a['street']==street])], 'warnings':warnings,
            'parser_version':'4.1-action-first','complete':False,'room':room,'inferred_button':button_hint,
            OBSERVATIONS_KEY: hole_cards,
            'table_snapshot':{str(n):{'player_id':r['player_id'],
                'name':byid[r['player_id']]['name'],'dealt_in':bool(r['active']),
                'stack_estimate':None if high else r.get('stack_estimate')}
                for n,r in ss.items() if r['player_id'] and (nine or n!=9)},
            'featured_player_ids':[r['player_id'] for n,r in ss.items() if r['player_id'] and (nine or n!=9)
                and not re.fullmatch(r'NPC\d+',byid[r['player_id']]['name'])]}
        if raw.strip():
            parsed['supplemental_notes']=raw
            if not action_log and not board_events and not has_hole_cards:
                legacy=parse_with_seat_anchor(raw,eligible,seat_map)
                parsed['events']=legacy['events']
                parsed['warnings']+=legacy['warnings']
                parsed['parser_version']='4.0-fallback-text-unverified'
                parsed['unverified']=True
        return parsed

    if st.button('Preview hand',use_container_width=True,key=prefix+'preview'):
        st.session_state[prefix+'show_preview']=True
    has_content=bool(action_log or any(board) or has_hole_cards or raw.strip())
    if st.button('Save hand → Next hand',type='primary',use_container_width=True,
                 disabled=not has_content,key=prefix+'save'):
        parsed=build_parsed()
        id_key = prefix+'draft_id'
        if id_key not in st.session_state:
            st.session_state[id_key] = uuid.uuid4().hex
        hid = st.session_state[id_key]
        source = 'High-stakes study' if high else 'Live observation'
        try:
            count = save_logged_hand(c,hid,sid,raw,parsed,source)
        except SyncConflictError:
            st.warning('HandLogger changed in another session. This save was rejected. Your draft is still available. Review the current data before retrying.')
        except SyncError:
            st.error('Staging snapshot save could not be confirmed. Your draft is still available. Retry the same draft after storage recovers.')
        except sqlite3.Error:
            st.error('HandLogger storage could not confirm the hand save. Your draft is still available.')
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.session_state[prefix+'saved_notice']=f'Saved hand {hid[:8]} to {mode} · {count} structured study actions. Ready for next hand.'
            st.session_state[prefix+'reset_pending']=True
            st.rerun()
    if st.button('Discard current hand / Start blank',key=prefix+'discard'):
        st.session_state[prefix+'reset_pending']=True;st.rerun()
    if st.session_state.get(prefix+'show_preview'):
        parsed=build_parsed()
        with st.container(key='handlogger-recap'):
            for street in ('preflop','flop','turn','river'):
                related=[e for e in parsed['events'] if e.get('street')==street]
                if related:
                    st.markdown('**'+street.title()+'**')
                    for e in related:
                        if e['type']=='board':st.write('Board: '+' '.join(e['cards']))
                        else:st.write(f'S{e.get("seat","?")} · {e.get("player","Unknown")}: {e["action"]}' + (f' ${e["amount"]:g}' if e.get('amount') is not None else ''))
            for w in parsed['warnings']:st.warning(w)
    with st.expander('Hand Library · Backup · New session'):
        hands=c.execute("""SELECT h.* FROM hands h JOIN sessions s ON s.id=h.session_id
            WHERE s.room=? ORDER BY h.created_at DESC LIMIT 100""",(room,)).fetchall()
        st.caption(f'{len(hands)} recent hands')
        for h in hands[:15]:
            with st.expander(f'{h["created_at"][:16]} · {h["raw_text"][:65]}'):
                st.write(h['raw_text'])
                try:
                    saved = json.loads(h['parsed_json'])
                except (ValueError, TypeError):
                    continue
                observations = saved.get(OBSERVATIONS_KEY) if isinstance(saved, dict) else None
                if isinstance(observations, dict) and observations.get('version') == 1:
                    for seat in observations['seats']:
                        cards = [
                            ('Unknown' if card['status'] == 'unknown' else
                             card_label(observation_card(card)) +
                             (' (inferred)' if card['status'] == 'inferred' else ''))
                            for card in seat['cards']
                        ]
                        st.text(f'S{seat["seat"]} · {" · ".join(cards)}')
        st.download_button('Download HandLogger JSON backup',export_31(c),
            file_name='mct_handlogger_rev4_0_backup.json',mime='application/json',use_container_width=True)
        if st.button('Start new table session',key=f'hl32_newsession_{sid}'):
            c.execute('UPDATE sessions SET closed_at=? WHERE id=?',(utc(),sid));c.commit();st.rerun()
        st.caption('HandLogger backup includes its players, seats, sessions, hands, study decisions and seat changes.')
