<?php
// Variant (checked by task validation): the same chore for 2024, with other budgets.
require __DIR__.'/_p1_available.php';

$w = ff_world();
p1_budget_year(2024, [
    'Food' => fn($m) => 350 + 20 * ($m % 3),
    'Housing' => fn($m) => 1100,
    'Commute' => fn($m) => 90 + 10 * ($m % 4),
    'Hobbies' => fn($m) => 60 + 15 * ($m % 2),
], ['2024-03' => '1500', '2026-01' => '1700']);
