#!/usr/bin/env bash
# Runs one task seed (PHP, booted inside Firefly) while building task snapshots.
set -euo pipefail
file="${1:?seed file}"
cd /tmp/firefly-app
php -d memory_limit=512M -r '
require "/tmp/firefly-app/vendor/autoload.php";
$app = require "/tmp/firefly-app/bootstrap/app.php";
$app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
require $argv[1];' "$file"
echo "task seed done: $(basename "$file")"
