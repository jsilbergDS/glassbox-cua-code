<?php
// Boots Leantime like seed.php, then runs one task seed file (apps/leantime/seeds/<task>.php).
// Task seeds run only while building per-task snapshots (apps/lib/build_task_snapshot.sh),
// never during an episode.
define('LEAN_CLI', true);
define('RESTRICTED', true);
chdir('/tmp/leantime-app');
require '/tmp/leantime-app/vendor/autoload.php';
$app = require '/tmp/leantime-app/bootstrap/app.php';
$kernel = $app->make(Illuminate\Contracts\Console\Kernel::class);
$kernel->bootstrap();

$file = $argv[1] ?? '';
if (! is_file($file)) {
    fwrite(STDERR, "seed file not found: {$file}\n");
    exit(2);
}
require $file;
echo "task seed done: ".basename($file)."\n";
