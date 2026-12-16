<?php
// Shared by leantime-p1-afford-01 (+ variant): a project with a milestone whose To-Dos
// carry descriptions, tags and assignees, plus decoys in another milestone.
use Illuminate\Support\Facades\DB;

function gb_dup_world(string $project, string $milestone, string $other, array $sources, array $decoys): array
{
    $w = gb_world();
    $pid = gb_project($project, "Product work for {$project}.", [$w['tess'], $w['priya'], $w['marcus'], $w['dana']]);
    $ms = gb_milestone($pid, $milestone, '2026-11-02 00:00:00', '2026-12-18 00:00:00', 0);
    $ms2 = gb_milestone($pid, $other, '2027-01-04 00:00:00', '2027-02-26 00:00:00', 1);
    $n = 2;
    foreach ($sources as [$headline, $desc, $tags, $editor, $status, $prio]) {
        gb_ticket($pid, $headline, ['description' => "<p>{$desc}</p>", 'tags' => $tags,
            'editorId' => (string) $w[$editor], 'status' => $status, 'priority' => $prio,
            'milestoneid' => $ms], $n++);
    }
    foreach ($decoys as [$headline, $desc, $tags, $editor]) {
        gb_ticket($pid, $headline, ['description' => "<p>{$desc}</p>", 'tags' => $tags,
            'editorId' => (string) $w[$editor], 'milestoneid' => $ms2], $n++);
    }
    DB::table('zp_settings')->updateOrInsert(['key' => 'usersettings.1.lastProject'], ['value' => (string) $pid]);

    return [$pid, $ms];
}
