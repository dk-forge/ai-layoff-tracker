<?php
/** Place fields adapted from talent-intelligence-tracker S1, b0c2996ea2bb7b46aaadffdba7ebcdbf2f83af8a. */
if (!defined('ABSPATH')) exit;

function alt_signup_places_options() {
    static $options;
    if ($options === null) {
        $path = dirname(__DIR__) . '/data/signup-options.json';
        $data = is_readable($path) ? json_decode(file_get_contents($path), true) : null;
        $options = $data['places'] ?? array();
    }
    return $options;
}

function alt_signup_place_choice($key, $text) {
    if (!is_string($key)) return null;
    if (isset(alt_signup_places_options()[$key])) return array('value' => $key, 'suggestion' => '');
    if ($key !== 'other' || !is_string($text) || strlen($text) > 480) return null;
    $text = wp_html_excerpt(sanitize_text_field($text), 120, '');
    return $text === '' ? null : array('value' => 'other', 'suggestion' => $text);
}

/** Return null for invalid input. A blank choice is valid for legacy readers. */
function alt_signup_places_from_post($post) {
    $value = $post['alt_place'] ?? '';
    $place = $value === '' ? null : alt_signup_place_choice($value, $post['alt_place_tell'] ?? '');
    if ($value !== '' && $place === null) return null;

    $items = $post['alt_other_places'] ?? '[]';
    if (!is_string($items) || strlen($items) > 64000) return null;
    $items = json_decode($items, true);
    if (!is_array($items) || count($items) > 100) return null;
    $other = array();
    foreach ($items as $item) {
        if (!is_array($item)) return null;
        $choice = alt_signup_place_choice($item['value'] ?? null, $item['suggestion'] ?? '');
        if ($choice === null) return null;
        if ($choice !== $place && !in_array($choice, $other, true)) $other[] = $choice;
    }
    return array('place' => $place, 'other' => $other);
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
    $version = '?ver=' . rawurlencode(ALT_VERSION);
    echo '<link rel="stylesheet" href="' . esc_url(alt_signup_places_asset_url('signup.css') . $version) . '">';
    echo '<script defer src="' . esc_url(alt_signup_places_asset_url('signup.js') . $version) . '"></script>';
}

function alt_signup_place_picker($id, $label, $choice = array(), $main = false) {
    ?>
    <div class="tit-signup-picker" data-picker="places">
        <label for="<?php echo esc_attr($id); ?>"><?php echo esc_html($label); ?></label>
        <div class="tit-signup-select">
            <img width="20" height="14" alt="" hidden>
            <select id="<?php echo esc_attr($id); ?>"<?php if ($main) echo ' name="alt_place"'; ?>>
                <option value=""><?php echo $main ? 'Choose a place (optional)' : 'Choose a place'; ?></option>
                <?php foreach (alt_signup_places_options() as $key => $option) : ?>
                    <option value="<?php echo esc_attr($key); ?>" data-flag="<?php
                        echo esc_url(alt_signup_places_asset_url('signup-flags/' . strtolower($option['country']) . '.png'));
                    ?>"<?php if (($choice['value'] ?? '') === $key) echo ' selected'; ?>><?php
                        echo esc_html($option['label'] . ($option['city'] ? ' · 📍 ' . $option['city'] : ''));
                    ?></option>
                <?php endforeach; ?>
                <option value="other"<?php if (($choice['value'] ?? '') === 'other') echo ' selected'; ?>>Not listed</option>
            </select>
        </div>
        <label class="tit-signup-tell" hidden>Tell us
            <input type="text" maxlength="120" disabled<?php if ($main) echo ' name="alt_place_tell"'; ?>
                   value="<?php echo esc_attr($choice['suggestion'] ?? ''); ?>">
        </label>
    </div>
    <?php
}

function alt_signup_places_fields($id, $saved = '') {
    if (!alt_signup_places_options()) return;
    $places = json_decode((string) $saved, true);
    alt_signup_places_assets();
    ?>
    <div class="tit-signup alt-signup-places" data-alt-places hidden>
        <input type="hidden" name="alt_other_places" disabled
               value="<?php echo esc_attr(wp_json_encode($places['other'] ?? array())); ?>">
        <?php alt_signup_place_picker($id . '-place', 'Where are you based?', $places['place'] ?? array(), true); ?>
        <fieldset class="tit-signup-other">
            <legend>Other places you watch <span>(optional)</span></legend>
            <ul class="tit-signup-chips" aria-label="Selected other places"></ul>
            <div id="<?php echo esc_attr($id); ?>-other-panel" data-other hidden>
                <?php alt_signup_place_picker($id . '-other', 'Another place'); ?>
                <button class="tit-signup-link" type="button" data-save-place>Add place</button>
            </div>
            <button class="tit-signup-link" type="button" data-add-place aria-controls="<?php echo esc_attr($id); ?>-other-panel" aria-expanded="false">+ Add another</button>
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
