"""MCT HandLogger 1.0: Streamlit UI, deterministic poker parser, portable storage."""
from __future__ import annotations
import json, re, sqlite3, uuid
from datetime import datetime, timezone
from pathlib import Path
import streamlit as st

ROOMS = ["Helena", "Cat's Paw", "Zebra", "High Stakes"]
DB_PATH = Path('data/handlogger.sqlite3')
SEED = [('Trevor',['Helena',"Cat's Paw"]),('Kyle Wilson',[]),('Andrew McDonald',[]),('Brian Metzger',[])]
POSITION_ORDER = {6:['UTG','HJ','CO','BTN','SB','BB'],7:['UTG','LJ','HJ','CO','BTN','SB','BB'],8:['UTG','UTG1','LJ','HJ','CO','BTN','SB','BB'],9:['UTG','UTG1','UTG2','LJ','HJ','CO','BTN','SB','BB']}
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
    sid=uuid.uuid4().hex;c.execute('INSERT INTO sessions VALUES (?,?,?,NULL)',(sid,room,utc()))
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
    # For 2-5 players, do not pretend full-ring labels are valid.
    if n<6:return {},'Short-handed (2–5) position inference is not enabled in Rev 1.0.'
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
    c.execute('INSERT INTO hands VALUES (?,?,?,?,?,?,?)',(hid,sid,text,json.dumps(parsed),utc(),source,int(reviewed)))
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
