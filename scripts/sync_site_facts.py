#!/usr/bin/env python3
"""Publish the lab's hours and rates from site-facts.json. Use --check in CI."""

import argparse
import calendar
import json
import re
import sys
from collections import defaultdict
from datetime import date, time, timedelta
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAYS = list(calendar.day_name)


def date_text(value, fmt="%B %d, %Y"):
    return date.fromisoformat(value).strftime(fmt).replace(" 0", " ")


def clock_range(group, dash="-"):
    start, end = [time.fromisoformat(group[k]) for k in ("opens", "closes")]
    start_format = "%I:%M" if (start.hour < 12) == (end.hour < 12) else "%I:%M %p"
    return start.strftime(start_format).lstrip("0") + dash + end.strftime("%I:%M %p").lstrip("0")


def english_list(items):
    if len(items) < 3:
        return " and ".join(items)
    return ", ".join(items[:-1]) + ", and " + items[-1]


def schedule(groups, short=False, prose=False, dash="-"):
    parts = []
    for group in groups:
        days = group["days"]
        label = "/".join(day[:3] for day in days) if short else english_list(days)
        parts.append(f"{label} {clock_range(group, dash)}")
    return english_list(parts) if prose else "; ".join(parts)


def closure_text(closure, short=False):
    month = "%b" if short else "%B"
    weekday = "%a " if short else "%A, "
    def fmt(key, prefix=""):
        return date_text(closure[key], f"{prefix}{month} %d, %Y")
    last = fmt("lastOpenDay", weekday)
    span = f"{fmt('closedFrom')} to {fmt('closedThrough')}"
    reopen = f"the week of {fmt('reopenWeekOf')}"
    return last, span, reopen


def hours_outputs(hours, regions):
    term = hours["term"]
    groups = hours["weeklySchedule"]
    by_day = {}
    opening = []
    for group in groups:
        days = group["days"]
        for day in days:
            if day not in DAYS or day in by_day:
                raise ValueError(f"invalid or repeated schedule day: {day}")
            by_day[day] = group
        opening.append({"@type": "OpeningHoursSpecification", "dayOfWeek": days[0] if len(days) == 1 else days,
                        "opens": group["opens"], "closes": group["closes"], "validFrom": hours["effectiveDate"]})

    effective = date_text(hours["effectiveDate"])
    effective_day = date_text(hours["effectiveDate"], "%A, %B %d, %Y")
    eff_short = date_text(hours["effectiveDate"], "%b %d, %Y")
    page = regions["lab-hours.html"]
    page["meta"] = (f'<meta name="description" content="Illinois MakerLab {escape(term)} hours and schedule. '
                    f'Open {schedule(groups, dash="–")} at BIF Room 3030, UIUC.">')
    page["term"] = f"{escape(term)} Hours"
    page["schedule"] = (f'<table class="pricing-table" style="min-width: 0;" aria-label="{escape(term)} open hours">\n'
                        '              <thead>\n                <tr>\n                  <th scope="col">Day</th>\n'
                        '                  <th scope="col">Open Hours</th>\n                </tr>\n              </thead>\n'
                        '              <tbody>\n' + "\n".join(
                            f'                <tr><td>{day}</td><td>{clock_range(by_day[day], "&ndash;")}</td></tr>'
                            for day in DAYS if day in by_day) + '\n              </tbody>\n            </table>')
    page["regular-closures"] = escape(hours["regularClosures"])
    updated = []
    announcements = []
    for note in hours["datedNotes"]:
        day = note["day"]
        stamp = date_text(note["updated"])
        updated.append(f"{day} updated {stamp}")
        if day in by_day:
            announcements.append(f"{day} hours are now {clock_range(by_day[day], '&ndash;')} (updated {stamp}).")
        else:
            announcements.append(f"The lab is now closed on {day} (updated {stamp}).")
    updated = f" ({'; '.join(updated)})" if updated else ""
    page["effective"] = " ".join([f"<strong>Effective {effective_day}</strong> &middot; All times {escape(hours['timezone'])}.",
                                  *announcements])
    note = f"{term} hours effective {effective_day}: {schedule(groups)}{updated}."
    answer = f"{term} hours are {schedule(groups, prose=True)}, effective {effective}{updated}."
    short_answer = f"A: {term} hours are {schedule(groups, short=True, prose=True)}, effective {eff_short}."
    short_line = f"- Lab Hours: /lab-hours.html ({term}: {schedule(groups, short=True)}; effective {eff_short}."
    notices, special, paragraphs = [], [], []
    status = f"Open for {term}"
    tile = "SEE HOURS →"
    wednesday = by_day.get("Wednesday")
    free = (f"Free Print Wednesdays are available during our {escape(term)} Wednesday open hours, "
            f"{clock_range(wednesday, '&ndash;')}." if wednesday else
            f"There are no regular Wednesday open hours for {escape(term)}.")
    semester_breaks = [c for c in hours["closures"] if "lastOpenDay" in c]
    if len(semester_breaks) > 1:
        raise ValueError("a term can have only one last open day")
    for closure in hours["closures"]:
        if "lastOpenDay" not in closure:
            start, end = (date_text(closure[k]) for k in ("closedFrom", "closedThrough"))
            message = f"{closure['status'].capitalize()}: closed {start} to {end}."
            special.append({"@type": "OpeningHoursSpecification", "opens": "00:00", "closes": "00:00",
                            "validFrom": closure["closedFrom"], "validThrough": closure["closedThrough"],
                            "description": message})
            notices.append({"date": closure["closedFrom"], "through": closure["closedThrough"],
                            "status": closure["status"], "hours": message})
            paragraphs.append(f"<p>{escape(message)}</p>")
            note += " " + message
            answer += " " + message
            short_answer += " " + message
            short_line += " " + message
            continue
        last, span, reopen = closure_text(closure)
        short_last, short_span, short_reopen = closure_text(closure, short=True)
        description = closure["reopenDescription"]
        next_term = closure["nextTerm"]
        posted = closure["schedulePostedIn"]
        notices.append({"date": closure["closedFrom"], "through": closure["closedThrough"],
                        "status": closure["status"], "hours": f"Closed; reopens {reopen}"})
        special.append({"@type": "OpeningHoursSpecification", "opens": "00:00", "closes": "00:00",
                        "validFrom": closure["closedFrom"], "validThrough": closure["closedThrough"],
                        "description": f"{closure['status'].capitalize()}. Last open day is {last}; "
                                       f"the lab reopens {reopen}, the {description}."})
        last_date = date.fromisoformat(closure["lastOpenDay"])
        day = DAYS[last_date.weekday()]
        hours_last = clock_range(by_day[day], "&ndash;")
        from_day = date_text(closure["closedFrom"], "%A, %B %d")
        paragraphs.append(f"<p><strong>End of semester:</strong> our last open day this semester is {last}, "
                          f"with regular hours ({hours_last}). The lab is closed from {from_day} and reopens {reopen}, "
                          f"the {escape(description)}. {escape(next_term)} hours will be posted in {escape(posted)}.</p>")
        note += (f" Last open day this semester: {last} (regular hours). Closed {span}; reopens {reopen} "
                 f"({description}). {next_term} hours posted in {posted}.")
        answer += f" The last open day this semester is {last}; the lab is closed {span} and reopens {reopen}."
        short_answer += f" The last open day this semester is {short_last}; the lab is closed {short_span} and reopens {short_reopen}."
        short_line += f" Last open day {short_last}; closed {short_span}; reopens {short_reopen}"
        status = f"Open for {term} through {date_text(closure['lastOpenDay'])}"
        tile = f"OPEN THROUGH {date_text(closure['lastOpenDay'], '%b %d').upper()} &middot; SEE HOURS →"
        if wednesday:
            last_wed = last_date - timedelta(days=(last_date.weekday() - 2) % 7)
            while any(c["closedFrom"] <= last_wed.isoformat() <= c["closedThrough"] for c in hours["closures"]):
                last_wed -= timedelta(weeks=1)
            free += (f" The last Free Print Wednesday this semester is {date_text(last_wed.isoformat())}; "
                     f"they return when the lab reopens {reopen}.")
    page["semester-notice"] = "\n          ".join(paragraphs)
    regions["free-print-wednesday.html"]["wednesday-hours"] = free
    regions["index.html"].update(term="<br>".join(escape(term).upper().split()), deadline=tile)
    regions["online-ordering.html"].update(term=f"{escape(term)} Online Orders", pickup=f"{escape(term)} lab hours")
    regions["llms.txt"].update(hours=short_line + ")", **{"hours-answer": short_answer + " Check /lab-hours.html for updates."})
    return opening, special, {"note": note, "currentStatus": status, "notices": notices}, answer


USERS = ("student", "faculty", "general")


def rate_rows(labels, values):
    rows = []
    for user, label in zip(USERS, labels):
        cells = "\n".join(f"                    <td>{value}</td>" for value in [label, *values(user)])
        rows.append(f"                  <tr>\n{cells}\n                  </tr>")
    return "\n".join(rows)


def price_outputs(p, regions):
    rates = p["perGramCents"]
    design = p["designPerHour"]
    base = p["baseFee"]
    campus = p["campusMinimum"]
    online = p["onlineSurchargePercent"]
    special = p["specialFilamentSurchargePercent"]
    tutor, minutes = p["tutoring"]["price"], p["tutoring"]["minutes"]
    labels = ["Illinois Student", "Illinois Faculty/Staff/Alumni/Departments", "All Other Users"]
    page = regions["pricingservices.html"]
    confirmed = ("when rates were last confirmed" if p["asOf"] == p["lastConfirmed"] else
                 f"rates last confirmed {date_text(p['lastConfirmed'])}")
    page.update({
        "dates": f"Updated {date_text(p['updatedMonth']+'-01', '%B %Y')}. Prices as of {date_text(p['asOf'])}, {confirmed}.",
        "surcharges": f"There will be a {online}% surcharge for all prints setup and managed by our Gurus, "
                      f"as reflected in the online ordering rates below. Dual color or special filament prints have a "
                      f"{special}% surcharge on base prices. Payments made with campus accounts require a minimum billing "
                      f"of ${campus}, and will be charged at Illinois Faculty/Staff rates.",
        "base-fee": f"Each order has one ${base} base fee, plus material costs per gram for all pieces as given below.",
        "print-rates": rate_rows(labels, lambda u: [f"{rates[u][k]}¢" for k in ("walkin", "online")]),
        "online-surcharge": f"{online}% surcharge for online orders over Walk-In rates",
        "design-terms": f"{p['designMinimumMinutes']} minute minimum + {p['designIncrementMinutes']} minute increments + material costs",
        "design-rates": rate_rows([labels[0], "Illinois Faculty/Staff", "All Other Users (Or CFOAPAL account payment)"],
                                  lambda u: [f"${design[u]} per hour"]),
        "tutoring": f"${tutor} for {minutes} minute session",
    })
    order = regions["online-ordering.html"]
    order.update({
        "shipping": f"Most small models shipping to US addresses have a flat ${p['shippingSmallUS']} fee.",
        "payment": f"Payment for orders under ${p['depositThreshold']} is done when your order is ready, online or "
                   f"when you pickup (Credit/debit card only). We will also update you with your total estimated cost "
                   f"(see our pricing for more information) of the order. Any orders above ${p['depositThreshold']} "
                   f"will require a {p['depositPercent']}% down-payment made online.",
        "order-fee": f"Each order has one ${base} base fee, plus material costs for all pieces.",
        "base-fee": page["base-fee"],
        "online-rates": rate_rows([labels[0], "Illinois Faculty/Staff/Department/CFOAPAL payment", labels[2]],
                                  lambda u: [f"{rates[u]['online']}¢"]),
        "rate-note": f"One ${base} charge per order + material costs for all pieces",
    })
    for item, price in p["merchandise"].items():
        order[item] = f"${price:.2f}"
    regions["quote.html"].update({
        "order-note": f"Each order includes one ${base} base fee, plus material costs for all copies. Online rates already "
                      f"include the {online}% staff-managed surcharge. Campus-account payments use faculty/staff rates "
                      f"with a ${campus} minimum per order.",
        "base-fee": f"${base:.2f}",
        "special-filament": f"{special}% dual-color or specialty-filament surcharge",
    })
    def cents(user, mode):
        return f"{rates[user][mode]}¢"
    regions["llms.txt"].update({
        "print-prices": f"A: One base fee of ${base} per order plus material costs per gram: Students "
                        f"{cents('student','walkin')} walk-in / {cents('student','online')} online, "
                        f"Faculty/Staff {cents('faculty','walkin')}/{cents('faculty','online')}, "
                        f"Others {cents('general','walkin')}/{cents('general','online')}. See /pricingservices.html",
        "design-prices": f"A: 1-to-1 tutoring for 3D modeling: ${tutor}/{minutes}min. Design services: "
                         f"${min(design.values())}-{max(design.values())}/hr depending on affiliation. See /pricingservices.html",
    })
    regions["docs/development/commands.md"]["campus-minimum"] = f"the ${campus} campus-account minimum"
    # Only the expected values are generated. The browser test computes totals independently.
    browser = regions["tests/mobile-ux.cjs"]
    browser["base"] = str(base)
    browser["minimum"] = str(campus)
    browser["title"] = f"'quote: one ${base} order fee for multiple copies across every rate'"
    expected_rates = []
    for user in USERS:
        pair = [f"{rates[user][mode] / 100:.2f}".lstrip("0") for mode in ("walkin", "online")]
        expected_rates.append("[" + ", ".join(pair) + "]")
    browser["rates"] = "[" + ", ".join(expected_rates) + "]"
    js = regions["js/quote.js"]
    js["summary"] = "\n".join([
        " *   Walk-in: " + ", ".join(f"{u.title()} {cents(u,'walkin')}/g" for u in USERS),
        " *   Online:  " + ", ".join(f"{u.title()} {cents(u,'online')}/g" for u in USERS) + f"  (+{online}% surcharge)",
        f" *   Each order: ${base} base fee + material cost for all copies",
    ])
    js_rates = []
    for mode in ("walkin", "online"):
        row = ", ".join(f"{key}: {rates[user][mode]/100:.2f}" for key, user in
                        (("student", "student"), ("faculty", "faculty"), ("campus", "faculty"), ("general", "general")))
        js_rates.append(f"    {mode}: {{ {row} }}")
    js["prices"] = (f"  // Standard PLA rates. Dual-color or specialty filaments (PVA soluble\n"
                    f"  // supports, PETG, etc.) carry a {special}% surcharge on these base prices.\n"
                    f"  // That surcharge is NOT calculated here — noted in the disclaimer instead.\n"
                    "  var RATES = {\n" + ",\n".join(js_rates) + "\n  };\n"
                    f"  var BASE_FEE = {base:.2f}; // ${base} base fee applies once per order\n"
                    f"  var CAMPUS_MINIMUM = {campus:.2f};")
    js["campus-note"] = f"    // Campus-account payments use faculty/staff rates and a ${campus} order minimum."
    workshop, party = p["workshops"], p["birthdayParty"]
    workshop_rate = workshop["perPerson"]
    for name in ("generative-ai", "tinkercad", "fusion", "printing"):
        regions["workshops.html"][name] = f"<strong>Duration:</strong> {workshop['minutes']} minutes | <strong>Price:</strong> ${workshop_rate}"
    regions["private-events.html"]["rates"] = (f"${workshop_rate} per person for a {workshop['minutes']}-minute workshop "
                                              f"but with a minimum charge of ${workshop['privateMinimum']}")
    regions["birthday-parties.html"].update(rates=f"The cost is ${party['perPerson']} per participant, with a minimum of ${party['minimum']}",
                                           deposit=f"A ${party['deposit']} deposit is payable when making the booking.")
    promo = p["freePrintWednesday"]
    hours = promo["freeHours"]
    duration = f"{hours} hour" if hours == 1 else f"{hours} hours"
    words = "one hour" if hours == 1 else duration
    regions["free-print-wednesday.html"].update({
        "free-duration": words.title() + " of Free 3D Printing",
        "free-limit": f"{words} or less are free of charge",
        "example-duration": "less than " + ("an hour" if hours == 1 else duration),
        "discount-threshold": "longer than " + words,
        "discount": f"save {promo['socialDiscountPercent']}%",
    })
    question = f"What day can you get {duration} free prints?"
    regions["faq.html"]["free-question"] = question
    return duration, question


def markers(path, name):
    if path.endswith(".cjs"):
        return f"/* site-facts:{name} */", f"/* /site-facts:{name} */"
    if path.endswith(".js"):
        return f"// site-facts:{name}\n", f"\n// /site-facts:{name}"
    start, end = f"<!-- site-facts:{name} -->", f"<!-- /site-facts:{name} -->"
    if path.endswith(".txt"):
        return start + "\n", "\n" + end
    return start, end


def replace_regions(path, text, regions):
    marked = set(re.findall(r"(?:<!-- |// |/\* )/?site-facts:([\w-]+)", text))
    extra = marked.difference(regions)
    if extra:
        raise ValueError(f"unexpected generated regions: {', '.join(sorted(extra))}")
    for name, value in regions.items():
        start, end = markers(path, name)
        if text.count(start) != 1 or text.count(end) != 1:
            raise ValueError(f"missing or duplicate markers for {name}")
        before, rest = text.split(start)
        _, after = rest.split(end)
        text = before + start + value + end + after
    return text


def select(items, key, value):
    matches = [idx for idx, item in enumerate(items) if item.get(key) == value]
    if len(matches) != 1:
        raise ValueError(f"expected one {key} matching {value!r}")
    return matches[0]


def json_span(text, path):
    """Locate a JSON value by path without reformatting its siblings."""
    decode = json.JSONDecoder().raw_decode
    def skip(i):
        while text[i].isspace():
            i += 1
        return i
    i = skip(0)
    for key in path:
        obj = text[i] == "{"
        i = skip(i + 1)
        index = 0
        while text[i] not in "]}":
            if obj:
                field, i = decode(text, i)
                i = skip(skip(i) + 1)  # colon, then the value
            else:
                field = index
            if field == key:
                break
            _, i = decode(text, i)
            i = skip(i)
            if text[i] == ",":
                i = skip(i + 1)
            index += 1
        else:
            raise ValueError(f"missing structured-data field {path}")
    return i, decode(text, i)[1]


def schema_changes(path, obj, facts, opening, special, duration, question):
    prices = facts["prices"]
    if path == "lab-hours.html" and obj.get("@type") == "LocalBusiness":
        return {("openingHoursSpecification",): opening, ("specialOpeningHoursSpecification",): special}
    if path == "faq.html" and obj.get("@type") == "FAQPage":
        questions = obj["mainEntity"]
        matches = [i for i, item in enumerate(questions) if "free prints?" in item["name"]]
        if len(matches) != 1:
            raise ValueError("missing or duplicate free-print FAQ")
        prefix = ("mainEntity", matches[0])
        return {(*prefix, "name"): question, (*prefix, "acceptedAnswer", "text"):
                f"Free Print Wednesdays! During the Fall and Spring Semester, you can get {duration} of free 3D printing on Wednesdays."}
    if path == "pricingservices.html" and "@graph" in obj:
        graph = obj["@graph"]
        updates = {}
        for service, kind, labels in (
            ("3D Printing Services", "Walk-In", ("Student", "Faculty/Staff", "General")),
            ("3D Design & Prototyping", "Design", ("Student", "Faculty/Staff")),
        ):
            i = select(graph, "name", service)
            for label, user in zip(labels, USERS):
                j = select(graph[i]["offers"], "name", f"{label} {kind} Rate")
                price = prices["designPerHour"][user] if kind == "Design" else prices["perGramCents"][user]["walkin"] / 100
                updates[("@graph", i, "offers", j, "price")] = f"{price:.2f}"
        i = select(graph, "name", "1-to-1 Private Tutoring for 3D Modeling")
        updates[("@graph", i, "offers", "price")] = f"{prices['tutoring']['price']:.2f}"
        updates[("@graph", i, "offers", "unitText")] = f"per {prices['tutoring']['minutes']} minutes"
        return updates
    return {}


def rewrite_schema(path, text, *args):
    count = 0
    def replace(match):
        nonlocal count
        body = match[2]
        updates = schema_changes(path, json.loads(body), *args)
        if updates:
            count += 1
        for keys, value in updates.items():
            start, end = json_span(body, keys)
            encoded = json.dumps(value, ensure_ascii=False, indent=2).replace("<", r"\u003c")
            if isinstance(value, list):
                # Keep the page's compact day arrays and existing four-space nesting.
                encoded = re.sub(r'"dayOfWeek": (\[[^\]]*\])', lambda m: '"dayOfWeek": ' +
                                 json.dumps(json.loads(m[1])), encoded)
                encoded = encoded.replace("\n", "\n    ")
            body = body[:start] + encoded + body[end:]
        return match[1] + body + match[3]
    text = re.sub(r'(<script type="application/ld\+json">)(.*?)(</script>)', replace, text, flags=re.S)
    if count != 1:
        raise ValueError("expected exactly one matching JSON-LD block")
    return text


def generated_files(root, problems):
    facts = json.loads((root / "site-facts.json").read_text())
    regions = defaultdict(dict)
    opening, special, hours, answer = hours_outputs(facts["hours"], regions)
    duration, question = price_outputs(facts["prices"], regions)
    for path, entries in regions.items():
        try:
            original = (root / path).read_text()
            content = replace_regions(path, original, entries)
            if path in ("lab-hours.html", "pricingservices.html", "faq.html"):
                content = rewrite_schema(path, content, facts, opening, special, duration, question)
            yield path, original, content
        except (ValueError, KeyError, OSError) as exc:
            problems.append(f"{path}: {exc}")
    for path in ("api/site-info.json", "agent-guide.json", "api/pages.json"):
        try:
            original = (root / path).read_text()
            obj = json.loads(original)
            if path == "api/site-info.json":
                obj["hours"].update(hours)
                questions = obj["commonQuestions"]
                questions[select(questions, "url", "/lab-hours.html")]["answer"] = answer + " See /lab-hours.html for updates."
            elif path == "agent-guide.json":
                examples = obj["example_interactions"]
                examples[select(examples, "user_query", "What are the Illinois MakerLab hours?")]["sample_response"] = (
                    "Illinois MakerLab is located in BIF Room 3030 at UIUC. " + answer +
                    " Check updates at https://makerlab.illinois.edu/lab-hours.html.")
            else:
                pages = obj["pages"]
                pages[select(pages, "slug", "free-print-wednesday")]["description"] = (
                    f"Get {duration} of free 3D printing every Wednesday during Fall and Spring semesters. "
                    "Learn about this popular MakerLab program.")
            yield path, original, json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
        except (ValueError, KeyError, OSError) as exc:
            problems.append(f"{path}: {exc}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="list stale files without writing")
    args = parser.parse_args()
    try:
        problems = []
        changes = [(path, expected) for path, actual, expected in generated_files(ROOT, problems) if actual != expected]
        if problems:
            for path, _ in changes:
                print(path)
            for problem in problems:
                print(problem, file=sys.stderr)
            return 1
        for path, expected in changes:
            if not args.check:
                (ROOT / path).write_text(expected)
            print(path)
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        print(f"site-facts: {exc}", file=sys.stderr)
        return 1
    if not changes:
        print("Site hours and prices are in sync.")
    return int(args.check and bool(changes))


if __name__ == "__main__":
    sys.exit(main())
