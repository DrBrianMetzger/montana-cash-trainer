import argparse
from collections import Counter
from copy import deepcopy
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen

from forum import candidates, parse, clean, player

ROOT = Path(__file__).resolve().parent

def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as stream:
        stream.write(content)
    os.replace(stream.name, path)

def jsonl(rows):
    return ''.join(json.dumps(row, ensure_ascii=False, separators=(',', ':'))+'\n' for row in rows)

def load(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]

def fingerprint(hand):
    parts = [hand[key] for key in ('small_blind','big_blind','seats','streets')]
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:16]

def validate(hand):
    seats = {s['player']: s['stack_bb'] for s in hand['seats']}
    cards = [c for s in hand['streets'] for c in s['cards']]
    cards += [c for pair in hand['shown_cards'].values() for c in pair]
    if len(cards) != len(set(cards)) or not set(hand['shown_cards']) <= seats.keys():
        return 'Conflicting board or hole cards'
    if any(s < 0 for s in seats.values()):
        return 'Negative starting stack'
    pots = [s['pot_bb'] for s in hand['streets']] + [hand['total_pot_bb']]
    if any(b < a for a,b in zip(pots,pots[1:])):
        return 'Pot decreases between streets'
    for street in hand['streets']:
        for action in street['actions']:
            amount = action.get('amount_bb', 0)
            if amount < 0 or amount > seats.get(action.get('player'), float('inf')) + 0.00001:
                return 'Action exceeds starting stack'
    return None

def index(hand, roster):
    stacks = {seat['player']: seat['stack_bb'] for seat in hand['seats']}
    actors = {a['player'] for s in hand['streets'] for a in s['actions'] if 'player' in a}
    postflop = {a['player'] for s in hand['streets'][1:] for a in s['actions'] if 'player' in a}
    hand['drill_players'] = sorted(actors & roster)
    hand['effective_stack_bb_by_postflop_opponent'] = {
        n: {o:min(stacks[n],stacks[o]) for o in sorted(postflop-{n})}
        for n in hand['drill_players'] if n in postflop and postflop-{n}
    }
    return hand

def original_amounts(hand):
    # Convert through Decimal so serialization preserves the source precision.
    bb = Decimal(str(hand['big_blind']))
    def chips(amount):
        return str((Decimal(str(amount))*bb).normalize())
    return dict(total_pot=chips(hand['total_pot_bb']),
                stacks={s['player']:chips(s['stack_bb']) for s in hand['seats']},
                streets=[dict(pot=chips(s['pot_bb']), actions=[
                    chips(a['amount_bb']) if 'amount_bb' in a else None for a in s['actions']
                ]) for s in hand['streets']])

def summarize(hands, roster, new_ids):
    counts = {n:Counter(hands=0, new_hands=0, cards_shown=0, shown_150bb=0, shown_200bb=0) for n in sorted(roster)}
    for hand in hands:
        for name in hand['drill_players']:
            c = counts[name]
            c['hands'] += 1
            c['new_hands'] += hand['id'] in new_ids
            if name in hand['shown_cards']:
                c['cards_shown'] += 1
                depth = max(hand['effective_stack_bb_by_postflop_opponent'].get(name, {}).values(), default=0)
                c['shown_150bb'] += depth >= 150
                c['shown_200bb'] += depth >= 200
    return counts

def build(args, config):
    roster = {player(n) for n in config['players']}
    inbox = args.workspace/'inbox'
    inbox.mkdir(parents=True, exist_ok=True)
    versions = args.workspace/'published'
    current = versions/'CURRENT'
    source = versions/(current.read_text().strip()+'.jsonl') if current.exists() else ROOT/'seed/hands.jsonl'
    hands = {fingerprint(row):row for row in load(source)}
    original_ids = {row['id'] for row in hands.values()}
    pending = []
    activity = {}
    for meta in sorted(inbox.glob('*.json')):
        info = json.loads(meta.read_text())
        url = info['url']
        stats = activity[url] = Counter()
        if info.get('last_fetch_error') and info.get('file'):
            stats['last_fetch_error'] = info['last_fetch_error']
        if info.get('error'):
            activity[url] = {'error':info['error']}
            continue
        path = inbox/info['file']
        try:
            blocks = list(candidates(path.read_text(encoding='utf-8-sig'), url, path.suffix == '.html'))
        except (ValueError, OSError) as error:
            activity[url] = {'error':str(error)}
            continue
        for link, lines in blocks:
            stats['candidates'] += 1
            row = parse(lines, link)
            issue = validate(row) if row else 'Incomplete or unsupported formatted hand'
            if issue:
                pending.append(dict(url=link, issue=issue, lines=lines))
                stats['review'] += 1
                continue
            row = clean(row)
            key = fingerprint(row)
            if key in hands:
                merged = deepcopy(hands[key])
                current_cards = merged['shown_cards']
                if any(n in current_cards and set(pair) != set(current_cards[n]) for n,pair in row['shown_cards'].items()):
                    issue = 'Repost has conflicting hole cards'
                elif merged['total_pot_bb'] != row['total_pot_bb']:
                    issue = 'Repost has a different final pot'
                else:
                    current_cards.update(row['shown_cards'])
                    issue = validate(merged)
                if issue:
                    pending.append(dict(url=link, issue=issue, lines=lines))
                    stats['review'] += 1
                    continue
                merged['source_urls'] = sorted(set(merged['source_urls']+row['source_urls']))
                hands[key] = merged
                stats['matched'] += 1
            else:
                row['id'] = 'cgwc-'+key
                hands[key] = row
                stats['accepted'] += 1
    rows = []
    for row in hands.values():
        row['source_amounts'] = original_amounts(row)
        rows.append(index(row,roster))
    rows.sort(key=lambda row:row['id'])
    new_ids = {row['id'] for row in rows} - original_ids
    payload = jsonl(rows)
    version = hashlib.sha256(payload.encode()).hexdigest()[:16]
    stage = args.workspace/'review'
    write(stage/'hands.jsonl',payload)
    write(stage/'issues.jsonl',jsonl(pending))
    report = dict(version=version,total_hands=len(rows),new_hands=len(new_ids),review_items=len(pending),
                  players=summarize(rows,roster,new_ids),pages=activity)
    write(stage/'report.json',json.dumps(report,indent=2)+'\n')
    print(f'{len(rows)} total, {len(new_ids)} new, {len(pending)} to review. Candidate {version}.')

def save_page(workspace, url, path=None):
    folder = workspace/'inbox'
    key = hashlib.sha256(url.encode()).hexdigest()[:16]
    meta = folder/(key+'.json')
    try:
        if path:
            content = path.read_text(encoding='utf-8-sig')
            suffix = '.html' if path.suffix.lower() in {'.html','.htm'} else '.txt'
        else:
            with urlopen(Request(url, headers={'User-Agent':'MCT-Hand-History-Collector/1.0'}),timeout=20) as response:
                content = response.read().decode(response.headers.get_content_charset() or 'utf-8',errors='replace')
            suffix = '.html'
        list(candidates(content,url,suffix=='.html'))
        name = key+suffix
        write(folder/name,content)
        info = dict(url=url,file=name)
    except (OSError, ValueError) as error:
        info = json.loads(meta.read_text()) if meta.exists() else {'url':url}
        info['last_fetch_error'] = str(error)
        if 'file' not in info:
            info['error'] = str(error)
        write(meta,json.dumps(info))
        print(f'{url} | {error}')
        return False
    write(meta,json.dumps(info))
    print(f'{url} | saved')
    return True

def publish(workspace):
    stage = workspace/'review'
    report = json.loads((stage/'report.json').read_text())
    data = (stage/'hands.jsonl').read_text()
    version = hashlib.sha256(data.encode()).hexdigest()[:16]
    if version != report['version']:
        raise SystemExit('Candidate changed. Run build again before publishing.')
    path = workspace/'published'/(version+'.jsonl')
    write(path,data)
    write(path.with_suffix('.report.json'),json.dumps(report,indent=2)+'\n')
    write(path.parent/'CURRENT',version+'\n')
    print(path)

def main():
    cli = argparse.ArgumentParser(description='Collect and publish High Stakes room poker hands.')
    cli.add_argument('--workspace',type=Path,default=ROOT/'work')
    cli.add_argument('--config',type=Path,default=ROOT/'sources.json')
    commands = cli.add_subparsers(dest='command',required=True)
    fetch = commands.add_parser('fetch')
    fetch.add_argument('thread',help='Thread name from sources.json')
    fetch.add_argument('pages',nargs='+',type=int,help='Specific page numbers to fetch')
    ingest = commands.add_parser('ingest')
    ingest.add_argument('url')
    ingest.add_argument('file',type=Path)
    commands.add_parser('build')
    commands.add_parser('publish')
    args=cli.parse_args()
    config=json.loads(args.config.read_text())
    if args.command=='fetch':
        thread = next((t for t in config['threads'] if t['name']==args.thread),None)
        if not thread or any(p<1 for p in args.pages):
            cli.error('Use a configured thread name and positive page numbers.')
        successful = [save_page(args.workspace,thread['url']+(f'index{p}.html' if p>1 else '')) for p in sorted(set(args.pages))]
        if not all(successful):
            raise SystemExit(1)
    elif args.command=='ingest':
        if not save_page(args.workspace,args.url,args.file):
            raise SystemExit(1)
    elif args.command=='build':
        build(args,config)
    else:
        publish(args.workspace)

if __name__=='__main__':
    main()
