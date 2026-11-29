"""Conservative natural-language parser for MCT watched poker hands.

No invented cards, stack sizes, pot totals, seats or actions. Pure Python.
"""
import re

CARD = r'(?:10|[2-9TJQKA])[shdc♠♥♦♣]'
SUITS = {'s':'♠','h':'♥','d':'♦','c':'♣'}
STREET = re.compile(r'\b(preflop|flop|turn|river)\b\s*[:\-]?\s*', re.I)
BOARD_CARDS = re.compile(CARD, re.I)
ACTOR = r'(?:[A-Za-z][\w.\'-]*(?:\s+in\s+(?:UTG|HJ|LJ|CO|BTN|Button|SB|BB))?|(?:UTG|HJ|LJ|CO|BTN|Button|SB|BB))'
VERB = r'(?:checks?|folds?|calls?|bets?|raises?|opens?|opened|limps?|jams?|shoves?|3[- ]?bets?|4[- ]?bets?|5[- ]?bets?|x|f|c|b|r)'
ACTION = re.compile(r'(?<![\w])(?P<actor>'+ACTOR+r')\s+(?P<verb>'+VERB+r')\b(?:\s+(?:to\s+)?(?P<amount>\$?\d[\d,.]*(?:\s*(?:bb|k|m))?))?', re.I)
FOLDS = re.compile(r'\b((?:(?:CO|BTN|Button|SB|BB|HJ|LJ|UTG)\s*,?\s*){1,6})\bfold\b', re.I)
POT = re.compile(r'\bpot\s*(?:total\s*)?(?:is\s*|now\s*|total\s*|of\s*)?\$?\d[\d,.]*\b', re.I)
CARDS_WITH = re.compile(r'\bwith\s+('+CARD+r')\s*('+CARD+r')', re.I)


def _cards(value):
    return [m.group()[:-1].upper().replace('10','T') + SUITS.get(m.group()[-1].lower(),m.group()[-1]) for m in BOARD_CARDS.finditer(value)]


def _action_name(v):
    v=v.lower().replace(' ','').replace('-','')
    if v in ('x','check','checks'): return 'check'
    if v in ('f','fold','folds'): return 'fold'
    if v in ('c','call','calls'): return 'call'
    if v in ('b','bet','bets'): return 'bet'
    if v in ('r','raise','raises','open','opens','opened','3bet','4bet','5bet'): return 'raise'
    if v in ('limp','limps'): return 'limp'
    if v in ('jam','jams','shove','shoves'): return 'all-in'
    return None


# Structured metadata is parsed independently of action order. Never infer values.
MONEY = r"\$?([0-9][0-9,]*(?:\.[0-9]+)?)([kKmM]?)"
STACK_LINE = re.compile(r"^\s*(?P<who>[A-Za-z][A-Za-z0-9 ._'\-]*?)\s*:\s*" + MONEY + r"\s*$", re.I)
GAME_LINE = re.compile(r"^\s*(?:game|blinds?)\s+" + MONEY + r"\s*/\s*" + MONEY + r"(?:\s*[,;]?\s*ante\s*" + MONEY + r")?\s*$", re.I)
WITH_CARDS = re.compile(r"\bwith\s+("+CARD+r")\s*("+CARD+r")\b", re.I)
POSITION = re.compile(r"\b(?:UTG[12]?|LJ|HJ|CO|BTN|BUTTON|SB|BB|MP|EP)\b",re.I)
POT_TOTAL = re.compile(r"\bpot\s*(?:total\s*)?(?:is\s*|now\s*|total\s*|of\s*)?\$?([\d,]+(?:\.\d+)?)\b",re.I)

def _money(number, suffix=''):
    return float(number.replace(',', '')) * {'':1,'k':1000,'m':1000000}[suffix.lower()]

# Accept both "Game: 100/200, ante 200" and "game 100 200 200 ante".
GAME_WORDS = re.compile(r"^\s*(?:game|blinds?)\s*:?\s*(\d[\d,]*)\s*(?:/|\s+)\s*(\d[\d,]*)(?:\s*(?:/|,|\s+)\s*(?:(?:BB|big[ -]?blind)\s+)?(?:ante\s*)?(\d[\d,]*)\s*(?:ante)?)?\s*$", re.I)

def _game_values(line):
    m = GAME_WORDS.fullmatch(line)
    if not m:
        return None
    return tuple(float(x.replace(',', '')) if x is not None else None for x in m.groups())

def extract_metadata(note):
    result={'small_blind':None,'big_blind':None,'ante':None,'stacks':{},'positions':{},'hole_cards':{},'pot_totals':[], 'warnings':[]}
    in_stacks=False
    for line in (note or '').splitlines():
        line=line.strip()
        if not line: continue
        game=_game_values(line)
        if game:
            result['small_blind'], result['big_blind'], result['ante'] = game
            in_stacks=False;continue
        if line.lower() in ('stacks:', 'stacks', 'starting stacks:', 'starting stacks'):
            in_stacks=True;continue
        if re.match(r'^(preflop|flop|turn|river)\s*:',line,re.I): in_stacks=False
        if in_stacks:
            stack=STACK_LINE.fullmatch(line)
            if stack:
                name=stack['who'].strip()
                result['stacks'][name]=_money(stack[2],stack[3]);
                pos=POSITION.search(name)
                if pos: result['positions'][name]=pos[0].upper().replace('BUTTON','BTN')
                continue
        for m in POT_TOTAL.finditer(line):
            result['pot_totals'].append({'source':line,'amount':float(m[1].replace(',',''))})
        # Associate hole cards only with an explicit actor on that same line.
        match=WITH_CARDS.search(line)
        if match:
            action=ACTION.search(line[:match.start()])
            if action:
                actor=action['actor'].strip()
                result['hole_cards'][actor]=_cards(match[0][5:])
                pos=POSITION.search(actor)
                if pos: result['positions'][actor]=pos[0].upper().replace('BUTTON','BTN')
    return result

def parse_hand(note):
    """Return {'rows', 'validation'}; rows are compatible with existing previews.

    Each action has actor, verb, action, amount, street, text. Unknown fragments
    remain notes. No action count includes notes/boards.
    """
    rows=[]; street='Preflop'; notes=[]; warnings=[]; metadata=extract_metadata(note); in_stacks=False
    # Break at sentence boundaries, line breaks and commas outside amounts.
    chunks=re.split(r'[\n;]+',note or '')
    for line in chunks:
        line=line.strip()
        if not line: continue
        if _game_values(line) or line.lower() in ('stacks:', 'stacks', 'starting stacks:', 'starting stacks'):
            in_stacks = not bool(_game_values(line))
            continue
        if in_stacks and STACK_LINE.fullmatch(line): continue
        if re.match(r'^(preflop|flop|turn|river)\s*:',line,re.I): in_stacks=False
        line=re.sub(r'\b('+CARD+r')\s+on\s+(turn|river)\b', lambda m: m.group(2)+' '+m.group(1), line, flags=re.I)
        # A single line may contain multiple street markers.
        segments=[]; last=0
        for m in STREET.finditer(line):
            if m.start()>last: segments.append((None,line[last:m.start()]))
            segments.append((m.group(1).title(),''))
            last=m.end()
        if last<len(line): segments.append((None,line[last:]))
        if not segments: segments=[(None,line)]
        for marker,fragment in segments:
            if marker: street=marker; continue
            fragment=fragment.strip(' .,:')
            if not fragment: continue
            # Board may appear before or after street name; 'Jd on turn' handled below.
            bm=re.match(r'^('+CARD+r'(?:\s+'+CARD+r'){0,4})\s+on\s+(flop|turn|river)\b',fragment,re.I)
            if bm:
                street=bm.group(2).title()
                rows.append({'street':street,'board':' '.join(_cards(bm.group(1))),'type':'board'})
                fragment=fragment[bm.end():].strip(' .,:')
                if not fragment: continue
            elif street in ('Flop','Turn','River'):
                bm=re.match(r'^('+CARD+r'(?:\s+'+CARD+r'){0,4})(?=\s|$|:)',fragment,re.I)
                if bm:
                    expected={'Flop':3,'Turn':1,'River':1}[street]
                    cards=_cards(bm.group(1))
                    if len(cards)==expected:
                        rows.append({'street':street,'board':' '.join(cards),'type':'board'})
                        fragment=fragment[bm.end():].strip(' .,:')
                        if not fragment: continue
            # Remove pot metadata and exposed hole cards from action extraction,
            # but preserve raw source in row text.
            action_text=POT.sub(' ',fragment)
            action_text=CARDS_WITH.sub(' ',action_text)
            # 'Garrett in BB raises ...' => actor Garrett in BB.
            # Expand grouped positional folds without inventing seats.
            grouped=re.search(r'\b((?:(?:CO|BTN|Button|SB|BB|HJ|LJ|UTG)\s*,\s*)+(?:CO|BTN|Button|SB|BB|HJ|LJ|UTG))\s+fold\b',action_text,re.I)
            if grouped:
                for pos in re.findall(r'CO|BTN|Button|SB|BB|HJ|LJ|UTG',grouped.group(1),re.I):
                    rows.append({'street':street,'actor':pos,'verb':'fold','action':'fold','amount':None,'text':pos+' fold','type':'action','source':fragment})
                action_text=action_text[:grouped.start()]+action_text[grouped.end():]
            matches=list(ACTION.finditer(action_text))
            if not matches and not grouped:
                rows.append({'street':street,'note':fragment,'type':'note'})
                notes.append(fragment)
                continue
            for m in matches:
                act=_action_name(m.group('verb'))
                if not act: continue
                actor=m.group('actor').strip()
                amount=m.group('amount')
                rows.append({'street':street,'actor':actor,'verb':m.group('verb').lower(),
                             'action':act,'amount':amount,'text':m.group().strip(),
                             'type':'action','source':fragment})
            # Anything not accounted for (other than common punctuation/pot/card info)
            # stays explicitly flagged as unparsed context, not a made-up action.
            residual=ACTION.sub(' ',action_text)
            residual=re.sub(r'\b(?:with|and|then|pot|total|is|now|to|in|on|the|of|was|turn|river|flop)\b',' ',residual,flags=re.I)
            residual=re.sub(r'[\s.,:$]+','',residual)
            # Metadata-only fragments remain notes but do not masquerade as actions.
            if residual:
                rows.append({'street':street,'note':fragment,'type':'note'})
                notes.append(fragment)
    actions=[r for r in rows if r.get('type')=='action']
    boards=[r for r in rows if r.get('type')=='board']
    if notes: warnings.append(f'{len(notes)} unparsed or contextual fragment(s) require review')
    if not actions: warnings.append('No verified actions')
    if not any(r['street']!='Preflop' for r in actions): warnings.append('No verified postflop actions')
    # We do not claim that a valid action sequence alone makes a drill ready.
    return {'rows':rows,'metadata':metadata,'validation':{'verified_actions':len(actions),'unparsed_fragments':len(notes),
            'boards':len(boards),'warnings':warnings,'ready_for_automatic_promotion':False}}


def preview_rows(note):
    return parse_hand(note)['rows']


def validation_summary(note):
    return parse_hand(note)['validation']
