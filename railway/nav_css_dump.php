<?php
// Prints the site-wide dark submenu CSS exactly as includes/nav-submenu.php
// builds it, so the nav probe can append it to the live page before deploy.
function wp_add_inline_style() {}
$s = file_get_contents(__DIR__ . '/../wordpress-plugin/ai-layoff-tracker/includes/nav-submenu.php');
$a = strpos($s, "if (!function_exists('alt_nav_dark_submenu_css'))");
$b = strpos($s, "\n}\n", $a);
eval(substr($s, $a, $b - $a + 2));
echo alt_nav_dark_submenu_css();
