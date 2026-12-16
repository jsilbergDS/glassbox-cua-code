<?php
// Bug (natural, upstream #3633/#3751): the goal dialog's "Current Value" input. At the pin
// the field's tag carries an @if inside a Blade component tag, so the input never renders
// and the current value of a goal can't be entered (saving the dialog also blanks it).
require __DIR__.'/_lib.php';

use Illuminate\Support\Facades\DB;

$w = gb_world();
$p = $w['harbor'];
$board = (int) DB::table('zp_canvas')->insertGetId([
    'title' => 'Harbor 2026 goals', 'author' => $w['tess'], 'created' => GB_SEEDED_AT,
    'projectId' => $p, 'type' => 'goalcanvas', 'description' => '', 'modified' => GB_SEEDED_AT,
]);
$goals = [
    // [title, metric (description), start, current, end, metricType, status]
    ['Monthly active users', 'Users active in the last 30 days', 200, 980, 2000, 'number', 'status_ontrack'],
    ['Trial-to-paid conversion', 'Share of trials that convert', 5, 9, 15, 'percent', 'status_atrisk'],
    ['Newsletter subscribers', 'Confirmed subscribers', 1000, 1640, 3000, 'number', 'status_ontrack'],
];
foreach ($goals as $i => [$title, $metric, $start, $current, $end, $type, $status]) {
    DB::table('zp_canvas_items')->insert([
        'title' => $title, 'description' => $metric, 'assumptions' => '', 'data' => '', 'conclusion' => '',
        'box' => 'goal', 'author' => $w['tess'], 'created' => GB_SEEDED_AT, 'modified' => GB_SEEDED_AT,
        'canvasId' => $board, 'sortindex' => $i + 1, 'status' => $status, 'relates' => '',
        'milestoneId' => '', 'tags' => '', 'setting' => '', 'metricType' => $type,
        'startValue' => $start, 'currentValue' => $current, 'endValue' => $end,
        'startDate' => '2026-07-01 00:00:00', 'endDate' => '2026-12-31 00:00:00',
    ]);
}
