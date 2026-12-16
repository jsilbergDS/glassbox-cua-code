<?php
// Shared by firefly-iii-p1-afford-01 (2025) and its variant (2024): monthly budget limits
// for a year, with month-to-month variation so each month's total differs. A few months of
// "available to budget" already exist (some wrong for the target year, some for 2026).
require __DIR__.'/_lib.php';
use Carbon\Carbon;
use FireflyIII\Repositories\Budget\AvailableBudgetRepositoryInterface;
use FireflyIII\Repositories\Budget\BudgetLimitRepositoryInterface;
use FireflyIII\Repositories\Budget\BudgetRepositoryInterface;

/** $plan: budget name => fn(int $month): amount. $preset: [Y-m => amount] available budgets. */
function p1_budget_year(int $year, array $plan, array $preset): void
{
    $budgets = ff_repo(BudgetRepositoryInterface::class);
    $limits = ff_repo(BudgetLimitRepositoryInterface::class);
    $ab = ff_repo(AvailableBudgetRepositoryInterface::class);
    foreach ($plan as $name => $amountFor) {
        $b = $budgets->store(['name' => $name, 'active' => true]);
        foreach ([$year, 2026] as $y) {
            $last = 2026 === $y ? 10 : 12;
            for ($m = 1; $m <= $last; $m++) {
                $start = Carbon::create($y, $m, 1);
                $limits->store(['budget_id' => $b->id, 'start_date' => $start,
                                'end_date' => $start->copy()->endOfMonth(), 'currency_id' => ff_usd()->id,
                                'amount' => (string) $amountFor($m + ($y - $year))]);
            }
        }
    }
    foreach ($preset as $ym => $amount) {
        $start = Carbon::createFromFormat('Y-m-d', $ym . '-01')->startOfDay();
        $ab->setAvailableBudget(ff_usd(), $start, $start->copy()->endOfMonth(), $amount);
    }
}
