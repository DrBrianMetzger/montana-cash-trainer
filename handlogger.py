"""MCT HandLogger 1.0: Streamlit UI, deterministic poker parser, portable storage."""
from __future__ import annotations
import json, re, sqlite3, uuid
from datetime import datetime, timezone
from pathlib import Path
import streamlit as st

ROOMS = ["Helena", "Cat's Paw", "Zebra", "High Stakes"]
DB_PATH = Path('data/handlogger.sqlite3')
SEED = [('Trevor',['Helena',"Cat's Paw"]),('Kyle Wilson',[]),('Andrew McDonald',[]),('Brian Metzger',[])]
POSITION_ORDER = {3:['BTN','SB','BB'],4:['CO','BTN','SB','BB'],5:['HJ','CO','BTN','SB','BB'],6:['UTG','HJ','CO','BTN','SB','BB'],7:['UTG','LJ','HJ','CO','BTN','SB','BB'],8:['UTG','UTG1','LJ','HJ','CO','BTN','SB','BB'],9:['UTG','UTG1','UTG2','LJ','HJ','CO','BTN','SB','BB']}
ALIAS = {'UTG+1':'UTG1','UTG+2':'UTG2','BU':'BTN','BUTTON':'BTN','CUT OFF':'CO','CUTOFF':'CO','HIJACK':'HJ','LOJACK':'LJ'}
CARD = r'(?:[2-9TJQKA][cdhsCDHS])'


def connect(path=DB_PATH):
    path = Path(path); path.parent.mkdir(parents=True,exist_ok=True)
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
]
# Aliases resolve to the same canonical player ID; they are never new players.
PLAYER_ALIASES = {
    'Andrew Robl': ['Robl'],
    'Linus Loeliger': ['Linus', 'LinusLlove', 'LLinusLLove'],
    'PrOdigy': ['Prodigy'],
    'Matt Berkey': ['MattBerkey', 'Berkey'],
    'Patrick Antonius': ['PatrickAntonius', 'Patrik Antonius'],
    'Garrett Adelstein': ['Garrett', 'Garrett A'],
}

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
    # Existing original seed players have explicit Montana identities, not high-stakes.
    for name in ('Kyle Wilson', 'Andrew McDonald', 'Brian Metzger'):
        row=c.execute('SELECT id FROM players WHERE lower(name)=lower(?)',(name,)).fetchone()
        if row:
            c.execute('INSERT OR IGNORE INTO player_rooms VALUES (?,?)',(row['id'],'Helena'))
    c.commit()


def room_roster(c,room,query=''):
    # Never show high-stakes players in Montana or Montana players in High Stakes.
    # Montana cross-room players may be searched and seated across local rooms.

    if room == 'High Stakes':
        sql = '''SELECT p.*, 1 AS home FROM players p
                 JOIN player_rooms pr ON pr.player_id=p.id
                 WHERE pr.room='High Stakes' AND lower(p.name) LIKE ?
                 ORDER BY p.name COLLATE NOCASE'''
        args = ('%'+query.lower()+'%',)
    else:
        sql = '''SELECT p.*, EXISTS(SELECT 1 FROM player_rooms own
                   WHERE own.player_id=p.id AND own.room=?) AS home
                 FROM players p WHERE lower(p.name) LIKE ?
                   AND EXISTS(SELECT 1 FROM player_rooms pr
                     WHERE pr.player_id=p.id AND pr.room IN ('Helena',"Cat's Paw",'Zebra'))
                   AND NOT EXISTS(SELECT 1 FROM player_rooms hs
                     WHERE hs.player_id=p.id AND hs.room='High Stakes')
                 ORDER BY home DESC,p.name COLLATE NOCASE'''
        args = (room,'%'+query.lower()+'%')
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
    for button in (s for s,p in seated.items() if p):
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
        if inferred.get(pid) and inferred[pid]!=pos:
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


def make_decisions(c,hid,parsed):
    """Every observed player action is indexed for future lab replay; not a solver verdict."""
    street='preflop';n=0;board=[]
    for event in parsed['events']:
        if event['type']=='board':
            street=event['street'];board.extend(event['cards']);continue
        if not event.get('player_id'):continue
        n+=1
        item={'hand_id':hid,'ordinal':n,'player_id':event['player_id'],
              'player':event['player'],'street':street,'action':event['action'],
              'amount':event.get('amount'),'board':list(board),'ready_for_replay':False,
              'reason':'Stack sizes, pot, hole cards and prior action may be incomplete'}
        c.execute('''INSERT OR IGNORE INTO hand_decisions
            (id,hand_id,ordinal,player_id,street,action,decision_json,created_at)
            VALUES (?,?,?,?,?,?,?,?)''',(uuid.uuid4().hex,hid,n,event['player_id'],street,event['action'],json.dumps(item),utc()))
    c.commit();return n


def export_v2(c):
    tables=['players','player_rooms','sessions','seats','hands','hand_decisions']
    return json.dumps({'schema':'mct-handlogger-v2','tables':{t:[dict(x) for x in c.execute('SELECT * FROM '+t)] for t in tables}},indent=2)


def render_handlogger():
    st.header('♠ HandLogger · Rev 2.0 · Expanded Rosters')
    st.caption('Separate High Stakes and Montana rosters · nine-seat table · smart shorthand · study indexing')
    c=connect();upgrade(c)
    room=st.selectbox('Study source / poker room',['High Stakes','Helena',"Cat's Paw",'Zebra'],key='hl2_room')
    sid=current_session(c,room)
    allp=players(c);byid={p['id']:p for p in allp}
    eligible=room_roster(c,room)
    ss=seat_status(c,sid)
    session=c.execute('SELECT * FROM sessions WHERE id=?',(sid,)).fetchone()
    with st.expander('🎬 Video / session details',expanded=room=='High Stakes'):
        title=st.text_input('Recording title',value=session['label'] or '',key=f'hl2_title_{sid}',placeholder='Garrett — Hustler Casino Live, episode/date')
        url=st.text_input('Video URL (optional)',value=session['video_url'] or '',key=f'hl2_url_{sid}')
        if st.button('Save recording details'):
            c.execute('UPDATE sessions SET label=?,video_url=? WHERE id=?',(title,url,sid));c.commit();st.success('Recording details saved')
    st.subheader('1 · Build the table')
    st.caption('Select a player below, then tap a seat. The nine physical seats remain fixed even if some are empty.')
    search=st.text_input('Find player',key='hl2_search',placeholder='Garrett, Robl, Linus, Prodigy…')
    roster=room_roster(c,room,search)
    selected=st.session_state.get('hl2_selected')
    options=[p['id'] for p in roster]
    if selected not in [p['id'] for p in eligible]:
        selected=None;st.session_state.hl2_selected=None
    with st.container():
        cols=st.columns(3)
        for j,p in enumerate(roster[:18]):
            with cols[j%3]:
                if st.button(('✓ ' if p['id']==selected else '')+p['name']+(' · other room' if not p['home'] else ''),key='hl2_roster_'+p['id'],use_container_width=True):
                    st.session_state.hl2_selected=p['id'];st.rerun()
    selected=st.session_state.get('hl2_selected')
    if selected and selected in byid:st.info(f'Selected: {byid[selected]["name"]}. Tap a seat to assign.')
    # CSS applies only to this module's poker table panel.
    st.markdown('''<style>.mct-felt{background:radial-gradient(ellipse,#21785a,#104b39);color:#f5fff9;text-align:center;border:5px solid #6d4930;border-radius:90px;padding:16px;margin:6px 0 12px;font-weight:700;letter-spacing:1px}</style>''',unsafe_allow_html=True)
    def seat_button(s):
        pid=ss[s]['player_id'];name=byid[pid]['name'] if pid in byid else '＋ Empty'
        status=' · OUT' if pid and not ss[s]['active'] else ''
        if st.button(f'S{s} · {name}{status}',key=f'hl2_seat_{sid}_{s}',use_container_width=True):
            if selected:
                if selected not in {p['id'] for p in eligible}:
                    st.error('Select a player from the current player pool.');return
                assign(c,sid,s,selected);add_room(c,selected,room)
                st.rerun()
            else:
                st.session_state.hl2_manage=s;st.rerun()
    top=st.columns(4)
    for col,s in zip(top,[9,1,2,3]):
        with col:seat_button(s)
    mid=st.columns([1,2,1])
    with mid[0]:seat_button(8)
    with mid[1]:st.markdown('<div class="mct-felt">MCT<br>HIGH STAKES / CASH<br>HANDLOGGER</div>' if room=='High Stakes' else '<div class="mct-felt">MCT<br>MONTANA CASH<br>$800 POT CAP</div>',unsafe_allow_html=True)
    with mid[2]:seat_button(4)
    bottom=st.columns(3)
    for col,s in zip(bottom,[7,6,5]):
        with col:seat_button(s)
    active=[s for s in range(1,10) if ss[s]['player_id'] and ss[s]['active']]
    st.caption(f'{len(active)} dealt in · {sum(bool(ss[s]["player_id"]) for s in ss)} seated · 9 physical seats')
    if selected:
        if st.button('Stop assigning / manage seats',key='hl2_deselect'):
            st.session_state.hl2_selected=None;st.rerun()
    managed=st.session_state.get('hl2_manage')
    if managed and not selected:
        with st.expander(f'Seat {managed} controls',expanded=True):
            st.write('Player: '+(byid[ss[managed]['player_id']]['name'] if ss[managed]['player_id'] else 'Empty'))
            a,b=st.columns(2)
            if a.button('Empty seat',key='hl2_empty'):
                assign(c,sid,managed,None);st.session_state.hl2_manage=None;st.rerun()
            if b.button('Toggle dealt in / sitting out',key='hl2_active'):
                toggle_dealt(c,sid,managed);st.session_state.hl2_manage=None;st.rerun()
    with st.expander('➕ Add a new player',expanded=False):
        with st.form('hl2_new'):
            newname=st.text_input('Name or temporary nickname')
            if st.form_submit_button('Create and select player'):
                try:
                    pid=new_player(c,canonical_player_name(newname),room)
                    st.session_state.hl2_selected=pid;st.rerun()
                except ValueError as e:st.error(str(e))
    occupied=[s for s in active]
    button=st.selectbox('Dealer button (optional — parser can infer from a position)',[None]+occupied,index=([None]+occupied).index(session['button_seat']) if session['button_seat'] in occupied else 0,format_func=lambda s:'Unknown / infer from shorthand' if s is None else f'Seat {s} · {byid[ss[s]["player_id"]]["name"]}',key=f'hl2_button_{sid}')
    if button!=session['button_seat']:
        c.execute('UPDATE sessions SET button_seat=? WHERE id=?',(button,sid));c.commit()
    st.subheader('2 · Capture a hand')
    st.caption('Example: Garrett BTN opened to 2500. Robl BB called. Flop Kh 8d 4c. Robl checked. Garrett bet 1800. Robl raised to 7500. Garrett called.')
    raw=st.text_area('Type or dictate the hand',key='hl2_raw',height=135,placeholder='Garrett BTN opened 2500. Robl BB called. Flop Kh 8d 4c…')
    timestamp=st.text_input('Video timestamp (optional)',key='hl2_time',placeholder='01:23:45')
    if st.button('Preview parsed hand',type='primary',disabled=not raw.strip(),use_container_width=True):
        seat_map={s:r['player_id'] for s,r in ss.items() if r['active']}
        parsed=parse_v2(raw,eligible,seat_map,button)
        parsed.update({'room':room,'table_snapshot':{str(s):{'player_id':r['player_id'],'name':byid[r['player_id']]['name'],'dealt_in':bool(r['active'])} for s,r in ss.items() if r['player_id']},'video_reference':session['video_url'],'video_timestamp':timestamp})
        st.session_state.hl2_preview={'sid':sid,'text':raw,'parsed':parsed,'timestamp':timestamp}
    preview=st.session_state.get('hl2_preview')
    if preview and preview['sid']==sid:
        st.subheader('3 · Review and save')
        if preview['text']!=raw:st.warning('Text changed after preview; preview again before saving.')
        else:
            inferred=preview['parsed'].get('inferred_button')
            if inferred:st.caption(f'Button used or inferred: seat {inferred}')
            st.dataframe(preview['parsed']['events'],use_container_width=True,hide_index=True)
            for warning in preview['parsed']['warnings']:st.warning(warning)
            st.caption('Only observed actions are indexed. Incomplete hands are retained; replay readiness is not assumed.')
            if st.button('Save hand → Library + Study Index',type='primary',use_container_width=True):
                hid=save_hand(c,sid,raw,preview['parsed'],'Livestream/video' if room=='High Stakes' else 'Live observation',True)
                c.execute('UPDATE hands SET video_timestamp=? WHERE id=?',(timestamp,hid))
                n=make_decisions(c,hid,preview['parsed']);c.commit()
                st.session_state.hl2_last_saved=(hid,n)
                st.session_state.pop('hl2_preview',None)
                st.success(f'Saved hand {hid[:8]} and indexed {n} observed decisions for future study.')
    if st.session_state.get('hl2_last_saved'):
        hid,n=st.session_state.hl2_last_saved
        st.info(f'Latest saved hand: {hid[:8]} · {n} indexed decisions. Existing CASH LABS and LeakExploitFinder do not yet read this index automatically.')
    st.subheader('4 · Hand Library')
    hands=c.execute('''SELECT h.*,s.room,s.label,s.video_url FROM hands h JOIN sessions s ON s.id=h.session_id
        WHERE s.room=? ORDER BY h.created_at DESC LIMIT 100''',(room,)).fetchall()
    st.caption(f'{len(hands)} most recent hands for {room}')
    for h in hands[:20]:
        with st.expander(f'{h["created_at"][:16]} · {h["raw_text"][:85]}'):
            st.write(h['raw_text'])
            parsed=json.loads(h['parsed_json']);st.dataframe(parsed.get('events',[]),use_container_width=True,hide_index=True)
            st.caption(f'Video: {h["video_url"] or "Not recorded"} · Time: {h["video_timestamp"] or "Not recorded"}')
    st.download_button('⬇ Download complete HandLogger backup (JSON)',export_v2(c),file_name='mct_handlogger_rev2_backup.json',mime='application/json',use_container_width=True)
    with st.expander('Session management and limitations'):
        if st.button('End current session / start new table'):
            c.execute('UPDATE sessions SET closed_at=? WHERE id=?',(utc(),sid));c.commit();st.rerun()
        st.warning('SQLite storage is temporary on Streamlit Community Cloud. Download JSON backups. Rev 2.0 does not yet write to Supabase, existing CASH LABS, or LeakExploitFinder. The study index is stored for future integration.')
        st.caption('The parser is a deterministic beta. It does not know hidden cards, unspoken actions, exact pot size, or solver-optimal decisions. Review every parsed hand.')
    c.close()
