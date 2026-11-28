import re,json,collections,hashlib
from pathlib import Path

roster = dict((n.lower(), n) for n in ['PR0DIGY','LLinusLLove','Biluzin','riggedeck','SeaLlama','KevinPaque','TaxHere','DavyJones922','jasamgale'])
roster['llinusll0ve']='LLinusLLove'
def player(name):
    name = name.rstrip(":")
    return roster.get(name.lower(), name)
def number(text):
    return float(text.replace(',',''))
money = r'[§₮$]([\d,.]+)'
header = re.compile(r"^Coin\s?Poker, Hold['’]em No Limit - "+money+"/"+money+r" - (\d+) players")
suit = re.compile(r'【\d+†Image: (Spade|Heart|Diamond|Club)[^】]*】| ?Image: (Spade|Heart|Diamond|Club)')
card = r'[2-9TJQKA][shdc]'
stages = ['preflop','flop','turn','river']
def parse(lines, url):
    match = header.match(lines[0])
    sb, bb = map(number, match.groups()[:2])
    count = int(match[3])
    def chips(value): return round(number(value)/bb, 8)
    seats, streets, shown = [], [], {}
    total = None
    for line in lines[1:]:
        if header.match(line) or re.match(r'^\d{2}-\d{2}-\d{4}\s*,',line) or re.match(r'^【\d+†#\d+】',line):
            break
        if not line: continue
        s = re.match(r'^(\S+) \(([^)]+)\): '+money+r' \([\d,]+ bb\)',line)
        if s and not streets:
            seats.append(dict(player=player(s[1]), position=s[2], stack_bb=chips(s[3])))
            continue
        st = re.match(r'^(Pre-Flop|Flop|Turn|River): \('+money+r'\)(.*)',line)
        if st and total is None:
            streets.append(dict(street=st[1].lower().replace('-',''), pot_bb=chips(st[2]), cards=re.findall(r'\b'+card+r'\b',st[3]), actions=[]))
            continue
        p = re.match(r'^Total pot: '+money,line)
        if p and total is None:
            total=chips(p[1])
            continue
        if total is not None:
            s = re.match(r'^(\S+)(?: \([^)]+\))?:? shows ('+card+') ('+card+')',line)
            if s: shown[player(s[1])] = [s[2],s[3]]
            continue
        if not streets: continue
        for part in re.split(r',\s+',line):
            a=re.fullmatch(r'(\S+)(?: \([^)]+\))?:? (checks|folds|calls|bets|raises to|\d+-bets to)(?: '+money+r')?(?: \(all-in\))?',part)
            f=re.fullmatch(r'(\d+) (?:players? )?folds?',part)
            if a:
                action=dict(player=player(a[1]),action='raise' if 'to' in a[2] else a[2][:-1])
                if a[3]: action['amount_bb']=chips(a[3])
                if part.endswith('(all-in)'): action['all_in']=True
            elif f: action=dict(action='fold',count=int(f[1]))
            else: return
            streets[-1]['actions'].append(action)

    if total is None or len(seats)!=count or not streets or [s['street'] for s in streets]!=stages[:len(streets)]: return
    if any(len(s['cards'])!=[0,3,1,1][i] for i,s in enumerate(streets)): return
    names={s['player'] for s in seats}
    if any(a.get('player') and a['player'] not in names for s in streets for a in s['actions']): return
    if not streets[0]['actions'] or any(not s['actions'] for s in streets) and not any(a.get('all_in') for s in streets for a in s['actions']): return
    return dict(site='CoinPoker',game='NLHE',small_blind=sb,big_blind=bb,amount_unit='BB',raise_amount_semantics='street total',seats=seats,streets=streets,total_pot_bb=total,shown_cards=shown,source_urls=[url])
def chunks(raw):
    lines=raw.splitlines()
    if any(re.match(r'^L\d+:',l) for l in lines):
        section=[]
        prior=None
        for line in lines:
            m=re.match(r'^L(\d+): ?(.*)',line)
            if not m: continue
            idx=int(m[1])
            if prior is not None and idx!=prior+1:
                yield section
                section=[]
            section.append(m[2])
            prior=idx
        if section: yield section
    else:
        yield raw.split('\n--------------------------------------------------------------------------------\n')[-1].splitlines()

def clean(r):
    for s in r['seats']: s['player']=player(s['player']);s['stack_bb']=round(s['stack_bb'],8)
    for st in r['streets']:
        st['pot_bb']=round(st['pot_bb'],8)
        for a in st['actions']:
            if 'player' in a:a['player']=player(a['player'])
            if 'amount_bb' in a:a['amount_bb']=round(a['amount_bb'],8)
    r['shown_cards']={player(k):v for k,v in r['shown_cards'].items()}
    r['total_pot_bb']=round(r['total_pot_bb'],8)
    r.pop('focus_player',None)
    r.pop('id',None)
    return r


from html.parser import HTMLParser

class ForumPosts(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.posts = []
        self.post = None
        self.depth = 0
        self.excluded = 0

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'div':
            if (match := re.fullmatch(r'post_message_(\d+)', attrs.get('id', ''))):
                self.post = [match[1], []]
                self.posts.append(self.post)
                self.depth = 0
                self.excluded = 0
            if self.post:
                self.depth += 1
                if not self.excluded and 'quote' in attrs.get('class', '').lower():
                    self.excluded = self.depth
        if not self.post or self.excluded:
            return
        if tag in {'br', 'p', 'pre', 'li', 'div'}:
            self.post[1].append('\n')
        if tag == 'img':
            name = attrs.get('alt', '').lower().strip()
            if name in {'spade', 'heart', 'diamond', 'club'}:
                self.post[1].append(name[0])

    def handle_endtag(self, tag):
        if self.post and tag == 'div':
            if self.depth == self.excluded:
                self.excluded = 0
            self.depth -= 1
            if self.depth == 0:
                self.post = None
        if self.post and not self.excluded and tag in {'div', 'p', 'pre', 'li'}:
            self.post[1].append('\n')

    def handle_data(self, data):
        if self.post and not self.excluded:
            self.post[1].append(data)

def candidates(content, url, is_html):
    if is_html:
        reader = ForumPosts()
        reader.feed(content)
        if not reader.posts:
            raise ValueError('No forum posts found. Check for an access page or a changed forum layout.')
        sources = [(url.split('#')[0]+'#post'+pid, ''.join(parts).splitlines()) for pid, parts in reader.posts]
    else:
        sources = [(url, lines) for lines in chunks(content)]
    for link, lines in sources:
        lines = [suit.sub(lambda m: (m[1] or m[2])[0].lower(), l.strip()) for l in lines]
        starts = [i for i, line in enumerate(lines) if header.match(line)]
        for start,end in zip(starts,starts[1:]+[len(lines)]):
            yield link, lines[start:end]
