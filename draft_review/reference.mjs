// Small stand-in that obeys the rules. It exists only to prove the tests can pass. It is NOT the product.
const JOB=2.8;
export function planBookings(holds,arrivals,capacity,booked,{today}={}){
  const num=(v,n)=>{if(typeof v!=='number'||!Number.isFinite(v)||v<0)throw new Error('bad number: '+n);return v};
  const free={},stores=[];
  for(const a of arrivals){ if(a.store in free)throw new Error('store listed twice: '+a.store);
    stores.push(a.store); free[a.store]=num(a.countedOnHand,'on hand')+num(a.countedOffTruck??a.kitsArrived,'kits')-booked.filter(b=>b.store===a.store).length; if(free[a.store]<0)free[a.store]=0;}
  for(const h of holds)if(!(h.store in free))throw new Error('no kit count for '+h.store);
  const D=['Mon','Tue','Wed','Thu','Fri','Sat'];
  const days=capacity.map(c=>({store:c.store,day:c.day,slots:today&&D.indexOf(c.day)<=D.indexOf(today)?0:Math.floor(num(c.openCertifiedHours,'hours')/JOB),loaners:num(c.loanersFree,'loaners')}));
  const by=new Map(),S=['yes','unknown','no'];
  for(const h of [...holds].sort((a,b)=>a.saidYes.localeCompare(b.saidYes))){const p=by.get(h.vin);
    if(!p){by.set(h.vin,{...h});continue}
    if(h.riskTier==='A')p.riskTier='A'; p.doNotContact||=h.doNotContact; p.phoneOk&&=h.phoneOk; p.needsLoaner||=h.needsLoaner;
    if(S.indexOf(h.smsOptIn)>S.indexOf(p.smsOptIn))p.smsOptIn=h.smsOptIn;}
  const taken=new Set(booked.map(b=>b.vin)); const offers=[];offers.waiting=[];offers.noContact=[];
  const q=[...by.values()].filter(h=>!taken.has(h.vin)).sort((a,b)=>a.riskTier.localeCompare(b.riskTier)||a.saidYes.localeCompare(b.saidYes));
  for(const h of q){
    if(h.doNotContact||!h.phoneOk){offers.noContact.push(h.holdId);continue}
    const channel=h.smsOptIn==='yes'?'text':'call';
    const places=[h.store,...(h.okOtherStore==='Y'?stores.filter(s=>s!==h.store):[])]; let hit;
    for(const s of places){const from=free[s]>0?s:stores.find(x=>free[x]>0); if(!from)break;
      const d=days.find(d=>d.store===s&&d.slots>0&&(!h.needsLoaner||d.loaners>0)&&(!h.preferredDays||h.preferredDays==='any'||h.preferredDays.split(',').includes(d.day)));
      if(d){hit={d,from};break}}
    if(!hit){offers.waiting.push(h.holdId);continue}
    free[hit.from]--;hit.d.slots--;if(h.needsLoaner)hit.d.loaners--;
    offers.push({holdId:h.holdId,store:hit.d.store,day:hit.d.day,kitFrom:hit.from,channel,
      message:`Harborline ${hit.d.store}: we can fix the recalled fuel pump on your car on ${hit.d.day}.${h.needsLoaner?' A loaner car is held for you.':''} Reply YES to accept or NO to keep your place. You are not booked until we confirm. Reply STOP to opt out.`});
  }
  return offers;
}
