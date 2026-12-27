#!/usr/bin/env python3
"""Harborline weekly recall planner. Writes a plan and message drafts. Sends nothing."""
import argparse
import csv
import json
import math
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
JOB_HOURS = 2.8
COLUMNS = {
    "holds.csv": "hold_id,vin_id,store,said_yes_date,risk_tier,phone_ok,sms_opt_in,"
                 "do_not_contact,needs_loaner,ok_other_store,preferred_days",
    "arrivals.csv": "store,kits_on_shipping_notice,counted_on_hand_before",  # counted_after_truck is optional
    "booked.csv": "appt_id,store,day,vin_id",
    "week_capacity.csv": "store,day,open_certified_hours,loaners_free"}
# Allowed values for these holds columns, strictest first (rule 1).
STRICT = {"risk_tier": ["A", "B"], "phone_ok": ["N", "Y"], "sms_opt_in": ["no", "unknown", "yes"],
          "do_not_contact": ["Y", "N"], "needs_loaner": ["Y", "N"], "ok_other_store": ["N", "unknown", "Y"]}
COUNT_FIRST = ("Do not send an offer until the truck is counted at the store its kit comes from (see kit from). "
               "If the count is short, fill in counted_after_truck and run again.")

# ---- Reading the files. Anything odd stops the run with a plain message. ----

def fail(msg):
    sys.exit(f"ERROR: {msg}")  # exit code 1

def read_csv(folder, name):
    path = Path(folder) / name
    try:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            reader.fieldnames = [h.strip() for h in reader.fieldnames or []]
            missing = [h for h in COLUMNS[name].split(",") if h not in reader.fieldnames]
            if missing:
                fail(f"{name} is missing column(s): {', '.join(missing)}")
            rows = []
            for row in reader:
                if None in row or None in row.values():
                    fail(f"{name} line {reader.line_num}: wrong number of fields")
                rows.append({k: v.strip() for k, v in row.items()})
            return rows
    except (OSError, UnicodeError, csv.Error) as e:
        fail(f"cannot read {path}: {e}")

def number(text, what, kind=int):
    try:
        value = kind(text)
    except ValueError:
        value = -1
    if not math.isfinite(value) or value < 0:
        fail(f"{what}: bad number '{text}'")
    return value

def check(value, allowed, what):
    if value not in allowed:
        fail(f"{what}: unknown value '{value}'")
    return value

def to_date(text, what):
    try:
        return date.fromisoformat(text)
    except ValueError:
        fail(f"{what}: bad date '{text}'")

def load(folder):
    data = {name: read_csv(folder, name) for name in COLUMNS}
    stores = {}
    for r in data["arrivals.csv"]:
        if not r["store"] or r["store"] in stores:
            fail(f"arrivals.csv: blank or repeated store '{r['store']}'")
        on_hand = number(r["counted_on_hand_before"], "arrivals.csv counted_on_hand_before")
        on_notice = number(r["kits_on_shipping_notice"], "arrivals.csv kits_on_shipping_notice")
        count = r.get("counted_after_truck", "")  # rule 4: a real count replaces on hand + notice
        kits = number(count, "arrivals.csv counted_after_truck") if count else on_hand + on_notice
        stores[r["store"]] = {"on_hand": on_hand, "on_notice": on_notice, "counted": bool(count), "kits": kits}
    capacity = {}
    for r in data["week_capacity.csv"]:
        key = check(r["store"], stores, "week_capacity.csv store"), check(r["day"], DAYS, "week_capacity.csv day")
        if key in capacity:
            fail(f"week_capacity.csv: {key[0]} {key[1]} appears twice")
        capacity[key] = (number(r["open_certified_hours"], "week_capacity.csv open_certified_hours", float),
                         number(r["loaners_free"], "week_capacity.csv loaners_free"))
    for r in data["booked.csv"]:
        check(r["store"], stores, "booked.csv store")
        check(r["day"], DAYS, "booked.csv day")
    seen = set()
    for r in data["holds.csv"]:
        who = f"holds.csv {r['hold_id']}"
        if not r["hold_id"] or not r["vin_id"] or r["hold_id"] in seen:
            fail(f"{who}: blank or repeated hold_id, or blank vin_id")
        seen.add(r["hold_id"])
        check(r["store"], stores, f"{who} store")
        for col, allowed in STRICT.items():
            check(r[col], allowed, f"{who} {col}")
        r["said_yes_date"] = to_date(r["said_yes_date"], f"{who} said_yes_date").isoformat()
        days = DAYS if r["preferred_days"] == "any" else r["preferred_days"].split(",")
        r["days"] = {check(d.strip(), DAYS, f"{who} preferred_days") for d in days}
    return data["holds.csv"], stores, data["booked.csv"], capacity

# ---- The rules. Numbers match SPEC.md. ----

def clean(holds, booked, flags):
    """Rule 1: drop cars already booked, merge holds for the same car."""
    booked_vins = {b["vin_id"] for b in booked}
    by_vin = {}
    for h in holds:
        by_vin.setdefault(h["vin_id"], []).append(h)
    customers = []
    for vin, rows in by_vin.items():
        rows.sort(key=lambda r: (r["said_yes_date"], r["hold_id"]))
        ids = [r["hold_id"] for r in rows]
        if vin in booked_vins:
            flags.append({"hold_ids": ids, "issue": f"{vin} already booked, hold dropped"})
            continue
        c = dict(rows[0])  # the earliest hold gives the hold_id, store and date
        for col, order in STRICT.items():  # the strictest value wins
            c[col] = min((r[col] for r in rows), key=order.index)
        c["days"] = set.intersection(*(r["days"] for r in rows))
        if len(rows) > 1:
            no_day = "" if c["days"] else "; no preferred day in common"
            flags.append({"hold_ids": ids, "issue": f"{vin}: {len(rows)} holds merged into {ids[0]}{no_day}"})
        c["home_store"] = c["store"]
        c["channel"], c["reason"] = channel(c)
        customers.append(c)
    return customers

def channel(c):
    """Rule 2: how to reach the customer, and the reason if we cannot."""
    if c["do_not_contact"] == "Y":
        return "none", "do_not_contact"
    if c["phone_ok"] == "N":
        return "none", "no_working_phone"
    return ("text" if c["sms_opt_in"] == "yes" else "call"), ""

def pick(c, keys):
    return {k: c[k] for k in keys.split(",")}

def place(queue, free, slots, loaners, offers, keep_own):
    """Rule 7: one walk down the queue. keep_own: a store only gives away kits it has no slots for."""
    def slots_left(store):
        return sum(slots[store, d] for d in DAYS)

    for c in queue:
        if c["hold_id"] in offers:
            continue
        home, loaner = c["home_store"], c["needs_loaner"] == "Y"
        candidates = [home]
        if c["ok_other_store"] == "Y":
            candidates += sorted((s for s in free if s != home), key=slots_left, reverse=True)
        for store in candidates:
            day = next((d for d in DAYS if d in c["days"] and slots[store, d] > 0
                        and (not loaner or loaners[store, d] > 0)), None)  # rule 6: loaner that day
            if day is None:
                continue
            source = store
            if free[store] == 0:  # no kit here, so look for a spare one elsewhere
                spare = {s: free[s] - (slots_left(s) if keep_own else 0) for s in free if s != store}
                source = max(spare, key=spare.get, default=None)  # a tie goes to arrivals.csv order
                if source is None or spare[source] <= 0:
                    continue
            free[source] -= 1
            slots[store, day] -= 1
            loaners[store, day] -= loaner
            offers[c["hold_id"]] = {
                "order": len(offers) + 1, **pick(c, "hold_id,vin_id,risk_tier,said_yes_date,home_store"),
                "offer_store": store, "day": day, "channel": c["channel"], "needs_loaner": loaner,
                "kit_from": source}
            break

def build(folder, today, week_of, include_today):
    holds, stores, booked, capacity = load(folder)
    flags = []
    customers = clean(holds, booked, flags)  # rule 1
    customers.sort(key=lambda c: (c["risk_tier"], c["said_yes_date"], c["hold_id"]))  # rule 3
    queue = [c for c in customers if c["channel"] != "none"]  # rule 2
    kits, short = [], {}
    for name, s in stores.items():  # rule 4
        jobs = sum(b["store"] == name for b in booked)
        left = s["kits"] - jobs
        if left < 0:
            flags.append({"hold_ids": [], "issue": f"{name} is short {-left} kit(s) for jobs already booked"})
            short[name] = -left
        kits.append({"store": name, "on_hand": s["on_hand"], "on_notice": s["on_notice"], "booked": jobs,
                     "free": max(left, 0), "counted": s["counted"]})
    first = DAYS.index(today) + (0 if include_today else 1)  # rule 5
    slots, loaners = {}, {}
    for store in stores:
        for i, day in enumerate(DAYS):
            hours, cars = capacity.get((store, day), (0, 0))
            slots[store, day] = int(hours / JOB_HOURS + 1e-9) if i >= first else 0  # rule 5
            loaners[store, day] = cars  # rule 6
    free = {k["store"]: k["free"] for k in kits}
    offers, moves = {}, Counter()
    for store, n in short.items():  # rule 4: booked jobs come first, cover them from the fullest store
        for _ in range(n):
            source = max(free, key=free.get)
            if free[source] > 0:
                free[source] -= 1
                moves[source, store] += 1
    place(queue, free, slots, loaners, offers, keep_own=True)   # rule 7, first walk
    place(queue, free, slots, loaners, offers, keep_own=False)  # rule 7, second walk
    moves.update((o["kit_from"], o["offer_store"]) for o in offers.values() if o["kit_from"] != o["offer_store"])
    plan = {
        "run_day": today, "first_offer_day": DAYS[first] if first < len(DAYS) else None,
        "week_of": week_of.isoformat(), "kits": kits, "offers": list(offers.values()),
        "kit_moves": [{"from": a, "to": b, "kits": n} for (a, b), n in sorted(moves.items())],
        "waiting": [pick(c, "hold_id,vin_id,risk_tier,said_yes_date,home_store,channel")
                    for c in queue if c["hold_id"] not in offers],  # rule 8
        "no_contact": [pick(c, "hold_id,vin_id,home_store,reason") for c in customers if c["channel"] == "none"],
        "flags": flags,
        "totals": {"booked": len(booked), "offers": len(offers), "max_installs": len(booked) + len(offers),
                   "kits_unused": sum(free.values())}}
    return plan, {c["hold_id"]: c for c in customers}

# ---- Writing the drafts and the plan. ----

def nice_date(plan, day):
    d = date.fromisoformat(plan["week_of"]) + timedelta(DAYS.index(day))
    return f"{day} {d:%b} {d.day}"

def offer_words(plan, o):
    store, home, when = o["offer_store"], o["home_store"], nice_date(plan, o["day"])
    away = f", about half an hour from {home}, where we can fit you in sooner" if store != home else ""
    loaner = " A loaner car is held for you." if o["needs_loaner"] else ""
    facts = ("we have your Calder fuel pump recall part and one is set aside for you. "
             f"We can do the repair {when} at {store}{away}. It takes about 3 hours.{loaner}")
    text = (f"Harborline {store}: {facts} Reply YES and we will confirm a drop-off time with you, or NO to keep "
            "your place for another day. You are not booked until you confirm. We hold this until 5 pm today. "
            "Reply STOP to opt out.")
    script = (f'Say: "This is Harborline {store}. We have {facts[8:]} Does that day work for you?" '
              "If yes: agree a drop-off time with them. If no: they keep their place for another day. "
              "Hold this slot until 5 pm today.")
    return text, script

def waiting_words(w):
    facts = ("still on our list for the Calder fuel pump recall and you keep your place. "
             "We do not have a part and a day for you this week. You are not booked.")
    return (f"Harborline {w['home_store']}: you are {facts} We will text you again next Monday with where you "
            "stand. Reply STOP to opt out.",
            f'Say: "This is Harborline {w['home_store']}. You are {facts} We will be in touch again next Monday."')

def messages(plan, customers):
    """Rows for texts.csv and call_list.csv."""
    texts, calls = [], []
    drafts = [("offer", o, offer_words(plan, o)) for o in plan["offers"]]
    drafts += [("waiting", w, waiting_words(w)) for w in plan["waiting"]]
    for kind, item, (text, script) in drafts:
        row = {"hold_id": item["hold_id"], "vin_id": item["vin_id"], "type": kind}
        if item["channel"] == "text":
            texts.append({**row, "message": text})
            continue
        if customers[item["hold_id"]]["sms_opt_in"] == "unknown":
            script += ' Ask for text opt-in: "Can we text you about this recall?"'
        if customers[item["hold_id"]]["ok_other_store"] == "unknown":
            script += ' Ask if another Harborline store is OK.'
        calls.append({**row, "order": item.get("order", ""), "script": script})
    return texts, calls

def table(head, rows):
    if not rows:
        return "none"
    cells = [head.split(",")] + [[str(v) for v in r] for r in rows]
    widths = [max(map(len, column)) for column in zip(*cells)]
    return "\n".join("  ".join(v.ljust(w) for v, w in zip(r, widths)).rstrip() for r in cells)

def plan_text(plan):
    def offer_table(rows):
        return table("#,hold,tier,said yes,home -> offer store,day,by,loaner,kit from",
                     [[o["order"], o["hold_id"], o["risk_tier"], o["said_yes_date"],
                       f"{o['home_store']} -> {o['offer_store']}", nice_date(plan, o["day"]), o["channel"],
                       "yes" if o["needs_loaner"] else "no", o["kit_from"]] for o in rows])
    short = [f"WARNING: {f['issue'].upper()}" for f in plan["flags"] if not f["hold_ids"]]  # rule 4
    counts = [f"{k['store']}: " + ("counted from the truck (replaces on hand + on notice)" if k["counted"] else
              "NOT COUNTED, number is only from the shipping notice") for k in plan["kits"]]
    moved = [o for o in plan["offers"] if o["home_store"] != o["offer_store"]]
    t = plan["totals"]
    return "\n\n".join([
        f"Recall plan, week of {plan['week_of']} (run {plan['run_day']})", *short,
        "TRUCK COUNT\n" + "\n".join(counts + [COUNT_FIRST]),
        "KITS\n" + table("store,on hand,on notice,booked,free", [list(k.values())[:5] for k in plan["kits"]]),
        "KIT MOVES\n" + table("from,to,kits", [m.values() for m in plan["kit_moves"]]),
        "OFFERS (an offer is not a booking)\n" + offer_table(plan["offers"]),
        "CUSTOMERS MOVED BETWEEN STORES\n" + offer_table(moved),
        "WAITING LIST\n" + table("hold,tier,said yes,home store,by", [
            pick(w, "hold_id,risk_tier,said_yes_date,home_store,channel").values() for w in plan["waiting"]]),
        "DO NOT CONTACT / NO PHONE\n" + table("hold,home store,reason", [
            pick(n, "hold_id,home_store,reason").values() for n in plan["no_contact"]]),
        "FLAGS\n" + table("holds,issue", [[", ".join(f["hold_ids"]), f["issue"]] for f in plan["flags"]]),
        f"TOTALS\nAlready booked: {t['booked']}\n{t['offers']} offers\nAt most {t['max_installs']} installed if "
        f"every offer is accepted and shows (booked jobs included)\nKits unused: {t['kits_unused']}"]) + "\n"

def write_csv(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields.split(","))
        writer.writeheader()
        writer.writerows(rows)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder")
    ap.add_argument("--today", required=True)
    ap.add_argument("--week-of", required=True)
    ap.add_argument("--include-today", action="store_true")
    args = ap.parse_args()
    check(args.today, DAYS, "--today")
    week_of = to_date(args.week_of, "--week-of")
    if week_of.weekday() != 0:
        fail(f"The week-of date must be a Monday, got {args.week_of}")
    plan, customers = build(args.folder, args.today, week_of, args.include_today)
    texts, calls = messages(plan, customers)
    out = Path("out")
    out.mkdir(exist_ok=True)
    (out / "plan.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    (out / "plan.md").write_text(plan_text(plan), encoding="utf-8")
    write_csv(out / "texts.csv", "hold_id,vin_id,type,message", texts)
    write_csv(out / "call_list.csv", "hold_id,vin_id,type,order,script", calls)
    print(plan_text(plan))
    (out / "plan.html").unlink(missing_ok=True)  # never leave last week's page behind
    try:
        from render import render
    except ImportError:
        print("Note: render.py not found, so plan.html was skipped.")
    else:
        (out / "plan.html").write_text(render(plan), encoding="utf-8")

if __name__ == "__main__":
    main()
