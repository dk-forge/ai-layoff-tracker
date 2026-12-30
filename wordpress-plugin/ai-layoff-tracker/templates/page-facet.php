<?php
/**
 * Country / US state / industry page; data is prepared by facet-pages.php.
 *
 * A LIST and not a table, for the reason page-company-directory.php gives: the
 * hard bar on this project is no horizontal bleed at 375px, and a table of
 * dates, counts, employers and source links either overflows or hides half its
 * columns behind a scroller on a phone.
 *
 * Every sentence is assembled from fields the data actually carries. A facet
 * with no AI-attributed event prints no AI sentence rather than a zero, and a
 * dimension with no breakdown to show prints no empty heading.
 */
if (!defined('ABSPATH')) exit;
$alt_f = alt_facet_current();
if (!$alt_f) return;
alt_render_page_header();
$alt_dims = alt_facet_dimensions();
$alt_meta = $alt_dims[$alt_f['dim']];
$alt_verif = array(
    'gold'   => 'SEC filing',
    'warn'   => 'State WARN notice',
    'silver' => 'Press release',
    'bronze' => 'News report',
);
$alt_bd_titles = array(
    'industry' => 'Industries affected here',
    'state'    => 'US states affected here',
    'country'  => 'Countries affected here',
);
?>
<main class="alt-wrap alt-facet-page" data-src-scope>
<?php if (function_exists('alt_source_line')) { alt_source_line(); } ?>
    <?php if (function_exists('alt_breadcrumbs_render')) alt_breadcrumbs_render(alt_breadcrumbs_facet_trail($alt_f, alt_facet_heading($alt_f))); ?>
    <p class="alt-eyebrow">Source-linked <?php echo esc_html($alt_meta['noun']); ?> record</p>
    <h1><?php echo esc_html(($alt_f['dim'] === 'state' && !empty($alt_f['warn']['notices']))
        ? $alt_f['display'] . ' layoffs and WARN notices' : alt_facet_heading($alt_f)); ?></h1>
    <?php if (function_exists('alt_page_freshness_html')) echo alt_page_freshness_html($alt_f['events'], function_exists('alt_facet_content_date') ? alt_facet_content_date($alt_f['dim'], $alt_f['value']) : ''); ?>

    <?php if (isset($alt_f['intro'])) : ?>
    <p class="alt-facet-summary"><?php echo esc_html($alt_f['intro']); ?></p>
    <?php else : ?>
    <p class="alt-facet-summary">
        This page lists every layoff entry we hold
        <?php echo $alt_f['dim'] === 'industry'
            ? 'for the ' . esc_html($alt_f['display']) . ' sector'
            : 'for ' . esc_html(alt_facet_phrase($alt_f['dim'], $alt_f['display'])); ?>
        that still links to its original source. It is a record of what we have verified,
        not a complete count of layoffs
        <?php echo $alt_f['dim'] === 'industry' ? 'in this sector' : 'in this ' . esc_html($alt_meta['noun']); ?>.
    </p>
    <?php endif; ?>

    <?php if (!$alt_f['indexable'] && isset($alt_f['intro'])) : ?>
        <p class="alt-directory-notice">This record is available for research and citation and is kept out of search results.</p>
    <?php elseif (!$alt_f['indexable']) : ?>
        <p class="alt-directory-notice">We publish this record for direct research and citation, and it is
        kept out of search results. With <?php echo number_format((int) $alt_f['entries']); ?> recorded
        entr<?php echo $alt_f['entries'] === 1 ? 'y' : 'ies'; ?>, it repeats what the individual entries and
        company pages already say. Pages reach search results at
        <?php echo (int) alt_facet_indexable_floor(); ?> or more source-linked entries.</p>
    <?php endif; ?>

    <?php // One block per statistic, not <br>-separated lines. The figure is set
          // much larger than the label, so a <br> layout sets an outsized
          // line-height for the whole run and a label that wraps leaves its tail
          // stranded on a line of its own, reading as a separate item. ?>
    <div class="alt-facet-total">
        <p><strong><?php echo number_format((int) $alt_f['entries']); ?></strong> recorded entries</p>
        <?php if ((int) $alt_f['jobs'] > 0) : ?>
            <p><strong><?php echo number_format((int) $alt_f['jobs']); ?></strong> jobs across
            <?php echo number_format((int) $alt_f['companies']); ?>
            <?php echo (int) $alt_f['companies'] === 1 ? 'employer' : 'employers'; ?></p>
        <?php endif; ?>
        <?php if ((int) $alt_f['ai_entries'] > 0) : ?>
            <p><strong><?php echo number_format((int) $alt_f['ai_entries']); ?></strong>
            <?php echo $alt_f['ai_entries'] === 1 ? 'entry the employer' : 'entries the employer'; ?>
            attributed to AI in its own words</p>
        <?php endif; ?>
        <?php if ($alt_f['min_date'] !== '' && $alt_f['max_date'] !== '') : ?>
            <p class="alt-facet-total-range">Covering <?php echo esc_html(substr($alt_f['min_date'], 0, 4)); ?>
            to <?php echo esc_html(substr($alt_f['max_date'], 0, 4)); ?></p>
        <?php endif; ?>
    </div>
    <?php // The sign-up line for this place or sector (todo#1881 item 1) and the same
          // place or sector in the hiring tracker (item 5). function_exists: FTP race guard.
          if (function_exists('alt_atr_cta_facet_html')) echo alt_atr_cta_facet_html($alt_f['dim'], $alt_f['display']);
          if (function_exists('alt_cross_links_html')) echo alt_cross_links_html($alt_f['dim'], alt_facet_slug($alt_f['display']), $alt_f['display']); ?>

    <?php // Official figure for scale, only on an EXACT industry/country match. ?>
    <?php if (($alt_f['dim'] === 'industry' || $alt_f['dim'] === 'country') && function_exists('alt_labour_context_stat')) {
        echo alt_labour_context_stat($alt_f['dim'], $alt_f['display']);
    } ?>

    <?php // This year's WARN notices, US states only (includes/state-warn.php).
          if ($alt_f['dim'] === 'state') include ALT_PLUGIN_DIR . 'templates/partials/state-warn.php'; ?>

    <?php $alt_timeline = $alt_f['timeline'] ?? array();
          include ALT_PLUGIN_DIR . 'templates/partials/timeline.php'; ?>

    <?php // The basis, said plainly, because the tracker's results list uses a
          // different one on purpose and a reader comparing the two numbers
          // deserves to know why they differ. ?>
    <p class="alt-facet-basis">
        <?php if ($alt_f['dim'] === 'country') : ?>
            Counted by where the jobs were located. The tracker's own results list
            additionally matches on employer headquarters, so it returns a slightly
            higher count for the same <?php echo esc_html($alt_meta['noun']); ?>.
        <?php elseif ($alt_f['dim'] === 'state') : ?>
            Counted by where the jobs were located. State is recorded from US WARN
            notices, so this covers United States records only.
        <?php else : ?>
            Counted by the industry recorded against each entry, normalised to a fixed
            list of <?php echo (int) count(alt_facet_catalogue()['industry']); ?> sectors.
        <?php endif; ?>
        Rollup records and the per-site notices they absorb are counted once.
        <a href="<?php echo esc_url($alt_f['tracker_url']); ?>">Open this filter in the full tracker</a>.
    </p>

    <?php if ($alt_f['dim'] === 'country' || $alt_f['dim'] === 'state') : ?>
        <p class="alt-facet-jurisdiction-note">Definitions differ by jurisdiction:
        see <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/methodology/#m-jurisdictions')); ?>">what
        qualifies as a record for <?php echo esc_html($alt_f['display']); ?></a> before comparing
        this page&rsquo;s totals with another <?php echo esc_html($alt_meta['noun']); ?>&rsquo;s.</p>
    <?php endif; ?>

    <?php
    // HOW THIS COUNTRY IS COVERED. Country pages only. The tier, the languages,
    // the sources and the measurements are read from data/country-coverage.json,
    // which railway/generate_country_tiers.py derives from the committed
    // disclosure-regime register and the collectors' own scopes; the last
    // successful collection is read from the health ledger. A country the file
    // does not hold renders no block rather than a guessed one. Recall is
    // printed ONLY where a real event-recall sample exists; an official-total
    // comparison is labelled as exactly that, never as recall or accuracy.
    $alt_cov = ($alt_f['dim'] === 'country' && function_exists('alt_country_coverage'))
        ? alt_country_coverage($alt_f['display']) : null;
    if ($alt_cov) :
        $alt_cov_tier = isset($alt_cov['tier']) ? (int) $alt_cov['tier'] : 0;
        $alt_cov_defs = alt_country_coverage_tier_definitions();
        $alt_cov_last = alt_country_coverage_last_ok($alt_cov);
        $alt_cov_last_t = $alt_cov_last !== '' ? strtotime($alt_cov_last) : 0;
        $alt_cov_src = isset($alt_cov['sources']) && is_array($alt_cov['sources']) ? $alt_cov['sources'] : array();
        $alt_cov_n_outlets = (int) ($alt_cov_src['gdelt_outlets'] ?? 0);
        $alt_cov_n_pub = (int) ($alt_cov_src['local_publishers'] ?? 0);
        $alt_cov_feeds = isset($alt_cov_src['feeds']) && is_array($alt_cov_src['feeds']) ? $alt_cov_src['feeds'] : array();
        $alt_cov_officials = isset($alt_cov['official_collectors']) && is_array($alt_cov['official_collectors']) ? $alt_cov['official_collectors'] : array();
        $alt_cov_reg = isset($alt_cov['register']) && is_array($alt_cov['register']) ? $alt_cov['register'] : null;
    ?>
    <section class="alt-facet-coverage" aria-labelledby="alt-facet-coverage-h">
<?php if (function_exists('alt_source_line')) { alt_source_line(); } ?>
        <h2 id="alt-facet-coverage-h">How <?php echo esc_html(alt_facet_phrase($alt_f['dim'], $alt_f['display'])); ?> is covered</h2>
        <p class="alt-facet-coverage-tier">
            <span class="alt-gap-status alt-facet-tier-<?php echo $alt_cov_tier > 0 ? (int) $alt_cov_tier : 'none'; ?>"><?php
                echo $alt_cov_tier > 0 ? 'Tier ' . (int) $alt_cov_tier . ': ' : ''; ?><?php echo esc_html($alt_cov['tier_label'] ?? 'Not yet classified'); ?></span>
            <?php if ($alt_cov_tier > 0 && isset($alt_cov_defs[$alt_cov_tier])) : ?>
                <span class="alt-muted"><?php echo esc_html(ucfirst($alt_cov_defs[$alt_cov_tier])); ?>.</span>
            <?php elseif (!empty($alt_cov['tier_reason'])) : ?>
                <span class="alt-muted"><?php echo esc_html(ucfirst($alt_cov['tier_reason'])); ?>.</span>
            <?php endif; ?>
        </p>
        <dl class="alt-facet-coverage-facts">
            <?php if ($alt_cov_officials) : ?>
            <dt>Official sources read</dt>
            <dd><?php echo esc_html(implode('; ', array_map(function ($o) { return (string) ($o['label'] ?? ''); }, $alt_cov_officials))); ?></dd>
            <?php elseif ($alt_cov_reg && !empty($alt_cov_reg['authority'])) : ?>
            <dt>Official regime</dt>
            <dd>Notifications go to <?php echo esc_html($alt_cov_reg['authority']); ?>.
                <?php if (!empty($alt_cov_reg['cite'])) : ?><a href="<?php echo esc_url($alt_cov_reg['cite']); ?>" target="_blank" rel="noopener nofollow">Statute or publisher</a>.<?php endif; ?>
                No employer-level register is ingested.</dd>
            <?php endif; ?>

            <dt>Languages searched</dt>
            <dd><?php if (!empty($alt_cov['languages'])) : ?><?php echo esc_html(implode(', ', $alt_cov['languages'])); ?> in the national news editions, plus English worldwide.<?php else : ?>English worldwide.<?php endif; ?>
                <?php if (!empty($alt_cov['gdelt_index_note'])) : ?><span class="alt-muted"><?php echo esc_html($alt_cov['gdelt_index_note']); ?>.</span><?php endif; ?></dd>

            <dt>Sources monitored</dt>
            <dd><?php
                $alt_cov_parts = array();
                if ($alt_cov_n_outlets > 0) $alt_cov_parts[] = number_format($alt_cov_n_outlets) . ' allowlisted news ' . ($alt_cov_n_outlets === 1 ? 'outlet' : 'outlets');
                if ($alt_cov_n_pub > 0) $alt_cov_parts[] = number_format($alt_cov_n_pub) . ' reviewed national ' . ($alt_cov_n_pub === 1 ? 'publisher' : 'publishers');
                foreach ($alt_cov_feeds as $alt_cov_feed) $alt_cov_parts[] = 'the ' . $alt_cov_feed . ' feed';
                foreach ($alt_cov_officials as $alt_cov_o) $alt_cov_parts[] = (string) ($alt_cov_o['label'] ?? '');
                $alt_cov_parts = array_values(array_filter($alt_cov_parts));
                echo $alt_cov_parts ? esc_html(implode('; ', $alt_cov_parts)) . '.' : 'No named source is configured for this country; entries arrive through the worldwide index.';
            ?></dd>

            <dt>Last successful collection</dt>
            <dd><?php if ($alt_cov_last_t) : ?><time datetime="<?php echo esc_attr($alt_cov_last); ?>"><?php echo esc_html(gmdate('j M Y, H:i', $alt_cov_last_t)); ?> UTC</time>, the newest completed run among the collectors serving this country.<?php else : ?><span class="alt-muted">Not yet reported by any collector serving this country.</span><?php endif; ?></dd>

            <dt>Represented entries</dt>
            <dd><?php echo number_format((int) $alt_f['entries']); ?> source-linked <?php echo (int) $alt_f['entries'] === 1 ? 'entry' : 'entries'; ?> on this page's basis.</dd>

            <?php if (!empty($alt_cov['recall'])) : ?>
            <dt>Measured recall</dt>
            <dd>
                <?php foreach ($alt_cov['recall'] as $alt_cov_r) :
                    $alt_cov_m = (int) ($alt_cov_r['matched'] ?? 0); $alt_cov_n = (int) ($alt_cov_r['reference'] ?? 0);
                    if ($alt_cov_n < 1) continue; ?>
                    <span class="alt-facet-coverage-measure"><b><?php echo esc_html($alt_cov_m); ?> of <?php echo esc_html($alt_cov_n); ?></b>
                    (<?php echo esc_html(alt_country_coverage_pct($alt_cov_m / $alt_cov_n)); ?>) reference cases held: <?php echo esc_html($alt_cov_r['label'] ?? ''); ?><?php
                    if (!empty($alt_cov_r['window']['from']) && !empty($alt_cov_r['window']['to'])) : ?>, filed <?php echo esc_html($alt_cov_r['window']['from']); ?> to <?php echo esc_html($alt_cov_r['window']['to']); ?><?php endif; ?><?php
                    if (!empty($alt_cov_r['pending_adjudication'])) : ?>; <?php echo (int) $alt_cov_r['pending_adjudication']; ?> candidate matches await an editor<?php endif; ?><?php
                    if (!empty($alt_cov_r['measured_at'])) : ?>; measured <?php echo esc_html(substr((string) $alt_cov_r['measured_at'], 0, 10)); ?><?php endif; ?>.</span>
                <?php endforeach; ?>
            </dd>
            <?php endif; ?>

            <?php if (!empty($alt_cov['official_total_comparisons'])) : ?>
            <dt>Official-total comparison</dt>
            <dd>
                <?php foreach ($alt_cov['official_total_comparisons'] as $alt_cov_c) :
                    $alt_cov_lo = alt_country_coverage_pct($alt_cov_c['coverage_lower'] ?? null);
                    $alt_cov_hi = alt_country_coverage_pct($alt_cov_c['coverage_upper'] ?? null);
                    if ($alt_cov_lo === '') continue; ?>
                    <span class="alt-facet-coverage-measure">We hold <b><?php echo esc_html($alt_cov_lo === $alt_cov_hi ? $alt_cov_lo : $alt_cov_lo . ' to ' . $alt_cov_hi); ?></b> of the <?php echo esc_html(number_format((int) ($alt_cov_c['denominator'] ?? 0))); ?> <?php echo esc_html($alt_cov_c['unit'] ?? 'workers'); ?> notified to <?php echo esc_html($alt_cov_c['authority'] ?? 'the national authority'); ?><?php if (!empty($alt_cov_c['period'])) : ?> in <?php echo esc_html($alt_cov_c['period']); ?><?php endif; ?><?php if (!empty($alt_cov_c['measured_at'])) : ?>; measured <?php echo esc_html(substr((string) $alt_cov_c['measured_at'], 0, 10)); ?><?php endif; ?>.</span>
                <?php endforeach; ?>
                <span class="alt-muted">This compares the jobs we hold against a national notified total. It is not recall of individual cases and not a measure of accuracy: a notified total counts intentions, is revised, and can include cuts no outlet ever reported.</span>
            </dd>
            <?php endif; ?>
        </dl>
        <p class="alt-facet-coverage-note alt-muted">Tiers, in short: Tier 1, <?php echo esc_html($alt_cov_defs[1]); ?>; Tier 2, <?php echo esc_html($alt_cov_defs[2]); ?>; Tier 3, <?php echo esc_html($alt_cov_defs[3]); ?>; Tier 4, <?php echo esc_html($alt_cov_defs[4]); ?>. The tier is derived from the disclosure-regime research behind the <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/methodology/#m-jurisdictions')); ?>">methodology</a>, and no figure above is typed by hand.</p>
    </section>
    <?php endif; ?>

    <?php foreach ($alt_f['breakdowns'] as $alt_bd => $alt_rows) : ?>
        <h2><?php echo esc_html($alt_bd_titles[$alt_bd]); ?></h2>
        <ul class="alt-facet-links">
        <?php foreach ($alt_rows as $alt_row) : ?>
            <li><a href="<?php echo esc_url($alt_row['url']); ?>"><?php echo esc_html($alt_row['display']); ?></a>
                <span class="alt-facet-links-val"><?php echo number_format((int) $alt_row['jobs']); ?> jobs</span></li>
        <?php endforeach; ?>
        </ul>
    <?php endforeach; ?>

    <?php if ($alt_f['employers']) : ?>
        <h2>Employers with more than one recorded round here</h2>
        <?php // Rounds, not jobs. The underlying figure is computed row-level on
              // purpose so site-level filings are not lost, which means its job
              // total can include a row already folded into a rollup above. A
              // count of filings is the honest number to print beside a deduped
              // headline. ?>
        <ul class="alt-facet-links">
        <?php foreach ($alt_f['employers'] as $alt_emp) : ?>
            <li><a href="<?php echo esc_url($alt_emp['url']); ?>"><?php echo esc_html($alt_emp['name']); ?></a>
                <span class="alt-facet-links-val"><?php echo number_format((int) $alt_emp['rounds']); ?> recorded rounds</span></li>
        <?php endforeach; ?>
        </ul>
    <?php endif; ?>

    <h2>Recorded entries</h2>
    <?php if ((int) $alt_f['entries'] > (int) $alt_f['shown']) : ?>
        <p class="alt-directory-notice">Showing the <?php echo number_format((int) $alt_f['shown']); ?> most
        recent of <?php echo number_format((int) $alt_f['entries']); ?> recorded entries.
        <a href="<?php echo esc_url($alt_f['tracker_url']); ?>">See all of them in the tracker</a>.</p>
    <?php endif; ?>

    <ol class="alt-company-event-list">
    <?php foreach ($alt_f['events'] as $alt_event) :
        $alt_jobs = (int) $alt_event['job_count'];
        $alt_loc = function_exists('alt_short_location')
            ? alt_short_location($alt_event['state'] ?? '', $alt_event['country'] ?? '') : '';
        $alt_level = $alt_verif[$alt_event['verification_level'] ?? ''] ?? '';
        $alt_name = trim((string) ($alt_event['company_name'] ?? ''));
    ?>
        <li>
            <h3>
                <?php if ($alt_event['company_url'] !== '') : ?>
                    <a href="<?php echo esc_url($alt_event['company_url']); ?>"><?php echo esc_html($alt_name ?: 'Employer not stated'); ?></a>
                <?php else : ?>
                    <?php echo esc_html($alt_name ?: 'Employer not stated'); ?>
                <?php endif; ?>
                <?php if ($alt_jobs > 0) : ?>&middot; <?php echo number_format($alt_jobs); ?> jobs<?php endif; ?>
            </h3>

            <p class="alt-company-event-meta">
                <?php echo esc_html($alt_event['layoff_date'] ?: 'Date not stated'); ?>.
                <?php echo !empty($alt_event['announced'])
                    ? 'Announcement-stage record.'
                    : 'Filed or independently reported record.'; ?>
                <?php // Only when it ADDS something. On a state page every row is
                      // in that state, and on the Germany page alt_short_location()
                      // returns "Germany" for every row, so the line read
                      // "Location: Germany." 50 times. On the United States page it
                      // returns the state code, which is genuinely new information.
                      if ($alt_loc !== '' && $alt_f['dim'] !== 'state'
                          && strcasecmp($alt_loc, (string) $alt_f['display']) !== 0) : ?>Location: <?php echo esc_html($alt_loc); ?>.<?php endif; ?>
                <?php if (!empty($alt_event['industry']) && $alt_f['dim'] !== 'industry') : ?>Industry: <?php echo esc_html($alt_event['industry']); ?>.<?php endif; ?>
                <?php if ($alt_level !== '') : ?>Evidence: <?php echo esc_html($alt_level); ?>.<?php endif; ?>
            </p>

            <?php if (!empty($alt_event['ai_explicit'])) : ?>
                <p class="alt-company-event-ai">The employer attributed this to AI.</p>
                <?php if (!empty($alt_event['ai_language'])) : ?>
                    <blockquote class="alt-company-event-quote">&ldquo;<?php echo esc_html($alt_event['ai_language']); ?>&rdquo;</blockquote>
                <?php endif; ?>
            <?php elseif (($alt_event['ai_causation'] ?? '') === 'explicitly_denied') : ?>
                <p class="alt-company-event-ai">The employer explicitly denied AI was a cause.</p>
            <?php endif; ?>

            <ul class="alt-company-source-list">
            <?php foreach ($alt_event['sources'] as $alt_source) :
                // Name what each link opens. Two WARN links on one event is
                // normal (a state publishes a rolling data file and a landing
                // page) and identical wording on two different destinations
                // reads as a duplicated link, which is the defect 2.19.237 fixed
                // on the company pages.
                $alt_warn_kind = '';
                if ($alt_source['type'] === 'warn') {
                    $alt_warn_kind = preg_match('/\.(xlsx?|csv|pdf)(\?|$)/i', $alt_source['url'])
                        ? ' (data file)' : ' (state page)';
                }
            ?>
                <li><a href="<?php echo esc_url($alt_source['url']); ?>" target="_blank" rel="noopener nofollow"><?php
                    echo esc_html($alt_source['name'] ?: 'Cited source') . $alt_warn_kind; ?></a></li>
            <?php endforeach; ?>
            <?php // Wayback copy or honest next-check note, same as the company pages
                  // and the tracker cards (one helper, alt_archive_note_html()).
                  $alt_arch = function_exists('alt_archive_note_html') ? alt_archive_note_html($alt_event) : '';
                  if ($alt_arch !== '') : ?>
                <li><?php echo $alt_arch; // built from esc_url/esc_html above ?></li>
            <?php endif; ?>
            <?php if (!empty($alt_event['permalink'])) : ?>
                <li><a href="<?php echo esc_url($alt_event['permalink']); ?>">Full entry on this site</a></li>
            <?php endif; ?>
            </ul>
        </li>
    <?php endforeach; ?>
    </ol>

    <?php
    // Said once per page, not once per event: on the company pages the per-event
    // version printed this sentence 316 times and added ~28KB.
    $alt_has_warn = false;
    foreach ($alt_f['events'] as $alt_e) {
        foreach ($alt_e['sources'] as $alt_s) {
            if (($alt_s['type'] ?? '') === 'warn') { $alt_has_warn = true; break 2; }
        }
    }
    if ($alt_has_warn) : ?>
    <p class="alt-company-source-note">A state page link goes to that state's official
    WARN list and a data file link goes to the file it publishes. The notice was filed at
    that source; older notices roll into the state archive.</p>
    <?php endif; ?>

    <?php
    // Industry-in-place pages (includes/facet-combo-pages.php): only cells that are published pages.
    if (function_exists('alt_facet_combo_links_html')) echo alt_facet_combo_links_html($alt_f['dim'], $alt_f['value'], $alt_f['display']);

    // Link to sibling pages that meet the event floor. Country records can
    // still be linked here when their intro does not qualify for indexing.
    $alt_siblings = alt_facet_index($alt_f['dim']);
    if (count($alt_siblings) > 1) : ?>
        <h2>Other <?php echo esc_html($alt_meta['plural']); ?></h2>
        <ul class="alt-facet-links alt-facet-siblings">
        <?php foreach ($alt_siblings as $alt_sib) :
            if ($alt_sib['value'] === $alt_f['value']) continue; ?>
            <li><a href="<?php echo esc_url($alt_sib['url']); ?>"><?php echo esc_html($alt_sib['display']); ?></a>
                <span class="alt-facet-links-val"><?php echo number_format((int) $alt_sib['events']); ?> entries</span></li>
        <?php endforeach; ?>
        </ul>
    <?php endif; ?>

    <?php // The employer index. These pages already link to the handful of
          // employers they can show; this is the way to the rest of them.
          // function_exists is the FTP-deploy race guard.
          if (function_exists('alt_company_index_url')) : ?>
        <p class="alt-company-index-link"><a href="<?php echo esc_url(alt_company_index_url()); ?>">Browse
        all employers with layoff records</a></p>
    <?php endif; ?>

    <?php if ($alt_f['dim'] === 'state') : ?>
        <p><a href="<?php echo esc_url(alt_facet_url('country', 'United States')); ?>">All United States layoff records</a></p>
    <?php endif; ?>

    <p>See the <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/methodology/')); ?>">tracker methodology</a>
    and <a href="<?php echo esc_url(home_url('/contact/')); ?>">submit a correction</a>.</p>

    <?php // A pasteable reference, server-rendered. These pages are where a
          // citer lands from a search for one state or one industry, and they
          // carried no citation affordance at all. function_exists is the
          // FTP-deploy race guard every optional call in this plugin uses.
          if (function_exists('alt_cite_box_html')) {
              echo alt_cite_box_html(alt_facet_heading($alt_f), $alt_f['url']); // escaped inside
          } ?>

    <?php
    /* THE LIGHTER HALF OF THE COMPANY PAGE'S NEXT-STEP BLOCK.
     *
     * The company pages carry the full version, because somebody searching one
     * employer plus "layoffs" has already identified themselves as connected to
     * that employer. A facet page is a slice of the record, and the person
     * reading "California layoffs" is much more often researching than
     * affected. So this version is deliberately shorter and, more importantly,
     * carries NO product line at all. The commercial mention stays on the one
     * surface where the reader's intent is personal, and the pages a reporter
     * is most likely to slice the data from stay entirely free of it.
     *
     * RENDERED ONLY WHERE IT IS TRUE. The three items are United States
     * programmes, so this appears on US state pages and on the United States
     * country page and nowhere else. An industry page spans every country and a
     * non-US country page is not covered by any of it, and a block of links
     * that do not apply is worse than no block.
     */
    $alt_ns_show = $alt_f['dim'] === 'state'
        || ($alt_f['dim'] === 'country' && $alt_f['value'] === 'United States');
    if ($alt_ns_show) : ?>
    <aside class="alt-next-step" aria-labelledby="alt-next-step-h">
        <span class="alt-detail-h">Not part of the record</span>
        <h2 id="alt-next-step-h">If a layoff affects you</h2>
        <p>Some people reach this page because the cuts are their own. These are
        the first practical steps, and none of them costs anything.</p>
        <ul class="alt-next-step-list">
            <li><b>What the notice period means.</b> The federal WARN Act requires
            covered US employers to give 60 days of written notice.
            <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/methodology/#m-notice-gap')); ?>">We
            measure what each notice we hold recorded</a>.</li>

            <li><b>Unemployment insurance.</b> Your state runs it, not your
            employer, and you file the claim yourself.
            <a href="https://www.careeronestop.org/LocalHelp/UnemploymentBenefits/find-unemployment-benefits.aspx"
               target="_blank" rel="noopener nofollow">Find your state office</a>.</li>

            <li><b>Rapid Response.</b> States offer a free service to people in a
            layoff. It covers benefits, health insurance and training.
            <a href="https://www.dol.gov/agencies/eta/layoffs/workers"
               target="_blank" rel="noopener nofollow">Read what it offers workers</a>.</li>
        </ul>
        <p class="alt-next-step-note">This is background, not legal advice.</p>
    </aside>
    <?php endif; ?>

    <?php // Share this page (includes/reach.php). function_exists: FTP race guard.
          if (function_exists('alt_share_buttons_html')) echo alt_share_buttons_html(alt_facet_heading($alt_f)); ?>

    <?php // Follow this state (includes/follows.php): new entries in the digest,
          // through the digest's own double opt-in. US state pages only.
          if ($alt_f['dim'] === 'state' && function_exists('alt_follow_form_html')) {
              echo alt_follow_form_html('state', $alt_f['value'], $alt_f['display']);
          } ?>

    <?php // Author box on US state pages (owner scope); nothing until filled.
          if ($alt_f['dim'] === 'state' && function_exists('alt_author_box')) echo alt_author_box(); ?>

    <?php // Our own signup, once, as the last block. function_exists is the
          // FTP-deploy race guard every optional call in this plugin uses.
          if (function_exists('alt_digest_placement')) echo alt_digest_placement('facet'); ?>
</main>
<?php alt_render_page_footer(); ?>
