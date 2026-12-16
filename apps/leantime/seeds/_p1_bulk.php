<?php
// Shared by leantime-p1-afford-02 (+ variant): a milestone with many open To-Dos (tags and
// due dates), some done ones in it, and decoys in another milestone.
use Illuminate\Support\Facades\DB;

function gb_bulk_world(string $project, string $milestone, string $other, int $open, int $done, int $decoys, array $topics): void
{
    $w = gb_world();
    $pid = gb_project($project, "Engineering work for {$project}.", [$w['tess'], $w['priya'], $w['marcus'], $w['dana']]);
    $ms = gb_milestone($pid, $milestone, '2026-11-02 00:00:00', '2026-12-18 00:00:00', 0);
    $ms2 = gb_milestone($pid, $other, '2027-01-04 00:00:00', '2027-02-26 00:00:00', 1);
    $editors = ['priya', 'marcus', 'dana', 'tess'];
    $tagsets = ['backend', 'api,backend', '', 'frontend', 'backend,urgent', 'docs'];
    $statuses = [3, 4, 3, 1, 4, 2];
    $n = 2;
    $rows = [];
    for ($i = 0; $i < $open + $done + $decoys; $i++) {
        $isDone = $i >= $open && $i < $open + $done;
        $isDecoy = $i >= $open + $done;
        $due = date('Y-m-d', strtotime('2026-11-09') + 86400 * (($i * 3) % 37)).' 17:00:00';
        $headline = $topics[$i % count($topics)].' ('.chr(65 + intdiv($i, count($topics))).')';
        gb_ticket($pid, $headline, [
            'editorId' => (string) $w[$editors[$i % 4]],
            'tags' => $tagsets[$i % count($tagsets)],
            'dateToFinish' => $due,
            'status' => $isDone ? 0 : $statuses[$i % count($statuses)],
            'milestoneid' => $isDecoy ? $ms2 : $ms,
        ], $n++);
    }
    DB::table('zp_settings')->updateOrInsert(['key' => 'usersettings.1.lastProject'], ['value' => (string) $pid]);
}
