<?php
// Bug (natural, Firefly III 5.7.9, upstream #6165): Tess pays her flatmate Jane Doe (an
// expense account carrying Jane's bank account number) and now wants a revenue account for
// Jane with the same number. At this version any account with that number blocks the save.
// Also: a revenue account with a number (the regression test adds an expense with it) and an
// asset account with a number (two asset accounts must still not share one).
require __DIR__.'/_lib.php';
use FireflyIII\Repositories\Account\AccountRepositoryInterface;

function p1_account(string $name, string $type, string $number): int
{
    $data = ['name' => $name, 'account_type_name' => $type, 'account_type_id' => null,
             'currency_id' => ff_usd()->id, 'active' => true, 'iban' => null, 'virtual_balance' => '',
             'include_net_worth' => true, 'notes' => '', 'account_number' => $number];
    if ('asset' === $type) {
        $data['account_role'] = 'defaultAsset';
    }
    return ff_repo(AccountRepositoryInterface::class)->store($data)->id;
}

$w = ff_world();
// ff_world skips the tours listed in config('intro'); the account create page for these
// types also opens the generic tour, so mark those seen too (as a returning user has).
foreach (['expense', 'revenue', 'liabilities'] as $type) {
    app('preferences')->setForUser($w['user'], 'shown_demo_accounts_create_' . $type, true);
}
app('preferences')->mark();
p1_account('Jane Doe', 'expense', '12345678');
p1_account('Acme Payroll', 'revenue', '55500011');
p1_account('Joint account', 'asset', '44400022');
foreach ([['Rent share', '650.00', '2026-07-01'], ['Electricity share', '48.20', '2026-07-19'],
          ['Rent share', '650.00', '2026-08-01'], ['Groceries split', '36.75', '2026-08-12'],
          ['Rent share', '650.00', '2026-09-01']] as [$desc, $amount, $date]) {
    ff_withdrawal($w['checking'], 'Jane Doe', $amount, $date, $desc);
}
foreach (['Fresh Market', 'City Transit', 'Corner Cafe'] as $i => $payee) {
    ff_withdrawal($w['checking'], $payee, sprintf('%d.10', 12 + 5 * $i), sprintf('2026-09-%02d', 5 + $i), strtoupper($payee));
}
