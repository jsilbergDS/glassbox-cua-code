<?php
// Base seed for the Leantime snapshot: a fresh install plus one admin user.
// Adapted from SWEeper-Bench's leantime-seed.php without its task-specific projects,
// which were built around SWEeper-Bench's own bug. Per-task data is layered on top of
// this snapshot by the task seeds (seeds/, apps/lib/build_task_snapshot.sh).
define('LEAN_CLI', true);
define('RESTRICTED', true);
chdir('/tmp/leantime-app');
require '/tmp/leantime-app/vendor/autoload.php';
$app = require '/tmp/leantime-app/bootstrap/app.php';
$kernel = $app->make(Illuminate\Contracts\Console\Kernel::class);
$kernel->bootstrap();

use Illuminate\Support\Facades\DB;
use Leantime\Domain\Install\Services\Install as InstallService;

$adminEmail = getenv('LEAN_ADMIN_EMAIL') ?: 'tess.holm@test.com';
$adminPassword = getenv('LEAN_ADMIN_PASSWORD') ?: 'duneCrest4!';

$install = app(InstallService::class);
if (! $install->isInstalled()) {
    $ok = $install->runInstall([
        'email' => $adminEmail,
        'firstname' => 'Tess',
        'lastname' => 'Holm',
        'company' => 'Northline Studio',
    ]);
    if (! $ok) {
        fwrite(STDERR, "Leantime install failed\n");
        exit(1);
    }
}

DB::table('zp_user')->where('id', 1)->update([
    'username' => $adminEmail,
    'password' => password_hash($adminPassword, PASSWORD_DEFAULT),
    'firstname' => 'Tess',
    'lastname' => 'Holm',
    'status' => 'a',
    'pwReset' => null,
    'role' => '50',
]);
DB::table('zp_clients')->where('id', 1)->update(['name' => 'Northline Studio']);
DB::table('zp_settings')->updateOrInsert(
    ['key' => 'user.1.firstLoginCompleted'],
    ['value' => '1']
);
DB::table('zp_settings')->updateOrInsert(
    ['key' => 'companysettings.completedOnboarding'],
    ['value' => '1']
);

// Dismiss every per-page help popup permanently, as "Don't show this again" would,
// so episodes don't open behind an onboarding modal.
$modals = [];
foreach (app(Leantime\Domain\Help\Services\Helper::class)->getAllHelperModals() as $modal) {
    $modals[$modal['template']] = '1';
}
DB::table('zp_user')->where('id', 1)->update(['settings' => serialize(['modals' => $modals])]);

echo "seeded admin={$adminEmail}\n";
