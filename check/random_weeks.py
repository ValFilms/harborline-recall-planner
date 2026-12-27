import random,csv,os,subprocess,json,sys,tempfile
D=['Mon','Tue','Wed','Thu','Fri','Sat'];S=['Northgate','Riverside','Bayview','Eastfield']
HERE=os.path.dirname(os.path.abspath(__file__))
bad=0
for seed in range(1000):
    r=random.Random(seed);d=tempfile.mkdtemp()
    w=lambda n,h,rows:csv.writer(open(f'{d}/{n}','w',newline='')).writerows([h]+rows)
    vins=[f'CM-{r.randint(10000,10040)}' for _ in range(r.randint(5,60))]
    w('holds.csv','hold_id,vin_id,store,said_yes_date,risk_tier,phone_ok,sms_opt_in,do_not_contact,needs_loaner,ok_other_store,preferred_days'.split(','),
      [[f'H{i:03}',v,r.choice(S),f'2026-{r.randint(8,11):02}-{r.randint(1,28):02}',r.choice('ABBB'),r.choice('YYYYN'),r.choice(['yes','yes','no','unknown']),r.choice('NNNNNY'),r.choice('YN'),r.choice(['Y','N','unknown']),r.choice(['any','any',','.join(sorted(r.sample(D,2),key=D.index))])] for i,v in enumerate(vins)])
    w('arrivals.csv',['store','kits_on_shipping_notice','counted_on_hand_before']+(['counted_after_truck'] if seed%3==0 else []),[[s,r.randint(0,12),r.randint(0,5)]+([r.choice(['',r.randint(0,10)])] if seed%3==0 else []) for s in S])
    w('booked.csv',['appt_id','store','day','vin_id'],[[f'B{i}',r.choice(S),r.choice(D),f'CM-{r.randint(10030,10060)}'] for i in range(r.randint(0,9))])
    w('week_capacity.csv',['store','day','open_certified_hours','loaners_free'],[[s,x,r.choice([0,2.0,2.8,3.0,5.6,6.0,8.4,8.5]),r.randint(0,3)] for s in S for x in D])
    p=subprocess.run([sys.executable,os.path.join(HERE,'..','planner.py'),d,'--today','Mon','--week-of','2026-11-16'],capture_output=True,text=True,cwd=d)
    q=subprocess.run([sys.executable,os.path.join(HERE,'second_build.py'),d,'Tue',d+'/o.json'],capture_output=True,text=True)
    if p.returncode or q.returncode: print(seed,'ERR',p.stderr[-200:],q.stderr[-200:]);bad+=1;continue
    out=[x for x in (d+'/out/plan.json',) if os.path.exists(x)]
    a=json.load(open(out[0])) if out else None
    if a is None: print(seed,'no out',p.stdout[-200:]);bad+=1;continue
    b=json.load(open(d+'/o.json'))
    for k in ('offers','kit_moves','waiting','no_contact'):
        if a[k]!=b[k]: print(seed,'DIFF',k);bad+=1;break
print('bad',bad,'of 1000')
