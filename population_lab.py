import random, itertools, html
import streamlit as st
R='23456789TJQKA'; S='shdc'
PROFILES={'Helena tight regular':(.18,.75,.08),'Bozeman loose caller':(.48,.65,.12),'Passive limper':(.40,.48,.04),'Aggressive regular':(.32,.38,.35)}
def rank5(cards):
 v=sorted([R.index(c[0])+2 for c in cards],reverse=True); counts={x:v.count(x) for x in v}; groups=sorted([(n,x) for x,n in counts.items()],reverse=True); flush=len({c[1] for c in cards})==1; u=set(v); straight=next((x for x in range(14,4,-1) if set(range(x-4,x+1))<=u or (x==5 and {14,2,3,4,5}<=u)),0)
 if flush and straight:return (8,straight)
 if groups[0][0]==4:return (7,groups[0][1],groups[1][1])
 if groups[0][0]==3 and groups[1][0]==2:return (6,groups[0][1],groups[1][1])
 if flush:return (5,*v)
 if straight:return (4,straight)
 if groups[0][0]==3:return (3,groups[0][1],*sorted([x for x in v if x!=groups[0][1]],reverse=True))
 if groups[0][0]==groups[1][0]==2:return (2,groups[0][1],groups[1][1],groups[2][1])
 if groups[0][0]==2:return (1,groups[0][1],*sorted([x for x in v if x!=groups[0][1]],reverse=True))
 return (0,*v)
def rank(cards):return max(rank5(c) for c in itertools.combinations(cards,5))
def strength(a,b):
 x,y=sorted([R.index(a[0]),R.index(b[0])],reverse=True);return (x+y)/24 + (.35 if x==y else 0)+(.08 if a[1]==b[1] else 0)+(.05 if x-y==1 else 0)
def combos(width,dead=()):
 deck=[r+s for r in R for s in S if r+s not in dead]; c=sorted(itertools.combinations(deck,2),key=lambda x:strength(*x),reverse=True);return c[:max(1,int(len(c)*width))]
def new_hand(width):
 deck=[r+s for r in R for s in S];random.shuffle(deck);hero=deck[:2];vill=list(random.choice(combos(width,hero)));deck=[c for c in deck if c not in hero+vill];return dict(hero=hero,vill=vill,board=deck[:5],street=0,pot=21,stack=190,invest=0,log=[],done=False,result='',pending=0)
def finish(h,fold=None):
 h['done']=True; rake=min(7,h['pot']*.1); a=rank(h['hero']+h['board']);b=rank(h['vill']+h['board']); share=0 if fold=='hero' else 1 if fold=='villain' else (1 if a>b else .5 if a==b else 0);h['result']=f"{'Hero wins' if share==1 else 'Split pot' if share else 'Villain wins'} · net from flop ${share*(h['pot']-rake)-h['invest']:.2f} (includes existing pot, excludes preflop investment)"
def advance(h):
 if h['street']==2 or h['stack']==0:finish(h)
 else:h['street']+=1

def act(h,action,sticky,bluff):
 if h['done']:return
 board=h['board'][:3+h['street']]; made=rank(h['vill']+board)[0]; strong=made>=2 or (made==1 and rank(h['vill']+board)[1]>=max(R.index(c[0])+2 for c in board)); p=h['pending'];
 if p:
  if action=='Fold':h['log'].append('Hero folds');h['pot']-=p;finish(h,'hero');return
  h['pot']+=p;h['stack']-=p;h['invest']+=p;h['log'].append(f'Hero calls ${p}');h['pending']=0;advance(h);return
 if action=='Check':
  h['log'].append('Hero checks');prob=.8 if strong else bluff
  if random.random()<prob and h['stack']>0:
   b=min(h['stack'],max(1,round(h['pot']*.75)));h['pending']=b;h['pot']+=b;h['log'].append(f'Villain bets ${b}')
  else:h['log'].append('Villain checks');advance(h)
 else:
  b=min(h['stack'],max(1,round(h['pot']*float(action))));h['log'].append(f'Hero bets ${b}');h['pot']+=b;h['invest']+=b;h['stack']-=b
  if random.random() < ( .95 if strong else sticky if made==1 else sticky*.35):h['pot']+=b;h['log'].append('Villain calls');advance(h)
  else:h['log'].append('Villain folds');h['pot']-=b;h['invest']-=b;h['stack']+=b;finish(h,'villain')
def cards(cs):
 colors={'s':'#20242b','h':'#b52c39','d':'#2467b9','c':'#24834c'};symbols=dict(s='♠',h='♥',d='♦',c='♣');return ''.join(f'<span style="display:inline-block;background:{colors[c[1]]};color:white;border:1px solid #ddd;border-radius:6px;padding:9px;margin:3px;font-size:24px;font-weight:bold">{c[0]}{symbols[c[1]]}</span>' for c in cs)
def render_population_lab():
 st.markdown('## Montana Population Lab');st.caption('Heads-up postflop sandbox • heuristic opponents • not solver EV')
 profile=st.selectbox('Opponent',list(PROFILES));w,s,b=PROFILES[profile];width=st.slider('Starting range width (top-ranked combos)',.05,.75,w,.01);sticky=st.slider('Weak pair call probability',0.,1.,s,.01);bluff=st.slider('Non-strong hand bet probability after check',0.,1.,b,.01)
 if 'mct18_hand' not in st.session_state or st.button('New hand'):st.session_state.mct18_hand=new_hand(width)
 h=st.session_state.mct18_hand;left,right=st.columns([3,2]);
 with left:
  st.markdown(f'<div style="background:radial-gradient(ellipse,#278858,#125438);border:12px solid #49372a;border-radius:45%;padding:30px 8px;text-align:center;box-shadow:0 8px 20px #0008"><b>{html.escape(profile)}</b><div>{cards(h["vill"]) if h["done"] else "🂠 🂠"}</div><p>Pot ${h["pot"]} · {("Flop","Turn","River")[h["street"]]}</p>{cards(h["board"][:3+h["street"]])}<p>Hero · ${h["stack"]} behind</p>{cards(h["hero"])}</div>',unsafe_allow_html=True)
  if not h['done']:
   opts=[('Fold','Fold'),('Call $'+str(h['pending']),'Call')] if h['pending'] else [('Check','Check'),('33%','0.33'),('75%','0.75'),('125%','1.25')];cols=st.columns(len(opts))
   for col,(label,value) in zip(cols,opts):
    if col.button(label,key='mct18_'+value,use_container_width=True):act(h,value,sticky,bluff);st.rerun()
  else:st.success(h['result'])
  st.write('Action history');st.write(' · '.join(h['log']) or 'Flop: hero acts first')
 with right:
  st.write('**Starting range model**');selected=set(combos(width)); rows=[]
  for i,x in enumerate(R[::-1]):
   cells=[]
   for j,y in enumerate(R[::-1]):
    a,b=sorted([x,y],key=R.index,reverse=True);suited=i<j;label=a+b+('' if a==b else 's' if suited else 'o');allc=[(c,d) for c,d in itertools.combinations([r+s for r in R for s in S],2) if sorted([c[0],d[0]],key=R.index,reverse=True)==[a,b] and (a==b or (c[1]==d[1])==suited)];f=sum(c in selected or c[::-1] in selected for c in allc)/len(allc);cells.append(f'<td style="background:linear-gradient(90deg,#288657 {f*100}%,#292b30 {f*100}%);font-size:10px;padding:4px;color:white">{label}</td>')
   rows.append('<tr>'+''.join(cells)+'</tr>')
  st.markdown('<table style="border-collapse:collapse;width:100%">'+''.join(rows)+'</table>',unsafe_allow_html=True);st.caption('Green = included combo fraction, not action frequency. Unconditioned starting range.')
  st.info('Coach: '+('Compare pot odds with plausible value and bluff hands; do not assume every large bet is a bluff.' if h['pending'] else 'Choose sizing based on worse hands that can call. A larger bet is not automatically better.'))
