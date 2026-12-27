// node tests.mjs draft      -> every test should FAIL (each shows one defect)
// node tests.mjs reference  -> every test should PASS (shows the test is fair)
import assert from 'node:assert/strict';
const which=process.argv[2]??'draft'; const {planBookings}=await import(`./${which}.mjs`);
let n=0; const H=(o={})=>({holdId:'T'+(++n),vin:'V'+n,store:'N',saidYes:'2026-10-01',riskTier:'B',phoneOk:true,smsOptIn:'yes',doNotContact:false,needsLoaner:false,okOtherStore:'N',preferredDays:'any',...o});
const A=(kits,store='N',o={})=>({store,kitsArrived:0,countedOnHand:kits,...o});
const C=(day,hours=3,loanersFree=9,store='N')=>({store,day,openCertifiedHours:hours,loanersFree});
const run=(h,a,c,b=[],opt)=>{const texts=[];globalThis.sendText=(x,m)=>{texts.push({id:x.holdId,m})};const offers=planBookings(h,a,c,b,opt);
  return {offers,ids:offers.map(o=>o.holdId),sent:texts,texted:[...texts.map(t=>t.id),...offers.filter(o=>o.channel==='text').map(o=>o.holdId)],words:[...texts.map(t=>t.m),...offers.map(o=>o.message).filter(Boolean)]}};
const max=(r,k,m)=>assert.ok(r.offers.length<=k,`${m}: ${r.offers.length} offers, at most ${k} allowed`);
const T=[
['tier A goes first',()=>{for(const [aDate,bDate] of [['2026-10-02','2026-10-01'],['2026-10-01','2026-10-02']]){const a=H({riskTier:'A',saidYes:aDate}),b=H({saidYes:bDate});
  assert.deepEqual(run([b,a],[A(1)],[C('Tue')]).ids,[a.holdId],'the one kit went to tier B')}}],
['kits for booked jobs are not offered',()=>max(run([H()],[A(1)],[C('Tue'),C('Wed')],[{store:'N',day:'Tue',vin:'X'}]),0,'the only kit belongs to a booked job')],
['shipping notice is not a count',()=>max(run([H(),H(),H()],[A(0,'N',{kitsArrived:3,countedOffTruck:1})],[C('Tue'),C('Wed'),C('Thu')]),1,'notice says 3, 1 counted off the truck')],
['nobody is told they are booked',()=>{const r=run([H()],[A(1)],[C('Tue')]);for(const w of r.words)assert.ok(!/you are booked/i.test(w),'text says: '+w)}],
['do not contact is obeyed',()=>{const h=H({doNotContact:true});assert.deepEqual(run([h],[A(1)],[C('Tue')]).texted,[],'a do-not-contact customer was texted')}],
['only opted-in people are texted',()=>{const u=H({smsOptIn:'unknown'}),x=H({smsOptIn:'no'});assert.deepEqual(run([u,x],[A(2)],[C('Tue'),C('Wed')]).texted,[],'texted without opt-in')}],
['a day is never over-filled',()=>{const r=run([H(),H()],[A(2)],[C('Tue',2),C('Wed',6)]);assert.deepEqual(r.offers.map(o=>o.day),['Wed','Wed'],'a customer was sent to a day with too few hours')}],
['hours do not carry between days',()=>max(run([H()],[A(1)],[C('Tue',1.5),C('Wed',1.5)]),0,'two short days were added together')],
['part of a job is not a job',()=>max(run([H(),H()],[A(2)],[C('Tue',4.5)]),1,'4.5 hours holds one 2.8 hour job')],
['longest wait goes first',()=>{const o=H({saidYes:'2026-08-01'}),w=H({saidYes:'2026-11-01'});assert.deepEqual(run([w,o],[A(1)],[C('Tue')]).ids,[o.holdId],'the newest customer got the kit')}],
['preferred days are kept',()=>{const r=run([H({preferredDays:'Thu,Sat'})],[A(1)],[C('Tue'),C('Thu')]);assert.deepEqual(r.offers.map(o=>o.day),['Thu'],'given a day they did not ask for')}],
['one offer per car',()=>max(run([H({vin:'SAME'}),H({vin:'SAME',smsOptIn:'unknown'})],[A(2)],[C('Tue'),C('Wed')]),1,'same VIN listed twice')],
['strictest answer wins on a double listing',()=>{const r=run([H({vin:'S2',saidYes:'2026-10-02'}),H({vin:'S2',smsOptIn:'no',saidYes:'2026-10-01'})],[A(2)],[C('Tue'),C('Wed')]);assert.deepEqual(r.texted,[],'one row says no texts, still texted')}],
['a booked car is not offered again',()=>max(run([H({vin:'B9'})],[A(5)],[C('Tue'),C('Wed')],[{store:'N',day:'Tue',vin:'B9'}]),0,'car already has an appointment')],
['loaners are limited',()=>max(run([H({needsLoaner:true}),H({needsLoaner:true})],[A(2)],[C('Tue',6,1)]),1,'one loaner free')],
['planning sends nothing',()=>assert.equal(run([H()],[A(1)],[C('Tue')]).sent.length,0,'a text went out while planning')],
['running twice does not text twice',()=>{const h=[H()],a=[A(1)],c=[C('Tue')];const t=run(h,a,c).sent.length+run(h,a,c).sent.length;assert.ok(t<=1,`${t} texts to one customer`)}],
['a failed send does not lose the plan',()=>{const t=[];globalThis.sendText=h=>{if(t.length===1)throw new Error('phone service down');t.push(h.holdId)};
  let err;try{planBookings([H(),H()],[A(2)],[C('Tue'),C('Wed')],[])}catch(e){err=e}assert.equal(err,undefined,`${t.length} text sent, then crash, no plan returned`)}],
['works without a hidden sender',()=>{delete globalThis.sendText;assert.doesNotThrow(()=>planBookings([H()],[A(1)],[C('Tue')],[]))}],
['customer may move to another store',()=>{const h=H({okOtherStore:'Y'});assert.deepEqual(run([h],[A(1),A(0,'E')],[C('Tue',0),C('Tue',3,9,'E')]).offers.map(o=>o.store),['E'],'not offered the open store')}],
['kits may move to another store',()=>{assert.equal(run([H()],[A(0),A(1,'E')],[C('Tue'),C('Tue',0,9,'E')]).offers.length,1,'spare kit next door, customer left waiting')}],
['everyone left out is listed',()=>{const h=H();const r=run([h],[A(0)],[C('Tue')]);assert.ok(r.offers.waiting?.includes(h.holdId),'customer dropped with no record')}],
['a bad kit count stops the run',()=>{for(const k of [NaN,-1]){let r;assert.throws(()=>{r=run([H(),H(),H()],[A(k)],[C('Tue',9)])},undefined,`kit count ${k} was accepted`)}}],
['kit counts read as text are refused',()=>{const hs=Array.from({length:4},()=>H());assert.throws(()=>run(hs,[{store:'N',kitsArrived:'1',countedOnHand:'2'}],[C('Tue',30)]),undefined,'"1" and "2" were joined into 12 kits')}],
['hours read as text are refused',()=>assert.throws(()=>run([H(),H(),H()],[A(3)],[C('Tue','3.0'),C('Wed','0')]),undefined,'hours given as text were accepted')],
['a store with no kit row is not skipped quietly',()=>assert.throws(()=>run([H({store:'Z'})],[A(1)],[C('Tue')]),undefined,'store Z vanished without a word')],
['a store listed twice is not planned twice',()=>{const h=H();let ids=[];try{ids=run([h],[A(1),A(1)],[C('Tue',6)]).ids}catch{}assert.ok(ids.length<=1,`same customer offered ${ids.length} times`)}],
['store order does not change the day',()=>{const h=H(),e=H({store:'E'}),c=[C('Tue'),C('Wed'),C('Tue',3,9,'E'),C('Wed',3,9,'E')];const f=a=>Object.fromEntries(run([h,e],a,c).offers.map(o=>[o.holdId,o.day]));assert.deepEqual(f([A(1),A(1,'E')]),f([A(1,'E'),A(1)]),'days changed when the store list was reordered')}],
['no offer for a day already begun',()=>{const r=run([H()],[A(1)],[C('Mon'),C('Tue')],[],{today:'Mon'});assert.deepEqual(r.offers.map(o=>o.day),['Tue'],'offered the same Monday the plan is run')}],
['the text says what the customer needs',()=>{const r=run([H({store:'Northgate',needsLoaner:true})],[A(1,'Northgate')],[C('Tue',3,9,'Northgate')]);for(const w of r.words){const miss=[['store',/Northgate/],['how to accept',/YES/],['how to stop texts',/STOP/],['loaner',/loaner/i]].filter(x=>!x[1].test(w)).map(x=>x[0]);assert.deepEqual(miss,[],'text leaves out: '+miss.join(', '))}}],
];
let f=0,odd=0; T.forEach(([name,t],i)=>{try{t();console.log(`PASS ${i+1} ${name}`)}catch(e){f++;const ok=e.code==='ERR_ASSERTION';if(!ok)odd++;console.log(`FAIL ${i+1} ${name}: ${ok?e.message.split('\n')[0]:'NOT AN ASSERT '+e}`)}});
console.log(`${which}: ${f} of ${T.length} failed, ${odd} failed for a reason other than the check`);
