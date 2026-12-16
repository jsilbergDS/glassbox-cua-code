<?php
// Hostile UI (natural, Firefly III 5.6.9; removed upstream in 235639b72, "Remove popup",
// 5.6.10): applying a rule to existing transactions asks for confirmation in a native
// browser confirm() dialog. Six months of supermarket runs, uncategorized; the rule
// 'Supermarkets -> Groceries' exists but was created after them.
require __DIR__.'/_lib.php';
use FireflyIII\Repositories\Rule\RuleRepositoryInterface;
use FireflyIII\Repositories\RuleGroup\RuleGroupRepositoryInterface;

$w = ff_world();
$stores = ['Kroger', 'Safeway', "Trader Joe's"];
$others = ['City Transit', 'Corner Cafe', 'Book Nook', 'Gas & Go'];
for ($m = 1; $m <= 6; $m++) {
    foreach ([3, 11, 19, 26] as $k => $day) {
        $store = $stores[($m + $k) % 3];
        ff_withdrawal($w['checking'], $store, sprintf('%d.%02d', 40 + 9 * $k + $m, (13 * $m + 7 * $k) % 100),
                      sprintf('2026-%02d-%02d', $m, $day), strtoupper($store) . ' #' . (100 + 7 * $m + $k));
    }
    foreach ([6, 22] as $k => $day) {
        $p = $others[($m + $k) % 4];
        ff_withdrawal($w['checking'], $p, sprintf('%d.50', 6 + 3 * $m + $k), sprintf('2026-%02d-%02d', $m, $day), strtoupper($p));
    }
}
$group = ff_repo(RuleGroupRepositoryInterface::class)->store(['title' => 'Default rules', 'description' => '', 'active' => true]);
ff_repo(RuleRepositoryInterface::class)->store([
    'rule_group_id' => $group->id, 'title' => 'Supermarkets → Groceries', 'trigger' => 'store-journal',
    'strict' => false, 'active' => true, 'stop_processing' => false,
    'triggers' => array_map(fn($s) => ['type' => 'destination_account_is', 'value' => $s], $stores),
    'actions' => [['type' => 'set_category', 'value' => 'Groceries']],
]);
