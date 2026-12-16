<?php
// Shared by firefly-iii-p1-afford-02 and its variant: one trip's transactions, tagged, plus
// unrelated spending around them.
require __DIR__.'/_lib.php';

/** $rows: [description, payee, amount, date]. */
function p1_trip(int $from, string $tag, array $rows): void
{
    foreach ($rows as [$desc, $payee, $amount, $date]) {
        ff_withdrawal($from, $payee, $amount, $date, $desc, ['tags' => [$tag]]);
    }
}

function p1_everyday(int $from, int $n, string $month): void
{
    $payees = ['Fresh Market', 'City Transit', 'Corner Cafe', 'Book Nook', 'Gas & Go'];
    for ($i = 0; $i < $n; $i++) {
        ff_withdrawal($from, $payees[$i % 5], sprintf('%d.25', 7 + 2 * $i), sprintf('%s-%02d', $month, 1 + (3 * $i) % 28),
                      strtoupper($payees[$i % 5]));
    }
}
