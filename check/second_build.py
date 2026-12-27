import csv,sys,math,json
from collections import defaultdict
D=sys.argv[1]; FIRST=sys.argv[2] if len(sys.argv)>2 else 'Tue'
DAYS=['Mon','Tue','Wed','Thu','Fri','Sat']
rd=lambda f:list(csv.DictReader(open(f'{D}/{f}')))
holds,arr,booked,cap=rd('holds.csv'),rd('arrivals.csv'),rd('booked.csv'),rd('week_capacity.csv')
bookedv={b['vin_id'] for b in booked}
flags=[]
byv=defaultdict(list)
for h in holds:
    if h['vin_id'] in bookedv: flags.append((h['hold_id'],'already booked')); continue
    byv[h['vin_id']].append(h)
strict=lambda vals,order:min(vals,key=order.index)
cust=[]
for v,hs in byv.items():
    c=dict(min(hs,key=lambda h:(h['said_yes_date'],h['hold_id'])))
    if len(hs)>1:
        flags.append(('+'.join(h['hold_id'] for h in hs),'duplicate vin merged'))
        c['said_yes_date']=min(h['said_yes_date'] for h in hs)
        c['risk_tier']=min(h['risk_tier'] for h in hs)
        c['phone_ok']=strict([h['phone_ok'] for h in hs],['N','Y'])
        c['sms_opt_in']=strict([h['sms_opt_in'] for h in hs],['no','unknown','yes'])
        c['do_not_contact']=strict([h['do_not_contact'] for h in hs],['Y','N'])
        c['needs_loaner']=strict([h['needs_loaner'] for h in hs],['Y','N'])
        c['ok_other_store']=strict([h['ok_other_store'] for h in hs],['N','unknown','Y'])
        ds=[set(h['preferred_days'].split(',')) for h in hs if h['preferred_days']!='any']
        c['preferred_days']=','.join(d for d in DAYS if all(d in s for s in ds)) if ds else 'any'
    cust.append(c)
def channel(c):
    if c['do_not_contact']=='Y': return 'none_dnc'
    if c['phone_ok']!='Y': return 'none_nophone'
    return 'text' if c['sms_opt_in']=='yes' else 'call'
cust.sort(key=lambda c:(c['risk_tier'],c['said_yes_date'],c['hold_id']))
kits={a['store']:(int(a['counted_after_truck']) if (a.get('counted_after_truck') or '').strip() else int(a['kits_on_shipping_notice'])+int(a['counted_on_hand_before'])) for a in arr}
for b in booked: kits[b['store']]-=1
moves=defaultdict(int)
for s_ in list(kits):
    while kits[s_]<0:
        d=max(kits,key=kits.get)
        if kits[d]<=0: kits[s_]=0;break
        kits[d]-=1;kits[s_]+=1;moves[d,s_]+=1
print('free kits',kits)
slots={};loan={}
for r in cap:
    ok=DAYS.index(r['day'])>=DAYS.index(FIRST)
    slots[r['store'],r['day']]=int(float(r['open_certified_hours'])/2.8+1e-9) if ok else 0
    loan[r['store'],r['day']]=int(r['loaners_free'])
stores=list(kits)
sl=lambda s:sum(slots[s,d] for d in DAYS)
print('slots',{s:sl(s) for s in stores})
offers=[];placed=set()
def try_place(c,relaxed):
    cands=[c['store']]+([s for s in sorted(stores,key=lambda s:-sl(s)) if s!=c['store']] if c['ok_other_store']=='Y' else [])
    pd=DAYS if c['preferred_days']=='any' else c['preferred_days'].split(',')
    for s in cands:
        day=next((d for d in DAYS if d in pd and slots[s,d]>0 and (c['needs_loaner']!='Y' or loan[s,d]>0)),None)
        if not day: continue
        src=None
        if kits[s]>0: src=s
        else:
            ds=[(kits[x]-(0 if relaxed else sl(x)),x) for x in stores if x!=s and kits[x]>0]
            ds=[d for d in ds if d[0]>0]
            if ds: src=max(ds,key=lambda t:t[0])[1]
        if not src: continue
        kits[src]-=1; slots[s,day]-=1
        if c['needs_loaner']=='Y': loan[s,day]-=1
        if src!=s: moves[src,s]+=1
        offers.append((len(offers)+1,c['hold_id'],c['vin_id'],c['risk_tier'],c['said_yes_date'],c['store'],s,day,channel(c),src))
        return True
    return False
for relaxed in (False,True):
    for c in cust:
        if c['hold_id'] in placed or channel(c).startswith('none'): continue
        if try_place(c,relaxed): placed.add(c['hold_id'])
for o in offers: print(*o)
print('moves',dict(moves)); print('kits left',kits,'offers',len(offers))
print('unplaced:')
for c in cust:
    if c['hold_id'] not in placed: print(c['hold_id'],c['risk_tier'],c['said_yes_date'],c['store'],channel(c),c['needs_loaner'],c['ok_other_store'],c['preferred_days'])
print(flags)
info={c['hold_id']:c for c in cust}
booked_n=defaultdict(int)
for b in booked: booked_n[b['store']]+=1
plan={'run_day':'Mon','first_offer_day':FIRST,
 'kits':[{'store':a['store'],'on_hand':int(a['counted_on_hand_before']),'on_notice':int(a['kits_on_shipping_notice']),'booked':booked_n[a['store']],'free':int(a['kits_on_shipping_notice'])+int(a['counted_on_hand_before'])-booked_n[a['store']]} for a in arr],
 'offers':[{'order':o[0],'hold_id':o[1],'vin_id':o[2],'risk_tier':o[3],'said_yes_date':o[4],'home_store':o[5],'offer_store':o[6],'day':o[7],'channel':o[8],'needs_loaner':info[o[1]]['needs_loaner']=='Y','kit_from':o[9]} for o in offers],
 'kit_moves':[{'from':k[0],'to':k[1],'kits':v} for k,v in sorted(moves.items())],
 'waiting':[{'hold_id':c['hold_id'],'vin_id':c['vin_id'],'risk_tier':c['risk_tier'],'said_yes_date':c['said_yes_date'],'home_store':c['store'],'channel':channel(c)} for c in cust if c['hold_id'] not in placed and not channel(c).startswith('none')],
 'no_contact':[{'hold_id':c['hold_id'],'vin_id':c['vin_id'],'home_store':c['store'],'reason':'do_not_contact' if channel(c)=='none_dnc' else 'no_working_phone'} for c in cust if channel(c).startswith('none')],
 'flags':[{'hold_ids':f[0],'issue':f[1]} for f in flags],
 'totals':{'booked':len(booked),'offers':len(offers),'max_installs':len(booked)+len(offers),'kits_unused':sum(kits.values())}}
json.dump(plan,open(sys.argv[3],'w'),indent=1) if len(sys.argv)>3 else None
