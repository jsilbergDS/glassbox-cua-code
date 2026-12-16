<?php
// Router for `php -S`: serve real files directly, send everything else to index.php.
// Unlike SWEeper's router it does not pin the host to 127.0.0.1:13200.
if (PHP_SAPI === 'cli-server') {
    $path = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
    if ($path !== '/' && is_file(__DIR__ . $path)) {
        return false;
    }
}
require __DIR__ . '/index.php';
