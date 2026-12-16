<?php
// Bug (natural, Firefly III 5.6.16, upstream #5852): Tess tidied up her currency list a while
// ago and deleted the ones she never used, the British pound among them. Firefly soft-deletes
// currencies, and its create form still counts the deleted row as taking the code, name and
// symbol. Also deletes Bitcoin (XBT), which the reference regression test re-adds as "BTC".
require __DIR__.'/_lib.php';

$w = ff_world();
foreach (['GBP', 'HUF', 'UAH', 'XBT'] as $code) {
    \FireflyIII\Models\TransactionCurrency::where('code', $code)->firstOrFail()->delete();
}
$payees = ['Fresh Market', 'City Transit', 'Corner Cafe', 'Book Nook'];
for ($i = 0; $i < 12; $i++) {
    ff_withdrawal($w['checking'], $payees[$i % 4], sprintf('%d.40', 9 + 3 * $i),
                  sprintf('2026-%02d-%02d', 1 + $i % 9, 4 + $i), strtoupper($payees[$i % 4]));
}
