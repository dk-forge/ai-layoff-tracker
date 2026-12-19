# Growth features runbook

Written for a Claude session with no memory of the build (plugin 2.20.210,
branch `claude/growth-press-magnet`, 2026-09-24). Every feature below runs on
its own: WP-cron inside the plugin, or an existing GitHub workflow. Nothing
here sends email to a journalist without an admin click.

Common checks for everything on this page:

- `php -l` every file you touch; run the named test before and after.
- An FTP deploy runs no activation hook. The new tables (`wp_alt_press_contacts`,
  `wp_alt_follows`, and the `admitted_by` column on `wp_alt_company_directory`)
  are created by version-gated `dbDelta` calls on the first request after a
  version bump. If a table is missing, bump `Version:` + `ALT_VERSION` and load
  any page once.
- WP-cron needs traffic. If a scheduled hook has not run, list it with
  `wp cron event list` (owner, over SSH) or load any page to trigger it.

---

## 1. Resume call to action

**What it does.** A quiet line, "Changing jobs? / Laid off? / Returning to
work? / New grad or student?", then "Tailor your résumé" linking to
asktherecruiter.com with `utm_source=ai-layoff-tracker&utm_medium=referral&utm_campaign=<surface>`.
The line is picked by `crc32(surface|seed)` so each page is stable in cache.
Surfaces: report pages (`report`, after the citable card, never inside it),
company pages (`company`, inside the existing next-step block), chart embeds
(`embed`), digest footer (`digest`).

**Not on state/facet pages, on purpose.** `railway/tests/test_next_step_block.py`
pins the product off those pages (a reporter slices data there). The owner
must change that ruling in the test's docstring before anyone adds it.

**Where.** `ai-layoff-tracker.php`: `ALT_RESUME_CTA_DEFAULT_BASE`,
`alt_resume_cta_base()`, `alt_resume_cta_url()`, `alt_resume_cta_lines()`,
`alt_resume_cta_html()`, `alt_next_step_tool_url()`. Digest footer: the
`resume` block in `alt_digest_footer_blocks()` (`includes/subscribe.php`) and
its mirror `FOOTER_BLOCKS` in `railway/digest_layout.py`; the payload field
`resume_cta_url` in `includes/digest-api.php`.

**Change the destination.** Set the WP option `alt_resume_cta_base` (for
example `wp option update alt_resume_cta_base https://app.example.org`). A value
that is not a valid http(s) URL falls back to the default. The relay footer
only accepts a URL on the same host as the unsubscribe link; on another host it
falls back to `RESUME_CTA_DEFAULT_URL`. So a different domain also needs
`RESUME_CTA_DEFAULT_BASE` in `digest_layout.py` changed, together with the PHP
constant. `test_resume_cta.py` fails if the two literals differ.

**Broken looks like.** Links without `utm_` params, or the old sandbox
Railway hostname, in page source. **Test:** `railway/tests/test_resume_cta.py`,
`test_digest_sender.py` (footer parity across the three renderers).

### 1b. Layoff-to-resume line and its click counter (todo#2983)

**What it does.** One line on every company page and in the daily and weekly
digest: "Laid off from <company>? Check your resume against open jobs, free."
The link goes to `/blog/wp-json/layoffs/v1/resume-go?m=<medium>&c=<slug>`,
which adds 1 to a daily total and redirects (302) to `/resume-score` with
`utm_source=ai-layoff-tracker&utm_medium=company-page|digest-email&utm_campaign=layoff-resume-loop&utm_content=<slug>`.
It exists because PostHog sees no `/blog` session at all, so it could not say
whether anyone clicked (2026-12-18: 0 campaign sessions, 56 site-wide in 24 days).

**What is stored.** `wp_alt_resume_clicks`: day, medium, slug, human, bot.
No address, no user agent. A bot-like or empty user agent counts as `bot`; a
HEAD is not counted; one address adds at most `ALT_RESUME_CLICK_CEILING` per ten
minutes. The reader is always redirected. A mail scanner with a browser user
agent counts as human, so read `digest-email` and `company-page` apart.

**Read it.** `WP_API_KEY=... python3 railway/resume_loop_report.py --days 28`
(keyed `GET /layoffs/v1/resume-clicks?days=N`). Exit 3 is UNKNOWN, never zero.

**Where.** `includes/resume-click.php` (counter, routes),
`includes/atr-signup-cta.php` (`alt_layoff_resume_*`, the line and the href),
`includes/digest-briefing.php` (the digest line after "Biggest cuts").
Without `resume-click.php` loaded the line links straight to `/resume-score`.

**Broken looks like.** The report reads zero human clicks while company pages
get traffic, or `/resume-go` does not answer 302. **Test:**
`railway/tests/test_resume_click_counter.py`, `test_layoff_resume_loop.py`.

## 2. Company, country and US state pages

**What it does.** Every employer with a source-linked event has
`/company-layoffs/<slug>/`, and every country, US state and industry has a
facet page. Each has its own canonical, title and meta, Dataset and
BreadcrumbList JSON-LD (indexable pages only), a headline stat, sources, a
thin-content floor (companies: 2 events; facets: 10 entries) with
`noindex,follow` below it, and a self-served sitemap. New in 2.20.210: a
year-by-year **timeline** (`templates/partials/timeline.php`,
`alt_timeline_by_year()` in `includes/facet-pages.php`). It counts an
in-progress month as of today (`to_date`).

**Auto-update.** `.github/workflows/company-directory-autopilot.yml` runs
**daily** at 14:20 UTC on the self-hosted runner. It admits new employers and,
new in 2.20.210, **promotes** its own `noindex` admissions that have reached
the floor (`alt_company_directory_promote_autopilot()`). Only rows with
`admitted_by = 'autopilot'` are promoted. An editor's noindex is never touched.

**Owner decision pending.** Rows admitted before 2.20.210 have
`admitted_by = ''` and are not promoted. If every existing `noindex` row came
from the autopilot, one statement fixes them:
`UPDATE wp_alt_company_directory SET admitted_by='autopilot' WHERE review_status='noindex';`
Only run it if no editor ever set noindex by hand.

**Broken looks like.** The run summary shows "Promoted to indexable (final
call): 0" for weeks while companies clearly have 2+ events, or the workflow
is red. Read the run log. The server decides everything, so a red run is
usually an HTTP failure. **Tests:** `test_company_pages_auto_update.py`,
`test_facet_timeline.py`, `test_facet_pages.py`.

**This year's WARN notices (2.20.234).** US state pages with notices dated
this year add a year block (`includes/state-warn.php`,
`templates/partials/state-warn.php`): by month, top employers, cities (read
from the WARN excerpt), latest-notices table, FAQ + FAQPage JSON-LD, and a
"<State> WARN notices <year>" title. Broken looks like a state page titled
"Layoffs in <state>" in a year it clearly has notices. **Test:**
`test_state_warn_pages.py`.

## 3. Embeddable charts

**What it does.** Every chart card with an id in `EMBED_OK` (`assets/layoffs.js`)
has an Embed button. It opens "Embed this chart" with copyable code: the iframe
(`?alt_chart_embed=1&chart=<id>`), then a plain paragraph with **Source: AI
Layoff Tracker** (a followed link to the tracker view) and **CC BY 4.0**. The
framed page (`templates/page-chart-embed.php`) repeats source and licence in
its footer, plus the `embed` resume link (nofollow).

**Broken looks like.** Copied code without the Source paragraph, or a
`nofollow` on the source link. **Test:** `test_embed_attribution.py`.

## 4. Monthly report and press

**What it does.** `/ai-layoff-tracker/report/?period=YYYY-MM` renders live.
Monthly mode now adds: top employers, top US states and top countries, a CSV
link for exactly that period (`alt_mr_csv_url()`), a press contact line, and a
"Press release summary" textarea (`alt_mr_pitch()`) under the card.

**Schedule.** WP-cron `alt_monthly_report_tick` runs daily at 10:00 UTC
(06:00 ET). From the **first business day** of a month
(`alt_mr_first_business_day()`: skips weekends, New Year's Day and its Monday
observance, and Labor Day), it freezes the previous month's figures and pitch
into the option `alt_monthly_report_latest`. That is always on or before
the national announcement survey's first-Thursday release, except when 1 January is itself the first
Thursday. `/press` shows it under "Latest monthly report" (`#alt-latest-monthly`).

**Broken looks like.** `/press` has no "Latest monthly report" section after
the first business day. Then `alt_monthly_report_latest` is missing or stale:
`wp option get alt_monthly_report_latest`, then `wp cron event run alt_monthly_report_tick`.
**Test:** `test_monthly_report.py`.

## 5. Press list (journalist contacts)

**What it does.** Tools > Press list (admin only, `manage_options` plus nonces).
Holds name, outlet, email, beat, consent/source note, status, last contacted.
You can add a contact, import a CSV (header row required:
`name,outlet,email,beat,consent_note`), or copy the opted-in `/press` signups.
**Sending:** tick contacts and click Send. Each ticked, active contact not yet
pitched this period gets one plain-text `wp_mail` with the frozen pitch and an
opt-out link. The opt-out asks for a POST confirm, then records `opted_out` +
`opted_out_at`. A re-import never re-activates an opted-out contact.

**Owner action.** There is no journalist list, and none may be bought or
scraped. Who goes on the list, and on what basis, is the owner's decision.
Mail goes through `wp_mail`, which the Brevo plugin sends under its own From
identity.

**Broken looks like.** Send reports "Sent 0 of N". Check the contacts are
`active` and not already pitched for this period, and check Brevo's plugin
log. **Test:** `test_press_list.py` (no scheduled send, one `wp_mail` call site).

## 6. Follow a company or a US state

**What it does.** A "Follow <name>" form on company pages and US state pages.
It calls the digest's own `alt_digest_signup()`, which keeps the reader's
existing lists and adds the layoff list, so the existing confirmation email is
the double opt-in. The follow is stored `pending` in `wp_alt_follows`.
`alt_digest_confirm()` fires `alt_digest_confirmed`, which activates it. Each
digest, `alt_follows_section_for()` composes up to 10 matching rows: written in
the window, or announced or effective in it. The relay (`follow_section` in
`/digest-recipients`, appended by `railway/digest_send.py`) and the wp_mail
fallback add it after the reader's sections, for layoff-list readers only.
`alt_follows_cleanup` (WP-cron, daily) deletes follows of unsubscribed or
deleted subscribers, and pending ones older than 30 days.

**Broken looks like.** Followers get no "What you follow" block during a week
with matching rows. Check that `alt_follows_db_version` is set, that the row's
status is `active` (the reader clicked confirm), and that the subscriber is
`confirmed` with the layoff list at this frequency. **Test:** `test_follow_alerts.py`.

**City follows (2.20.262, built switched OFF, owner ruling 2026-10-14).**
Same table, same opt-in, kind `city`, value `ST|City`. There is no city
column, so a city is matched through `alt_state_warn_city()`, the reader behind
the state page's city list; an employer name containing the city never
matches. Off until the WP option `alt_follow_city` is true (or the constant
`ALT_FOLLOW_CITY`). While off, the "Follow a city" form on US state pages
renders nothing, the submit handler refuses the kind, and stored city follows
match nothing. To arm: `wp option update alt_follow_city 1`, then check one
state page shows the form. **Test:** `test_follow_city_flag.py`.

**Stop / preferences / welcome (2.20.213, owner decisions 2026-09-27).**
`includes/subscriber-prefs.php`. Each follow in the digest carries a
"Stop following X" link (`/ai-layoff-tracker/stop-follow/<token>/`, GET asks,
POST stops); every footer links the reader's own
`/ai-layoff-tracker/preferences/<token>/` page (less mail at once, more mail
by confirmation email); a first confirmation sends one welcome, capped at
`ALT_WELCOME_DAILY_CAP` (40) a day, seen as `welcome_mail` in
`/subscriber-stats`. A dead link page means the row is gone or unsubscribed.
**Test:** `test_email_owner_decisions.py`.

## 7. Author box

**What it does.** "About the author" plus a Person JSON-LD node on report,
company, US state, methodology and press pages. **It is invisible until the
owner fills `ALT_AUTHOR_PROFILE` in `includes/author-box.php`** (look for
`TODO_OWNER_BIO`). Both name and bio are required. **Test:** `test_author_box.py`.

## 8. Corrections log and update log pages (2.20.306)

- **Where:** `includes/public-logs.php`. `/ai-layoff-tracker/corrections/` renders `alt_corrections_log` (the same option the tracker page and `/wp-json/layoffs/v1/corrections` read). `/ai-layoff-tracker/update-log/` renders `data/update-log.json`. Both are in `/layoff-logs-sitemap.xml`.
- **How it updates:** corrections are live as they are logged. The update log is built from `docs/release-notes.d/*.md`: after adding or releasing a note, run `python3 railway/build_update_log.py` and commit the JSON. A note shows only once its `version:` is released (not `vNEXT`, not newer than the plugin's `Version:`).
- **How to tell it broke:** either URL 404s (rewrite not flushed: it flushes once per version), or `railway/tests/test_public_logs_pages.py` fails with "update-log.json is stale".
- **Fix:** stale JSON, regenerate. A 404 after a deploy, request any page once more (the per-version flush runs on `init`), then check `alt_public_logs_rewrite_ver`.

## Press targets for the monthly report (drafted 2026-09-29)

The press list stays the owner's call (includes/press-list.php): no scraped or
bought addresses. This is where to look, not who to add. For each outlet, find
the reporter who covered AI and layoffs in the last 30 days (their byline page
usually lists a public email or a tips form), and record the basis in
`consent_note` ("public byline email, covers AI and jobs").

| Beat | Outlets to check first |
|---|---|
| AI and work | Axios (Markets, AI+), Business Insider (Tech, Careers), Fortune (Future of Work), The Information, Semafor Tech |
| Layoffs and labor | Bloomberg (Work Shift), Reuters (US and Europe business), CNBC (Work), HR Dive, Fast Company (Work Life) |
| Data and charts | Visual Capitalist, Statista news, Axios Visuals, Chartr, The Economist data team |
| Europe | Handelsblatt, FT (work and careers), Sifted, Les Echos, NRC |
| Newsletters | Morning Brew, TLDR AI, Ben's Bites, The Neuron, Exponential View |

Send once a month, on the report's release day, from the Press list screen.
The pitch text is generated from the frozen monthly figures (alt_mr_pitch),
now including "Employers that named AI as a reason". Keep the list to people
who cover this beat; unsubscribes are honoured automatically.

## Digest signup and confirmation

Brief 08 uses the S1 location picker and flags from Talent Intelligence Tracker
(`b0c2996ea2bb7b46aaadffdba7ebcdbf2f83af8a`). The three example metros from S1
use their main city names. The form writes the places to the ALT subscriber row.
The signed preferences page displays the saved places, lists and frequency.
The existing digest editions still use their current geographic coverage.

Confirmation uses WordPress's bundled PHPMailer with the ChemiCloud local
mail transport. This is separate from the Brevo delivery path for digests and
welcome emails. Before deploying a transport change, verify local mail on a
throwaway site with a test mailbox. Check the original MIME for aligned sender
authentication, a direct confirmation link and no open pixel. If the local
mailer rejects the message, signup shows the existing error and permits a retry.
