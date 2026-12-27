# Review of planBookings.ts

Verdict: do not use this draft with customers. It has 23 defects. Each one is shown by at least one failing test.

How this was checked: the types were removed by a tool, so no logic was retyped. The draft ran on the four real files with a fake text sender. No real text was sent. All 30 tests fail on the draft. All 30 pass on a small stand-in that follows the rules, so the tests are fair.

Two things to know about the numbers. The files give kits on the shipping notice, not kits counted off the truck, so the draft was given the notice numbers. Open hours are taken as hours left after the jobs already booked. If they are not, the overfilled days are worse than shown.

Run the tests: `node draft_review/tests.mjs draft`
Run the real data: `node draft_review/measure.mjs`

## Defects, worst for the customer first

1. **Cars told to park outside do not go first.**
   - Wrong: the risk tier is never read. 3 of 8 tier A customers got nothing (H001, H002, H028), while 14 texts went to tier B.
   - Hurts: the people most at risk. H002 is tier A and has waited longest of anyone, since August 26.
   - Test 1: one kit, one tier A and one tier B customer. Tier A must get it, whichever said yes first.

2. **It gives away kits that belong to booked jobs.**
   - Wrong: the booked list is passed in and never used. Even if every kit on the notice arrived, it promises 3 too many: Riverside offers 4 with 3 free, Bayview offers 2 with 0 free.
   - Hurts: customers who drive in for a part that is not there, and booked customers whose part was given away.
   - Test 2: one kit and one booked job. There must be no offers.

3. **It treats the shipping notice as kits in the building.**
   - Wrong: it adds the notice number to the shelf count. There is no field for what was counted off the truck. Counting only kits on the shelf, less booked jobs, 2 of the 19 texts have a kit behind them. The other 17 rely on the truck being right.
   - Hurts: anyone told "your part is in" when the box is short or late.
   - Test 3: the notice says 3 and 1 is counted off the truck. There must be at most 1 offer.

4. **It tells people they are booked before they agree.**
   - Wrong: the first message says "You are booked for" a day. All 19 texts say this. Nobody was asked.
   - Hurts: customers who cannot come that day, and the shop that holds a bay for them.
   - Test 4: no message may say "you are booked".

5. **It texts a person who asked for no contact.**
   - Wrong: the do-not-contact mark is never read. 1 text went to H020.
   - Hurts: that customer, and the company, which was told to stop.
   - Test 5: a do-not-contact customer must get nothing.

6. **It texts people who never agreed to texts.**
   - Wrong: the opt-in answer is never read. 6 texts went to people marked unknown: H005, H007, H010, H016, H030, H031. Nobody marked "no" was texted this week, but only by luck.
   - Hurts: those customers. They should get a phone call.
   - Test 6: customers marked "unknown" and "no" must not be texted.

7. **It sends people on days the shop cannot do the job.**
   - Wrong: it adds up the whole week's hours, then deals out days in turn without checking each day. 4 offers have no room. Northgate has 2 offers on Monday and 2 on Tuesday, with room for 1 each day. It has 1 on Saturday with 2.0 hours open. Riverside has 1 on Saturday, when it has no hours at all. For the week, it thinks Northgate can do 8 jobs. It can do 7.
   - Hurts: customers who come in and are sent home. One of them, H016, is tier A.
   - Tests 7 and 8: a short day must get no offer, and two short days must not add up to one job.

8. **The newest customers go first.**
   - Wrong: the sort is backwards. The earliest yes date that got an offer is October 16. 21 reachable listings (20 cars) with an earlier yes got nothing.
   - Hurts: the people who have waited longest. They would fall further behind each week.
   - Test 10: one kit and two customers. The earlier yes must get it.

9. **It ignores the days customers asked for.**
   - Wrong: the draft has no field for preferred days. 6 of 19 were given a day they did not ask for: H004, H006, H007, H009, H025, H031.
   - Hurts: customers who said when they can come.
   - Test 11: a customer who wants Thursday or Saturday must get Thursday, not Tuesday.

10. **It treats one car listed twice as two cars.**
    - Wrong: it never compares VINs. CM-59437 was told Monday (H007) and Tuesday (H009), using 2 kits. The two rows also disagree on texts: one says unknown, one says yes. CM-48867 is listed twice too, with "yes" and "no".
    - Hurts: the owner, who gets two different days, and the customer who loses the second kit.
    - Tests 12 and 13: one car gets one offer, and the stricter answer on texts wins.

11. **It never checks loaner cars.**
    - Wrong: the loaner numbers are never read. 9 texts went to people who need a loaner. No day ran out this week, but only by luck.
    - Hurts: customers left at the shop with no car.
    - Test 15: two people need a loaner and one is free. Only one may be offered that day.

12. **It can offer a second appointment to a car already booked.**
    - Wrong: it does not compare the hold list with the booked list. H023 is already booked at Northgate on Monday. It was missed this week only because newer customers used up the places. Fixing the sort alone could bring this out.
    - Hurts: that customer, and the person who should have had the kit.
    - Test 14: a car on the booked list must get no offer.

13. **The message leaves out what the customer needs.**
    - Wrong: all 19 texts leave out the store, the date, how to say yes or no, how to stop texts, and the loaner. It gives only a day name, such as "Mon". It does not say the job takes about 3 hours.
    - Hurts: every customer who reads it.
    - Test 30: the text must name the store, how to accept, how to stop, and the loaner if one is needed.

14. **It offers the same Monday the plan is run.**
    - Wrong: it does not know what day it is. The plan runs on Monday morning, and 4 people were told Monday: H006, H007, H010, H031. Run later in the week, it would offer days that have passed.
    - Hurts: customers with no time to plan, or with a day already gone.
    - Test 29: a plan run on Monday must start on Tuesday.

15. **It sends texts while it is still planning.**
    - Wrong: there is no way to look at the plan first. Running it twice sends 38 texts, two to each of 19 listings.
    - Hurts: customers who get repeats or mistakes nobody could catch.
    - Tests 16 and 17: planning sends nothing, and a second run sends no repeats.

16. **It can stop halfway with some texts already sent.**
    - Wrong: the send function is not in the file. As written, the draft crashes at its first offer. With a sender added, one failed text ends the run and the plan is lost. It also does not wait to learn whether a text was sent.
    - Hurts: customers told something that no staff member has a record of.
    - Tests 18 and 19: a failed text must not lose the plan, and the planner must run without a sender.

17. **It never moves a customer or a kit between stores.**
    - Wrong: there is no field for "another store is OK", and each store is planned alone. Eastfield has room for 17 jobs and got 5 offers. Northgate has 5 spare kits after its 8 offers and its booked jobs, if the notice is right. 4 Northgate cars whose owners said another store is fine got nothing.
    - Hurts: customers left waiting while parts and bays sit unused.
    - Tests 20 and 21: a willing customer goes to the open store, and a spare kit goes to the store that needs it.

18. **People who get no offer vanish.**
    - Wrong: it returns only the offers. 29 of 48 listings are left out with no list and no reason. That includes 3 with no working phone.
    - Hurts: customers nobody follows up with.
    - Test 22: a customer with no offer must be on a waiting list.

19. **Bad numbers make it promise more, not less.**
    - Wrong: it stops only when kits equal exactly 0. A missing or negative count never hits 0. If numbers come straight from the files as text, "12" and "5" join to make 125. With kits and hours both read that way, it sent 35 texts, not 19.
    - Hurts: customers promised kits that do not exist.
    - Tests 23, 24 and 25: a missing, negative or text number must stop the run with a clear message.

20. **A store listed twice is planned twice.**
    - Wrong: two delivery rows for one store make it go through the same customers again. This week each store has one row, so it did not happen.
    - Hurts: customers who get two texts with two days.
    - Test 27: two rows for one store must not give a customer two offers.

21. **A store missing from the delivery file is skipped without a word.**
    - Wrong: it plans only the stores in that file. A store with no delivery, or a misspelled name, loses all its customers. This did not happen this week.
    - Hurts: every customer at that store, even if it has kits on the shelf.
    - Test 26: a customer at a store with no row must stop the run with a clear message.

22. **It rounds job counts up.**
    - Wrong: 4.5 hours becomes 2 jobs, but only 1 fits. It added no extra offers this week.
    - Hurts: the last customer of the day.
    - Test 9: 4.5 open hours must give at most 1 offer.

23. **A customer's day depends on the order of the stores in the file.**
    - Wrong: the day is picked using the count of offers at all stores so far. Listing the stores in reverse changed the day for all 19 offers.
    - Hurts: customers whose day changes for no reason, and staff who cannot explain it.
    - Test 28: changing the store order must not change anyone's day.

## What the draft does on this week's data

1. It makes 19 offers and sends 19 texts: Northgate 8, Riverside 4, Bayview 2, Eastfield 5. This is with a fake sender. As written, it crashes first.
2. All 19 say "You are booked", and nobody has agreed to a time.
3. 7 of the 19 should not have been texted: 1 asked for no contact and 6 never agreed to texts.
4. It promises 3 kits too many even if the whole shipment arrives, and only 2 of the 19 have a counted kit behind them today.
5. 4 offers are on days with no room, 6 are on days the customer did not ask for, and one car gets two different days.
6. It passes over 3 of 8 tier A customers and 20 reachable cars whose owners waited longer than anyone it texted.
