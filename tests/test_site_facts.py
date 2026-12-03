import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from html import unescape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = "scripts/sync_site_facts.py"
FILES = (
    "site-facts.json", SCRIPT, "agent-guide.json", "api/site-info.json", "api/pages.json",
    "index.html", "lab-hours.html", "free-print-wednesday.html", "llms.txt", "quote.html",
    "tests/mobile-ux.cjs", "pricingservices.html", "online-ordering.html", "js/quote.js", "workshops.html",
    "private-events.html", "birthday-parties.html", "faq.html", "docs/development/commands.md",
)


class SiteFactsTests(unittest.TestCase):
    def run_sync(self, *args, root=ROOT, expected=0):
        result = subprocess.run([sys.executable, SCRIPT, *args], cwd=root, capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return result.stdout

    def copy_site(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        for name in FILES:
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        return root, json.loads((root / "site-facts.json").read_text())

    def publish(self, root, facts):
        (root / "site-facts.json").write_text(json.dumps(facts))
        before = {name: (root / name).read_bytes() for name in FILES}
        stale = self.run_sync("--check", root=root, expected=1)
        self.assertEqual(before, {name: (root / name).read_bytes() for name in FILES})
        self.assertEqual(stale, self.run_sync(root=root))
        self.run_sync("--check", root=root)

    def test_checked_in_files_are_current(self):
        self.run_sync("--check")

    def test_wednesday_change(self):
        root, facts = self.copy_site()
        wed = next(g for g in facts["hours"]["weeklySchedule"] if "Wednesday" in g["days"])
        wed.update(opens="09:30", closes="15:45")
        self.publish(root, facts)
        page = unescape((root / "lab-hours.html").read_text())
        for expected in ('Wednesday 9:30 AM–3:45 PM at BIF', '<td>Wednesday</td><td>9:30 AM–3:45 PM</td>',
                         'Wednesday hours are now 9:30 AM–3:45 PM', 'regular hours (9:30 AM–3:45 PM)'):
            self.assertIn(expected, page)
        blocks = [json.loads(body) for body in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)]
        business = next(b for b in blocks if b.get("@type") == "LocalBusiness")
        spec = next(g for g in business["openingHoursSpecification"] if g["dayOfWeek"] == "Wednesday")
        self.assertEqual((spec["opens"], spec["closes"]), ("09:30", "15:45"))
        info = json.loads((root / "api/site-info.json").read_text())
        answer = next(q["answer"] for q in info["commonQuestions"] if q["url"] == "/lab-hours.html")
        for text in (info["hours"]["note"], answer, (root / "agent-guide.json").read_text()):
            self.assertIn("Wednesday 9:30 AM-3:45 PM", text)
        self.assertEqual((root / "llms.txt").read_text().count("Wed 9:30 AM-3:45 PM"), 2)
        self.assertIn("Wednesday open hours, 9:30 AM–3:45 PM", unescape((root / "free-print-wednesday.html").read_text()))

    def test_closure_changes_home_tile_and_last_free_wednesday(self):
        root, facts = self.copy_site()
        end = facts["hours"]["closures"][0]
        end.update(lastOpenDay="2026-12-11", closedFrom="2026-12-12")
        facts["hours"]["closures"].insert(0, {"status": "lab maintenance", "closedFrom": "2026-12-09",
                                              "closedThrough": "2026-12-09"})
        self.publish(root, facts)
        self.assertIn("OPEN THROUGH DEC 11", (root / "index.html").read_text())
        self.assertIn("this semester is December 2, 2026", (root / "free-print-wednesday.html").read_text())
        info = json.loads((root / "api/site-info.json").read_text())
        self.assertEqual([n["date"] for n in info["hours"]["notices"]], ["2026-12-09", "2026-12-12"])
        self.assertIn("Friday, December 11, 2026, with regular hours (1:00", (root / "lab-hours.html").read_text())

    def test_updated_prices_reach_pages_calculator_and_structured_offers(self):
        root, facts = self.copy_site()
        p = facts["prices"]
        p.update(baseFee=6, campusMinimum=14, specialFilamentSurchargePercent=55)
        p["perGramCents"]["faculty"].update(walkin=40, online=48)
        p["tutoring"].update(price=38, minutes=45)
        self.publish(root, facts)
        text = (root / "pricingservices.html").read_text()
        for expected in ("one $6 base fee", "minimum billing of $14", "55% surcharge", "<td>40¢</td>",
                         "<td>48¢</td>", '"price": "0.40"', '"price": "38.00"', '"unitText": "per 45 minutes"'):
            self.assertIn(expected, text)
        js = (root / "js/quote.js").read_text()
        for expected in ("BASE_FEE = 6.00", "CAMPUS_MINIMUM = 14.00", "faculty: 0.48, campus: 0.48"):
            self.assertIn(expected, js)
        for expected in ("one $6 base fee", "$6.00", "$14 minimum", "55% dual-color"):
            self.assertIn(expected, (root / "quote.html").read_text())
        self.assertIn("Faculty/Staff 40¢/48¢", (root / "llms.txt").read_text())
        self.assertIn("<td>48¢</td>", (root / "online-ordering.html").read_text())

    def test_check_finds_hand_edits_and_repair_preserves_other_copy(self):
        root, facts = self.copy_site()
        base = facts["prices"]["baseFee"]
        quote = root / "quote.html"
        quote.write_text(quote.read_text().replace(f"one ${base} base fee", "one INVALID base fee")
                         .replace("Upload. Preview. Price.", "A new tagline."))
        page = root / "lab-hours.html"
        page.write_text(re.sub(r'"closes": "[^"]+"', '"closes": "invalid"', page.read_text(), count=1))
        self.assertEqual(set(self.run_sync("--check", root=root, expected=1).splitlines()), {"lab-hours.html", "quote.html"})
        self.assertIn("one INVALID base fee", quote.read_text())
        self.run_sync(root=root)
        self.assertIn("A new tagline.", quote.read_text())
        self.assertNotIn("one INVALID base fee", quote.read_text())
        self.run_sync("--check", root=root)
