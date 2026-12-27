# Harborline weekly recall planner

It reads four lists: who is waiting, what parts came in, what is already booked, and open bay time.
It works out who should get an offer this week, at which store and on which day.
It writes the plan, the draft texts and the call scripts. A person checks them and sends them.

## How to run it next Monday

Easiest: open the page (index.html, hosted from this repo). Pick your job. Parts and Calls also ask for your name; Service and Overview only show things, so they don't. The four buttons at the top switch views:

- Parts: type the kit count for each store (it saves by itself), then tick off the kits to move today.
- Calls: one card per customer, with the message to copy and buttons for what they said.
- Service: one store, day by day. What is already booked, who said yes, and what room is left.
- Overview: the whole week in plain numbers, for all the stores.

Views keep each job's screen separate. They are not logins. Everything is saved in this browser only, so people on other computers won't see each other's work until this is connected to your systems.

Whoever starts Monday loads the four new files once, under More: "Start the week: use new files". The page runs the same planner.py in the browser. Nothing leaves the computer.

Or from a command line:

1. Put the four new files in `data/`: holds.csv, arrivals.csv, booked.csv and week_capacity.csv.
2. Each parts manager unloads the truck and counts every kit in the store, old stock included. Put that number in arrivals.csv, in a column named `counted_after_truck`. Add the column if it is not there. Leave it blank if the truck is not counted yet.
3. Run this command from this folder. Change the date to that Monday.

       python3 planner.py data/ --today Mon --week-of 2026-11-23

4. Read `out/plan.md`. Check the week at the top, then the truck counts, then any warning. `out/plan.html` is the same plan as a page you can print.
5. If a truck is counted later, fill in the number and run the command again before you send that store's offers. If a kit is coming from another store, that store must be counted too.
6. A person sends the texts in `out/texts.csv` and makes the calls in `out/call_list.csv`, in plan order.

If a file has a mistake, the run stops and says what is wrong. The files in `out/` are then still the old ones. Do not use them.

## The rules

1. One car, one customer. Cars already booked come off the list. If a car is listed twice, we keep the earliest date and the strictest answers.
2. We text only people who said yes to texts. Everyone else gets a call. People who said do not contact, or have no working phone, get nothing.
3. Risk tier A goes first. After that, whoever said yes earliest goes first.
4. Booked jobs get their kits first. Only what is left can be offered. A real truck count replaces the shipping notice.
5. One repair needs 2.8 hours in one day at one store. Leftover hours do not carry to the next day. No offers are for the day of the run.
6. If the customer needs a loaner car, one must be free at that store that day.
7. We try the home store first, on the earliest day that suits the customer. We try another store only if the customer said that is OK. If a store has a bay but no kit, a spare kit can come from another store.
8. Everyone else we can contact goes on the waiting list, keeps their place, and is told so.

## Who did what, and when

Type your name once on the page. A count typed by someone whose job is not Parts says so, for example "Entered by Jasmine (Calls)". Each count, kit move, contact and answer (yes, no, no answer) then shows who did it and when. The page also keeps a contact log, with the drop-off time when a customer agreed one. It is under More: "Download the contact log" saves contact_log.csv.

This log is saved in this browser only. Someone on another computer won't see it. Download it at the end of the day.

There are no accounts and no server, and it is not connected to the dealership's own systems yet. For each car number, the log holds who made contact, when and how (text or call). Matched with closed repair orders, that is proof of contact.

## What it does not do

- It does not send anything.
- It does not book anything. An offer is not a booking.
- It never drafts a message to a do-not-contact person.

## How to run the tests

    python3 test_planner.py
    python3 test_render.py

The second one checks the page. Run the planner once before it.
