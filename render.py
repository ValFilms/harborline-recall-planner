#!/usr/bin/env python3
"""Weekly recall plan as one self-contained HTML page: python3 render.py plan.json out.html"""
import json
import sys
from datetime import date, timedelta
from html import escape

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
REASONS = {"no_working_phone": "No working phone number", "do_not_contact": "Asked not to be contacted"}
CSS = """:root{--ink:#1c2630;--soft:#55616d;--rule:#cfd6dc;--accent:#1b5480;--park:#a8231b}
*{box-sizing:border-box} body{margin:0 auto;padding:28px 32px 56px;max-width:1240px;color:var(--ink);background:#fff;
 font:15px/1.45 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;font-variant-numeric:tabular-nums}
h1{font-size:26px;line-height:1.2;margin:0} h3{font-size:15px;margin:22px 0 4px}
h2{font-size:19px;margin:40px 0 4px;color:var(--accent)} p{margin:4px 0 10px;max-width:76ch}
.sums{display:flex;flex-wrap:wrap;margin:20px 0 0;border-block:2px solid var(--accent)}
.sums div{flex:1 1 150px;padding:10px 16px 12px 0;display:flex;flex-direction:column-reverse;justify-content:flex-end}
.sums dd{margin:0;font-size:34px;font-weight:650;line-height:1.15} .sums dt,.soft{color:var(--soft)}
table{border-collapse:collapse;width:100%;margin:8px 0}
.pair{display:flex;flex-wrap:wrap;gap:0 56px} .pair table{width:auto;min-width:320px}
th,td{text-align:left;vertical-align:top;padding:6px 14px 6px 0;border-bottom:1px solid var(--rule)}
thead th{color:var(--soft);font-weight:600;border-bottom:1.5px solid var(--ink)}
.n{text-align:right} td b.o{font-size:17px} .week{table-layout:fixed} .week th:first-child{width:104px}
.week ul{list-style:none;margin:0;padding:0} .week li{padding:0 0 9px 34px;position:relative}
.week li b.o{position:absolute;left:0;width:26px;text-align:right;line-height:1.3}
.week li>span{display:block;font-size:13px;color:var(--soft)}
.a{display:inline-block;color:var(--park);border:1.5px solid var(--park);border-radius:3px;font-size:12px;font-weight:700;line-height:1.3;padding:0 5px;white-space:nowrap}
.call,.away,.week li>.away{color:var(--accent);font-weight:700}
@media screen{.p{display:none}}
@media screen and (max-width:760px){
 body{padding:18px 16px 40px} .sums div{flex-basis:50%} .pair table{width:100%;min-width:0}
 .stack,.stack tbody,.week tr,.stack td,.week tbody th{display:block;width:auto;border:0;padding:2px 0}
 .stack thead,.stack td.none,.stack td.p{display:none}
 .stack tr{padding:8px 0;border-bottom:1px solid var(--rule)}
 .stack:not(.week) tr{display:grid;grid-template-columns:1fr 1fr;gap:0 16px}
 .stack td[data-l]::before{content:attr(data-l);display:block;font-size:13px;color:var(--soft)}
 .week tbody th{font-size:17px}
}
@media print{
 @page{size:landscape;margin:12mm}
 body{padding:0;max-width:none;font-size:10.5pt} h2{margin-top:20px} h2,h3,h2+p{break-after:avoid} thead{display:table-header-group} p,tr,li,.sums,.pair,.short,.week{break-inside:avoid}
 th,td{padding:3px 8px 3px 0} td b.o{font-size:11pt} .order{break-before:page;margin-top:0} .sums dd{font-size:24pt} .week li>span{font-size:9pt} .p{width:130px}
}"""


def e(v):
    return escape("" if v is None else str(v))


def day_label(s, long=False):
    """2026-08-26 -> Aug 26; anything unreadable is shown as it came."""
    try:
        d = date.fromisoformat(str(s))
    except ValueError:
        return e(s)
    return f"{d:%b} {d.day}" + (f", {d.year}" if long else "")


def table(cols, rows, empty, cls="", stack=True):
    """cols: (label, css class). rows: lists of ready-made HTML cells."""
    if not rows:
        return f"<p>{empty}</p>"
    head = "".join(f'<th scope="col" class="{c}">{l}</th>' for l, c in cols)
    body = "".join("<tr>" + "".join(f'<td class="{c}" data-l="{l}">{v}</td>' for (l, c), v in zip(cols, r)) + "</tr>" for r in rows)
    return f'<table class="{cls}{" stack" if stack else ""}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def tier(r):
    return '<span class="a">A, park outside</span>' if r.get("risk_tier") == "A" else e(r.get("risk_tier"))


def channel(r):
    return '<span class="call">Call</span>' if r.get("channel") == "call" else e(r.get("channel")).capitalize()


def moved(o):
    return o.get("home_store") != o.get("offer_store")


def week_table(offers, stores, days, dates):
    def item(o):
        notes = [channel(o)] + (["loaner"] if o.get("needs_loaner") else [])
        away = f'<span class="away">Home store is {e(o.get("home_store"))}</span>' if moved(o) else ""
        mark = ' <b class="a">A</b>' if o.get("risk_tier") == "A" else ""
        return f'<li><b class="o">{e(o.get("order"))}</b>{e(o.get("vin_id"))}{mark}<span>{", ".join(notes)}</span>{away}</li>'
    head = "".join(f'<th scope="col">{e(d)}{dates.get(d, "")}</th>' for d in days)
    body = ""
    for s in stores:
        body += f'<tr><th scope="row">{e(s)}</th>'
        for d in days:
            got = [item(o) for o in offers if o.get("offer_store") == s and o.get("day") == d]
            body += f'<td data-l="{e(d)}"><ul>{"".join(got)}</ul></td>' if got else '<td class="none"></td>'
        body += "</tr>"
    return f'<table class="week stack"><thead><tr><th scope="col">Store</th>{head}</tr></thead><tbody>{body}</tbody></table>'


def render(plan: dict) -> str:
    kits, offers, moves, waiting, blocked, flags = (plan.get(k) or [] for k in ("kits", "offers", "kit_moves", "waiting", "no_contact", "flags"))
    totals, week = plan.get("totals") or {}, plan.get("week_of")
    offers = sorted(offers, key=lambda o: o.get("order") or 0)
    stores = list(dict.fromkeys([k.get("store") for k in kits] + [o.get("offer_store") for o in offers]))
    first = plan.get("first_offer_day")
    days = DAYS[DAYS.index(first) if first in DAYS else 0:6]
    days += [d for d in dict.fromkeys(o.get("day") for o in offers) if d not in days]
    days.sort(key=lambda d: DAYS.index(d) if d in DAYS else 9)
    try:
        monday = date.fromisoformat(str(week))
        dates = {d: f" {day_label(monday + timedelta(i))}" for i, d in enumerate(DAYS)} if monday.weekday() == 0 else {}
    except ValueError:
        dates = {}
    sums = [("Kits free", sum(k.get("free") or 0 for k in kits)), ("Offers going out", totals.get("offers", len(offers))),
            ("Already booked", totals.get("booked", 0)), ("Most installs possible this week", totals.get("max_installs", 0))]
    sums = "".join(f"<div><dt>{l}</dt><dd>{e(v)}</dd></div>" for l, v in sums)
    short = ""
    for k in kits:
        out = sum(m.get("kits") or 0 for m in moves if m.get("from") == k.get("store"))
        if out > (k.get("on_hand") or 0):
            short += f'<p><strong>Check first:</strong> {e(k.get("store"))} sends {out} but has {e(k.get("on_hand"))} on hand. The rest must come from the kits on its shipping notice.</p>'
    left = f'<p>{e(totals["kits_unused"])} free kits have no offer against them.</p>' if totals.get("kits_unused") else ""
    kit_t = table([("Store", ""), ("On hand", "n"), ("On shipping notice", "n"), ("Booked", "n"), ("Free", "n")],
                  [[e(k.get("store")), e(k.get("on_hand")), e(k.get("on_notice")), e(k.get("booked")), f'<b>{e(k.get("free"))}</b>'] for k in kits], "No kit counts.", stack=False)
    move_t = table([("From", ""), ("To", ""), ("Kits", "n")], [[e(m.get("from")), e(m.get("to")), f'<b>{e(m.get("kits"))}</b>'] for m in moves], "No kits need to move today.", stack=False)
    offer_t = table([("Order", ""), ("Hold", ""), ("Car", ""), ("Tier", ""), ("Contact", ""), ("Offer", ""), ("Home store", ""), ("Loaner", ""), ("Kit from", ""), ("Waiting since", ""), ("Result", "p")],
                    [[f'<b class="o">{e(o.get("order"))}</b>', e(o.get("hold_id")), e(o.get("vin_id")), tier(o), channel(o), f'{e(o.get("day"))}, {e(o.get("offer_store"))}',
                      f'<span class="away">{e(o.get("home_store"))}</span>' if moved(o) else "Same", "Yes" if o.get("needs_loaner") else "No", e(o.get("kit_from")), day_label(o.get("said_yes_date")), ""] for o in offers], "")
    offer_s = (f'<h3>By store and day</h3>{week_table(offers, stores, days, dates)}<h3 class="order">Contact in this order</h3>{offer_t}' if offers else "<p>No offers go out this week.</p>")
    wait_t = table([("Place", ""), ("Hold", ""), ("Car", ""), ("Tier", ""), ("Home store", ""), ("Contact", ""), ("Waiting since", "")],
                   [[f"<b>{i}</b>", e(w.get("hold_id")), e(w.get("vin_id")), tier(w), e(w.get("home_store")), channel(w), day_label(w.get("said_yes_date"))] for i, w in enumerate(waiting, 1)], "Nobody is waiting.")
    block_t = table([("Hold", ""), ("Car", ""), ("Home store", ""), ("Why", "")],
                    [[e(b.get("hold_id")), e(b.get("vin_id")), e(b.get("home_store")), e(REASONS.get(b.get("reason"), str(b.get("reason") or "").replace("_", " ")))] for b in blocked], "Everyone on the list can be contacted.", "short")
    flag_t = table([("Holds", ""), ("What was found", "")], [[e(" and ".join(f.get("hold_ids") or [])), e(f.get("issue"))] for f in flags], "No problems found in the data.", "short")
    title = f"Fuel pump recall plan, {'week of ' + day_label(week, True) if week else 'this week'}"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title><style>{CSS}</style></head><body>
<header><h1>{title}</h1><p class="soft">Harborline, all stores</p></header>
<main><dl class="sums">{sums}</dl>
<p class="soft">The last figure assumes every offer is accepted.</p>{left}
<section class="pair"><div><h2>Move kits today</h2>{move_t}</div><div><h2>Kits by store</h2>{kit_t}</div></section>{short}
<section><h2>Offers to make</h2><p>The number is the contact order across all four stores. An offer holds nothing on the schedule until the customer accepts. <span class="a">A</span> means the car must be parked outside until it is fixed.</p>{offer_s}</section>
<section><h2>Waiting list</h2><p>No offer this week. Listed in plan order.</p>{wait_t}</section>
<section><h2>Cannot be contacted</h2>{block_t}</section>
<section><h2>Data flags</h2>{flag_t}</section></main></body></html>
"""


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python3 render.py plan.json out.html")
    with open(sys.argv[1], encoding="utf-8") as f:
        page = render(json.load(f))
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write(page)
