<?php
/**
 * Industry-in-place page (e.g. Technology layoffs in California); data is
 * prepared by includes/facet-combo-pages.php.
 *
 * A LIST and not a table (375px, no horizontal bleed), as page-facet.php does.
 * Counts are worded as what the tracker recorded, never as the size of the
 * real-world layoff wave: coverage differs by place and sector.
 */
if (!defined('ABSPATH')) exit;
$alt_f = alt_facet_combo_current();
if (!$alt_f) return;
alt_render_page_header();
$alt_verif = array(
    'gold'   => 'SEC filing',
    'warn'   => 'State WARN notice',
    'silver' => 'Press release',
    'bronze' => 'News report',
);
$alt_is_state = $alt_f['cell']['kind'] === 'state';
$alt_sector_rows = alt_facet_combo_links($alt_f['cell']['kind'], (string) $alt_f['cell']['place'], 12);
$alt_place_rows = alt_facet_combo_links('industry', (string) $alt_f['cell']['industry'], 12);
?>
<main class="alt-wrap alt-facet-page">
    <?php if (function_exists('alt_breadcrumbs_render')) alt_breadcrumbs_render(alt_facet_combo_trail($alt_f)); ?>
    <p class="alt-eyebrow">Source-linked sector record</p>
    <h1><?php echo esc_html(alt_facet_combo_heading($alt_f)); ?></h1>
    <?php if (function_exists('alt_page_freshness_html')) echo alt_page_freshness_html($alt_f['events']); ?>

    <p class="alt-facet-summary"><?php echo esc_html($alt_f['intro']); ?>
        This is a record of the entries we have verified, not a complete count of layoffs in
        this sector or place.</p>

    <?php if (!$alt_f['indexable']) : ?>
        <p class="alt-directory-notice">This record is available for research and citation and is kept out of search results.</p>
    <?php endif; ?>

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
    <?php // Visible, UTM-tagged sign-up line (todo#1881) and the same place in the hiring tracker.
          if (function_exists('alt_atr_cta_facet_html')) echo alt_atr_cta_facet_html($alt_f['cell']['kind'], $alt_f['place']); ?>

    <?php $alt_timeline = $alt_f['timeline'] ?? array();
          include ALT_PLUGIN_DIR . 'templates/partials/timeline.php'; ?>

    <p class="alt-facet-basis alt-muted">Basis: verified entries with a linked source, one entry per
    event, grouped by where the jobs are. <?php echo $alt_is_state
        ? 'The place is a US state, so this page covers United States entries only.'
        : 'Entries whose country is stated as several countries are not counted under any one of them.'; ?>
    <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/methodology/')); ?>">Methodology</a>.</p>

    <?php if ($alt_f['employers']) : ?>
        <h2>Employers with more than one recorded round here</h2>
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
                $alt_warn_kind = '';
                if ($alt_source['type'] === 'warn') {
                    $alt_warn_kind = preg_match('/\.(xlsx?|csv|pdf)(\?|$)/i', $alt_source['url']) ? ' (data file)' : ' (state page)';
                }
            ?>
                <li><a href="<?php echo esc_url($alt_source['url']); ?>" target="_blank" rel="noopener nofollow"><?php
                    echo esc_html($alt_source['name'] ?: 'Cited source') . $alt_warn_kind; ?></a></li>
            <?php endforeach; ?>
            <?php $alt_arch = function_exists('alt_archive_note_html') ? alt_archive_note_html($alt_event) : '';
                  if ($alt_arch !== '') : ?>
                <li><?php echo $alt_arch; // built from esc_url/esc_html in the helper ?></li>
            <?php endif; ?>
            <?php if (!empty($alt_event['permalink'])) : ?>
                <li><a href="<?php echo esc_url($alt_event['permalink']); ?>">Full entry on this site</a></li>
            <?php endif; ?>
            </ul>
        </li>
    <?php endforeach; ?>
    </ol>

    <h2>Related pages</h2>
    <ul class="alt-facet-links">
        <li><a href="<?php echo esc_url($alt_f['industry_url']); ?>"><?php echo esc_html($alt_f['industry']); ?> layoffs, all places</a></li>
        <li><a href="<?php echo esc_url($alt_f['place_url']); ?>">Layoffs in <?php echo esc_html($alt_f['place_phrase']); ?>, all sectors</a></li>
    </ul>

    <?php if (count($alt_sector_rows) > 1) : ?>
        <h2>Other sectors in <?php echo esc_html($alt_f['place_phrase']); ?></h2>
        <ul class="alt-facet-links">
        <?php foreach ($alt_sector_rows as $alt_row) :
            if ($alt_row['industry'] === $alt_f['cell']['industry']) continue; ?>
            <li><a href="<?php echo esc_url($alt_row['url']); ?>"><?php echo esc_html($alt_row['industry_display']); ?></a>
                <span class="alt-facet-links-val"><?php echo number_format((int) $alt_row['events']); ?> entries</span></li>
        <?php endforeach; ?>
        </ul>
    <?php endif; ?>

    <?php if (count($alt_place_rows) > 1) : ?>
        <h2><?php echo esc_html($alt_f['industry']); ?> in other places</h2>
        <ul class="alt-facet-links">
        <?php foreach ($alt_place_rows as $alt_row) :
            if ($alt_row['kind'] === $alt_f['cell']['kind'] && $alt_row['place'] === $alt_f['cell']['place']) continue; ?>
            <li><a href="<?php echo esc_url($alt_row['url']); ?>"><?php echo esc_html($alt_row['place_display']); ?></a>
                <span class="alt-facet-links-val"><?php echo number_format((int) $alt_row['events']); ?> entries</span></li>
        <?php endforeach; ?>
        </ul>
    <?php endif; ?>

    <p>See the <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/methodology/')); ?>">tracker methodology</a>
    and <a href="<?php echo esc_url(home_url('/contact/')); ?>">submit a correction</a>.</p>

    <?php if (function_exists('alt_cite_box_html')) echo alt_cite_box_html(alt_facet_combo_heading($alt_f), $alt_f['url']); ?>
    <?php if (function_exists('alt_share_buttons_html')) echo alt_share_buttons_html(alt_facet_combo_heading($alt_f)); ?>
    <?php if (function_exists('alt_digest_placement')) echo alt_digest_placement('facet'); ?>
</main>
<?php alt_render_page_footer(); ?>
