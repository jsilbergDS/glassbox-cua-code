<?php
// Base seed: the owner account (same test login as the other apps), USD, and the
// preferences Firefly asks a first-time user for, so episodes don't start in onboarding.
// Adapted from SWEeper's firefly-bootstrap-user.php.
require '/tmp/firefly-app/vendor/autoload.php';
$app = require '/tmp/firefly-app/bootstrap/app.php';
$app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();

$email = 'tess.holm@test.com';
$user = FireflyIII\User::where('email', $email)->first();
if (! $user) {
    $user = app(FireflyIII\Repositories\User\UserRepositoryInterface::class)->store([
        'blocked' => false, 'blocked_code' => null, 'email' => $email, 'role' => 'owner',
    ]);
}
$user->password = Illuminate\Support\Facades\Hash::make('duneCrest4!');
$user->save();
auth()->login($user);

$currencyRepo = app(FireflyIII\Repositories\Currency\CurrencyRepositoryInterface::class);
$currency = $currencyRepo->findByCodeNull('USD');
$currencyRepo->enable($currency);
app('preferences')->set('currencyPreference', $currency->code);
app('preferences')->set('language', 'en_US');
app('preferences')->mark();
echo "owner ready: {$email}\n";
