<?php
/**
 * Renders the digest COMPOSERS against a fixture /aggregate response.
 *
 * WHY A SECOND HARNESS. tests/fixtures/digest_harness.php drives the signup
 * and confirm handlers, and to do that it carries a SQLite $wpdb and a stack
 * of request plumbing. The composers need almost none of it and need one
 * thing it does not have: a `rest_do_request` that answers with a payload the
 * test chose. Bolting a REST stub onto the signup harness would couple two
 * unrelated tests to one file, so this is its own.
 *
 * NOTHING HERE INVENTS A FIGURE. The fixture payloads are shapes copied from
 * a real /aggregate response (the column order of the top_* tuples especially,
 * which is [label, all_jobs, ai_jobs, display_label, verified_jobs,
 * ai_verified_jobs] and is the reason the country block was reading the wrong
 * tier). The composer does the arithmetic; this only feeds it.
 *
 * argv[1] = absolute path to includes/subscribe.php
 * argv[2] = absolute path to a JSON file: {"layoff": {...}, "ytd": {...},
 *           "from": "...", "to": "..."}
 * stdout  = one JSON object: {"html": ..., "text": ...} or {"null": true}
 */

error_reporting(E_ALL & ~E_DEPRECATED);

define('ABSPATH', '/tmp/');
define('DAY_IN_SECONDS', 86400);
define('HOUR_IN_SECONDS', 3600);
define('MINUTE_IN_SECONDS', 60);

function add_action(...$a) {}
function add_shortcode(...$a) {}
function wp_schedule_event(...$a) {}
function wp_next_scheduled(...$a) { return time(); }
function esc_html($s) { return htmlspecialchars((string) $s, ENT_QUOTES); }
function esc_attr($s) { return htmlspecialchars((string) $s, ENT_QUOTES); }
function esc_url($s) { return (string) $s; }
function number_format_i18n($n) { return number_format((float) $n); }
function sanitize_key($s) { return preg_replace('/[^a-z0-9_\-]/', '', strtolower((string) $s)); }
function sanitize_text_field($s) { return trim((string) $s); }
function wp_unslash($s) { return $s; }
function wp_json_encode($d) { return json_encode($d); }
function home_url($p = '') { return 'https://asktherecruiter.com/blog' . $p; }
function admin_url($p = '') { return 'https://asktherecruiter.com/blog/wp-admin/' . $p; }
function rest_url($p = '') { return 'https://asktherecruiter.com/blog/wp-json/' . ltrim($p, '/'); }
/*
  Options the composer really reads. `alt_last_write` is the one that matters:
  alt_digest_data_cut_label() renders it as the "as of" stamp, and a harness
  that always returned the default would only ever exercise the branch where
  the stamp is missing. The fixture supplies it as a unix timestamp, which is
  what the real option holds.
*/
function get_option($k, $d = false) {
    global $FIXTURE;
    $opts = (array) ($FIXTURE['options'] ?? array());
    // THE BRIEFING SWITCH defaults to all tiers in production (2026-11-02).
    // A fixture that does not name it pins the FALLBACK composer, which is
    // what every fixture written before the briefing was written against;
    // test_digest_briefing.py names the tiers and reads the real default.
    if (in_array($k, array('alt_digest_briefing_tiers', 'alt_digest_talent_briefing_tiers'), true)
        && !array_key_exists($k, $opts)) return 'none';
    return array_key_exists($k, $opts) ? $opts[$k] : $d;
}
// Persists into the fixture's options so a later read in the same run sees it,
// and is echoed back (`options_after`) so a test can carry state to the next edition.
function update_option($k, $v, $a = null) { global $FIXTURE; $FIXTURE['options'][$k] = $v; return true; }
function get_transient($k) { return false; }
function set_transient($k, $v, $t = 0) { return true; }
function apply_filters($tag, $value) { return $value; }
function wp_parse_url($url, $component = -1) { return parse_url($url, $component); }
    /*
      DROPS THE `=` ON AN EMPTY VALUE, because the real one does. Observed in
      a live preview on 2026-08-17: a caller passing '' got `&years&quarters`
      and not `&years=&quarters=`. This stub used to append `=` unconditionally
      and so passed a test about the digest's tracker link that production
      would have failed. A stub that is kinder than the function it stands in
      for is worse than no stub: it makes the assertion about the wrong thing.
    */
function add_query_arg($k, $v = null, $url = null) {
    if (is_array($k)) { $args = $k; $url = $v; } else { $args = array($k => $v); }
    $sep = strpos((string) $url, '?') === false ? '?' : '&';
    foreach ($args as $ak => $av) {
        $url .= $sep . rawurlencode($ak);
        if ((string) $av !== '') $url .= '=' . rawurlencode((string) $av);
        $sep = '&';
    }
    return $url;
}

// The shared sentence the real db.php owns. Copied verbatim so a drift shows
// up as a failing assertion rather than as a quietly missing clause.
function alt_announced_tier_sentence() {
    return 'Announced cuts are plans companies have stated that no filing or named report verifies yet.';
}

/**
 * api.php's "data last updated" stamp, fed from the fixture.
 *
 * Nothing is copied here, unlike alt_announced_tier_sentence above: the real
 * function's job is to FORMAT a timestamp out of an option, which is api.php's
 * business and not the composer's. What the composer has to get right is the
 * two branches, a stamp and no stamp, so the fixture supplies the string and a
 * fixture that omits it exercises the empty one. Absence of a stamp must print
 * no sentence, never a guess.
 */
function alt_data_last_updated_label() {
    global $FIXTURE;
    return (string) ($FIXTURE['last_updated_label'] ?? '');
}

/*
  api.php's US state map, LIFTED FROM api.php RATHER THAN COPIED.

  alt_digest_place() expands "KY" to "Kentucky" through alt_us_state_names(),
  which is api.php's single definition and also the source of the state page
  slugs. Requiring the whole of api.php here would drag in the REST plumbing
  this harness deliberately does not have, and pasting the array in would give
  the project a second copy of a list whose whole point is that there is one.
  So the function is read out of the real file at load time. When it cannot be
  found the composer falls back to the stored code, which is the same thing
  production does, so the test still runs and still means something.
*/
/*
  THE ARCHIVE'S OWN TWO FUNCTIONS, LIFTED RATHER THAN STUBBED.

  The layoff section links to the edition's permalink, and it derives the slug
  through alt_edition_slug(), the archive's single definition. Requiring the
  whole of includes/digest-archive.php here would drag in the table plumbing
  and the rewrite rules this harness deliberately does not have, and writing a
  stub would give the project a second definition of a URL whose whole point is
  that a reader can cite it. So the two pure functions are read out of the real
  file at load time, exactly as alt_us_state_names() is below. When they cannot
  be found the composer's function_exists guard prints no link, which is the
  same thing production does when the archive is not loaded.
*/
$alt_archive_php = dirname($argv[1]) . '/digest-archive.php';
if (is_readable($alt_archive_php)) {
    $alt_arch_src = file_get_contents($alt_archive_php);
    foreach (array('alt_edition_index_url', 'alt_edition_url', 'alt_edition_slug') as $alt_fn) {
        if (function_exists($alt_fn)) continue;
        if (preg_match('/function\s+' . $alt_fn . '\([^)]*\)\s*\{.*?\n\}/s',
                       $alt_arch_src, $alt_am)) {
            $alt_sig = substr($alt_am[0], strlen('function ' . $alt_fn));
            $alt_sig = substr($alt_sig, 0, strpos($alt_sig, ')') + 1);
            eval('function ' . $alt_fn . $alt_sig . ' '
                 . substr($alt_am[0], strpos($alt_am[0], '{')));
        }
    }
}

/*
  api.php's two vocabularies the composer maps through, LIFTED not stubbed for
  the same reason the state map is: alt_us_state_names() expands the state block
  and alt_role_categories() is the label->slug reverse the roles block links
  through. Both are api.php's single definition; copying either here would give
  the project a second list whose whole point is that there is one. When a lift
  cannot find a function the composer's function_exists guard degrades exactly
  as production does (the state code prints unchanged, the role row drops its
  link), so the test still runs and still means something.
*/
$alt_api_php = dirname($argv[1]) . '/api.php';
if (is_readable($alt_api_php)) {
    $alt_api_src = file_get_contents($alt_api_php);
    foreach (array('alt_us_state_names', 'alt_role_categories') as $alt_fn) {
        if (function_exists($alt_fn)) continue;
        if (preg_match('/function\s+' . $alt_fn . '\(\)\s*\{.*?\n\}/s',
                       $alt_api_src, $alt_m)) {
            eval('function ' . $alt_fn . '() '
                 . substr($alt_m[0], strpos($alt_m[0], '{')));
        }
    }
}

class WP_REST_Request {
    public $method, $route, $params = array();
    public function __construct($method, $route) { $this->method = $method; $this->route = $route; }
    public function set_param($k, $v) { $this->params[$k] = $v; }
    public function get_param($k) { return $this->params[$k] ?? null; }
}

class WP_REST_Response_Stub {
    private $data, $error;
    public function __construct($data, $error = false) { $this->data = $data; $this->error = $error; }
    public function is_error() { return $this->error; }
    public function get_data() { return $this->data; }
}

$FIXTURE = json_decode(file_get_contents($argv[2]), true);
if (array_key_exists('open_roles', $FIXTURE)) {
    function tit_open_roles_data($now = null) { global $FIXTURE; return $FIXTURE['open_roles']; }
}


/*
  THE SIBLING TALENT PLUGIN'S INDEED BACKDROP, STUBBED FROM THE FIXTURE and only
  when the fixture supplies it. The monthly layoff edition reads
  tit_indeed_index_data() through a function_exists guard (both plugins share
  one WordPress install in production), so a fixture with NO `indeed` key leaves
  this function undefined and exercises the real talent-plugin-absent path - the
  block is omitted - while a fixture that supplies `indeed` exercises the
  present path. Nothing is invented here: the block renders exactly the numbers
  the fixture carries, the same contract as every other stub in this harness.
*/
// The sibling plugin's ISO-code -> name map, stubbed only when a fixture
// supplies it; absent, the Where block prints the code (production's fallback).
if (array_key_exists('country_names', $FIXTURE)) {
    function tit_country_name($code) {
        global $FIXTURE;
        return (string) ($FIXTURE['country_names'][$code] ?? '');
    }
}
if (array_key_exists('indeed', $FIXTURE)) {
    function tit_indeed_index_data() {
        global $FIXTURE;
        return is_array($FIXTURE['indeed']) ? $FIXTURE['indeed'] : array();
    }
}

/**
 * The stub REST layer. Chooses a fixture by the window the composer asked
 * for, so the year-to-date call and the period call cannot be confused: the
 * composer sending the wrong `from` is exactly the kind of bug worth failing.
 */
/*
  EVERY REQUEST THE COMPOSER REALLY MADE, RECORDED.

  A test can read the links out of the rendered body, but the other half of the
  question "does the link land on the basis these figures were counted on?" is
  the parameter the composer sent to /aggregate, and that was invisible from
  outside. Recording it here means the assertion compares two things the real
  composer did, rather than one thing it did against a string a test remembers.
*/
$GLOBALS['__requests'] = array();

function rest_do_request($req) {
    global $FIXTURE;
    $GLOBALS['__requests'][] = array('route' => $req->route, 'params' => $req->params);
    if (strpos($req->route, '/talent/') === 0) {
        /*
          THE ROUTE, NOT ONLY THE WINDOW. The talent section reads TWO routes
          over the same window: /aggregate for the headline and /query for the
          ranked rows. Keying on `since` alone handed the query call the
          aggregate payload, which carries no `rows`, so the ranked list could
          never be rendered here at all. A fixture without `talent_q` keeps the
          old behaviour, so existing cases are unaffected.
        */
        // A category-narrowed /query (2026-10-12: top 3 named items per
        // category) answers from talent_q_<filter>_<value>, or an ERROR.
        if (strpos($req->route, '/query') !== false) {
            foreach (array('pillar', 'funding') as $filter) {
                $value = $req->get_param($filter);
                if ($value === null || $value === '') continue;
                $key = 'talent_q_' . $filter . '_' . $value;
                if (!isset($FIXTURE[$key])) return new WP_REST_Response_Stub(null, true);
                return new WP_REST_Response_Stub($FIXTURE[$key]);
            }
        }
        // The late-arrival read: hiring rows published BEFORE the window.
        if (strpos($req->route, '/query') !== false && $req->get_param('direction') === 'hiring'
            && (isset($FIXTURE['talent_late']) || !empty($FIXTURE['talent_late_error']))) {
            if (!empty($FIXTURE['talent_late_error'])) return new WP_REST_Response_Stub(null, true);
            return new WP_REST_Response_Stub($FIXTURE['talent_late']);
        }
        if (strpos($req->route, '/query') !== false && !empty($FIXTURE['talent_q'])) {
            return new WP_REST_Response_Stub($FIXTURE['talent_q']);
        }
        /*
          THE CATEGORY CALLS ARE THEIR OWN ANSWERS, NOT THE HEADLINE'S.

          "Other talent activity" asks /aggregate three more times over the
          SAME window, each narrowed by one filter. Keying on `since` alone
          handed all three the headline payload, so the harness printed the
          same total three times and a test could not tell a working category
          count from a broken one.

          A fixture that does not supply a category answers with an ERROR,
          which is what a talent plugin that cannot serve that filter really
          does, and the composer's documented response to it is to print no
          line for that category rather than a zero. So existing fixtures keep
          exercising the absent branch instead of acquiring an invented count.
        */
        foreach (array('pillar', 'funding', 'direction') as $filter) {
            $value = $req->get_param($filter);
            if ($value === null || $value === '') continue;
            $key = 'talent_cat_' . $filter . '_' . $value;
            if (!isset($FIXTURE[$key])) return new WP_REST_Response_Stub(null, true);
            return new WP_REST_Response_Stub($FIXTURE[$key]);
        }
        /*
          THE "WHERE" BLOCK (2026-10-19) asks the FULL /aggregate (no
          `include`) for by_country, then again with country=US for by_state.
          A fixture answers from talent_geo / talent_geo_us, or an ERROR, so
          older fixtures keep exercising the omitted branch.
        */
        if (strpos($req->route, '/aggregate') !== false && $req->get_param('include') === null) {
            $key = ($req->get_param('country') === 'US') ? 'talent_geo_us' : 'talent_geo';
            if (empty($FIXTURE[$key])) return new WP_REST_Response_Stub(null, true);
            return new WP_REST_Response_Stub($FIXTURE[$key]);
        }
        $key = ($req->get_param('since') === $FIXTURE['from']) ? 'talent' : 'talent_ytd';
        if (empty($FIXTURE[$key])) return new WP_REST_Response_Stub(null, true);
        return new WP_REST_Response_Stub($FIXTURE[$key]);
    }
    /*
      THREE WINDOWS NOW, NOT TWO. The layoff composer asks for the period, the
      PRIOR period (the week-on-week comparison added 2026-08-19) and the year
      to date, and keying on "is this the period, else it is the year" handed
      the prior-week call the year-to-date payload. That would have made the
      comparison silently enormous and the test would have passed.

      A fixture with no `prior` key answers the prior-week call with an ERROR,
      which is the real behaviour when the endpoint cannot serve that window,
      and the composer's documented response to it is to print no comparison at
      all. So the existing fixtures keep exercising the no-comparison branch
      rather than acquiring an invented one.
    */
    /*
      THE WINDOW RE-READ WITHOUT ONE ROW (2026-09-29). When the digest leaves
      a single unconfirmed report out, it asks /aggregate for the same window
      with `exclude_id`. A fixture supplies that answer as `layoff_excluded`;
      one that does not answers with an ERROR, and the composer's documented
      response is the old in-place subtraction, so earlier fixtures keep
      exercising the path they were written for.
    */
    /*
      THE BRIEFING (digest-briefing.php) reads /query for the window's rows and
      seven earlier weeks. A fixture answers from `layoff_rows` and
      `weeks[<from>]`; one without them answers the /query call with an ERROR,
      which the briefing treats as rows UNKNOWN, so older fixtures are untouched.
    */
    if (strpos($req->route, '/layoffs/v1/query') === 0) {
        if (!isset($FIXTURE['layoff_rows'])) return new WP_REST_Response_Stub(null, true);
        $rows = (array) $FIXTURE['layoff_rows'];
        return new WP_REST_Response_Stub(array('total' => count($rows), 'data' => $rows));
    }
    if (isset($FIXTURE['weeks']) && isset($FIXTURE['weeks'][(string) $req->get_param('from')])
        && $req->get_param('from') !== $FIXTURE['from']) {
        return new WP_REST_Response_Stub($FIXTURE['weeks'][(string) $req->get_param('from')]);
    }
    if ((int) $req->get_param('exclude_id') > 0) {
        if (empty($FIXTURE['layoff_excluded'])) return new WP_REST_Response_Stub(null, true);
        return new WP_REST_Response_Stub($FIXTURE['layoff_excluded']);
    }
    $from = $req->get_param('from');
    if ($from === $FIXTURE['from']) $key = 'layoff';
    elseif (isset($FIXTURE['prior_from']) && $from === $FIXTURE['prior_from']) $key = 'prior';
    else $key = 'ytd';
    if (empty($FIXTURE[$key])) return new WP_REST_Response_Stub(null, true);
    return new WP_REST_Response_Stub($FIXTURE[$key]);
}

/**
 * The blog posts, for `compose: articles`. Stubbed rather than faked out: the
 * composer reads the title, the permalink, the excerpt, the GMT publish date
 * and the body word count, so the fixture supplies exactly those five and
 * nothing invents one. A fixture item with no `content` gets no read time,
 * which is the real behaviour for a post whose body cannot be counted.
 */
/*
  THE DATE WINDOW IS HONOURED, because the composer's whole caption is about
  it. The real get_posts() is given a `date_query` on post_date_gmt and returns
  only posts inside the window; this stub returned every fixture post, so a
  render could print "12 posts we published on 17 and 18 August 2026" over a
  list spanning two months. A stub that is more generous than the function it
  stands in for makes the assertion about the wrong thing.
*/
/*
  THE CEILING IS HONOURED TOO, and so is `fields => 'ids'`. This stub returned
  every fixture post whatever `numberposts` said, so a caption that printed the
  fetch ceiling as the number of posts published could never be caught here:
  the stub was kinder than get_posts(), which stops at the ceiling. It now
  stops where production stops, and answers an ids-only query with ids, which
  is how the composer counts what it did not fetch.
*/
function get_posts($args = array()) {
    global $FIXTURE;
    $after = '';
    $before = '';
    foreach ((array) ($args['date_query'] ?? array()) as $clause) {
        $after = substr((string) ($clause['after'] ?? ''), 0, 10);
        $before = substr((string) ($clause['before'] ?? ''), 0, 10);
    }
    $limit = (int) ($args['numberposts'] ?? 5);
    $ids_only = (($args['fields'] ?? '') === 'ids');
    $out = array();
    foreach (($FIXTURE['posts'] ?? array()) as $i => $p) {
        $day = substr((string) ($p['date'] ?? ''), 0, 10);
        if ($after !== '' && $day !== '' && $day < $after) continue;
        if ($before !== '' && $day !== '' && $day > $before) continue;
        if ($limit > 0 && count($out) >= $limit) break;
        if ($ids_only) { $out[] = $i + 1; continue; }
        $o = new stdClass();
        $o->post_title = (string) ($p['title'] ?? '');
        $o->post_excerpt = (string) ($p['excerpt'] ?? '');
        $o->post_date_gmt = (string) ($p['date'] ?? '');
        $o->post_content = (string) ($p['content'] ?? '');
        $o->permalink = (string) ($p['link'] ?? '');
        $o->cover = (string) ($p['cover'] ?? '');
        $o->cover_alt = (string) ($p['cover_alt'] ?? '');
        $out[] = $o;
    }
    return $out;
}
function get_the_title($p) { return $p->post_title; }
function get_permalink($p) { return $p->permalink; }
function get_the_excerpt($p) { return $p->post_excerpt; }
function get_the_post_thumbnail_url($p, $size = '') { return $p->cover ?? ''; }
function get_post_thumbnail_id($p) { return $p; }
function get_post_meta($p, $k = '', $single = false) { return is_object($p) ? ($p->cover_alt ?? '') : ''; }
function wp_strip_all_tags($s) { return strip_tags((string) $s); }

require $argv[1];
// The plugin loads digest-extras.php beside subscribe.php; so does the harness.
$alt_extras = dirname($argv[1]) . '/digest-extras.php';
if (is_file($alt_extras)) require_once $alt_extras;
// And digest-sections.php, which the plugin also loads (alt_digest_top_n).
$alt_sections = dirname($argv[1]) . '/digest-sections.php';
if (is_file($alt_sections)) require_once $alt_sections;
// And atr-signup-cta.php, which the plugin loads from the main file: the
// briefing's layoff-to-resume line (todo#2983) is built there. The base URL
// lives in the main file, so its default is stubbed here.
if (!function_exists('alt_resume_cta_base')) {
    function alt_resume_cta_base() { return 'https://asktherecruiter.com'; }
}
$alt_atr_cta = dirname($argv[1]) . '/atr-signup-cta.php';
if (is_file($alt_atr_cta)) require_once $alt_atr_cta;
// And resume-click.php, which routes that line through the click counter.
$alt_resume_click = dirname($argv[1]) . '/resume-click.php';
if (is_file($alt_resume_click)) require_once $alt_resume_click;

/*
  PROBE MODE. The window, validation, period and last-sent-column helpers are
  plain functions with no REST dependency, but they load only inside the same
  WP-stub environment this harness already builds, so testing them anywhere else
  would mean a second copy of these stubs. A fixture carrying `probe` short-
  circuits composition and returns those values instead, over an explicit `now`
  so the month-to-date window is deterministic rather than clock-dependent.
*/
if (!empty($FIXTURE['probe'])) {
    $now = strtotime(((string) ($FIXTURE['now'] ?? '')) . ' 00:00:00 UTC');
    echo json_encode(array(
        'valid' => array(
            'daily'   => alt_digest_valid_freq('daily'),
            'weekly'  => alt_digest_valid_freq('weekly'),
            'monthly' => alt_digest_valid_freq('monthly'),
            'bogus'   => alt_digest_valid_freq('bogus'),
        ),
        'period' => array(
            'daily'   => alt_digest_period_seconds('daily'),
            'weekly'  => alt_digest_period_seconds('weekly'),
            'monthly' => alt_digest_period_seconds('monthly'),
        ),
        'column' => array(
            'daily'   => alt_digest_last_sent_column('daily'),
            'weekly'  => alt_digest_last_sent_column('weekly'),
            'monthly' => alt_digest_last_sent_column('monthly'),
        ),
        'window_monthly' => alt_digest_monthly_window($now),
        'window_dispatch' => alt_digest_window('monthly', $now),
    ));
    exit;
}

/*
  NOUN PROBE. alt_digest_talent_signal_noun decides what the talent figure may
  be CALLED, from the measured hiring share. Three of its four inputs are
  reachable through a composed edition and the fourth is not: today's
  /talent/v1/aggregate answers an unrecognised filter with the unfiltered
  total, so the composer is obliged to read "all of them are hiring" as
  UNKNOWN, and the all-hiring branch cannot be driven from a fixture.

  It is probed directly rather than left untested. A definition with an
  unreachable branch is exactly the thing that rots into being wrong by the
  time the transport can express it.
*/
if (!empty($FIXTURE['noun_probe'])) {
    $out = array();
    foreach ((array) $FIXTURE['noun_probe'] as $case) {
        $out[] = alt_digest_talent_signal_noun(
            $case['total'], array_key_exists('hiring', $case) ? $case['hiring'] : null);
    }
    echo json_encode($out);
    exit;
}

// A send id above zero reaches the click-tracking table check; an empty $wpdb
// answers "no such table", so links stay plain (the real fallback).
if (!empty($FIXTURE['send_id'])) {
    $wpdb = new class {
        public $prefix = 'wp_';
        function get_var(...$a) { return null; }
        function prepare($q, ...$a) { return $q; }
        function esc_like($s) { return $s; }
    };
}
$which = $FIXTURE['compose'] ?? 'layoff';
if ($which === 'talent') {
    // The fourth argument is the tier, exactly as it is for the layoff composer
    // below. It is empty for the daily/weekly cases (byte-identical to before,
    // and the case that carries the Indeed backdrop) and 'monthly' for the
    // month-to-date edition, where the talent section DEFERS the backdrop to the
    // layoff section so a combined monthly email never prints it twice.
    // A pinned clock (`compose_now`, ISO) lets the late-arrival window be
    // asserted: it is "captured in the 24 hours before composing".
    if (isset($FIXTURE['compose_now']) && function_exists('alt_talent_briefing_compose')) {
        $out = alt_talent_briefing_compose($FIXTURE['from'], $FIXTURE['to'], (int) ($FIXTURE['send_id'] ?? 0),
                   strtolower(trim((string) ($FIXTURE['freq'] ?? ''))), strtotime((string) $FIXTURE['compose_now']));
    } else {
        $out = alt_digest_compose_talent($FIXTURE['from'], $FIXTURE['to'], 0,
                                         (string) ($FIXTURE['freq'] ?? ''));
    }
} elseif ($which === 'articles') {
    $out = alt_digest_compose_articles($FIXTURE['from'], $FIXTURE['to'], 0,
                                       (string) ($FIXTURE['freq'] ?? ''));
} elseif (isset($FIXTURE['compose_now']) && function_exists('alt_briefing_enabled')
          && alt_briefing_enabled((string) ($FIXTURE['freq'] ?? ''))) {
    /*
      A PINNED COMPOSE CLOCK. The briefing decides which weeks are still being
      counted (settle < alt_briefing_settle_days()) from the compose time, and
      the production dispatcher passes none, so it reads time(). A fixture
      that left the clock free went red the day its week turned 14 days old
      (2026-11-15, issue #675) with no code change. `compose_now` is an ISO
      timestamp; the branch mirrors alt_digest_compose_layoff's own dispatch
      exactly (same enabled check, same lower-cased tier) and only adds the
      clock. A fixture without it still composes through the real door below.
    */
    $out = alt_briefing_compose($FIXTURE['from'], $FIXTURE['to'], 0,
                                strtolower(trim((string) ($FIXTURE['freq'] ?? ''))),
                                strtotime((string) $FIXTURE['compose_now']));
} else {
    // The fourth argument is the tier. It is empty for the daily/weekly cases
    // (byte-identical to before) and 'monthly' for the month-to-date edition,
    // which is what turns on the month masthead and the Indeed backdrop.
    $out = alt_digest_compose_layoff($FIXTURE['from'], $FIXTURE['to'], 0,
                                     (string) ($FIXTURE['freq'] ?? ''));
}

// `commit_send_id`: this edition went out, so its cutoff becomes the next one's
// start (what the senders do once a message is delivered).
if (!empty($FIXTURE['commit_send_id']) && function_exists('alt_talent_late_commit')) {
    alt_talent_late_commit((int) $FIXTURE['commit_send_id'], (string) ($FIXTURE['freq'] ?? ''));
}
if ($out === null) {
    echo json_encode(array('null' => true, 'requests' => $GLOBALS['__requests']));
} else {
    $out['requests'] = $GLOBALS['__requests'];
    $out['options_after'] = $FIXTURE['options'] ?? array();
    echo json_encode($out);
}
