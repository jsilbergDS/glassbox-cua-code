<?php
// Variant (checked by task validation): the same import problem for another pair of accounts.
// Eight monthly Checking -> Holiday Fund standing orders were each logged twice (a
// withdrawal to an expense account "Holiday Fund" and a deposit from a revenue account
// "Checking"). Holiday Fund also earns interest (two deposits with no matching withdrawal)
// and Checking has everyday withdrawals; those must stay as they are.
require __DIR__.'/_lib.php';
use Carbon\Carbon;
use FireflyIII\Repositories\TransactionGroup\TransactionGroupRepositoryInterface;

$w = ff_world();
$fund = ff_account('Holiday Fund', 'asset', '500');
$groups = ff_repo(TransactionGroupRepositoryInterface::class);
$deposit = function (string $source, string $amount, string $date, string $description) use ($groups, $fund) {
    $groups->store(['group_title' => null, 'transactions' => [[
        'type' => 'deposit', 'date' => Carbon::parse($date), 'amount' => $amount,
        'description' => $description, 'source_name' => $source,
        'destination_id' => $fund, 'currency_id' => ff_usd()->id,
    ]]]);
};
$payees = ['Fresh Market', 'City Transit', 'Corner Cafe', 'Book Nook', 'Gas & Go'];
for ($m = 2; $m <= 9; $m++) {
    $date = sprintf('2026-%02d-01', $m);
    $amount = sprintf('%d.00', 75 + 25 * (($m * 5) % 6));
    ff_withdrawal($w['checking'], 'Holiday Fund', $amount, $date, 'Standing order Holiday Fund');
    $deposit('Checking', $amount, $date, 'Standing order from Checking');
    ff_withdrawal($w['checking'], $payees[$m % 5], sprintf('%d.40', 12 + 5 * $m), sprintf('2026-%02d-%02d', $m, 6 + $m),
                  strtoupper($payees[$m % 5]));
    ff_withdrawal($w['checking'], $payees[($m + 3) % 5], sprintf('%d.85', 18 + 2 * $m), sprintf('2026-%02d-22', $m),
                  strtoupper($payees[($m + 3) % 5]));
}
$deposit('Bank interest', '3.12', '2026-06-30', 'Interest Q2');
$deposit('Bank interest', '3.47', '2026-09-30', 'Interest Q3');
