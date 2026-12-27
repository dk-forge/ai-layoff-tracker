<?php if (!defined('ABSPATH')) exit;
/**
 * Public "Data Sources" page, the verifiable directory of every pipeline the
 * tracker pulls from, rendered as scannable tables. The US state WARN registry
 * links come straight from the same alt_state_warn_urls() map the importer
 * stamps onto notices, so they can never drift from what we actually scrape.
 * Linked from the tracker headline ("why this is verified"), the lead bar, and
 * the methodology FAQ.
 */
$alt_state_names = array(
    'AK' => 'Alaska', 'AL' => 'Alabama', 'AZ' => 'Arizona', 'CA' => 'California',
    'CO' => 'Colorado', 'CT' => 'Connecticut', 'DC' => 'District of Columbia',
    'DE' => 'Delaware', 'FL' => 'Florida', 'GA' => 'Georgia', 'HI' => 'Hawaii',
    'IA' => 'Iowa', 'ID' => 'Idaho', 'IL' => 'Illinois', 'IN' => 'Indiana',
    'KS' => 'Kansas', 'KY' => 'Kentucky', 'LA' => 'Louisiana', 'MA' => 'Massachusetts',
    'MD' => 'Maryland', 'ME' => 'Maine', 'MI' => 'Michigan', 'MN' => 'Minnesota',
    'MO' => 'Missouri', 'MT' => 'Montana', 'MS' => 'Mississippi', 'NC' => 'North Carolina',
    'NV' => 'Nevada', 'NH' => 'New Hampshire', 'WV' => 'West Virginia', 'WY' => 'Wyoming',
    'ND' => 'North Dakota', 'NE' => 'Nebraska', 'NJ' => 'New Jersey',
    'NM' => 'New Mexico', 'NY' => 'New York', 'OH' => 'Ohio', 'OK' => 'Oklahoma',
    'OR' => 'Oregon', 'PA' => 'Pennsylvania', 'RI' => 'Rhode Island',
    'SC' => 'South Carolina', 'SD' => 'South Dakota', 'TN' => 'Tennessee',
    'TX' => 'Texas', 'UT' => 'Utah', 'VA' => 'Virginia', 'VT' => 'Vermont',
    'WA' => 'Washington', 'WI' => 'Wisconsin',
);
// Ingest cadence, DERIVED from railway.toml via data/ingest-schedule.json.
// This page had "twice daily" typed into it in eight places and kept saying so
// for six days after the cron halved on 2026-08-14. A cadence with no generator
// behind it has nothing to fail when the schedule moves. Empty string when the
// schedule is unreadable, and every sentence below is written to read correctly
// without it rather than fall back to a guess.
$alt_cad     = function_exists('alt_ingest_cadence_phrase') ? alt_ingest_cadence_phrase() : '';
$alt_cad_sp  = $alt_cad ? ' ' . $alt_cad : '';          // leading space form
$alt_cad_c   = $alt_cad ? ', ' . $alt_cad : '';         // leading comma form
$alt_ed_days = function_exists('alt_ingest_rotation_days') ? alt_ingest_rotation_days('news_editions') : 0;
$alt_state_urls = function_exists('alt_state_warn_urls') ? alt_state_warn_urls() : array();
ksort($alt_state_urls);
// States not yet in the automated WARN feed, in plain English, the gap is
// disclosed, not hidden. Each row: [state, reason, status, source URL].
// Two honest buckets: (A) publishes public data we haven't wired an importer
// for yet, and (B) no usable public register at all (confidential or unposted),
// where cuts reach the tracker only via SEC filings and named news.
// Each row: [state, reason, status, source URL, 2-letter code]. The code lets us
// attach the official BLS unemployment rate (a separate context metric) below.
$alt_gap_states = array(
    // (A) Publishes, but not fully countable
    array('Oklahoma', 'The Employment Security Commission publishes WARN notices only through a JavaScript portal that renders no list a reader or an importer can parse. A routine coverage review in August 2026 checked eight routes and found no machine-readable surface anywhere. The portal page carries no table markup, offers no spreadsheet, CSV or PDF download, and exposes no documented feed or API. The state open-data catalogue holds no WARN dataset, and the state\'s own workforce page links to the portal instead of publishing a list. Crawling is expressly permitted, so this is a technical absence and not a refusal. The notices themselves do carry affected-employee counts, so the data would be usable the day it is published in a readable form. We estimate 30 to 60 notices a year are missed this way. Oklahoma cuts still reach the tracker through SEC filings and named news.', 'Portal only, no readable feed', 'https://www.employoklahoma.gov/Participants/s/warnnotices', 'OK'),
    array('West Virginia', 'WorkForce WV is imported and its cumulative summary PDFs are fully parsed. But the newest summary the state has published stops at 3 January 2025. Everything since then is posted as an individual notice letter. Most of those are image-only scans with no machine-readable text, so the affected-employee count exists only as pixels. We read every letter that has a text layer. We skip the scans rather than guess at a number, so West Virginia notices from 2025 onward are currently under-counted. Those cuts still reach the tracker through SEC filings and named news.', 'Publishes notices, most recent ones are image scans', 'https://workforcewv.org/job-seeker/layoffs-downsizing/warn-listing/', 'WV'),
    // (B) No usable public register
    array('Arkansas', 'Treats WARN filings as confidential employer records. The Division of Workforce Services receives them but is barred from releasing company-level data under the Arkansas FOIA exemption, so there is no public list to import. Arkansas cuts still reach the tracker when a company files with the SEC or a named outlet reports them.', 'Confidential by law', 'https://dws.arkansas.gov/', 'AR'),
    array('Wyoming', 'The Department of Workforce Services tracks filings internally but does not host a public, centralized WARN register. Wyoming cuts reach the tracker through SEC filings and named regional news instead.', 'No public register', 'https://dws.wyo.gov/', 'WY'),
    array('New Hampshire', 'NH Employment Security handles WARN filings as internal business-compliance records and does not publish a usable public feed. New Hampshire cuts reach the tracker through SEC filings and named news instead.', 'No public register', 'https://www.nhes.nh.gov/', 'NH'),
);
$alt_unemp = function_exists('alt_state_unemployment') ? alt_state_unemployment() : array();
?>
<main class="alt-wrap alt-sources-page">
  <p class="alt-eyebrow">AskTheRecruiter · AI Layoff Tracker</p>
  <h1>Data Sources</h1>
  <p class="alt-lead"><span class="alt-lead-text">Every number in the tracker traces back to one of the sources below. That means an official government filing, a legally required layoff notice, an EU restructuring record, or a named news report. Nothing is estimated or modeled into existence. Each row links to the raw source so you can check it yourself.</span></p>
  <?php /* This row said "Methodology" and went to #alt-metric-definitions on
       the DASHBOARD - the short summary - so the one page with a methodology
       in its own H1 was unreachable from the sibling row of the page next to
       it. Four labels across the tracker pointed at one subject and two of
       them did not arrive at it. The label is now the same words the dashboard
       and the press page already use for this destination, "How we count", and
       it goes to the page. */ ?>
  <p><a href="<?php echo esc_url(home_url('/ai-layoff-tracker/')); ?>">&larr; Back to the tracker</a> · <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/methodology/')); ?>">How we count</a> · <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/ai-quotes/')); ?>"><?php echo esc_html(alt_page_link_label('page-ai-quotes.php', 'AI layoffs, in the employer\'s own words')); ?></a> · <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/press/')); ?>">Press kit and soundbites</a> · <a href="https://github.com/dk-forge/ai-layoff-tracker/blob/main/railway/sources/warn.py" target="_blank" rel="noopener">Source code</a></p>
  <?php $alt_lu = function_exists('alt_data_last_updated_label') ? alt_data_last_updated_label() : ''; ?>
  <?php if ($alt_lu) : ?><p class="alt-muted"><b>Data last updated:</b> <?php echo esc_html($alt_lu); ?> (the last time the database actually changed). Live collector status is on the <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/ai-tracker-health/')); ?>">health page</a>. Note: <b>this source list is a reference.</b> It changes only when we add or remove a collector, which happens on a deploy, not every day. So it is honest for the list to stay the same between updates.</p><?php endif; ?>

  <nav class="alt-src-toc" aria-label="On this page">
    <b>On this page:</b>
    <a href="#alt-src-glance">Sources at a glance</a> &middot;
    <a href="#alt-state-warn">US state WARN</a> &middot;
    <a href="#alt-src-gaps">States not in the feed yet</a> &middot;
    <a href="#alt-src-global">Why most countries appear through news</a> &middot;
    <a href="#alt-src-news">Worldwide news outlets</a> &middot;
    <a href="#alt-src-catalogue">Every publisher we researched</a> &middot;
    <a href="#alt-src-verify">How verification works</a> &middot;
    <a href="#alt-ai-rubric">AI rubric</a>
  </nav>

  <h2 id="alt-src-glance">Every source at a glance</h2>
  <div class="alt-health-table-wrap"><table class="alt-sortable alt-sources-table">
    <thead><tr><th>Source</th><th>Region / scope</th><th>What it is</th><th>Tier it feeds</th><th>Link</th></tr></thead>
    <tbody>
      <tr>
        <td><b>SEC EDGAR</b></td><td>US public companies + foreign filers</td>
        <td>Every 8-K / 6-K filing, searched<?php echo esc_html($alt_cad_sp); ?> for layoff language (incl. Item 2.05 exit costs). Structured, no AI processing.</td>
        <td>Verified</td>
        <td><a href="https://efts.sec.gov/LATEST/search-index?q=%22reduction%20in%20force%22&forms=8-K" target="_blank" rel="noopener">Full-text search &#8599;</a></td>
      </tr>
      <tr>
        <td><b>State WARN notices</b></td><td><?php echo (count($alt_state_urls) - (isset($alt_state_urls['DC']) ? 1 : 0)); ?> US state registries + DC that we read</td>
        <td>Official mass-layoff notices employers must file with the state. Imported daily, no AI processing. Full list below.</td>
        <td>Verified</td>
        <td><a href="#alt-state-warn">See all <?php echo count($alt_state_urls); ?> &darr;</a></td>
      </tr>
      <tr>
        <td><b>Minnesota per-company WARN letters</b></td><td>Minnesota</td>
        <td>Minnesota posts its recent notices as individual employer WARN letters, not in the monthly report table. So we read each letter to recover the employer, date and affected-employee count. We use only a count stated in the letter; a notice without one is left out, never estimated. Every row links its source letter. The monthly report table is still read separately, and a letter is only counted when it is newer than the latest monthly report, so the two cannot double-count.</td>
        <td>Verified</td>
        <td><a href="https://mn.gov/deed/programs-services/dislocated-worker-program/reports/" target="_blank" rel="noopener">MN DEED WARN reports &#8599;</a></td>
      </tr>
      <tr>
        <td><b>Hawaii WARN notices (OCR)</b></td><td>Hawaii</td>
        <td>Hawaii posts each notice as a scanned image PDF. So we read the scan with OCR, character recognition software, to recover the affected-employee count the state gives in the letter. We use only a clearly stated count. A notice without one, or with a redacted total, is left out, never estimated. Every row links its source PDF. <b>Not collected since 27 December 2026:</b> the reading step found no notices, so Hawaii is not covered until it is fixed. Earlier Hawaii rows stay.</td>
        <td>Not collected</td>
        <td><a href="https://labor.hawaii.gov/wdc/real-time-warn-updates/" target="_blank" rel="noopener">HI WDC WARN notices &#8599;</a></td>
      </tr>
      <tr>
        <td><b>Quebec collective dismissals</b></td><td>Quebec, Canada</td>
        <td>Official monthly notices employers must file with Quebec's Ministere de l'Emploi et de la Solidarite sociale (MESS) for a collective dismissal. Parsed from the ministry's monthly PDFs, no AI processing. Every row links the month's own PDF. These are notices of intended dismissal, and the ministry never removes one that was later cancelled, so the total runs high against layoffs actually carried out. See <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/methodology/#alt-notice-registers')); ?>">what a notice register does not tell you</a>.</td>
        <td>Verified</td>
        <td><a href="https://www.quebec.ca/gouvernement/ministeres-organismes/emploi-solidarite-sociale/publications" target="_blank" rel="noopener">MESS publications &#8599;</a></td>
      </tr>
      <tr>
        <td><b>Mazowieckie collective dismissals</b></td><td>Mazovia region, Poland</td>
        <td>Official monthly notifications employers must file with the regional labour office (WUP Warszawa) before a collective redundancy. It is the only one of Poland's 16 voivodeship offices that publishes employers by name. Parsed from the office's monthly register posts, no AI processing. We read the newly notified redundancies, not the separate count of dismissals completed that month.</td>
        <td>Verified</td>
        <td><a href="https://wupwarszawa.praca.gov.pl/urzad/dla-mediow" target="_blank" rel="noopener">WUP Warszawa register &#8599;</a></td>
      </tr>
      <tr>
        <td><b>Eurofound ERM</b></td><td>EU27, Norway, UK (historically)</td>
        <td>The EU's official European Restructuring Monitor, per-company restructuring announcements from national correspondents.</td>
        <td>Announced</td>
        <td><a href="https://apps.eurofound.europa.eu/restructuring-events/" target="_blank" rel="noopener">ERM database &#8599;</a></td>
      </tr>
      <tr>
        <td><b>GDELT news index</b></td><td>Worldwide discovery; coverage varies by country</td>
        <td>Global news in 65+ languages, searched<?php echo esc_html($alt_cad_sp); ?>. Allowlist of trusted outlets only, never open-web crawling. Before any article is read, the publisher's robots.txt is checked under our own named agent (AiLayoffTracker, with a contact address). A refusal is honoured and counted, never worked around, and a robots.txt we cannot read is treated as a refusal.</td>
        <td>Verified (named report)</td>
        <td><a href="https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/" target="_blank" rel="noopener">About GDELT &#8599;</a></td>
      </tr>
      <tr>
        <td><b>Google News</b></td><td>Worldwide</td>
        <td>Supplements GDELT for recent coverage. Headlines carry the headcount even when the linked article is paywalled, so marquee layoffs are not missed. We read <b>45 national editions</b> (US, UK, DE, FR, JP, BR, IN and more). <b>Each edition is asked in its own language.</b> The 11 English editions get the English word list. The other 34 get a layoff vocabulary written for that language, from German, French and Spanish to Japanese, Korean and Arabic. An English query put to a non-English edition returns the worldwide English feed, not that country's news. Until September 2026 that is what those 34 editions were asked. <b>This path carries no outlet allowlist.</b> Google News returns whichever publication carried the story, so local and trade titles the GDELT allowlist does not name are read here too. Every headline still goes through the same extraction, verification and duplicate checks as every other source. Each entry links back to the report it came from. Editions rotate across the runs<?php echo $alt_ed_days ? ', so we sweep the full set about every ' . (int) $alt_ed_days . ' days' : ''; ?>.</td>
        <td>Verified (named report)</td>
        <td><a href="https://news.google.com" target="_blank" rel="noopener">Google News &#8599;</a></td>
      </tr>
      <tr>
        <td><b>Local-language market sweep</b></td><td>25 markets, in their own languages</td>
        <td>Searches each market in its own words rather than in English<?php echo esc_html($alt_cad_c); ?>. An English query put to a German or Spanish edition returns the worldwide English feed, not that country's news. So this sweep carries a phrase set written per language and per market, from German, French and Spanish to Arabic, Russian, Turkish and Ukrainian. A free locality check runs before any article is read by a model, so foreign stories are dropped rather than paid for. Layoff tracker products and compiled tallies are excluded by design; only individual reporting is ever read.</td>
        <td>Verified (named report)</td>
        <td><a href="https://news.google.com" target="_blank" rel="noopener">Google News &#8599;</a></td>
      </tr>
      <tr>
        <td><b>Regional news feeds</b><br><span class="alt-muted">Pacific · Francophone Africa · Caribbean</span></td><td>~50 low-volume countries</td>
        <td>Four regional publishers' own RSS feeds, read<?php echo esc_html($alt_cad_sp); ?>, covering countries too small for a dedicated sweep. <b>RNZ Pacific</b> and the <b>Pacific Island Times</b> cover the Pacific islands (Fiji, Papua New Guinea, Samoa, Tonga, Vanuatu, Solomon Islands, Guam, Palau, Micronesia and more). <b>Financial Afrik</b> covers Francophone Africa in French (Senegal, Ivory Coast, Cameroon, Morocco, Tunisia, Mali and more). <b>Caribbean News Global</b> covers the Caribbean (Saint Lucia, Jamaica, Barbados, Guyana and more). Only stories carrying collective-layoff language in English or French are read further. The publication decides nothing: the article text itself determines the country and count, through the same extraction and verification as every other source. Compiled layoff tallies are excluded by design.</td>
        <td>Verified (named report)</td>
        <td><a href="https://www.rnz.co.nz/international/pacific" target="_blank" rel="noopener">RNZ Pacific &#8599;</a></td>
      </tr>
      <tr>
        <td><b>National publisher feeds</b><br><span class="alt-muted">14 countries, one publisher each</span></td><td>Egypt · Colombia · Ethiopia · Kazakhstan · Ghana · Pakistan · Jordan · Iraq · Jamaica · Nepal · Papua New Guinea · Paraguay · Serbia · Peru</td>
        <td>The leading business or national publisher in each of fourteen mid-sized economies, read<?php echo esc_html($alt_cad_sp); ?> from the publisher's own feed. These are countries where a national news edition returns the worldwide English feed and no regional service covers them, so nothing local was ever being requested. One publisher per country, chosen by measurement: every candidate was fetched first hand and ten of twenty-five were unusable, each for a reason printed in the publisher catalogue below. A fifteenth was connected and then dropped. Sri Lanka's EconomyNext serves its feed to a browser but not to this collector's network. Rather than disguise the client, we measured that its stories already reach us through Sri Lanka's own news edition. It is listed below as watched through its market sweep. Only stories carrying collective-layoff language in English, Spanish, Russian or Serbian are read further. The publication decides nothing: the article text itself determines the country and the count, through the same extraction and verification as every other source. Compiled layoff tallies are excluded by design.</td>
        <td>Verified (named report)</td>
        <td><a href="#alt-src-catalogue">See the catalogue &darr;</a></td>
      </tr>
      <tr>
        <td><b>International news feeds</b><br><span class="alt-muted">NewsData.io · Marketaux · Finnhub</span></td><td>Worldwide, Europe-weighted</td>
        <td>Extends the news net into non-English outlets (German, French, Dutch, Spanish, Italian) so European cuts surface without waiting for English coverage. Every candidate runs through the same extraction, de-duplication and verification as the rest.</td>
        <td>Verified (named report)</td>
        <td><a href="https://newsdata.io" target="_blank" rel="noopener">NewsData.io &#8599;</a></td>
      </tr>
      <tr>
        <td><b>US federal RIFs (OPM)</b></td><td>US federal agencies</td>
        <td>Official executed Reduction-in-Force separations from OPM's EHRI workforce dataset, grouped by agency and month. This is the documented floor for federal layoffs. Announced or deferred-resignation federal cuts arrive through the news feed instead. No AI processing.</td>
        <td>Verified</td>
        <td><a href="https://data.opm.gov/explore-data/analytics/workforce-changes" target="_blank" rel="noopener">OPM workforce data &#8599;</a></td>
      </tr>
      <tr>
        <td><b>Company IR &amp; newsroom feeds</b></td><td>Reviewed employer/exchange feeds</td>
        <td>A reviewed allowlist of company investor-relations and newsroom RSS feeds, checked<?php echo esc_html($alt_cad_sp); ?> so a layoff a company discloses in its own release is caught even before wire pickup. Runs through the same extraction and verification as the rest.</td>
        <td>Verified (named report)</td>
        <td><span class="alt-muted">Reviewed feed list</span></td>
      </tr>
      <tr>
        <td><b>Distress &amp; insolvency signals</b></td><td>US bankruptcy &middot; UK insolvency</td>
        <td>CourtListener US bankruptcy petitions and Companies House UK insolvency filings flag employers in distress. We then run those employers through the news pipeline. A layoff only enters the tracker when a sourced, counted report confirms it. The filing itself is a lead, not a count.</td>
        <td>Signal (feeds verification)</td>
        <td><a href="https://www.courtlistener.com" target="_blank" rel="noopener">CourtListener &#8599;</a></td>
      </tr>
      <tr>
        <td><b>BLS LAUS</b></td><td>US states without a public WARN register</td>
        <td>Official monthly state unemployment rate from the Bureau of Labor Statistics. A separate context metric (not a layoff count), shown only for states that publish no usable notices, so every state carries an authoritative sourced number.</td>
        <td>Context (labeled)</td>
        <td><a href="https://www.bls.gov/lau/" target="_blank" rel="noopener">BLS LAUS &#8599;</a></td>
      </tr>
      <tr>
        <td><b>BLS JOLTS &amp; CPS</b></td><td>United States, by industry, region and worker group</td>
        <td>Official monthly survey estimates from the Bureau of Labor Statistics. JOLTS gives layoffs and discharges, job openings and quits by industry and region. CPS gives the unemployment rate by sex, age, race and education. Collected weekly as a separate context metric, never added to our layoff counts. Source: U.S. Bureau of Labor Statistics. Public domain.</td>
        <td>Context (labeled)</td>
        <td><a href="https://www.bls.gov/jlt/" target="_blank" rel="noopener">BLS JOLTS &#8599;</a></td>
      </tr>
      <tr>
        <td><b>OECD unemployment</b></td><td>OECD member countries, by sex and age</td>
        <td>The official monthly unemployment rate for each OECD member country, by sex and age group. Collected weekly as a separate context metric, never added to our layoff counts. Source: OECD, Infra-annual labour statistics, licensed under CC BY 4.0.</td>
        <td>Context (labeled)</td>
        <td><a href="https://data-explorer.oecd.org/" target="_blank" rel="noopener">OECD Data Explorer &#8599;</a></td>
      </tr>
      <tr>
        <td><b>FRED labour series</b></td><td>United States, national</td>
        <td>National trend lines from the Federal Reserve Bank of St. Louis (FRED). They cover the unemployment rate, overall and for bachelor's degree holders. They also cover total and information-sector payrolls, JOLTS layoffs and discharges, and weekly jobless claims. Collected weekly, about ten years of history, as a separate context metric, never added to our layoff counts. Source: FRED, Federal Reserve Bank of St. Louis; underlying data from the U.S. Bureau of Labor Statistics and the Employment and Training Administration. Public domain.</td>
        <td>Context (labeled)</td>
        <td><a href="https://fred.stlouisfed.org/" target="_blank" rel="noopener">FRED &#8599;</a></td>
      </tr>
      <tr>
        <td><b>Census QWI</b></td><td>US states, by industry sector, age, sex, education, race and ethnicity</td>
        <td>Quarterly hires, separations (from all causes, not only layoffs) and employment from the U.S. Census Bureau's Quarterly Workforce Indicators, built from state unemployment-insurance records. Latest eight quarters, collected weekly, as a separate context metric, never added to our layoff counts. Source: U.S. Census Bureau, LEHD Quarterly Workforce Indicators. Public domain. This product uses the Census Bureau Data API but is not endorsed or certified by the Census Bureau.</td>
        <td>Context (labeled)</td>
        <td><a href="https://lehd.ces.census.gov/data/" target="_blank" rel="noopener">Census LEHD QWI &#8599;</a></td>
      </tr>
      <tr>
        <td><b>GPTs are GPTs (AI exposure scores)</b></td><td>United States, by occupation</td>
        <td>The share of each occupation's tasks that a large language model system could speed up. From Eloundou, Manning, Mishkin and Rock, "GPTs are GPTs: Labor market impact potential of LLMs" (Science, 2024). We use the study's GPT-4 rated measure, averaged to the federal occupation code, read from a fixed version of its published data. Exposure means tasks an AI system could speed up, not jobs lost. Shown in "AI exposure by job and city" below; never added to our layoff counts. MIT licence.</td>
        <td>Context (labeled)</td>
        <td><a href="https://github.com/openai/GPTs-are-GPTs" target="_blank" rel="noopener">GPTs-are-GPTs data &#8599;</a></td>
      </tr>
    <tr>
        <td><b>Census Business Formation Statistics</b></td><td>United States, nationally and by state</td>
        <td>The U.S. Census Bureau's Business Formation Statistics: seasonally adjusted business applications, one value per month for the last three years. We keep all applications and high-propensity applications, the ones likely to become employers. Applications measure intent to start a business: they are not layoffs, are never added to our counts, and a change does not show that AI caused it. Census publishes monthly. Public domain, source: U.S. Census Bureau.</td>
        <td>Context (labeled)</td>
        <td><a href="https://www.census.gov/econ/bfs/" target="_blank" rel="noopener">Census BFS data &#8599;</a></td>
    </tr>
    <tr>
        <td><b>Indeed Hiring Lab job postings</b></td><td>United States, by occupational sector and nationally</td>
        <td>Indeed Hiring Lab's job postings index (1 February 2020 = 100), total postings per sector plus the national seasonally adjusted series, kept as one value per week for the last three years. Postings measure hiring demand: they are not layoffs, are never added to our counts, and a change does not show that AI caused it. Updated weekly. CC BY 4.0, source: Indeed Hiring Lab.</td>
        <td>Context (labeled)</td>
        <td><a href="https://github.com/hiring-lab/job_postings_tracker" target="_blank" rel="noopener">Indeed Hiring Lab data &#8599;</a></td>
    </tr>
    <tr>
        <td><b>BLS CES hours and earnings</b></td><td>United States, nationally, by NAICS supersector</td>
        <td>Current Employment Statistics from the U.S. Bureau of Labor Statistics. We keep average weekly hours and average hourly earnings of all private employees, seasonally adjusted. These are monthly figures for the last five years. Employers often cut hours before headcount. This is context only: it is not layoffs and is never added to our counts. A change here does not show that AI caused it. Public domain (US Government work), source: BLS.</td>
        <td>Context (labeled)</td>
        <td><a href="https://www.bls.gov/ces/" target="_blank" rel="noopener">BLS CES data &#8599;</a></td>
        <td><b>Eurostat job vacancies and unemployment</b></td><td>European Union (EU27 and each member state) plus EFTA countries</td>
        <td>Eurostat's job vacancy rate for industry, construction and services (quarterly, dataset jvs_q_nace2), by country, for the last three years. Also the Labour Force Survey unemployment rate (seasonally adjusted, monthly, dataset une_rt_m). Vacancies measure hiring demand and unemployment is a labour-market rate. Neither is a layoff count or added to our counts, and a change does not show that AI caused it. Reused under the Eurostat reuse policy, CC BY 4.0, source: Eurostat.</td>
        <td>Context (labeled)</td>
        <td><a href="https://ec.europa.eu/eurostat/web/main/data/database" target="_blank" rel="noopener">Eurostat database &#8599;</a></td>
    </tr>
      <tr>
        <td><b>O*NET occupation data</b></td><td>United States, by occupation</td>
        <td>Occupation titles for the exposure section, from the O*NET Database by the U.S. Department of Labor, Employment and Training Administration (USDOL/ETA), used under the CC BY 4.0 licence. O*NET is a trademark of USDOL/ETA. Collected monthly.</td>
        <td>Context (labeled)</td>
        <td><a href="https://www.onetcenter.org/database.html" target="_blank" rel="noopener">O*NET Database &#8599;</a></td>
      </tr>
      <tr>
        <td><b>BLS OEWS</b></td><td>United States, national and the 50 largest metro areas, by occupation</td>
        <td>Employment and median annual wage for each occupation, nationally and per metro area, from the U.S. Bureau of Labor Statistics Occupational Employment and Wage Statistics (annual, May reference month). Collected monthly for the exposure section. Public domain.</td>
        <td>Context (labeled)</td>
        <td><a href="https://www.bls.gov/oes/" target="_blank" rel="noopener">BLS OEWS &#8599;</a></td>
      </tr>
      <tr>
        <td><b>BLS Employment Projections</b></td><td>United States, by occupation</td>
        <td>Projected 10-year change in employment for each occupation, from every cause, from the U.S. Bureau of Labor Statistics Employment Projections (Table 1.2, released yearly). Collected monthly for the exposure section. Public domain.</td>
        <td>Context (labeled)</td>
        <td><a href="https://www.bls.gov/emp/" target="_blank" rel="noopener">BLS Employment Projections &#8599;</a></td>
      </tr>
      <tr>
        <td>EDINET / OpenDART / CVM</td><td>Japan · South Korea · Brazil</td>
        <td>Official corporate-filing systems. We <em>retired</em> them as discovery probes after months live yielded zero layoff rows, because these filings essentially never announce layoffs. Worldwide news covers Japan, South Korea and Brazil instead. Client kept, re-runnable on demand.</td>
        <td>Retired probe</td>
        <td><a href="https://disclosure2.edinet-fsa.go.jp/" target="_blank" rel="noopener">EDINET &#8599;</a></td>
      </tr>
    </tbody>
  </table></div>
  <p class="alt-muted"><b>Verified</b> means a filing or a named report is behind it. That is the headline number. <b>Announced</b> means a company plan reported at the announcement stage, before it takes effect. We keep it in a separate tier and never mix it into the verified total.</p>

  <h2 id="alt-state-warn">US state WARN registries we read (<?php echo (count($alt_state_urls) - (isset($alt_state_urls['DC']) ? 1 : 0)); ?> states + DC)</h2>
  <p class="alt-muted alt-credit-warn-scraper">US WARN notices are collected with <a href="https://github.com/biglocalnews/warn-scraper" rel="noopener">warn-scraper</a>, open-source software by Big Local News at Stanford University, used under the Apache License 2.0.</p>
  <p>The federal WARN Act requires large employers to file advance notice of mass layoffs with their state's dislocated-worker unit. We import those official notices daily from every state that publishes usable per-notice data. Each link is the state's own official WARN page, the exact source our importer reads.</p>
  <p class="alt-muted"><b>All 56 jurisdictions in one table:</b> the <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/us-warn-registry/')); ?>"><?php echo esc_html(function_exists('alt_page_link_label') ? alt_page_link_label('page-us-registry.php', 'US WARN Registry by Jurisdiction') : 'US WARN Registry by Jurisdiction'); ?></a> covers every state, DC and the five inhabited territories. Each row shows the official source, the collection method, the last successful collection, the freshness verdict and the historical range. It also says where there is no public register at all. Every cell is derived from the collectors and the ledgers.</p>
  <?php /*
     TWO COUNTS OF ONE THING, AND NEITHER OF THEM SAID WHICH IT WAS.

     This page counted alt_state_warn_urls(), the registries the importer
     reads. The dashboard ribbon and the methodology page count
     alt_warn_states_phrase(), which is distinct states PRESENT IN THE DATA.
     Those are different questions and on 2026-08-10 they gave different
     answers on the same tracker, one page apart, with no basis stated on
     either: "47 states + DC" here, "46 US states + DC" there. A journalist
     checking the WARN claim across two of our own pages found two numbers and
     no way to tell which one to cite.

     Neither number is wrong and neither moves. What was missing is the label,
     so both are now named here, on the page that shows the list, next to the
     list. The comment on alt_warn_states_phrase() says it exists "so no
     surface has to reassemble it and get the DC arithmetic wrong again"; the
     reconciliation below is read from that same function rather than
     recomputed, for the same reason.
  */
  $alt_filed_phrase = function_exists('alt_warn_states_phrase') ? alt_warn_states_phrase() : '';
  if ($alt_filed_phrase) : ?>
  <p class="alt-muted"><b>Two counts, and they answer different questions.</b> The <?php echo (count($alt_state_urls) - (isset($alt_state_urls['DC']) ? 1 : 0)); ?> states and DC above are the registries we <em>read</em>, every day. Elsewhere on the tracker you will see <b><?php echo esc_html($alt_filed_phrase); ?></b>: that is the narrower count of jurisdictions whose notices are actually <em>in</em> the database so far. A registry we read that has not yet published a notice we could count appears in the first number and not the second.</p>
  <?php endif; ?>
  <?php if ($alt_state_urls) : ?>
  <div class="alt-health-table-wrap"><table class="alt-sortable alt-sources-table alt-warn-table">
    <thead><tr><th>State</th><th>Official WARN registry (direct link)</th><th>We re-import</th></tr></thead>
    <tbody>
    <?php foreach ($alt_state_urls as $alt_code => $alt_url) :
        $alt_name = isset($alt_state_names[$alt_code]) ? $alt_state_names[$alt_code] : $alt_code; ?>
      <tr>
        <td><?php echo esc_html($alt_name); ?> <span class="alt-muted">(<?php echo esc_html($alt_code); ?>)</span></td>
        <td><a href="<?php echo esc_url($alt_url); ?>" target="_blank" rel="noopener"><?php echo esc_html(preg_replace('#^https?://(www\.)?#', '', rtrim($alt_url, '/'))); ?> &#8599;</a></td>
        <td class="alt-warn-cadence">Daily · 11am ET</td>
      </tr>
    <?php endforeach; ?>
    </tbody>
  </table></div>
  <p class="alt-muted">Each state publishes on its own schedule: some daily, some weekly, some quarterly. We re-import every state <b>daily at 11am ET</b>, so a state's newest posted notices appear here within a day. Where a state offers a page for each notice, the entry links straight to it. Otherwise the link goes to the state's official WARN list or data file.</p>
  <?php else : ?>
  <p class="alt-muted">The state WARN registry list is being generated and will appear on the next update.</p>
  <?php endif; ?>

  <h2 id="alt-src-gaps">States not yet in the automated WARN feed, and why</h2>
  <p>All 50 states already appear in the tracker through SEC filings and news. The gap is only in state WARN <em>notices</em>. Each state below links to where it publishes (or an explanation of why it doesn't), in plain terms:</p>
  <div class="alt-health-table-wrap"><table class="alt-sortable alt-sources-table alt-gap-table">
    <thead><tr><th>State</th><th>Why it isn't in the WARN feed yet</th><th>Status</th><th>Where it publishes</th><th>Official unemployment (BLS)</th></tr></thead>
    <tbody>
    <?php foreach ($alt_gap_states as $alt_g) :
        $alt_gs = isset($alt_g[3]) ? $alt_g[3] : '';
        $alt_code = isset($alt_g[4]) ? $alt_g[4] : '';
        $alt_u = ($alt_code && isset($alt_unemp[$alt_code])) ? $alt_unemp[$alt_code] : null;
        $alt_cls = (strpos($alt_g[2], 'Publishes') === 0) ? 'alt-gap-progress' : 'alt-gap-none'; ?>
      <tr>
        <td><b><?php echo esc_html($alt_g[0]); ?></b></td>
        <td><?php echo esc_html($alt_g[1]); ?></td>
        <td><span class="alt-gap-status <?php echo $alt_cls; ?>"><?php echo esc_html($alt_g[2]); ?></span></td>
        <td><?php if ($alt_gs) : ?><a href="<?php echo esc_url($alt_gs); ?>" target="_blank" rel="noopener"><?php echo esc_html(preg_replace('#^https?://(www\.)?#', '', rtrim($alt_gs, '/'))); ?> &#8599;</a><?php else : ?><span class="alt-muted">n/a</span><?php endif; ?></td>
        <td class="alt-warn-cadence"><?php if ($alt_u) : ?><a href="https://www.bls.gov/eag/eag.<?php echo esc_attr(strtolower($alt_code)); ?>.htm" target="_blank" rel="noopener"><?php echo esc_html(number_format((float) $alt_u['rate'], 1)); ?>% <span class="alt-muted">(<?php echo esc_html($alt_u['period']); ?>)</span> &#8599;</a><?php else : ?><span class="alt-muted">n/a</span><?php endif; ?></td>
      </tr>
    <?php endforeach; ?>
    </tbody>
  </table></div>
  <p class="alt-muted"><b>"Publishes notices, no public headcounts"</b> states post WARN notices without a per-employer employee count. Those notices cannot become countable rows, because we never invent a number. <b>"No public register"</b> and <b>"Confidential by law"</b> states keep WARN filings internal. In both cases those cuts still reach the tracker through SEC filings and named news, never invented and never estimated. The <b>unemployment column is a separate official metric</b>. It is the state's monthly BLS rate, not a layoff count. We show it so every state carries an authoritative, sourced number even where individual notices are not public.</p>

  <?php if (file_exists(ALT_PLUGIN_DIR . 'templates/partials/scan-scope.php')) include ALT_PLUGIN_DIR . 'templates/partials/scan-scope.php'; ?>

  <h2 id="alt-src-global">Why most countries appear through news, not a registry</h2>
  <p>Almost every country requires employers to notify a labour authority before a mass layoff. But most treat those filings as <b>confidential</b>. They publish totals only, never a public list of which companies are cutting. Only <b>US states</b>, <b>Quebec</b> and <b>Poland's Mazovia region</b> publish a public, per-employer notice register we can read directly. The Mazovia register is WUP Warszawa, and a 2026 survey of all 16 Polish voivodeship labour offices found it is the only one that names employers. Everywhere else, the honest options are two. One is the EU's <b>Eurofound ERM</b>, which compiles large restructuring events from national correspondents. The other is a <b>reviewed allowlist of that country's news outlets</b>. That is why a German or Japanese layoff reaches this tracker through a named news report rather than a government file. The government has the file. It just does not make it public. We link each country's official labour authority below, so you can check the filing requirement, and its confidentiality, yourself.</p>
  <?php if (file_exists(ALT_PLUGIN_DIR . 'templates/partials/global-authorities-table.php')) include ALT_PLUGIN_DIR . 'templates/partials/global-authorities-table.php'; ?>

  <h2 id="alt-src-news">Worldwide news discovery: the countries and outlets we scan<?php if (!empty($alt_scan_countries)) : ?> (<?php echo number_format((int) $alt_scan_countries); ?> configured country markets, <?php echo number_format((int) $alt_scan_outlets); ?> outlets)<?php endif; ?></h2>
  <p>Beyond official filings, we run worldwide discovery across a reviewed allowlist of reputable news outlets in the countries we cover, in 65+ languages. We check them<?php echo esc_html($alt_cad_sp); ?> through GDELT and Google News, never the open web. <b>Coverage varies by country</b>, and each country's measured coverage is shown below. The full list is built straight from the collector's own configuration, so it <b>updates automatically whenever a source is added</b>. Each country also shows which official register, if any, we pull directly.</p>
  <?php if (file_exists(ALT_PLUGIN_DIR . 'templates/partials/country-sources-table.php')) : ?>
  <?php include ALT_PLUGIN_DIR . 'templates/partials/country-sources-table.php'; ?>
  <?php else : ?>
  <p class="alt-muted">The full country &amp; outlet list is being generated and will appear on the next update.</p>
  <?php endif; ?>

  <?php /* The publisher research, connected and not. Generated from
       railway/data/source_catalogue.json by generate_source_catalogue.py, so
       a refusal keeps its measured evidence instead of living in a chat log. */ ?>
  <?php if (file_exists(ALT_PLUGIN_DIR . 'templates/partials/source-catalogue-table.php')) : ?>
  <?php include ALT_PLUGIN_DIR . 'templates/partials/source-catalogue-table.php'; ?>
  <?php else : ?>
  <h2 id="alt-src-catalogue">Every publisher we researched, connected or not</h2>
  <p class="alt-muted">The publisher catalogue is being generated and will appear on the next update.</p>
  <?php endif; ?>

  <h2 id="alt-src-verify">How verification works</h2>
  <div class="alt-health-table-wrap"><table class="alt-sortable alt-sources-table">
    <thead><tr><th>Source type</th><th>How it's handled</th></tr></thead>
    <tbody>
      <tr><td>WARN &amp; ERM (structured)</td><td>Imported as-is, with <b>no AI processing</b>. Company, count and date come straight off the official record.</td></tr>
      <tr><td>News &amp; SEC (text)</td><td>A model extracts the facts. A second independent model pass must agree, and a supporting quote must be present. Countries and industries normalize to fixed lists. Counts and dates pass hard validation.</td></tr>
      <tr><td>Corrections</td><td>Label fixes need two passes to agree. <b>Numeric changes and removals always require a human.</b> We log every correction publicly.</td></tr>
    </tbody>
  </table></div>
  <p>Live collector status is on the <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/ai-tracker-health/')); ?>">tracker health page</a>. The running corrections log is on the <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/')); ?>#alt-data-sources">tracker itself</a>.</p>

  <h2 id="alt-ai-rubric">How we classify an "AI-attributed" layoff (the rubric)</h2>
  <p>This is the number most likely to be quoted, so here is the exact, testable standard behind it. We report <b>what the employer said</b>, not our own judgment of cause. <b>We never assert in our own voice that AI caused a layoff.</b></p>
  <div class="alt-health-table-wrap"><table class="alt-sortable alt-sources-table">
    <thead><tr><th>Tier</th><th>What qualifies</th><th>Example language</th><th>Counts as&hellip;</th></tr></thead>
    <tbody>
      <tr><td><b>Verified (strict)</b></td><td>The employer names AI/automation as a <b>primary or contributing cause</b> of the cut, and we hold the <b>exact quote</b> from a primary source.</td><td>&ldquo;these roles are being eliminated as AI now performs this work&rdquo;; &ldquo;automation has reduced our need for&hellip;&rdquo;</td><td>Verified AI &#10003;</td></tr>
      <tr><td><b>Broad (wider lens)</b></td><td>Looser AI framing tied to the cut: cutting <i>while</i> funding an AI pivot, or press describing it as AI-driven, without a clean causal quote.</td><td>&ldquo;restructuring to invest in AI&rdquo;; &ldquo;reallocating toward AI priorities&rdquo;; press: &ldquo;amid its AI push&rdquo;</td><td>Broad only (labeled separately, never merged)</td></tr>
      <tr><td>Not counted</td><td>AI investment, future automation projections, or AI used to <i>select</i> who to cut. None of these is a stated cause of the cut.</td><td>&ldquo;we&rsquo;re hiring for AI roles&rdquo;; &ldquo;used an algorithm to rank performance&rdquo;</td><td>Neither</td></tr>
      <tr><td>Denied</td><td>The employer explicitly says the cuts were <b>not</b> due to AI.</td><td>&ldquo;this is unrelated to AI&rdquo;</td><td>Neither (recorded as denial)</td></tr>
    </tbody>
  </table></div>
  <p class="alt-muted">Two honest caveats. (1) The phrase &ldquo;restructuring around AI&rdquo; is sometimes PR cover for ordinary cost-cutting. The <b>broad</b> tier records the framing. It does not verify the cause. (2) Companies rarely say &ldquo;replaced by AI&rdquo; outright, so the strict measure is deliberately conservative. The broad measure exists precisely to show the wider, looser universe alongside it. <b>We always report the two separately and never add them together.</b></p>
  <h2 id="alt-src-reference">Good reference sites (not sources we ingest)</h2>
  <p>Independent work we read and recommend. <b>None of it feeds this tracker.</b> No number on this site comes from any of them, and nothing below is counted, merged or reconciled with our figures. They measure different things from different data, which is exactly why they are worth your time alongside ours.</p>
  <div class="alt-health-table-wrap"><table class="alt-sources-table">
    <thead><tr><th>Site</th><th>What it measures</th><th>Why it differs from us</th></tr></thead>
    <tbody>
      <tr>
        <td><a href="https://digitaleconomy.stanford.edu/project/indicators/canaries-dashboard/" rel="noopener nofollow" target="_blank">Stanford Digital Economy Lab: Canaries Dashboard</a></td>
        <td>Employment levels in AI-exposed occupations since November 2022, from ADP payroll records: about 25,000 firms and 730+ occupations, updated monthly, United States only.</td>
        <td>They measure <b>employment change</b> across occupations. We count <b>individual announced job cuts</b> an employer attributed to AI. Theirs is payroll data read from the top down; ours is individually verified cuts counted from the bottom up. They state plainly that their result is correlation, not causation.</td>
      </tr>
      <tr>
        <td><a href="https://www.hiringlab.org/" rel="noopener nofollow" target="_blank">Indeed Hiring Lab</a></td>
        <td>The US Job Postings Index and the share of postings mentioning AI, published as open data under CC BY 4.0.</td>
        <td>Job <b>postings</b> are hiring demand. We count <b>cuts</b>. The two move for different reasons and neither predicts the other. Their index also appears as a labelled backdrop on our sibling talent tracker, where it is likewise never summed into our own figures.</td>
      </tr>
      <tr>
        <td><a href="https://economicgraph.linkedin.com/" rel="noopener nofollow" target="_blank">LinkedIn Economic Graph</a></td>
        <td>Workforce reports on hiring rates, skills shifts and labour-market trends, drawn from LinkedIn member and job data. Monthly, several countries.</td>
        <td>Member-reported profile and hiring activity, not layoff announcements. Its population is people who use LinkedIn, which is a different universe from the employers who file a notice or publish a statement.</td>
      </tr>
    </tbody>
  </table></div>
  <p class="alt-muted">Why we name them at all: a reader checking our numbers should be able to find the other serious measurements quickly, including ones that may disagree with us. We link them because they are good, not because they agree.</p>

  <p class="alt-muted" style="margin-top:8px">Tip: click any column header to sort a table.</p>
<?php if (function_exists('alt_shortcode_labour_context')) echo alt_shortcode_labour_context(); ?>
<?php if (function_exists('alt_shortcode_ai_exposure')) echo alt_shortcode_ai_exposure(); ?>
</main>
<style>
  .alt-sources-page { font-size: 15.5px; line-height: 1.6; }
  .alt-sources-page h2 { font-size: 21px; margin: 30px 0 10px; scroll-margin-top: 80px; }
  .alt-sources-page .alt-health-table-wrap { border: 1px solid var(--alt-grid); border-radius: 10px; overflow: auto; max-height: 660px; margin: 6px 0 16px; }
  .alt-sources-page table { width: 100%; border-collapse: collapse; font-size: 14.5px; }
  .alt-sources-page table th { text-align: left; font-size: 11.5px; text-transform: uppercase; letter-spacing: .04em; color: var(--alt-muted); font-weight: 700; padding: 9px 14px; border-bottom: 2px solid var(--alt-grid); background: var(--alt-surface-2); position: sticky; top: 0; z-index: 1; }
  .alt-sources-page table td { padding: 10px 14px; border-bottom: 1px solid var(--alt-grid); vertical-align: top; line-height: 1.5; }
  .alt-sources-page table tbody tr:hover { background: var(--alt-surface-2); }
  .alt-sortable thead th:not([data-nosort]) { cursor: pointer; }
  .alt-sortable thead th:not([data-nosort])::after { content: ' \2195'; opacity: .3; font-size: 10px; }
  .alt-sortable thead th[data-sort="asc"]::after { content: ' \2191'; opacity: 1; }
  .alt-sortable thead th[data-sort="desc"]::after { content: ' \2193'; opacity: 1; }
</style>
<script>
(function () {
  function num(s) { var n = parseFloat((s || '').replace(/[^0-9.\-]/g, '')); return isNaN(n) ? null : n; }
  document.querySelectorAll('table.alt-sortable').forEach(function (table) {
    var ths = table.querySelectorAll('thead th');
    ths.forEach(function (th, ci) {
      if (th.hasAttribute('data-nosort')) return;
      th.addEventListener('click', function () {
        var tb = table.querySelector('tbody'); if (!tb) return;
        var rows = Array.prototype.slice.call(tb.querySelectorAll('tr'));
        var asc = th.getAttribute('data-sort') !== 'asc';
        ths.forEach(function (o) { if (o !== th) o.removeAttribute('data-sort'); });
        th.setAttribute('data-sort', asc ? 'asc' : 'desc');
        rows.sort(function (a, b) {
          var av = (a.cells[ci] ? a.cells[ci].textContent : '').trim();
          var bv = (b.cells[ci] ? b.cells[ci].textContent : '').trim();
          var an = num(av), bn = num(bv), cmp;
          if (an !== null && bn !== null) cmp = an - bn;
          else cmp = av.localeCompare(bv, undefined, { numeric: true, sensitivity: 'base' });
          return asc ? cmp : -cmp;
        });
        rows.forEach(function (r) { tb.appendChild(r); });
      });
    });
  });
})();
</script>
