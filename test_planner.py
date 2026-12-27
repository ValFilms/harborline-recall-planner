"""Tests for planner.py. Run: python3 test_planner.py"""
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
HOLDS = ("hold_id,vin_id,store,said_yes_date,risk_tier,phone_ok,sms_opt_in,do_not_contact,"
         "needs_loaner,ok_other_store,preferred_days")

def read(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))

def run_planner(data, work, *extra, script=HERE / "planner.py"):
    """Run the real command inside a scratch folder, so the real out/ is never touched."""
    return subprocess.run([sys.executable, str(script), str(data), "--today", "Mon", "--week-of", "2026-11-16",
                           *extra], cwd=work, capture_output=True, text=True)

class RealWeek(unittest.TestCase):
    """Things that must always be true, checked on this week's real files."""

    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        done = run_planner(HERE / "data", tmp.name)
        assert done.returncode == 0, done.stderr
        out = Path(tmp.name) / "out"
        cls.plan = json.loads((out / "plan.json").read_text())
        cls.md, cls.html = (out / "plan.md").read_text(), (out / "plan.html").read_text()
        cls.texts, cls.calls = read(out / "texts.csv"), read(out / "call_list.csv")
        cls.offers = cls.plan["offers"]
        cls.holds, cls.booked = read(HERE / "data/holds.csv"), read(HERE / "data/booked.csv")
        cls.capacity = {(r["store"], r["day"]): r for r in read(HERE / "data/week_capacity.csv")}

    def records(self, vin):
        """Every hold for this car, so merged customers are checked against all their records."""
        return [h for h in self.holds if h["vin_id"] == vin]

    def test_no_car_offered_twice(self):
        vins = [o["vin_id"] for o in self.offers]
        self.assertEqual(len(vins), len(set(vins)))

    def test_booked_cars_get_no_offer_and_no_message(self):
        booked = {b["vin_id"] for b in self.booked}
        self.assertTrue(booked & {h["vin_id"] for h in self.holds})
        for name, rows in (("offers", self.offers), ("waiting", self.plan["waiting"]),
                           ("texts", self.texts), ("calls", self.calls)):
            self.assertFalse(booked & {r["vin_id"] for r in rows}, name)

    def test_blocked_people_appear_nowhere(self):
        blocked = {h["vin_id"] for h in self.holds if h["do_not_contact"] == "Y" or h["phone_ok"] == "N"}
        self.assertTrue(blocked)
        for name, rows in (("offers", self.offers), ("texts", self.texts), ("calls", self.calls)):
            self.assertFalse(blocked & {r["vin_id"] for r in rows}, name)

    def test_texts_only_to_opted_in(self):
        for t in self.texts:
            self.assertEqual({h["sms_opt_in"] for h in self.records(t["vin_id"])}, {"yes"}, t["hold_id"])

    def test_everyone_reachable_gets_one_message(self):
        sent = sorted(r["hold_id"] for r in self.texts + self.calls)
        self.assertEqual(sent, sorted(r["hold_id"] for r in self.offers + self.plan["waiting"]))

    def test_offers_fit_the_hours(self):
        for key, n in Counter((o["offer_store"], o["day"]) for o in self.offers).items():
            self.assertLessEqual(n, float(self.capacity[key]["open_certified_hours"]) // 2.8, key)

    def test_offers_fit_the_loaners(self):
        need = [o for o in self.offers if any(h["needs_loaner"] == "Y" for h in self.records(o["vin_id"]))]
        self.assertTrue(all(o["needs_loaner"] for o in need))
        for key, n in Counter((o["offer_store"], o["day"]) for o in need).items():
            self.assertLessEqual(n, int(self.capacity[key]["loaners_free"]), key)

    def test_kits(self):
        booked = Counter(b["store"] for b in self.booked)
        free = {r["store"]: int(r["kits_on_shipping_notice"]) + int(r["counted_on_hand_before"]) - booked[r["store"]]
                for r in read(HERE / "data/arrivals.csv")}
        self.assertEqual({k["store"]: k["free"] for k in self.plan["kits"]}, free)
        self.assertLessEqual(len(self.offers), sum(free.values()))
        used = Counter(o["offer_store"] for o in self.offers)
        for m in self.plan["kit_moves"]:
            used[m["from"]] += m["kits"]
            used[m["to"]] -= m["kits"]
        for store in free:
            self.assertLessEqual(used[store], free[store], store)

    def test_days_are_wanted_and_not_too_soon(self):
        first = DAYS.index(self.plan["first_offer_day"])
        for o in self.offers:
            self.assertGreaterEqual(DAYS.index(o["day"]), first)
            for h in self.records(o["vin_id"]):
                self.assertTrue(h["preferred_days"] == "any" or o["day"] in h["preferred_days"], o["hold_id"])

    def test_only_willing_customers_change_store(self):
        moved = [o for o in self.offers if o["home_store"] != o["offer_store"]]
        self.assertTrue(moved)
        for o in moved:
            self.assertEqual({h["ok_other_store"] for h in self.records(o["vin_id"])}, {"Y"}, o["hold_id"])

    def test_queue_order(self):
        keys = [(o["risk_tier"], o["said_yes_date"], o["hold_id"]) for o in self.offers]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual([o["order"] for o in self.offers], list(range(1, len(keys) + 1)))

    def test_no_message_says_booked(self):
        for text in [t["message"] for t in self.texts] + [c["script"] for c in self.calls]:
            self.assertNotIn("you are booked", text.lower())

    def test_scripts_ask_only_what_is_unknown(self):
        for c in self.calls:
            people = self.records(c["vin_id"])
            opt_in, other = ({h[k] for h in people} for k in ("sms_opt_in", "ok_other_store"))
            self.assertEqual("text opt-in" in c["script"], "unknown" in opt_in and "no" not in opt_in, c["hold_id"])
            self.assertEqual("another Harborline" in c["script"], "unknown" in other and "N" not in other, c["hold_id"])

    def test_truck_count_warning(self):
        self.assertEqual(self.md.count("NOT COUNTED"), 4)
        self.assertEqual({k["counted"] for k in self.plan["kits"]}, {False})
        self.assertIn("Do not send an offer until the truck is counted at the store its kit comes from (see kit from). If the count is short, "
                      "fill in counted_after_truck and run again.", self.md.split("OFFERS")[0])

    def test_page_shows_every_hold(self):
        for row in self.offers + self.plan["waiting"] + self.plan["no_contact"]:
            self.assertIn(row["hold_id"], self.html)

    def test_this_weeks_totals(self):
        self.assertEqual((self.offers[0]["hold_id"], self.offers[-1]["hold_id"]), ("H002", "H021"))
        self.assertEqual(self.plan["totals"], {"booked": 7, "offers": 21, "max_installs": 28, "kits_unused": 0})
        self.assertEqual(self.plan["kit_moves"], [{"from": "Northgate", "to": "Bayview", "kits": 5},
                                                  {"from": "Northgate", "to": "Eastfield", "kits": 2}])

class SmallCases(unittest.TestCase):
    """One rule at a time, on tiny made-up files. Stores are North and South."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def hold(self, hold_id, vin=None, store="North", yes="2026-09-01", tier="B", sms="yes", loaner="N",
             other="N", days="any"):
        return f'{hold_id},{vin or "V" + hold_id},{store},{yes},{tier},Y,{sms},N,{loaner},{other},"{days}"'

    def go(self, holds, arrivals, capacity, booked=(), *extra, counted=False, holds_header=HOLDS, script=None):
        head = "store,kits_on_shipping_notice,counted_on_hand_before" + (",counted_after_truck" if counted else "")
        files = {"holds.csv": [holds_header, *holds], "arrivals.csv": [head, *arrivals],
                 "booked.csv": ["appt_id,store,day,vin_id", *booked],
                 "week_capacity.csv": ["store,day,open_certified_hours,loaners_free", *capacity]}
        for name, lines in files.items():
            (self.dir / name).write_text("\n".join(lines) + "\n")
        return run_planner(self.dir, self.dir, *extra, script=script or HERE / "planner.py")

    def plan(self, *args, **kwargs):
        done = self.go(*args, **kwargs)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads((self.dir / "out/plan.json").read_text())

    def offered(self, *args, **kwargs):
        return [o["hold_id"] for o in self.plan(*args, **kwargs)["offers"]]

    def test_one_kit_one_booked_job(self):
        self.assertEqual(self.offered([self.hold("H1")], ["North,1,0"], ["North,Tue,6,0"], ["B1,North,Tue,VX"]), [])

    def test_booked_car_is_not_offered_again(self):
        self.assertEqual(self.offered([self.hold("H1", vin="V1"), self.hold("H2")], ["North,3,0"],
                                      ["North,Tue,9,0"], ["B1,North,Tue,V1"]), ["H2"])

    def test_tier_a_beats_older_tier_b(self):
        holds = [self.hold("H1", yes="2026-08-01"), self.hold("H2", yes="2026-11-01", tier="A")]
        self.assertEqual(self.offered(holds, ["North,1,0"], ["North,Tue,6,0"]), ["H2"])

    def test_hours_do_not_add_across_days(self):
        self.assertEqual(self.offered([self.hold("H1")], ["North,1,0"], ["North,Tue,2.0,0", "North,Wed,2.0,0"]), [])

    def test_four_and_a_half_hours_is_one_job(self):
        self.assertEqual(self.offered([self.hold("H1"), self.hold("H2")], ["North,2,0"], ["North,Tue,4.5,0"]), ["H1"])

    def test_loaner_limit(self):
        holds = [self.hold("H1", loaner="Y"), self.hold("H2", loaner="Y"), self.hold("H3")]
        self.assertEqual(self.offered(holds, ["North,3,0"], ["North,Tue,9,1"]), ["H1", "H3"])

    def test_duplicate_with_mixed_opt_in_becomes_a_call(self):
        holds = [self.hold("H1", vin="V", sms="yes"), self.hold("H2", vin="V", sms="no", yes="2026-10-01")]
        plan = self.plan(holds, ["North,2,0"], ["North,Tue,6,0"])
        self.assertEqual([(o["hold_id"], o["channel"]) for o in plan["offers"]], [("H1", "call")])
        self.assertEqual(plan["flags"][0]["hold_ids"], ["H1", "H2"])
        self.assertEqual(read(self.dir / "out/texts.csv"), [])
        self.assertNotIn("opt-in", read(self.dir / "out/call_list.csv")[0]["script"])

    def test_only_a_yes_moves_a_customer(self):
        for other, expected in (("unknown", []), ("N", []), ("Y", ["H1"])):
            with self.subTest(other):
                self.assertEqual(self.offered([self.hold("H1", other=other)], ["North,1,0", "South,1,0"],
                                              ["South,Tue,6,0"]), expected)

    def test_spare_kit_moves_to_a_store_with_none(self):
        plan = self.plan([self.hold("H1", store="South")], ["North,1,0", "South,0,0"], ["South,Tue,3,0"])
        self.assertEqual(plan["kit_moves"], [{"from": "North", "to": "South", "kits": 1}])
        self.assertEqual(plan["offers"][0]["offer_store"], "South")

    def test_truck_count_replaces_the_notice(self):
        holds = [self.hold(f"H{i}") for i in range(1, 4)]
        for arrivals, expected, counted in ((["North,2,1,"], 3, False), (["North,2,1,1"], 1, True),
                                            (["North,2,1,0"], 0, True)):
            with self.subTest(arrivals):
                plan = self.plan(holds, arrivals, ["North,Tue,9,0"], counted=True)
                self.assertEqual((len(plan["offers"]), plan["kits"][0]["counted"]), (expected, counted))
                self.assertEqual("NOT COUNTED" in (self.dir / "out/plan.md").read_text(), not counted)

    def test_short_of_kits_for_booked_jobs(self):
        plan = self.plan([], ["North,1,0"], [], ["B1,North,Tue,V1", "B2,North,Wed,V2", "B3,North,Thu,V3"])
        self.assertEqual(plan["kits"][0]["free"], 0)
        self.assertEqual(plan["flags"], [{"hold_ids": [], "issue": "North is short 2 kit(s) for jobs already booked"}])
        self.assertIn("WARNING: NORTH IS SHORT 2 KIT(S)", (self.dir / "out/plan.md").read_text())

    def test_bad_files_stop_the_run(self):
        no_phone = HOLDS.replace("phone_ok,", "")
        for name, holds, header, message in (
                ("missing column", [], no_phone, "phone_ok"),
                ("store not in arrivals", [self.hold("H1", store="West")], HOLDS, "West")):
            with self.subTest(name):
                done = self.go(holds, ["North,1,0"], ["North,Tue,6,0"], holds_header=header)
                self.assertEqual(done.returncode, 1)
                self.assertIn(message, done.stderr)
                self.assertFalse((self.dir / "out").exists())

    def test_nothing_offered_on_the_run_day(self):
        case = [self.hold("H1")], ["North,1,0"], ["North,Mon,6,0"], []
        self.assertEqual(self.offered(*case), [])
        self.assertEqual(self.offered(*case, "--include-today"), ["H1"])

    def test_runs_without_the_page_maker(self):
        alone = self.dir / "alone"
        alone.mkdir()
        shutil.copy(HERE / "planner.py", alone)
        done = self.go([], ["North,1,0"], [], script=alone / "planner.py")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("render.py not found", done.stdout)
        self.assertFalse((self.dir / "out/plan.html").exists())

if __name__ == "__main__":
    unittest.main()
