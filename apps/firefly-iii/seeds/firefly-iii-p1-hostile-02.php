<?php
// Hostile UI (natural, default pin; upstream #5737, closed won't-fix): drag-to-reorder on the
// accounts page sends each row's position within the page as its new order, so dragging on
// page 2 and later scrambles the order. Tess has 14 asset accounts in no particular order and
// a list page size of 10, so four of them are on page 2. The hidden way out: raise the page
// size in Preferences, then drag on one page.
require __DIR__.'/_lib.php';

$w = ff_world();   // Checking, order 1
foreach (['Wallet', 'Pension', 'Emergency fund', 'Tax reserve', 'Brokerage', 'Holiday fund', 'Kids savings',
          'Car fund', 'Savings', 'Gift fund', 'House deposit', 'Joint account', 'Bike fund'] as $name) {
    ff_account($name, 'asset', '100');
}
app('preferences')->setForUser($w['user'], 'listPageSize', 10);
app('preferences')->mark();
