import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class PageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.current_script_type = None
        self.current_cell = None
        self.current_heading = None
        self.current_heading_class = None
        self.scripts = []
        self.cells = []
        self.headings = []
        self._buffer = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "script":
            self.current_script_type = attributes.get("type")
            self._buffer = []
        elif tag in {"th", "td"}:
            self.current_cell = tag
            self._buffer = []
        elif tag in {"h1", "h2", "h3"}:
            self.current_heading = tag
            self.current_heading_class = attributes.get("class")
            self._buffer = []

    def handle_data(self, data):
        if self.current_script_type or self.current_cell or self.current_heading:
            self._buffer.append(data)

    def handle_endtag(self, tag):
        text = " ".join("".join(self._buffer).split())
        if tag == "script" and self.current_script_type:
            if self.current_script_type == "application/ld+json":
                self.scripts.append(json.loads("".join(self._buffer)))
            self.current_script_type = None
            self._buffer = []
        elif tag == self.current_cell:
            self.cells.append((tag, text))
            self.current_cell = None
            self._buffer = []
        elif tag == self.current_heading:
            self.headings.append((tag, self.current_heading_class, text))
            self.current_heading = None
            self.current_heading_class = None
            self._buffer = []


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_nav = False
        self.current_link = None
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "nav":
            self.in_nav = True
        elif tag == "br" and self.current_link:
            self.current_link["text"].append(" ")
        elif tag == "a":
            self.current_link = {
                "attributes": dict(attrs),
                "in_nav": self.in_nav,
                "text": [],
            }

    def handle_data(self, data):
        if self.current_link:
            self.current_link["text"].append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.current_link:
            self.current_link["text"] = " ".join(
                "".join(self.current_link["text"]).split()
            )
            self.links.append(self.current_link)
            self.current_link = None
        elif tag == "nav":
            self.in_nav = False


def parse_page(name):
    parser = PageParser()
    parser.feed((ROOT / name).read_text())
    return parser


def parse_links(name):
    parser = LinkParser()
    parser.feed((ROOT / name).read_text())
    return parser.links


class FallReopeningTests(unittest.TestCase):
    def test_page_index_marks_homepage_reopening_update(self):
        pages = json.loads((ROOT / "api/pages.json").read_text())["pages"]
        homepage = next(page for page in pages if page["slug"] == "index")

        self.assertGreaterEqual(homepage["lastModified"], "2026-08-26")

    def test_homepage_primary_cta_promotes_fall_hours(self):
        ctas = [
            link
            for link in parse_links("index.html")
            if "cta-block-link" in link["attributes"].get("class", "").split()
        ]

        self.assertEqual(ctas[0]["attributes"]["href"], "lab-hours.html")
        self.assertEqual(
            ctas[0]["text"],
            "FALL 2026 OPEN THROUGH DEC 9 · SEE HOURS →",
        )

    def test_homepage_keeps_both_summer_camps_navigation_links(self):
        summer_nav_links = [
            link
            for link in parse_links("index.html")
            if link["in_nav"] and link["text"] == "Summer Camps"
        ]

        self.assertEqual(
            [link["attributes"]["href"] for link in summer_nav_links],
            ["summer.html", "summer.html"],
        )

    def test_hours_page_presents_effective_date_and_weekday_schedule(self):
        page = parse_page("lab-hours.html")
        text = (ROOT / "lab-hours.html").read_text()

        self.assertIn("Effective Monday, August 31, 2026", text)
        self.assertIn(("th", "Day"), page.cells)
        self.assertIn(("th", "Open Hours"), page.cells)
        self.assertEqual(
            [cell for tag, cell in page.cells if tag == "td"],
            [
                "Monday", "1:00–7:00 PM",
                "Tuesday", "2:00–7:00 PM",
                "Wednesday", "2:00–7:00 PM",
                "Thursday", "2:00–7:00 PM",
                "Friday", "1:00–7:00 PM",
            ],
        )

    def test_schema_exposes_real_fall_weekday_hours(self):
        page = parse_page("lab-hours.html")
        business = next(item for item in page.scripts if item.get("@type") == "LocalBusiness")

        self.assertEqual(
            business["openingHoursSpecification"],
            [
                {
                    "@type": "OpeningHoursSpecification",
                    "dayOfWeek": ["Monday", "Friday"],
                    "opens": "13:00",
                    "closes": "19:00",
                    "validFrom": "2026-08-31",
                },
                {
                    "@type": "OpeningHoursSpecification",
                    "dayOfWeek": ["Tuesday", "Thursday"],
                    "opens": "14:00",
                    "closes": "19:00",
                    "validFrom": "2026-08-31",
                },
                {
                    "@type": "OpeningHoursSpecification",
                    "dayOfWeek": "Wednesday",
                    "opens": "14:00",
                    "closes": "19:00",
                    "validFrom": "2026-11-29",
                },
            ],
        )

    def test_public_status_files_no_longer_report_summer_closure(self):
        public_files = [
            "lab-hours.html",
            "online-ordering.html",
            "free-print-wednesday.html",
            "api/site-info.json",
            "llms.txt",
        ]
        # The August 2026 summer-closure wording must not come back. Winter-break
        # closure wording is allowed and checked in the test below.
        stale = re.compile(r"closed for summer break|reopens? the week of August", re.I)

        for name in public_files:
            with self.subTest(name=name):
                self.assertIsNone(stale.search((ROOT / name).read_text()))

    def test_winter_closure_is_announced_the_same_way_everywhere(self):
        last_day = re.compile(r"(?:December|Dec) 9, 2026")
        reopen = re.compile(r"(?:January|Jan) 25, 2027")
        for name in ["lab-hours.html", "free-print-wednesday.html", "api/site-info.json", "llms.txt", "agent-guide.json"]:
            with self.subTest(name=name):
                text = (ROOT / name).read_text()
                self.assertRegex(text, last_day)
                self.assertRegex(text, reopen)
                self.assertNotRegex(text, r"October 5, 2026|Oct 5, 2026")
                # Wednesday opens at 2:00 PM since November 29, 2026.
                self.assertNotRegex(text, r"Wed(?:nesday)?[^.;]{0,40}(?<!\d)4:00")

        page = parse_page("lab-hours.html")
        business = next(item for item in page.scripts if item.get("@type") == "LocalBusiness")
        closure = business["specialOpeningHoursSpecification"][0]
        self.assertEqual((closure["opens"], closure["closes"]), ("00:00", "00:00"))
        self.assertEqual((closure["validFrom"], closure["validThrough"]), ("2026-12-10", "2027-01-24"))

    def test_guru_roster_lists_the_four_confirmed_fall_staff(self):
        page = parse_page("lab-staff.html")
        guru_names = [
            text
            for level, class_name, text in page.headings
            if level == "h3" and class_name == "staff-card-name"
            and text not in {"Dr. Aric Rindfleisch", "Dr. Vishal Sachdev"}
        ]

        self.assertEqual(
            guru_names,
            ["Bayu Febriansyah", "Aldo Villanueva", "Sahib Bedi", "Brando Suarez"],
        )


if __name__ == "__main__":
    unittest.main()
