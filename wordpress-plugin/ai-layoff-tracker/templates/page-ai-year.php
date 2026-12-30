<?php
/**
 * /ai-layoffs-<year>/ ; data prepared by includes/ai-year-page.php.
 * A LIST, not a table (no horizontal bleed at 375px). A figure that is 0 is
 * not printed.
 */
if (!defined('ABSPATH')) exit;
$alt_d = alt_ai_year_current();
if (!$alt_d) return;
alt_render_page_header();
$alt_y = (int) $alt_d['year'];
$alt_cat = function_exists('alt_facet_catalogue') ? alt_facet_catalogue() : array();
?>
<style>.alt-ai-year-list{list-style:none;margin:0 0 1.5rem;padding:0}.alt-ai-year-list li{display:block;padding:.6rem 0;border-bottom:1px solid rgba(128,128,128,.25);overflow-wrap:anywhere}.alt-ai-year-list .alt-ai-meta{display:block;opacity:.85}</style>
<main class="alt-wrap alt-facet-page" data-src-scope>
<?php if (function_exists('alt_source_line')) { alt_source_line(); } ?>
    <?php if (function_exists('alt_breadcrumbs_render')) alt_breadcrumbs_render(alt_ai_year_trail($alt_d)); ?>
    <p class="alt-eyebrow">AI classification by the tracker</p>
    <h1>AI layoffs <?php echo $alt_y; ?></h1>
    <p class="alt-facet-summary"><?php echo esc_html(alt_ai_year_intro($alt_d)); ?></p>
    <?php if ($alt_d['status'] === 'upcoming') : ?>
        <p class="alt-facet-summary">Tracking for <?php echo $alt_y; ?> starts on 1 January <?php echo $alt_y; ?>. Entries appear here as they are verified, with the same rules as every earlier year.</p>
    <?php elseif ($alt_d['status'] === 'archive') : ?>
        <p class="alt-facet-summary">This is the record for <?php echo $alt_y; ?>, a finished year. An entry can still change if a source is corrected; every change is dated in the <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/corrections/')); ?>">corrections log</a>.</p>
    <?php endif; ?>
    <?php if (!$alt_d['indexable']) : ?>
        <p class="alt-directory-notice">This record is kept out of search results until it holds ten or more entries.</p>
    <?php endif; ?>

    <?php if ($alt_d['rows']) : ?>
    <h2>Largest cuts in the tracker’s AI total</h2>
    <ul class="alt-ai-year-list">
    <?php foreach ($alt_d['rows'] as $alt_r) :
        $alt_name = trim((string) $alt_r['company']);
        $alt_curl = ($alt_name !== '' && function_exists('alt_company_directory_url_for_company')) ? alt_company_directory_url_for_company($alt_name) : '';
        $alt_src = (string) ($alt_r['source_url'] ?? '');
        $alt_src_ok = (bool) preg_match('#^https?://#i', $alt_src);
    ?>
        <li>
            <b><?php echo $alt_curl ? '<a href="' . esc_url($alt_curl) . '">' . esc_html($alt_name) . '</a>' : esc_html($alt_name); ?></b>
            <span class="alt-ai-meta"><?php echo number_format((int) $alt_r['job_count']); ?> jobs · <?php echo esc_html((string) $alt_r['layoff_date']); ?><?php echo $alt_r['country'] !== '' ? ' · ' . esc_html((string) $alt_r['country']) : ''; ?><?php if ($alt_src_ok) : ?> · <a href="<?php echo esc_url($alt_src); ?>" target="_blank" rel="noopener nofollow">Source</a><?php endif; ?></span>
        </li>
    <?php endforeach; ?>
    </ul>
    <?php endif; ?>

    <?php if (count($alt_d['industries']) > 1) : ?>
    <h2>Industries with the most AI-attributed cuts</h2>
    <ul class="alt-ai-year-list">
    <?php foreach ($alt_d['industries'] as $alt_i) :
        $alt_ind = (string) $alt_i['industry'];
        $alt_iurl = isset($alt_cat['industry'][$alt_ind]) && function_exists('alt_facet_url') && alt_facet_count('industry', $alt_ind) >= alt_facet_indexable_floor()
            ? alt_facet_url('industry', $alt_ind) : '';
    ?>
        <li><b><?php echo $alt_iurl ? '<a href="' . esc_url($alt_iurl) . '">' . esc_html($alt_ind) . '</a>' : esc_html($alt_ind); ?></b>
            <span class="alt-ai-meta"><?php echo number_format((int) $alt_i['jobs']); ?> jobs in <?php echo number_format((int) $alt_i['entries']); ?> entries</span></li>
    <?php endforeach; ?>
    </ul>
    <?php endif; ?>

    <?php $alt_years = alt_ai_years(); if (count($alt_years) > 1) : ?>
    <h2>Other years</h2>
    <ul class="alt-ai-year-list">
    <?php foreach (array_reverse($alt_years) as $alt_yy) : if ($alt_yy === $alt_y) continue; ?>
        <li><b><a href="<?php echo esc_url(alt_ai_year_url($alt_yy)); ?>">AI layoffs <?php echo (int) $alt_yy; ?></a></b>
            <span class="alt-ai-meta"><?php echo alt_ai_year_status($alt_yy) === 'upcoming' ? 'Starts 1 January ' . (int) $alt_yy : (alt_ai_year_status($alt_yy) === 'archive' ? 'Finished year' : 'Year in progress'); ?></span></li>
    <?php endforeach; ?>
    </ul>
    <?php endif; ?>

    <h2>How to read this</h2>
    <p>The yearly picture, with every layoff and not only the AI-attributed ones, is in the
    <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/report/' . $alt_y . '/')); ?>">Layoffs <?php echo $alt_y; ?> report</a>.
    To filter and sort the entries yourself, open the
    <a href="<?php echo esc_url(add_query_arg(array('ai' => '1', 'from' => $alt_d['from'], 'to' => $alt_d['to'], 'date_basis' => 'effective'), home_url('/ai-layoff-tracker/'))); ?>">tracker with the AI filter on</a>.
    How we decide what counts is on the <a href="<?php echo esc_url(home_url('/ai-layoff-tracker/methodology/')); ?>">methodology page</a>.</p>

    <?php if (function_exists('alt_share_buttons_html')) echo alt_share_buttons_html('AI layoffs ' . $alt_y); ?>
    <?php if (function_exists('alt_digest_placement')) echo alt_digest_placement('facet'); ?>
</main>
<?php alt_render_page_footer(); ?>
