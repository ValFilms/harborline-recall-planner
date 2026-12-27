# Harborline weekly recall planner: spec

One script, Python 3 standard library only. Run every Monday morning after the
shipping notices are in:

    python3 planner.py data/ --today Mon --week-of 2026-11-16

It reads four CSVs from the folder and writes `out/plan.md`, `out/plan.json`,
`out/texts.csv` and `out/call_list.csv`. It also writes `out/plan.html` using
`render(plan)` from render.py. If render.py is missing it prints a one-line
note and skips the page. It sends nothing. A person sends.

## Inputs (exact headers)
- holds.csv: hold_id,vin_id,store,said_yes_date,risk_tier,phone_ok,sms_opt_in,do_not_contact,needs_loaner,ok_other_store,preferred_days
- arrivals.csv: store,kits_on_shipping_notice,counted_on_hand_before
  and an optional 4th column, counted_after_truck: every kit in the store
  after the truck is unloaded, old stock included. Blank means not counted yet.
- booked.csv: appt_id,store,day,vin_id
- week_capacity.csv: store,day,open_certified_hours,loaners_free

Days are Mon..Sat. Fail loudly (exit 1, plain message) on a missing file,
missing column, unknown store or day, or bad number. Never guess.
A store and day with no row in week_capacity.csv counts as closed.

## Rules, in order

1. Clean the holds.
   - A hold whose VIN is in booked.csv is dropped (already booked). Flag it.
   - Holds with the same VIN are merged into one customer. Earliest
     said_yes_date wins. Everything else takes the strictest value:
     risk_tier A over B; phone_ok N over Y; sms_opt_in no over unknown over yes;
     do_not_contact Y over N; needs_loaner Y over N; ok_other_store N over
     unknown over Y; preferred_days = days common to all records ("any" is
     neutral). The merged customer keeps the hold_id and store of the earliest
     record (tie: lowest hold_id). Flag every merge.
2. Channel.
   - do_not_contact Y: channel `none`, reason `do_not_contact`. Never planned.
   - else phone_ok not Y: channel `none`, reason `no_working_phone`. Never planned.
   - else sms_opt_in == yes: `text`. Anything else (no, unknown): `call`.
3. Queue order, group wide: risk_tier A first, then earliest said_yes_date,
   then hold_id.
4. Kits. Per store: kits = counted_after_truck if it is filled in. Otherwise
   kits = counted_on_hand_before + kits_on_shipping_notice, and the store is
   marked not counted. free = kits - booked appointments at that store.
   If free is negative, treat it as 0, print a loud line at the top of plan.md
   naming the store and how many kits short, and add an entry to flags.
5. Slots. Per store and day: floor(open_certified_hours / 2.8). Hours never
   carry over between days. Days before the first offer day have 0 slots.
   First offer day = the day after --today (run Monday, first offer day is
   Tuesday). A flag --include-today turns that off.
6. Loaners. A customer with needs_loaner Y uses one of loaners_free for that
   store and day. No loaner free that day, no offer that day.
7. Placing. Walk the queue once in order. For each customer:
   - Candidate stores: home store first. Only if ok_other_store == Y, then the
     other stores, most remaining slots first (tie: file order in arrivals.csv).
   - In a candidate store, take the earliest day that is in the customer's
     preferred days, has a slot, and has a loaner if needed. No such day, try
     the next candidate store.
   - Kit for that store: a free kit at that store if there is one. Otherwise a
     kit moved from another store with surplus, where surplus = that store's
     free kits minus its remaining slots this week, and must be above 0.
     Take from the largest surplus (tie: file order). No kit, try the next
     candidate store.
   - On success: one kit, one slot, and one loaner if needed are used up, and
     the customer gets an offer with the next order number.
   Then walk the queue a second time for customers still without an offer,
   same steps, but any store's leftover free kit may move (surplus rule off).
8. Everyone contactable without an offer goes on the waiting list, in queue order.

## plan.json (exact keys)
    {"run_day","first_offer_day","week_of",
     "kits":[{"store","on_hand","on_notice","booked","free","counted"(bool)}],
     "offers":[{"order","hold_id","vin_id","risk_tier","said_yes_date","home_store","offer_store","day","channel","needs_loaner"(bool),"kit_from"}],
     "kit_moves":[{"from","to","kits"}],          sorted by from, to
     "waiting":[{"hold_id","vin_id","risk_tier","said_yes_date","home_store","channel"}],
     "no_contact":[{"hold_id","vin_id","home_store","reason"}],   queue order
     "flags":[{"hold_ids"(list, empty for a store short of kits),"issue"}],
     "totals":{"booked","offers","max_installs","kits_unused"}}

## plan.md
Plain text a store manager can read. Near the top, for each store, it says
whether the kit count is from the truck or only from the shipping notice, then:
"Do not send an offer until the truck is counted at the store its kit comes from (see kit from). If the count is short, fill in counted_after_truck and run again."
Then: kits table,
kit moves, offers in order (order, hold, tier, said yes, home store -> offer
store, day and date, text or call, loaner), customers moved between stores,
waiting list, no-contact list, flags, totals. Totals must say "offers" and
"at most N installed if every offer is accepted and shows". An offer is not
a booking.

## texts.csv and call_list.csv
texts.csv: hold_id,vin_id,type(offer|waiting),message. Only channel `text`.
call_list.csv: hold_id,vin_id,type(offer|waiting),order,script. Only channel `call`.
Nobody with channel `none` appears in either file.

Offer text (cross-store adds the bracket part; loaner adds its sentence):
"Harborline {offer_store}: we have your Calder fuel pump recall part and one is set aside for you. We can do the repair {day} {date} at {offer_store}[, about half an hour from {home_store}, where we can fit you in sooner]. It takes about 3 hours. [A loaner car is held for you.] Reply YES and we will confirm a drop-off time with you, or NO to keep your place for another day. You are not booked until you confirm. We hold this until 5 pm today. Reply STOP to opt out."

Waiting text:
"Harborline {home_store}: you are still on our list for the Calder fuel pump recall and you keep your place. We do not have a part and a day for you this week. You are not booked. We will text you again next Monday with where you stand. Reply STOP to opt out."

Call script, offer: same facts as the offer text. Only when sms_opt_in is unknown, add "Ask for text opt-in." (never when it is no). Only when ok_other_store is unknown, add "Ask if another Harborline store is OK."
Call script, waiting: same facts as the waiting text plus the same two asks under the same conditions.

## Keep it small
No classes needed, no dependencies, about 250 to 300 lines. Every rule above
should be findable in the code by its number in a comment.
