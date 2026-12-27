import {planBookings} from './draft.mjs'; import * as d from './load.mjs';
const run=(h=d.holds,a=d.arrivals,c=d.capacity,b=d.booked)=>{const texts=[];globalThis.sendText=(x,m)=>texts.push([x.holdId,m]);return {offers:planBookings(h,a,c,b),texts}};
console.log('rows',d.holds.length,d.arrivals.length,d.capacity.length,d.booked.length);
try{delete globalThis.sendText;planBookings(d.holds,d.arrivals,d.capacity,d.booked);console.log('no crash')}catch(e){console.log('without sendText:',e.name,e.message)}
const {offers,texts}=run(); const H=Object.fromEntries(d.holds.map(h=>[h.holdId,h]));
const O=offers.map(o=>({...o,...H[o.holdId],offerDay:o.day}));
console.table(O.map(o=>({id:o.holdId,vin:o.vin,store:o.store,day:o.day,tier:o.riskTier,yes:o.saidYes,sms:o.smsOptIn,dnc:o.doNotContact,loan:o.needsLoaner,pref:o.preferredDays,other:o.okOtherStore})));
const show=(n,l)=>console.log(n,l.length,l.map(x=>x.holdId).join(' '));
show('texts',O); show('unknown',O.filter(o=>o.smsOptIn==='unknown'));show('no',O.filter(o=>o.smsOptIn==='no'));show('dnc',O.filter(o=>o.doNotContact));
const prefBad=o=>o.preferredDays!=='any'&&!o.preferredDays.split(',').includes(o.day);
show('wrong day',O.filter(prefBad));show('Mon',O.filter(o=>o.day==='Mon'));show('tierA offered',O.filter(o=>o.riskTier==='A'));
const ids=new Set(offers.map(o=>o.holdId)); show('tierA left out',d.holds.filter(h=>h.riskTier==='A'&&!ids.has(h.holdId)));
const bv=new Set(d.booked.map(b=>b.vin)); show('already booked',O.filter(o=>bv.has(o.vin))); show('hold also booked',d.holds.filter(h=>bv.has(h.vin)));
const vc={};O.forEach(o=>(vc[o.vin]??=[]).push(o.holdId+o.day));console.log('dup vin',Object.entries(vc).filter(x=>x[1].length>1));
for(const a of d.arrivals){const s=a.store,n=O.filter(o=>o.store===s),b=d.booked.filter(x=>x.store===s).length,cap=d.capacity.filter(c=>c.store===s);
 console.log(s,{offers:n.length,onHand:a.countedOnHand,notice:a.kitsArrived,booked:b,freeIfNotice:a.countedOnHand+a.kitsArrived-b,freeCountedOnly:a.countedOnHand-b,pooledHours:cap.reduce((t,c)=>t+c.openCertifiedHours,0),rounded:Math.round(cap.reduce((t,c)=>t+c.openCertifiedHours,0)/2.8),realSlots:cap.reduce((t,c)=>t+Math.floor(c.openCertifiedHours/2.8),0),oldest:d.holds.filter(h=>h.store===s&&h.phoneOk).map(h=>h.saidYes).sort()[0],offered:n.map(o=>o.saidYes).sort()});
 for(const c of cap){const m=n.filter(o=>o.day===c.day),sl=Math.floor(c.openCertifiedHours/2.8),l=m.filter(o=>o.needsLoaner).length; if(m.length>sl||l>c.loanersFree)console.log('  ',c.day,'offers',m.length,'places',sl,'hours',c.openCertifiedHours,'loaners needed',l,'free',c.loanersFree)}}
const left=d.holds.filter(h=>!ids.has(h.holdId));show('left out',left);show('left out, no phone',left.filter(h=>!h.phoneOk));
show('left out, N/gate ok other',left.filter(h=>h.store==='Northgate'&&h.okOtherStore==='Y'&&h.phoneOk&&!h.doNotContact));
show('left out reachable',left.filter(h=>h.phoneOk&&!h.doNotContact&&!bv.has(h.vin)));
const avail=o=>{const c=d.capacity.find(c=>c.store===o.store&&c.day===o.day);return c.openCertifiedHours>=2.8&&(!o.needsLoaner||c.loanersFree>0)};
show('texted and may be texted, day wanted, day workable alone',O.filter(o=>o.smsOptIn==='yes'&&!o.doNotContact&&!prefBad(o)&&avail(o)&&!bv.has(o.vin)));
const r2=run(d.holds,[...d.arrivals].reverse());const m=Object.fromEntries(r2.offers.map(o=>[o.holdId,o.day]));console.log('reverse stores: days changed',offers.filter(o=>m[o.holdId]!==o.day).length,'of',offers.length);
{const t=[];globalThis.sendText=(h)=>t.push(h.holdId);planBookings(d.holds,d.arrivals,d.capacity,d.booked);planBookings(d.holds,d.arrivals,d.capacity,d.booked);console.log('two runs texts',t.length)}
{const c=d.capacity.map(c=>({...c,openCertifiedHours:String(c.openCertifiedHours)}));for(const [n,a,cc] of [['raw kits',d.rawArrivals,d.capacity],['raw hours',d.arrivals,c],['raw both',d.rawArrivals,c]])console.log(n,run(d.holds,a,cc).offers.length)}
console.log('one message:',texts[0]);
// earliest holds without offer per store
