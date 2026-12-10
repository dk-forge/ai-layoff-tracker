<?php
define('ABSPATH', __DIR__);
require __DIR__ . '/../../../wordpress-plugin/ai-layoff-tracker/includes/locations.php';
$out = array();
foreach (array_slice($argv, 1) as $id) $out[$id] = array('r' => alt_locations_resolve($id), 'label' => alt_locations_label($id));
$out['chain'] = alt_locations_chain($argv[1]);
echo json_encode($out);
