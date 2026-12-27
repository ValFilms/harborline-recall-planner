import json,re,sys
from pathlib import Path
from html.parser import HTMLParser
from render import render
P=json.load(open(Path(__file__).parent/'out'/'plan.json'))
class W(HTMLParser):
    def __init__(s): super().__init__(); s.st=[]; s.t=[]
    def handle_starttag(s,t,a):
        if t!='meta': s.st.append(t)
    def handle_endtag(s,t): assert s.st and s.st.pop()==t,t
    def handle_data(s,d):
        if 'style' not in s.st: s.t.append(d)
def walk(h):
    w=W(); w.feed(h); w.close(); assert not w.st,w.st; return ' '.join(w.t)
t=walk(render(P)); ids=set(re.findall(r'H\d{3}',json.dumps(P)))
assert not [i for i in ids if i not in t]; print('sample ok,',len(ids),'hold ids present')
sec=render(P).split('Offers to make')[1].split('Waiting list')[0]; assert 'booked' not in sec.lower(); print('no "booked" in offers')
L=['offers','kit_moves','waiting','no_contact','flags']
for k in L+['kits']: walk(render({**P,k:[]}))
walk(render({**P,**{k:[] for k in L}})); walk(render({})); print('empty lists, all empty, {} ok')
assert 'week of Nov 16, 2026' in walk(render({**P,'week_of':'2026-11-16'})); walk(render({**P,'week_of':'junk'})); print('week_of ok')
def evil(x): return {k:evil(v) for k,v in x.items()} if isinstance(x,dict) else [evil(v) for v in x] if isinstance(x,list) else x+'<script>"&' if isinstance(x,str) else x
h=render(evil(P)); walk(h); assert '<script' not in h; print('escaping ok')
