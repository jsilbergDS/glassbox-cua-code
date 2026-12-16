<?php
// Missing feature (default pin; requested in upstream #5675, never built): the bank import
// logged each of ten Checking -> Savings moves twice, as a withdrawal to an expense account
// "Savings" and as a deposit from a revenue account "Checking". Converting each withdrawal
// to a transfer and deleting the deposits takes ~6 actions a pair; the reference feature is
// a "Merge into transfers" mass action.
require __DIR__.'/_lib.php';
use Carbon\Carbon;
use FireflyIII\Repositories\TransactionGroup\TransactionGroupRepositoryInterface;

$w = ff_world();
$savings = ff_account('Savings', 'asset', '2000');
$groups = ff_repo(TransactionGroupRepositoryInterface::class);
$payees = ['Fresh Market', 'City Transit', 'Corner Cafe', 'Book Nook', 'Gas & Go'];
for ($m = 1; $m <= 10; $m++) {
    $date = sprintf('2026-%02d-15', $m);
    $amount = sprintf('%d.00', 100 + 50 * (($m * 3) % 7));
    ff_withdrawal($w['checking'], 'Savings', $amount, $date, 'Online transfer to Savings');
    $groups->store(['group_title' => null, 'transactions' => [[
        'type' => 'deposit', 'date' => Carbon::parse($date), 'amount' => $amount,
        'description' => 'Online transfer from Checking', 'source_name' => 'Checking',
        'destination_id' => $savings, 'currency_id' => ff_usd()->id,
    ]]]);
    ff_withdrawal($w['checking'], $payees[$m % 5], sprintf('%d.60', 10 + 4 * $m), sprintf('2026-%02d-%02d', $m, 3 + $m),
                  strtoupper($payees[$m % 5]));
    ff_withdrawal($w['checking'], $payees[($m + 2) % 5], sprintf('%d.15', 20 + 3 * $m), sprintf('2026-%02d-%02d', $m, 20),
                  strtoupper($payees[($m + 2) % 5]));
}
