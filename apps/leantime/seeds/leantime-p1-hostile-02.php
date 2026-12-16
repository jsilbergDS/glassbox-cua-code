<?php
// Hostile UI (natural, upstream #3798): on a Kanban board wider than the screen, the
// column headers don't scroll with the columns, so after scrolling right the visible
// header names sit over the wrong columns. "Client Services" uses ten statuses.
require __DIR__.'/_lib.php';

use Illuminate\Support\Facades\DB;

$w = gb_world();
$cs = gb_project('Client Services', 'Support and small change requests for retainer clients.',
    [$w['tess'], $w['priya'], $w['marcus'], $w['dana']]);

// Ten Kanban columns, in board order: [status key, name, class, statusType].
$statuses = [
    [3, 'New', 'label-info', 'NEW'],
    [5, 'Triage', 'label-info', 'NEW'],
    [6, 'Scoping', 'label-warning', 'INPROGRESS'],
    [4, 'In Progress', 'label-warning', 'INPROGRESS'],
    [1, 'Blocked', 'label-important', 'INPROGRESS'],
    [7, 'Awaiting customer', 'label-warning', 'INPROGRESS'],
    [2, 'Internal review', 'label-warning', 'INPROGRESS'],
    [8, 'QA', 'label-warning', 'INPROGRESS'],
    [9, 'Ready to ship', 'label-success', 'INPROGRESS'],
    [0, 'Done', 'label-success', 'DONE'],
];
$labels = [];
foreach ($statuses as $i => [$key, $name, $class, $type]) {
    $labels[$key] = ['name' => $name, 'class' => $class, 'statusType' => $type,
                     'kanbanCol' => true, 'sortKey' => $i + 1];
}
$labels[-1] = ['name' => 'Archived', 'class' => 'label-default', 'statusType' => 'DONE',
               'kanbanCol' => false, 'sortKey' => 11];
DB::table('zp_settings')->updateOrInsert(['key' => "projectsettings.{$cs}.ticketlabels"],
    ['value' => serialize($labels)]);

$todos = [
    // [headline, status key, editor]
    ['Brightwell: password reset emails', 3, 'priya'],
    ['Cobalt Foods: new menu PDF', 3, 'marcus'],
    ['Alder & Co: add second admin', 5, 'dana'],
    ['Juniper Health: appointment reminder copy', 5, 'priya'],
    ['Ironbridge: quote for the dealer portal', 6, 'tess'],
    ['Granite Labs: data retention question', 6, 'dana'],
    ['Invoice export', 4, 'marcus'],
    ['Everline Bank: update footer links', 4, 'priya'],
    ['Hollow Pine: booking widget colors', 4, 'marcus'],
    ['Fernhill School: SSO certificate renewal', 1, 'dana'],
    ['Driftwood Hotels: room photo upload', 7, 'priya'],
    ['Brightwell: monthly usage report', 7, 'tess'],
    ['Cobalt Foods: allergen filter', 2, 'marcus'],
    ['Juniper Health: GDPR export', 2, 'dana'],
    ['Alder & Co: checkout tax rounding', 8, 'priya'],
    ['Ironbridge: mobile menu overlap', 8, 'marcus'],
    ['Everline Bank: cookie banner text', 9, 'dana'],
    ['Granite Labs: staging SSL', 9, 'tess'],
    ['Hollow Pine: newsletter signup', 0, 'priya'],
    ['Driftwood Hotels: map embed', 0, 'marcus'],
];
foreach ($todos as $i => [$headline, $status, $editor]) {
    gb_ticket($cs, $headline, ['editorId' => (string) $w[$editor], 'status' => $status], $i);
}

// Open Client Services when Tess logs in.
DB::table('zp_settings')->updateOrInsert(
    ['key' => 'usersettings.1.lastProject'], ['value' => (string) $cs]);
