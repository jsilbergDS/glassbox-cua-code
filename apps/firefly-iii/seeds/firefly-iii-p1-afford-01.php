<?php
// Missing feature (natural, at the default pin; upstream #4198): "available to budget" can
// only be set one period at a time. Twelve months of 2025 budgets; Tess wants each month's
// available amount to equal what she budgeted that month.
require __DIR__.'/_p1_available.php';

$w = ff_world();
p1_budget_year(2025, [
    'Groceries' => fn($m) => 400 + 10 * ($m % 4),
    'Rent' => fn($m) => 1200,
    'Transport' => fn($m) => 100 + 15 * ($m % 3),
    'Fun' => fn($m) => 50 + 25 * ($m % 5),
    'Utilities' => fn($m) => 140 + (7 * $m) % 30,
], ['2025-01' => '2500', '2025-06' => '1800', '2026-01' => '2600', '2026-02' => '2600']);
