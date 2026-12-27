// planBookings.ts
// First draft from an AI assistant. Not reviewed.

type Hold = {
  holdId: string; vin: string; store: string; saidYes: string; // ISO date
  riskTier: 'A' | 'B'; phoneOk: boolean; smsOptIn: 'yes' | 'no' | 'unknown';
  doNotContact: boolean; needsLoaner: boolean;
};
type Arrival  = { store: string; kitsArrived: number; countedOnHand: number };
type Capacity = { store: string; day: string; openCertifiedHours: number; loanersFree: number };
type Booked   = { store: string; day: string; vin: string };

const JOB_HOURS = 2.8;

export function planBookings(holds: Hold[], arrivals: Arrival[], capacity: Capacity[], booked: Booked[]) {
  const offers: { holdId: string; store: string; day: string }[] = [];

  for (const a of arrivals) {
    let kits = a.kitsArrived + a.countedOnHand;

    const queue = holds
      .filter(h => h.store === a.store && h.phoneOk)
      .sort((x, y) => y.saidYes.localeCompare(x.saidYes));

    const days = capacity.filter(c => c.store === a.store);
    const hours = days.reduce((sum, d) => sum + d.openCertifiedHours, 0);
    let slots = Math.round(hours / JOB_HOURS);

    for (const h of queue) {
      if (kits === 0 || slots === 0) break;
      const day = days[offers.length % days.length].day;
      offers.push({ holdId: h.holdId, store: a.store, day });
      sendText(h, 'Good news! Your recall part is in. You are booked for ' + day + '.');
      kits--;
      slots--;
    }
  }
  return offers;
}
