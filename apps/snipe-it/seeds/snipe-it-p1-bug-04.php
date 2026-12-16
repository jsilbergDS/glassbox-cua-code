<?php
// snipe-it-p1-bug-04: software and supplies now need the user's acceptance. Liam O'Connor
// has a pending acceptance for a new Tableau Creator seat (the chore) and one for a
// USB-C to HDMI adapter (consumable; used only by the reference regression).
require __DIR__ . '/_lib.php';

use App\Events\CheckoutableCheckedOut;
use App\Models\{CheckoutAcceptance, Consumable};

foreach (['Productivity Software', 'Adapters & Supplies'] as $name) {
    $c = cat($name);
    $c->require_acceptance = 1;
    must($c, $name);
}
$liam = user('liam.oconnor');
$tableau = new_license('Tableau Creator', 'Salesforce', 5, 900.00);
give_seat($tableau, $liam);

$adapter = Consumable::where('name', 'USB-C to HDMI Adapter')->firstOrFail();
$adapter->users()->attach($adapter->id, ['consumable_id' => $adapter->id,
    'created_by' => admin()->id, 'assigned_to' => $liam->id, 'note' => 'For the conference room']);
$adapter->checkout_qty = 1;
event(new CheckoutableCheckedOut($adapter, $liam, admin(), 'For the conference room'));

$n = CheckoutAcceptance::where('assigned_to_id', $liam->id)->whereNull('accepted_at')->whereNull('declined_at')->count();
if ($n != 2) {
    fwrite(STDERR, "taskseed: expected 2 pending acceptances for liam, got $n\n");
    exit(1);
}
done('2 pending acceptances for liam.oconnor (Tableau seat, adapter)');
