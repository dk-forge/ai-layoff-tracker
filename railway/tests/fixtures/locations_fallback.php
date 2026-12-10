<?php
define('ABSPATH', __DIR__);
require __DIR__ . '/../../../wordpress-plugin/ai-layoff-tracker/includes/locations.php';
// argv: place, then the IDs that have items.
$have = array_slice($argv, 2);
echo json_encode(alt_locations_fallback($argv[1], function ($id) use ($have) { return in_array($id, $have, true); }));
