# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Static HTML/CSS/JS website for the Illinois MakerLab (makerlab.illinois.edu) - the world's first business school 3D printing lab at UIUC. Migrated from Squarespace in November 2025. Page and post counts live in `api/pages.json` and `api/blog/posts.json` (`total`).

## Development Commands

Local server: `python3 -m http.server 8000`. Validate before push: `python3 scripts/validate_agent_data.py`.
**Full script reference** (toolkit/nav/blog-index/accessibility/schema/availability/GA helpers): [docs/development/commands.md](docs/development/commands.md).

## Deployment

Automatically deploys to GitHub Pages on push to `main` (legacy branch mode — no Actions workflow needed). No build step required - static files only. Run `python3 scripts/validate_agent_data.py` locally before pushing.

- **Live site**: https://makerlab.illinois.edu (custom domain, verified)
- **GitHub Pages**: https://vishalsachdev.github.io/makerlab/
- **Google Analytics**: G-R2GVFSKNPE (all active pages — run `scripts/add_ga_tracking.py` after adding new pages)

## Data & Privacy (PII) — this repo is PUBLIC

**Never commit or push PII.** The repo is public (GitHub Pages, Free plan — can't go private without taking the live site down). PII = parent/camper names+emails+phones, addresses, minor DOBs, and IPay/payment data (transaction IDs, payment reference IDs).

- Registration dumps, cancellation logs, refund memos, and recipient lists are **local-only** and gitignored: `data/cancellations.csv`, `data/early-bird-registrations.csv`, `data/refund-memo-*.md`, `data/registrations-*`, `data/*ReportDump*`, `data/*.xlsx`, `data/*recipients*`.
- FormBuilder report exports (`Registrations_ReportDump_*.xlsx`, `ReportDump_*.csv`) contain payment data — keep them **out of the repo** (store in `~/Downloads` or a non-repo folder), never under `data/`.
- Before any commit touching `data/`, run `git status` and confirm no PII file is staged. `data/summer-camps-2026.json` (camp config) is the only safe-to-commit file in `data/`.
- **History was purged** of previously-committed PII on 2026-05-30 (git-filter-repo + force-push). Anything public before then is already exposed — treat those emails/IPay IDs as compromised.

## Architecture

Endpoint inventory, courses and issue templates: [docs/development/agent-reference.md](docs/development/agent-reference.md).

Static site: `*.html` pages at root, `blog/` (counts in `api/blog/posts.json`), `courses/`, `summer/`, `css/`, `js/`, `images/`, `api/` (LLM-agent JSON), `scripts/` (Python utilities), `archive/`.
**Full directory map**: [docs/development/architecture.md](docs/development/architecture.md).

⚠️ **Never run `archive/generate_site.py`** — it's the archived one-time Squarespace migration generator and will overwrite current HTML files from stale JSON. All content is edited directly in HTML now.

## Navigation

Dropdown navigation with two menus:
- **About** → About Us, Lab Staff, Partners, FAQ
- **Services** → Services & Pricing, Summer Camps, Birthday Parties, Workshops, Courses, Resources

Top-level links: About▾, Services▾, Order, Summer Camps, Lab Hours, Contact

To update navigation site-wide, edit the templates in `scripts/update_nav.py` (NAV_ROOT, NAV_SUBDIR, NAV_ARCHIVE for different path depths) and run:
```bash
python3 scripts/update_nav.py
```
Nav templates include ARIA attributes for accessibility. When editing, preserve `aria-haspopup`, `aria-expanded`, `role="menu"`, and `role="menuitem"` attributes.

Footer has four sections: Illinois MakerLab (address), Services & Pricing (quick links including Summer Camps), Resources, Connect (social + contact). Footer links also updated by `update_nav.py`.

## Branding

Illinois brand colors defined in CSS variables:
- `--illinois-orange: #FF5F05`
- `--illinois-blue: #13294B`

Uses Illinois Campus Brand Toolkit CDN:
- CSS: `//cdn.toolkit.illinois.edu/3/toolkit.css`
- JS: `//cdn.toolkit.illinois.edu/3/toolkit.js`


## Blog Generation (Monthly Workflow)

Scripts in `scripts/podio/` extract orders from Podio to generate blog content. Run monthly:

```bash
cd scripts/podio
python extract_orders.py      # Extract recent orders
python fetch_images.py        # Download images for selected orders
```

See `scripts/podio/README.md` for full workflow. Requires `.env` with Podio credentials.

## Summer Camps (Summer 2026)

Source of truth for camp operations data is `data/summer-camps-2026.json` — do not hand-edit duplicated camp facts. Regenerate + validate:
```bash
python3 scripts/sync_summer_data.py
python3 scripts/validate_agent_data.py
```
**Full ops runbook** (FormBuilder refunds/cancellations, token renewal, capacity gotchas, business-office refund memos): moved to the **private makerlab-camps repo** — `docs/operations/summer-camp-operations.md` in `vishalsachdev/makerlab-camps` (local: `~/admin/makerlab-camps`). A pointer stub remains at [docs/operations/summer-camp-operations.md](docs/operations/summer-camp-operations.md). File future cancellation/ops issues in makerlab-camps, not here.


## Accessibility

The site follows WCAG 2.1 AA practices:
- Skip-to-content link on all pages (`<a href="#main-content" class="skip-link">`)
- ARIA attributes on nav dropdowns (`aria-haspopup`, `aria-expanded`, `role="menu"`, `role="menuitem"`)
- Keyboard navigation for dropdown menus (Enter/Space/Escape/Arrow keys) in `js/main.js`
- `aria-current="page"` set dynamically on active nav link
- All blog images have `alt` text (either original or generated from post title)
- All iframes have `title` attributes
- Proper heading hierarchy (h1 → h2, no gaps) on all pages


## Known Issues (WEBMASTER-TODO.md)

- Workshops page: no active workshops scheduled (Eventbrite links removed)
- Some historical blog posts note "images no longer available" (Squarespace CDN expired)

## Key Contacts

- **Director**: Dr. Vishal Sachdev
- **Executive Director**: Dr. Aric Rindfleisch
- **Email**: uimakerlab@illinois.edu
- **Location**: BIF Room 3030, UIUC

## Current Equipment (confirmed October 30, 2026)

The current filament-printer fleet includes Bambu Lab P1 with AMS 2 combo,
Bambu Lab H2D Combo, and Elegoo Neptune Max. No resin printing is offered.
Staff use Bambu Studio for Bambu Lab printers. Do not infer a P1 variant,
Neptune generation, build dimensions, nozzle sizes, or installed options from
these names. Confirm job-specific fit and profiles with staff. Published rates,
the once-per-order $4 fee, and the campus-account minimum are unchanged.
Historical Ultimaker partnership/course/blog references are historical records.

## Current Focus

**Fall 2026, lab open since Mon Aug 31.** Hours Mon/Fri 1–7, Tue/Thu 2–7, Wed 2–7 PM (Wed from 2 PM since 2026-11-29); gurus Bayu (ops lead, Mon–Thu 4–7, Fri 1–7), Aldo Villanueva (Tue/Thu 2–5), Sahib Bedi (Mon 1–5), Brando Suarez (Wed 2–5, hired Nov 2026). Hours are hand-edited in seven places that move together: `lab-hours.html` (table, meta description, JSON-LD), `api/site-info.json` (`hours` and the `commonQuestions` answer), `agent-guide.json` sample response, `llms.txt` (two lines), `free-print-wednesday.html`; dated notices use `specialOpeningHoursSpecification` + `hours.notices[]`. `tests/test_fall_2026_reopening.py` checks they agree. Last open day Fall 2026: Wed Dec 9; reopens week of Jan 25, 2027. Private client work and operational follow-ups belong in `~/admin/makerlab-camps/docs/operations/prompt-ops-followups-2026-11-15.md`; treat older status as unverified until checked there.

## Roadmap

- [x] Squarespace migration (Nov 2025)
- [x] SEO: Schema.org JSON-LD on key pages, breadcrumbs, BlogPosting on all posts
- [x] Accessibility: skip links, ARIA nav, keyboard nav, heading hierarchy, alt text, iframe titles
- [x] LLM agent support: llms.txt, agent-guide.json, OpenAPI spec, posts.json with real dates/tags
- [x] ChambanaMoms campaign text deliverables
- [x] ChambanaMoms campaign images (2 social posts, round-up thumbnail, Facebook album photo)
- [ ] Podio: archive the 38 unused apps as a knowledge base; decide in Jan 2027 whether the 5 in-use apps move to Microsoft 365 (GlobiMail kept, decided 2026-10-16; now $25/mo Plus from 2026-11-05, options review assigned to Sahib, Podio Projects item 120; see makerlab-camps review)
- [ ] Monthly blog generation workflow from Podio orders
- [x] Commit Podio audit/automation scripts
- [x] Email auto-reply GitHub Action (Podio → OpenAI → SendGrid pipeline) — **deactivated 2026-05-12** (workflow file removed; recover from git history if revisited)
- [x] 3D Print Quote Calculator (STL/OBJ upload, Three.js preview, real-time pricing)
- [x] MakerLab Teams Bot POC — Power Automate "orders" keyword flow (SharePoint → Teams group chat)
- [x] Registration data pipeline: FormBuilder API → availability badges on website
- [x] Daily availability updates — GitHub Actions workflow (`.github/workflows/update-availability.yml`, 14:00 UTC when scheduled); needs repo secret `FORMBUILDER_TOKEN`. **Off-season:** schedule commented out 2026-08-03 and the workflow disabled in GitHub 2026-09-14 (`gh workflow enable 275662132` plus uncomment the cron to restore). (History: Cloudflare Worker → local launchd → GitHub Actions, 2026-05-12. Local launchd plist renamed `.disabled`; `scripts/daily_availability_cron.sh` kept as fallback.)
- [x] Summer camp instructor job postings + staff schedule + hiring landing page
- [ ] Before restoring camp automation, have Vishal verify and renew the FormBuilder token in both repositories. Its recorded expiry was 2026-11-08; current validity has not been tested.
- [ ] **Jan 2027: restore summer camp tooling** before registration opens: `git mv` the two skills back from `.claude/skills-disabled/` (see its README) and move the camp memories back from `~/.claude/projects/-Users-vishal-code-makerlab/memory/archive/`. Reconcile the `summer.html` refund wording with the 50%-flat tier first.

## Session Log

### 2026-11-29
- Completed: AEO work finished and live. PR 42 (founding year 2013, homepage question H2, pricing "as of" date, public-only deploy; Pages source switched to GitHub Actions, internal files now 404), PR 43 (blog link fixes, `scripts/check_internal_links.py`, `dateModified`), PR 44 (update dates, accessibility; Lighthouse 95-100), PR 45 (end-of-semester closure: last day Wed Dec 9, reopen week of Jan 25, 2027), PR 46 (Brando Suarez on Lab Staff; Wednesday hours 2-7 PM). Hours live in seven places; `tests/test_fall_2026_reopening.py` checks they agree. GA4 traffic: private `traffic/` folder (git-excluded, `traffic/README.md`), annual report dashboard "MakerLab Website: 2026 in Review" at https://claude.ai/artifact/9nJbLmNz9uujtTLKNmCdDt (shared by link). Team email (closing, Dec 9 pizza dinner 6-7 PM with Aric, website report) staged in Thunderbird Drafts, not sent. Reply to Wil Bingman (Extension makerspace questions) drafted for Vishal to send from Outlook.
- Next: (1) Send the staged team email. (2) Send the Wil Bingman reply from uimakerlab@ in Outlook. (3) Draft PR 47, hours and prices from `site-facts.json`: add the Nov 29 Wednesday start to the source (its `--check` fails after merging main), decide whether to keep workshop, party, merchandise and shipping prices in scope, run two Codex review rounds, verify no visible text changed. (4) Is the Elegoo Neptune Max retired? The site still lists it. (5) Homepage footer social icons fail Lighthouse tap-target size (Home scores 95); fix in `scripts/update_nav.py`. (6) January: spring hours PR (new table, remove closure notice, homepage tile); roll the traffic report to 2027 (`traffic/README.md`). (7) Refresh traffic: `python3 traffic/pull.py`, then ask Claude to refresh the dashboard; check the AEO milestone after Dec 6.

*Older entries archived to `docs/session-archive.md`.*
