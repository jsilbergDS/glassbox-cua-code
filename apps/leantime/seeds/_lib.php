<?php
// Shared seed helpers and the common "Northline Studio" world for Leantime tasks.
// Loaded by each task seed (apps/leantime/seeds/<task>.php) through seed_runner.php.
// Every timestamp is fixed, so task snapshots are deterministic.

use Illuminate\Support\Facades\DB;

const GB_SEEDED_AT = '2026-10-01 09:00:00';

function gb_user(string $email, string $first, string $last, string $role, string $status = 'a'): int
{
    return (int) DB::table('zp_user')->insertGetId([
        'username' => $email,
        'password' => password_hash(bin2hex(random_bytes(12)), PASSWORD_DEFAULT),
        'firstname' => $first,
        'lastname' => $last,
        'role' => $role,          // 20 editor, 30 manager, 40 admin, 50 owner
        'status' => $status,      // a active, i invited
        'clientId' => 1,
        'createdOn' => GB_SEEDED_AT,
        'source' => '',
        'jobTitle' => '',
    ]);
}

function gb_project(string $name, string $details, array $userIds): int
{
    $id = (int) DB::table('zp_projects')->insertGetId([
        'name' => $name,
        'clientId' => 1,
        'details' => $details,
        'state' => 0,
        'hourBudget' => '0',
        'dollarBudget' => 0,
        'active' => 1,
        'psettings' => 'restricted',
        'menuType' => 'default',
        'type' => 'project',
        'created' => GB_SEEDED_AT,
        'modified' => GB_SEEDED_AT,
    ]);
    foreach ($userIds as $uid) {
        DB::table('zp_relationuserproject')->insert([
            'userId' => $uid, 'projectId' => $id, 'wage' => 0, 'projectRole' => '',
        ]);
    }

    return $id;
}

// $n numbers tickets within a project so each gets a distinct, fixed creation time.
function gb_ticket(int $projectId, string $headline, array $extra = [], int $n = 0): int
{
    $date = date('Y-m-d H:i:s', strtotime('2026-10-12 09:00:00') + 60 * $n);

    return (int) DB::table('zp_tickets')->insertGetId(array_merge([
        'headline' => $headline,
        'type' => 'task',
        'description' => '',
        'acceptanceCriteria' => '',
        'date' => $date,
        'dateToFinish' => null,
        'priority' => '3',
        'status' => 3,            // 3 New, 4 In progress, 2 Waiting for approval, 1 Blocked, 0 Done
        'userId' => 1,
        'editorId' => '1',
        'projectId' => $projectId,
        'planHours' => 0,
        'hourRemaining' => 0,
        'storypoints' => 0,
        'sprint' => 0,
        'sortindex' => 10 * ($n + 1),
        'kanbanSortIndex' => 10 * ($n + 1),
        'tags' => '',
        'dependingTicketId' => 0,
        'milestoneid' => 0,
        'modified' => $date,
    ], $extra));
}

function gb_milestone(int $projectId, string $headline, string $start, string $end, int $n): int
{
    return gb_ticket($projectId, $headline, [
        'type' => 'milestone', 'editFrom' => $start, 'editTo' => $end, 'dateToFinish' => $end,
    ], $n);
}

/** The world every Leantime task starts from. Returns ids by name. */
function gb_world(): array
{
    $tess = 1;  // admin from the base seed; pin its creation time like everyone else's
    DB::table('zp_user')->where('id', $tess)->update(['createdOn' => GB_SEEDED_AT]);
    $priya = gb_user('priya.shah@northline.test', 'Priya', 'Shah', '20');
    $marcus = gb_user('marcus.lee@northline.test', 'Marcus', 'Lee', '20');
    $dana = gb_user('dana.reyes@northline.test', 'Dana', 'Reyes', '30');
    $team = [$tess, $priya, $marcus, $dana];

    $harbor = gb_project('Harbor Launch', 'Website and campaign launch for the Harbor product line.', $team);
    $harborTodos = [
        ['Draft launch email', $priya, 3],
        ['Finalize pricing page copy', $priya, 4],
        ['Record product walkthrough video', $marcus, 3],
        ['Set up press kit folder', $dana, 2],
        ['Write FAQ for support team', $priya, 3],
        ['Design social media banners', $marcus, 4],
        ['Schedule launch webinar', $dana, 3],
        ['Update partner landing page', $marcus, 3],
        ['Prepare analytics dashboard', $tess, 4],
        ['Review legal disclaimers', $dana, 2],
        ['Translate homepage into German', $priya, 3],
        ['QA checkout flow on mobile', $marcus, 1],
    ];
    $ids = ['tess' => $tess, 'priya' => $priya, 'marcus' => $marcus, 'dana' => $dana,
            'harbor' => $harbor, 'harbor_todos' => []];
    foreach ($harborTodos as $i => [$headline, $editor, $status]) {
        $ids['harbor_todos'][$headline] = gb_ticket($harbor, $headline,
            ['editorId' => (string) $editor, 'status' => $status], $i);
    }

    $meadow = gb_project('Meadow Board', 'Shared planning board for the studio.', $team);
    gb_ticket($meadow, 'Weekly stand-up notes', ['editorId' => (string) $tess], 0);
    gb_ticket($meadow, 'Order new monitor arms', ['editorId' => (string) $dana, 'status' => 4], 1);
    gb_ticket($meadow, 'Plan team offsite', ['editorId' => (string) $dana], 2);
    $ids['meadow'] = $meadow;

    // Open Harbor Launch when Tess logs in.
    DB::table('zp_settings')->updateOrInsert(
        ['key' => 'usersettings.1.lastProject'], ['value' => (string) $harbor]);

    return $ids;
}
