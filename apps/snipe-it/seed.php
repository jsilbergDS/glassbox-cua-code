<?php
// Base seed for the Snipe-IT snapshot (run by `start.sh seed` after migrate, SettingsSeeder
// and snipeit:create-admin). A small, fixed IT inventory for a made-up company so chores
// make sense: 3 locations, 4 departments, 6 users, 5 models, 13 assets (7 checked out),
// 2 licenses, 2 accessories, 2 consumables. SWEeper's task users (selene-park,
// kai-morales with null permissions) are left out: they were built around its bug.
// Every save is checked: Snipe-IT models validate on save() and return false silently.
chdir('/tmp/snipeit-app');
require '/tmp/snipeit-app/vendor/autoload.php';
$app = require '/tmp/snipeit-app/bootstrap/app.php';
$app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();

use App\Models\{Accessory, Asset, AssetModel, Category, Consumable, Department, License,
    LicenseSeat, Location, Manufacturer, Setting, Statuslabel, Supplier, User};
use App\Events\CheckoutableCheckedOut;

function must($model, string $what)
{
    if (! $model->save()) {
        fwrite(STDERR, "seed: could not save $what: " . json_encode($model->getErrors()) . "\n");
        exit(1);
    }
    return $model;
}

function make(string $class, array $attrs, string $what)
{
    $m = new $class;
    foreach ($attrs as $k => $v) {
        $m->{$k} = $v;
    }
    return must($m, $what);
}

$admin = User::where('username', 'tess.holm')->firstOrFail();
auth()->login($admin);

// Settings: offline (no gravatar / remote assets), no demo branding, our asset tag scheme.
$s = Setting::getSettings();
$s->site_name = 'Harbor Point IT';
$s->logo = null;
$s->alert_email = 'tess.holm@test.com';
$s->alerts_enabled = 0;
$s->load_remote = 0;
$s->email_domain = 'test.com';
$s->email_format = 'firstname.lastname';
$s->username_format = 'firstname.lastname';
$s->auto_increment_assets = 1;
$s->auto_increment_prefix = 'HPL-';
$s->zerofill_count = 4;
$s->next_auto_tag_base = 14;
$s->date_display_format = 'Y-m-d';
$s->show_alerts_in_menu = 1;
$s->save();
Setting::$_cache = null;

$admin->jobtitle = 'IT Manager';
must($admin, 'admin');

$loc = [];
foreach ([
    ['Boston HQ', '200 Atlantic Ave', 'Boston', 'MA', '02110'],
    ['Denver Office', '1600 Wynkoop St', 'Denver', 'CO', '80202'],
    ['Boston Warehouse', '45 Drydock Ave', 'Boston', 'MA', '02210'],
] as [$name, $addr, $city, $state, $zip]) {
    $loc[$name] = make(Location::class, ['name' => $name, 'address' => $addr, 'city' => $city,
        'state' => $state, 'country' => 'US', 'zip' => $zip, 'currency' => 'USD'], "location $name");
}
$admin->location_id = $loc['Boston HQ']->id;
must($admin, 'admin location');

$dept = [];
foreach (['IT' => 'Boston HQ', 'Engineering' => 'Boston HQ', 'Sales' => 'Denver Office', 'Finance' => 'Boston HQ'] as $name => $l) {
    $dept[$name] = make(Department::class, ['name' => $name, 'location_id' => $loc[$l]->id], "department $name");
}
$admin->department_id = $dept['IT']->id;
must($admin, 'admin department');

$users = [];
foreach ([
    // username, first, last, title, department, location, employee no., can log in
    ['ravi.patel', 'Ravi', 'Patel', 'Senior Software Engineer', 'Engineering', 'Boston HQ', 'E1004', 1],
    ['aisha.khan', 'Aisha', 'Khan', 'Software Engineer', 'Engineering', 'Denver Office', 'E1011', 1],
    ['maria.gonzalez', 'Maria', 'Gonzalez', 'Account Executive', 'Sales', 'Denver Office', 'E1007', 1],
    ['yuki.tanaka', 'Yuki', 'Tanaka', 'Sales Development Rep', 'Sales', 'Boston HQ', 'E1015', 1],
    ['liam.oconnor', 'Liam', "O'Connor", 'Financial Analyst', 'Finance', 'Boston HQ', 'E1009', 1],
    ['tom.becker', 'Tom', 'Becker', 'IT Support Specialist', 'IT', 'Boston HQ', 'E1002', 0],
] as [$un, $fn, $ln, $title, $d, $l, $emp, $act]) {
    $users[$un] = make(User::class, ['username' => $un, 'first_name' => $fn, 'last_name' => $ln,
        'email' => "$un@test.com", 'password' => bcrypt('pineHollow6!'), 'jobtitle' => $title,
        'department_id' => $dept[$d]->id, 'location_id' => $loc[$l]->id, 'employee_num' => $emp,
        'activated' => $act, 'permissions' => '{"user":1}', 'locale' => 'en-US',
        'created_by' => $admin->id], "user $un");
}
$users['tom.becker']->manager_id = $admin->id;
must($users['tom.becker'], 'tom manager');

$mfr = [];
foreach (['Apple', 'Dell', 'Lenovo', 'Logitech', 'Microsoft', 'Adobe', 'Anker'] as $name) {
    $mfr[$name] = make(Manufacturer::class, ['name' => $name], "manufacturer $name");
}
$supplier = make(Supplier::class, ['name' => 'CDW', 'city' => 'Vernon Hills', 'state' => 'IL',
    'country' => 'US', 'email' => 'orders@cdw.test', 'phone' => '800-555-0142'], 'supplier');

$cat = [];
foreach ([['Laptops', 'asset'], ['Monitors', 'asset'], ['Mobile Phones', 'asset'],
          ['Keyboards & Mice', 'accessory'], ['Adapters & Supplies', 'consumable'],
          ['Productivity Software', 'license']] as [$name, $type]) {
    $cat[$name] = make(Category::class, ['name' => $name, 'category_type' => $type,
        'checkin_email' => 0, 'require_acceptance' => 0, 'use_default_eula' => 0], "category $name");
}

$status = [];
foreach ([['Ready to Deploy', 1, 0, 0], ['Pending', 0, 1, 0], ['Out for Repair', 0, 1, 0],
          ['Broken', 0, 0, 0], ['Archived', 0, 0, 1]] as [$name, $dep, $pend, $arch]) {
    // Migrations already create Ready to Deploy / Pending / Archived: reuse those.
    $sl = Statuslabel::firstOrNew(['name' => $name]);
    $sl->deployable = $dep; $sl->pending = $pend; $sl->archived = $arch;
    $status[$name] = must($sl, "status $name");
}

$model = [];
foreach ([['MacBook Pro 14" (M3)', 'MRX33LL/A', 'Apple', 'Laptops'],
          ['Latitude 5440', 'LAT5440', 'Dell', 'Laptops'],
          ['ThinkPad T14 Gen 4', '21HD0041US', 'Lenovo', 'Laptops'],
          ['P2423D 24" Monitor', 'P2423D', 'Dell', 'Monitors'],
          ['iPhone 15', 'MTLW3LL/A', 'Apple', 'Mobile Phones']] as [$name, $num, $m, $c]) {
    $model[$name] = make(AssetModel::class, ['name' => $name, 'model_number' => $num,
        'manufacturer_id' => $mfr[$m]->id, 'category_id' => $cat[$c]->id], "model $name");
}

$mbp = 'MacBook Pro 14" (M3)';
foreach ([
    // tag, model, serial, status, home location, purchase date, cost, assigned user
    ['HPL-0001', $mbp, 'C02XK1AAMD6T', 'Ready to Deploy', 'Boston HQ', '2024-03-12', 2399.00, 'ravi.patel'],
    ['HPL-0002', $mbp, 'C02XK1ABMD6T', 'Ready to Deploy', 'Denver Office', '2024-03-12', 2399.00, 'aisha.khan'],
    ['HPL-0003', 'Latitude 5440', '7QZ4JX3', 'Ready to Deploy', 'Denver Office', '2024-06-03', 1289.00, 'maria.gonzalez'],
    ['HPL-0004', 'Latitude 5440', '7QZ4JX4', 'Ready to Deploy', 'Boston HQ', '2024-06-03', 1289.00, 'yuki.tanaka'],
    ['HPL-0005', 'Latitude 5440', '7QZ4JX5', 'Ready to Deploy', 'Boston HQ', '2024-06-03', 1289.00, null],
    ['HPL-0006', 'ThinkPad T14 Gen 4', 'PF4B8K21', 'Ready to Deploy', 'Boston HQ', '2023-11-20', 1449.00, 'liam.oconnor'],
    ['HPL-0007', 'ThinkPad T14 Gen 4', 'PF4B8K22', 'Broken', 'Boston Warehouse', '2023-11-20', 1449.00, null],
    ['HPL-0008', 'P2423D 24" Monitor', 'CN0P2423D81', 'Ready to Deploy', 'Boston HQ', '2024-01-15', 219.99, 'ravi.patel'],
    ['HPL-0009', 'P2423D 24" Monitor', 'CN0P2423D82', 'Ready to Deploy', 'Denver Office', '2024-01-15', 219.99, null],
    ['HPL-0010', 'P2423D 24" Monitor', 'CN0P2423D83', 'Ready to Deploy', 'Boston HQ', '2024-01-15', 219.99, null],
    ['HPL-0011', 'iPhone 15', 'F2LXQ0A1PLJ9', 'Ready to Deploy', 'Denver Office', '2024-09-30', 799.00, 'maria.gonzalez'],
    ['HPL-0012', 'iPhone 15', 'F2LXQ0A2PLJ9', 'Pending', 'Boston Warehouse', '2024-09-30', 799.00, null],
    ['HPL-0013', $mbp, 'C02WG0ZZMD6R', 'Archived', 'Boston Warehouse', '2021-02-08', 2199.00, null],
] as [$tag, $m, $serial, $st, $l, $pd, $cost, $who]) {
    $a = make(Asset::class, ['asset_tag' => $tag, 'model_id' => $model[$m]->id, 'serial' => $serial,
        'status_id' => $status[$st]->id, 'rtd_location_id' => $loc[$l]->id, 'location_id' => $loc[$l]->id,
        'purchase_date' => $pd, 'purchase_cost' => $cost, 'supplier_id' => $supplier->id,
        'order_number' => 'PO-' . str_replace('-', '', $pd), 'warranty_months' => 36,
        'created_by' => $admin->id], "asset $tag");
    if ($who) {
        $u = $users[$who];
        if (! $a->checkOut($u, $admin, $pd . ' 10:00:00', null, 'Initial deployment', null)) {
            fwrite(STDERR, "seed: checkout of $tag failed\n");
            exit(1);
        }
    }
}

foreach ([['Microsoft 365 Business Standard', 'Microsoft', 10, 150.00, '2025-01-01', '2026-12-31',
           ['ravi.patel', 'aisha.khan', 'maria.gonzalez', 'liam.oconnor']],
          ['Adobe Acrobat Pro', 'Adobe', 3, 239.88, '2025-04-15', '2026-04-14', ['liam.oconnor']]]
         as [$name, $m, $seats, $cost, $pd, $exp, $holders]) {
    $lic = make(License::class, ['name' => $name, 'manufacturer_id' => $mfr[$m]->id, 'seats' => $seats,
        'category_id' => $cat['Productivity Software']->id, 'purchase_cost' => $cost,
        'purchase_date' => $pd, 'expiration_date' => $exp, 'supplier_id' => $supplier->id,
        'license_email' => 'tess.holm@test.com', 'serial' => strtoupper(substr(md5($name), 0, 20)),
        'reassignable' => 1, 'maintained' => 1, 'created_by' => $admin->id], "license $name");
    $free = LicenseSeat::where('license_id', $lic->id)->whereNull('assigned_to')->orderBy('id')->get();
    if ($free->count() != $seats) {
        fwrite(STDERR, "seed: license $name has {$free->count()} seats, expected $seats\n");
        exit(1);
    }
    foreach ($holders as $i => $who) {
        $seat = $free[$i];
        $seat->assigned_to = $users[$who]->id;
        must($seat, "seat of $name");
        event(new CheckoutableCheckedOut($seat, $users[$who], $admin, 'Initial deployment'));
    }
}

foreach ([['Logitech MX Keys', 'Logitech', 10, 'Keyboards & Mice', 99.99],
          ['Logitech MX Master 3S', 'Logitech', 8, 'Keyboards & Mice', 99.99]] as [$name, $m, $qty, $c, $cost]) {
    make(Accessory::class, ['name' => $name, 'manufacturer_id' => $mfr[$m]->id, 'qty' => $qty,
        'category_id' => $cat[$c]->id, 'location_id' => $loc['Boston HQ']->id, 'purchase_cost' => $cost,
        'min_amt' => 2, 'created_by' => $admin->id], "accessory $name");
}
foreach ([['USB-C to HDMI Adapter', 'Anker', 25, 18.99, 5], ['Laptop Privacy Screen 14"', null, 6, 34.50, 2]]
         as [$name, $m, $qty, $cost, $min]) {
    make(Consumable::class, ['name' => $name, 'manufacturer_id' => $m ? $mfr[$m]->id : null, 'qty' => $qty,
        'category_id' => $cat['Adapters & Supplies']->id, 'location_id' => $loc['Boston Warehouse']->id,
        'purchase_cost' => $cost, 'min_amt' => $min, 'created_by' => $admin->id], "consumable $name");
}

echo 'seed ok: ' . User::count() . ' users, ' . Asset::count() . ' assets, '
    . Asset::whereNotNull('assigned_to')->count() . " checked out\n";
