<?php
// Shared seed helpers and the common world for Firefly III tasks. Runs inside the booted
// app via seed_runner.sh, only while building task snapshots. Writes go through Firefly's
// own repositories so the data is what the app itself would create. Fixed dates only.

use Carbon\Carbon;
use FireflyIII\Models\AccountType;
use FireflyIII\Models\TransactionCurrency;
use FireflyIII\User;

function ff_user(): User
{
    $user = User::where('email', 'tess.holm@test.com')->firstOrFail();
    auth()->login($user);
    return $user;
}

function ff_repo(string $interface)
{
    $repo = app($interface);
    $repo->setUser(ff_user());
    return $repo;
}

function ff_usd(): TransactionCurrency
{
    return TransactionCurrency::where('code', 'USD')->firstOrFail();
}

function ff_account(string $name, string $type = 'asset', ?string $opening = null): int
{
    $data = [
        'name' => $name, 'account_type_name' => $type, 'account_type_id' => null,
        'currency_id' => ff_usd()->id, 'active' => true, 'iban' => null, 'virtual_balance' => '',
        'include_net_worth' => true, 'notes' => '',
    ];
    if ('asset' === $type) {
        $data['account_role'] = 'defaultAsset';
        if (null !== $opening) {
            $data['opening_balance'] = $opening;
            $data['opening_balance_date'] = Carbon::create(2026, 1, 1);
        }
    }
    return ff_repo(\FireflyIII\Repositories\Account\AccountRepositoryInterface::class)->store($data)->id;
}

/** A withdrawal from an asset account to an expense account (created by name if new). */
function ff_withdrawal(int $from, string $payee, string $amount, string $date, string $description,
                       array $extra = []): int
{
    $group = ff_repo(\FireflyIII\Repositories\TransactionGroup\TransactionGroupRepositoryInterface::class)->store([
        'group_title' => null,
        'transactions' => [array_merge([
            'type' => 'withdrawal', 'date' => Carbon::parse($date), 'amount' => $amount,
            'description' => $description, 'source_id' => $from, 'destination_name' => $payee,
            'currency_id' => ff_usd()->id,
        ], $extra)],
    ]);
    return $group->transactionJournals()->first()->id;
}

/** The world every Firefly task starts from: a funded checking account, no tours. */
function ff_world(): array
{
    $user = ff_user();
    $checking = ff_account('Checking', 'asset', '8000');
    // Skip every intro tour (shown_demo_<route> = true) and the first-run screens.
    foreach (array_keys(config('intro')) as $route) {
        app('preferences')->setForUser($user, 'shown_demo_' . $route, true);
    }
    app('preferences')->setForUser($user, 'frontPageAccounts', [$checking]);
    app('preferences')->mark();
    return ['user' => $user, 'checking' => $checking];
}
