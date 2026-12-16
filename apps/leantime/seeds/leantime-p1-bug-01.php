<?php
// Bug (natural, upstream #3685): an Ideas board in Harbor Launch with project-specific
// column labels. Renaming an Ideas Kanban column at the pin stores the label under key 0,
// and from then on the Ideas board errors on every load.
require __DIR__.'/_lib.php';

use Illuminate\Support\Facades\DB;

$w = gb_world();
$p = $w['harbor'];

// Column labels the team already customized (keys are Leantime's idea status keys).
DB::table('zp_settings')->updateOrInsert(
    ['key' => "projectsettings.{$p}.idealabels"],
    ['value' => serialize([
        'idea' => 'New Idea',
        'research' => 'Customer Discovery',
        'prototype' => 'Delivering',
        'validation' => 'In Review',
        'implemented' => 'Accepted',
        'deferred' => 'Parked',
    ])]);

$board = (int) DB::table('zp_canvas')->insertGetId([
    'title' => 'Harbor product ideas', 'author' => $w['tess'], 'created' => GB_SEEDED_AT,
    'projectId' => $p, 'type' => 'idea', 'description' => '', 'modified' => GB_SEEDED_AT,
]);
$ideas = [
    ['Loyalty points for repeat buyers', 'idea', $w['priya']],
    ['Gift wrapping at checkout', 'idea', $w['marcus']],
    ['Interview ten harbor shop owners', 'research', $w['dana']],
    ['Live chat on the pricing page', 'prototype', $w['marcus']],
    ['Bundle discount for the starter kit', 'validation', $w['priya']],
    ['Referral codes for partners', 'validation', $w['dana']],
    ['Annual billing option', 'implemented', $w['tess']],
    ['Printed catalog for trade fairs', 'deferred', $w['dana']],
];
foreach ($ideas as $i => [$title, $box, $author]) {
    DB::table('zp_canvas_items')->insert([
        'description' => $title, 'assumptions' => '', 'data' => '', 'conclusion' => '',
        'box' => $box, 'author' => $author, 'created' => GB_SEEDED_AT, 'modified' => GB_SEEDED_AT,
        'canvasId' => $board, 'sortindex' => $i + 1, 'status' => '', 'milestoneId' => '',
        'tags' => '',
    ]);
}
