import {planBookings} from './draft.mjs'; import * as d from './load.mjs'; globalThis.sendText=()=>{};
const o=planBookings(d.holds,d.arrivals,d.capacity,d.booked),ids=new Set(o.map(x=>x.holdId)),bv=new Set(d.booked.map(b=>b.vin));
const got=d.holds.filter(h=>ids.has(h.holdId)); const first=got.map(h=>h.saidYes).sort()[0];
console.log('earliest offered',first,'| oldest hold',[...d.holds].sort((a,b)=>a.saidYes.localeCompare(b.saidYes))[0].holdId,'| loaner texts',got.filter(h=>h.needsLoaner).length);
const older=d.holds.filter(h=>!ids.has(h.holdId)&&h.phoneOk&&!h.doNotContact&&!bv.has(h.vin)&&h.saidYes<first);console.log('reachable, waiting longer than every offer',older.length,'rows',new Set(older.map(h=>h.vin)).size,'cars; tier A in all',d.holds.filter(h=>h.riskTier==='A').length);
