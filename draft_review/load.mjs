import fs from 'node:fs';
const D=new URL('../data/',import.meta.url).pathname;
const csv=f=>{const [h,...r]=fs.readFileSync(D+f,'utf8').trim().split(/\r?\n/).map(l=>[...l.matchAll(/("([^"]*)"|[^,]*)(,|$)/g)].map(m=>m[2]??m[1]));
  return r.map(x=>Object.fromEntries(h.slice(0).filter(k=>k).map((k,i)=>[k,x[i]])));};
export const holds=csv('holds.csv').map(r=>({holdId:r.hold_id,vin:r.vin_id,store:r.store,saidYes:r.said_yes_date,riskTier:r.risk_tier,phoneOk:r.phone_ok==='Y',smsOptIn:r.sms_opt_in,doNotContact:r.do_not_contact==='Y',needsLoaner:r.needs_loaner==='Y',okOtherStore:r.ok_other_store,preferredDays:r.preferred_days}));
export const arrivals=csv('arrivals.csv').map(r=>({store:r.store,kitsArrived:+r.kits_on_shipping_notice,countedOnHand:+r.counted_on_hand_before}));
export const capacity=csv('week_capacity.csv').map(r=>({store:r.store,day:r.day,openCertifiedHours:+r.open_certified_hours,loanersFree:+r.loaners_free}));
export const booked=csv('booked.csv').map(r=>({store:r.store,day:r.day,vin:r.vin_id}));
export const rawArrivals=csv('arrivals.csv').map(r=>({store:r.store,kitsArrived:r.kits_on_shipping_notice,countedOnHand:r.counted_on_hand_before}));
