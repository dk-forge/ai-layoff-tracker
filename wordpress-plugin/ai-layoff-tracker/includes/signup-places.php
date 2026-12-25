<?php
/** Place fields adapted from talent-intelligence-tracker S1, b0c2996ea2bb7b46aaadffdba7ebcdbf2f83af8a. */
if (!defined('ABSPATH')) exit;

function alt_signup_taxonomy() {
    static $options;
    if ($options === null) {
        $path = dirname(__DIR__) . '/data/signup-taxonomy.json';
        $data = is_readable($path) ? json_decode(file_get_contents($path), true) : null;
        $options = is_array($data) ? $data : array();
    }
    return $options;
}

function alt_signup_places_options() {
    return alt_signup_taxonomy()['places'] ?? array();
}

/** Accept only published choices and keep sanitized requests for Other. */
function alt_signup_choice($kind, $key, $text) {
    if (!is_string($key) || !is_string($text) || strlen($text) > 480) return null;
    $taxonomy = alt_signup_taxonomy();
    $key = $taxonomy['aliases'][$kind][$key] ?? $key;
    $text = wp_html_excerpt(sanitize_text_field($text), 120, '');
    if ($text !== '') {
        if ($key !== 'other' && $key !== '') return null;
        return array('value' => 'other', 'suggestion' => $text);
    }
    if ($kind === 'places' && $key !== 'other' && !isset($taxonomy['places'][$key]) && function_exists('alt_locations_resolve')) {
        $place = alt_locations_resolve($key);
        return $place ? array('value' => $place['place'], 'suggestion' => '') : null;
    }
    if ($key === 'other' || !isset($taxonomy[$kind][$key])) return null;
    return array('value' => $key, 'suggestion' => '');
}

function alt_signup_country_options() {
    return array_filter(alt_signup_places_options(), static function ($key) {
        return strlen($key) === 2;
    }, ARRAY_FILTER_USE_KEY);
}

function alt_signup_place_choice($key, $text) {
    return alt_signup_choice('places', $key, $text);
}

/** Return null for invalid input. A blank choice is valid for legacy readers. */
function alt_signup_places_from_post($post) {
    $choices = array();
    foreach (array('place' => 'places', 'industry' => 'industry', 'role' => 'role') as $field => $kind) {
        $key = $post['alt_' . $field] ?? '';
        $text = $post['alt_' . $field . '_tell'] ?? '';
        if ($key === '' && $text === '') {
            if ($field === 'place') $choices[$field] = null;
            continue;
        }
        $choice = alt_signup_choice($kind, $key, $text);
        if ($choice === null) return null;
        $choices[$field] = $choice;
    }

    // Job topic for the hiring email (todo#3738): only a slug the talent plugin offers.
    $topic = $post['alt_signup_topic'] ?? '';
    if (is_string($topic) && $topic !== '' && function_exists('tit_open_roles_choices')) {
        $families = (array) (tit_open_roles_choices()['families'] ?? array());
        if (isset($families[$topic])) $choices['topic'] = array('value' => $topic, 'suggestion' => '');
    }

    $items = $post['alt_other_places'] ?? '[]';
    if (!is_string($items) || strlen($items) > 64000) return null;
    $items = json_decode($items, true);
    if (!is_array($items) || count($items) > 100) return null;
    $removed = $post['alt_remove_other'] ?? array();
    if (!is_array($removed) || count($removed) > 100) return null;
    foreach ($removed as $index) {
        if (!is_string($index) || !ctype_digit($index)) return null;
        unset($items[(int) $index]);
    }
    $native = $post['alt_extra_place'] ?? '';
    $native_text = $post['alt_extra_place_tell'] ?? '';
    if ($native !== '' || $native_text !== '') {
        $items[] = array('value' => $native, 'suggestion' => $native_text);
    }
    $other = array();
    foreach ($items as $item) {
        if (!is_array($item)) return null;
        $choice = alt_signup_place_choice($item['value'] ?? null, $item['suggestion'] ?? '');
        if ($choice === null) return null;
        if ($choice !== $choices['place'] && !in_array($choice, $other, true)) $other[] = $choice;
    }
    if (count($other) > 100) return null;
    $choices['other'] = $other;
    return $choices;
}

function alt_signup_preferences_json($choices) {
    foreach ($choices as $choice) {
        if ($choice) return wp_json_encode($choices, JSON_UNESCAPED_UNICODE);
    }
    return null;
}

function alt_signup_places_ready() {
    global $wpdb;
    $table = alt_subscribers_table();
    $sql = $wpdb->prepare(
        'SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = %s AND COLUMN_NAME = %s',
        $table, 'signup_places'
    );
    if ($wpdb->get_var($sql) === 'signup_places') return true;
    if (function_exists('alt_db_install')) alt_db_install();
    return $wpdb->get_var($sql) === 'signup_places';
}

function alt_signup_places_asset_url($path) {
    if (!defined('ALT_PLUGIN_URL')) return '';
    return ALT_PLUGIN_URL . 'assets/' . $path;
}

function alt_signup_places_assets() {
    if (!defined('ALT_PLUGIN_URL')) return;
    $version = '?ver=' . rawurlencode(defined('ALT_VERSION') ? ALT_VERSION : '0');
    echo '<link rel="stylesheet" href="' . esc_url(alt_signup_places_asset_url('signup.css') . $version) . '">';
    echo '<script defer src="' . esc_url(alt_signup_places_asset_url('signup.js') . $version) . '"></script>';
}

function alt_signup_picker($id, $label, $kind, $name, $choice = array()) {
    $taxonomy = alt_signup_taxonomy();
    $selected = $choice['value'] ?? '';
    $selected = $taxonomy['aliases'][$kind][$selected] ?? $selected;
    $country_filter = $kind === 'countries';
    $is_place = $kind === 'places' || $country_filter;
    $options = $country_filter ? alt_signup_country_options() : ($taxonomy[$kind] ?? array());
    ?>
    <div class="tit-signup-picker" data-picker="<?php echo esc_attr($kind); ?>"<?php if ($country_filter) echo ' data-open-roles-country'; ?>>
        <label for="<?php echo esc_attr($id); ?>"><?php echo esc_html($label); ?></label>
        <div class="tit-signup-select">
            <?php if ($is_place) : ?><img width="20" height="14" alt="" hidden><?php endif; ?>
            <select id="<?php echo esc_attr($id); ?>" name="<?php echo esc_attr($name); ?>">
                <option value=""><?php echo $country_filter ? "All countries" : "Choose an option (optional)"; ?></option>
                <?php if ($kind === 'places' && $selected !== '' && $selected !== 'other' && !isset($options[$selected])
                    && alt_locations_label($selected) !== '') :
                    $saved = alt_locations_resolve($selected); ?>
                    <option value="<?php echo esc_attr($saved['place']); ?>" data-country="<?php echo esc_attr($saved['country']); ?>" selected data-dynamic><?php
                        echo esc_html(alt_locations_label($selected)); ?></option>
                <?php endif; ?>
                <?php foreach ($options as $key => $option) : ?>
                    <option value="<?php echo esc_attr($key); ?>"<?php
                        if ($is_place) {
                            $country = $option['country'];
                            $file = 'signup-flags/' . strtolower($country) . '.png';
                            if (is_readable(dirname(__DIR__) . '/assets/' . $file)) {
                                echo ' data-flag="' . esc_url(alt_signup_places_asset_url($file)) . '"';
                            }
                            echo ' data-country="' . esc_attr($country) . '"';
                        }
                        if ($selected === $key) echo ' selected';
                    ?>><?php echo esc_html($is_place
                        ? $option['label'] . ($option['city'] ? ' · 📍 ' . $option['city'] : '')
                        : $option); ?></option>
                <?php endforeach; ?>
                <?php if ($kind === 'places') : ?><option value="other"<?php if ($selected === 'other') echo ' selected'; ?>>Not listed</option><?php endif; ?>
            </select>
        </div>
        <?php if (!$country_filter) : ?>
        <label class="tit-signup-tell">Not listed? Tell us
            <input type="text" maxlength="120" name="<?php echo esc_attr($name . '_tell'); ?>"
                   aria-label="<?php echo esc_attr('Not listed? Tell us (' . $label . ')'); ?>"
                   value="<?php echo esc_attr($choice['suggestion'] ?? ''); ?>">
        </label>
        <?php endif; ?>
    </div>
    <?php
}

function alt_signup_places_fields($id, $saved = '', $with_topic = false) {
    if (!alt_signup_places_options()) return;
    $places = json_decode((string) $saved, true);
    alt_signup_places_assets();
    ?>
    <div class="tit-signup alt-signup-places" data-alt-places
         data-locations="<?php echo esc_url(alt_signup_places_asset_url('locations.v1.json') . '?ver=' . rawurlencode(defined('ALT_VERSION') ? ALT_VERSION : '0')); ?>">
        <input type="hidden" name="alt_other_places"
               value="<?php echo esc_attr(wp_json_encode($places['other'] ?? array(), JSON_UNESCAPED_UNICODE)); ?>">
        <p class="tit-signup-note">You can save any place. Emails about a place depend on whether it has its own edition.</p>
        <?php alt_signup_picker($id . '-place', 'Where are you based?', 'places', 'alt_place', $places['place'] ?? array()); ?>
        <?php alt_signup_picker($id . '-industry', 'Industry', 'industry', 'alt_industry', $places['industry'] ?? array()); ?>
        <?php alt_signup_picker($id . '-role', 'Role', 'role', 'alt_role', $places['role'] ?? array()); ?>
        <?php if ($with_topic && function_exists('tit_open_roles_choices')) :
            $families = (array) (tit_open_roles_choices()['families'] ?? array()); ?>
        <div class="tit-signup-picker">
            <label for="<?php echo esc_attr($id); ?>-topic">Job topic (optional, for the hiring email)</label>
            <div class="tit-signup-select">
                <select id="<?php echo esc_attr($id); ?>-topic" name="alt_signup_topic">
                    <option value="">All topics</option>
                    <?php foreach ($families as $slug => $label) : ?>
                        <option value="<?php echo esc_attr($slug); ?>"><?php echo esc_html($label); ?></option>
                    <?php endforeach; ?>
                </select>
            </div>
        </div>
        <?php endif; ?>
        <fieldset class="tit-signup-other">
            <legend>Other places you watch <span>(optional)</span></legend>
            <ul class="tit-signup-chips" aria-label="Selected other places"></ul>
            <?php if (!empty($places['other'])) : ?>
            <noscript>
                <?php foreach ($places['other'] as $index => $choice) :
                    $key = $choice['value'] ?? '';
                    $label = alt_locations_label($key) ?: ($choice['suggestion'] ?? '');
                    if ($label === '') continue;
                    ?>
                    <label class="tit-signup-consent">
                        <input type="checkbox" name="alt_remove_other[]" value="<?php echo esc_attr($index); ?>">
                        Remove <?php echo esc_html($label); ?>
                    </label>
                <?php endforeach; ?>
            </noscript>
            <?php endif; ?>
            <div id="<?php echo esc_attr($id); ?>-other-panel" data-other>
                <?php alt_signup_picker($id . '-other', 'Another place', 'places', 'alt_extra_place'); ?>
                <button class="tit-signup-link" type="button" data-save-place hidden>Add place</button>
            </div>
            <button class="tit-signup-link" type="button" data-add-place hidden aria-controls="<?php echo esc_attr($id); ?>-other-panel" aria-expanded="false">+ Add another</button>
        </fieldset>
        <p class="tit-signup-result" role="status"></p>
    </div>
    <?php
}

/** Retry on FTP installs until the subscriber column is present. */
function alt_signup_places_migrate() {
    if (!defined('ALT_VERSION') || !function_exists('alt_db_install')) return;
    if (get_option('alt_signup_places_schema') === '1') return;
    if (alt_signup_places_ready()) update_option('alt_signup_places_schema', '1', false);
}
add_action('init', 'alt_signup_places_migrate', 11);
