<?php
// Shared helpers for Snipe-IT task seeds (apps/snipe-it/seeds/<task>.php), run by
// `start.sh taskseed /opt/gbseeds/<task>.php` on top of the base seed (seed.php).
// Everything goes through the app's own models and events, as the GUI would.
chdir('/tmp/snipeit-app');
require '/tmp/snipeit-app/vendor/autoload.php';
$app = require '/tmp/snipeit-app/bootstrap/app.php';
$app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();

use App\Events\CheckoutableCheckedOut;
use App\Models\{Accessory, AccessoryCheckout, Asset, AssetModel, Category, Department, License,
    LicenseSeat, Location, Manufacturer, Setting, Statuslabel, Supplier, User};

function must($model, string $what)
{
    if (! $model->save()) {
        fwrite(STDERR, "taskseed: could not save $what: " . json_encode($model->getErrors()) . "\n");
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

function admin(): User
{
    return User::where('username', 'tess.holm')->firstOrFail();
}

$GLOBALS['gb_admin'] = admin();
auth()->login($GLOBALS['gb_admin']);

function user(string $username): User { return User::where('username', $username)->firstOrFail(); }
function asset(string $tag): Asset { return Asset::where('asset_tag', $tag)->firstOrFail(); }
function loc(string $name): Location { return Location::where('name', $name)->firstOrFail(); }
function cat(string $name): Category { return Category::where('name', $name)->firstOrFail(); }
function model(string $name): AssetModel { return AssetModel::where('name', $name)->firstOrFail(); }
function status(string $name): Statuslabel { return Statuslabel::where('name', $name)->firstOrFail(); }
function mfr(string $name): Manufacturer { return Manufacturer::firstOrCreate(['name' => $name]); }
function accessory(string $name): Accessory { return Accessory::where('name', $name)->firstOrFail(); }
function license(string $name): License { return License::where('name', $name)->firstOrFail(); }

function new_user(string $un, string $first, string $last, string $title, string $dept, string $location, string $emp): User
{
    return make(User::class, ['username' => $un, 'first_name' => $first, 'last_name' => $last,
        'email' => "$un@test.com", 'password' => bcrypt('pineHollow6!'), 'jobtitle' => $title,
        'department_id' => Department::where('name', $dept)->firstOrFail()->id,
        'location_id' => loc($location)->id, 'employee_num' => $emp, 'activated' => 1,
        'permissions' => '{"user":1}', 'locale' => 'en-US', 'created_by' => admin()->id], "user $un");
}

function new_asset(string $tag, string $model, string $serial, string $home, ?string $name = null,
                   string $status = 'Ready to Deploy', float $cost = 0): Asset
{
    $a = make(Asset::class, ['asset_tag' => $tag, 'name' => $name, 'model_id' => model($model)->id,
        'serial' => $serial, 'status_id' => status($status)->id, 'rtd_location_id' => loc($home)->id,
        'location_id' => loc($home)->id, 'purchase_date' => '2025-02-03', 'purchase_cost' => $cost ?: null,
        'supplier_id' => Supplier::first()->id, 'warranty_months' => 36, 'created_by' => admin()->id],
        "asset $tag");
    return $a;
}

// checkOut() overwrites the asset name with its $name argument, so pass the current one.
function checkout_asset(Asset $a, $target, string $note = 'Assigned by IT', ?int $location = null): void
{
    if (! $a->checkOut($target, admin(), date('Y-m-d H:i:s'), null, $note, $a->name, $location)) {
        fwrite(STDERR, "taskseed: checkout of {$a->asset_tag} failed: " . json_encode($a->getErrors()) . "\n");
        exit(1);
    }
}

function new_license(string $name, string $maker, int $seats, float $cost): License
{
    return make(License::class, ['name' => $name, 'manufacturer_id' => mfr($maker)->id, 'seats' => $seats,
        'category_id' => cat('Productivity Software')->id, 'purchase_cost' => $cost,
        'purchase_date' => '2025-06-01', 'expiration_date' => '2027-05-31',
        'supplier_id' => Supplier::first()->id, 'license_email' => 'tess.holm@test.com',
        'serial' => strtoupper(substr(md5($name), 0, 20)), 'reassignable' => 1, 'maintained' => 1,
        'created_by' => admin()->id], "license $name");
}

function give_seat(License $lic, User $u): void
{
    $seat = LicenseSeat::where('license_id', $lic->id)->whereNull('assigned_to')->whereNull('asset_id')
        ->orderBy('id')->first();
    if (! $seat) {
        fwrite(STDERR, "taskseed: no free seat of {$lic->name}\n");
        exit(1);
    }
    $seat->assigned_to = $u->id;
    must($seat, "seat of {$lic->name}");
    event(new CheckoutableCheckedOut($seat, $u, admin(), 'Assigned by IT'));
}

function new_accessory(string $name, string $maker, int $qty, float $cost): Accessory
{
    return make(Accessory::class, ['name' => $name, 'manufacturer_id' => mfr($maker)->id, 'qty' => $qty,
        'category_id' => cat('Keyboards & Mice')->id, 'location_id' => loc('Boston HQ')->id,
        'purchase_cost' => $cost, 'min_amt' => 1, 'created_by' => admin()->id], "accessory $name");
}

function give_accessory(Accessory $acc, User $u): void
{
    $c = new AccessoryCheckout(['accessory_id' => $acc->id, 'assigned_to' => $u->id,
        'assigned_type' => User::class, 'note' => 'Assigned by IT']);
    $c->created_by = admin()->id;
    must($c, "checkout of {$acc->name}");
    event(new CheckoutableCheckedOut($acc, $u, admin(), 'Assigned by IT'));
}

function set_next_tag(int $n): void
{
    $s = Setting::getSettings();
    $s->next_auto_tag_base = $n;
    $s->save();
    Setting::$_cache = null;
}

function done(string $what): void
{
    echo "taskseed ok: $what\n";
}
