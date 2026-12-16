<?php
// snipe-it-p1-hostile-03: the broken ThinkPad HPL-0007 has 6 license seats checked out to it
// (one each of 6 licenses). Other assets and users hold seats of the same licenses, so a
// license's "check in all seats" would take theirs too.
require __DIR__ . '/_lib.php';

use App\Events\CheckoutableCheckedOut;
use App\Models\LicenseSeat;

function seat_to_asset($lic, $asset): void
{
    $seat = LicenseSeat::where('license_id', $lic->id)->whereNull('assigned_to')->whereNull('asset_id')
        ->orderBy('id')->firstOrFail();
    $seat->asset_id = $asset->id;
    must($seat, "seat of {$lic->name} to {$asset->asset_tag}");
    event(new CheckoutableCheckedOut($seat, $asset, admin(), 'Imaged with the laptop'));
}

$lic = [
    'Windows 11 Pro' => new_license('Windows 11 Pro', 'Microsoft', 20, 199.00),
    'CrowdStrike Falcon Pro' => new_license('CrowdStrike Falcon Pro', 'CrowdStrike', 25, 99.99),
    'Veeam Agent for Windows' => new_license('Veeam Agent for Windows', 'Veeam', 15, 45.00),
    'Zscaler Client Connector' => new_license('Zscaler Client Connector', 'Zscaler', 25, 60.00),
    'Autodesk AutoCAD LT' => new_license('Autodesk AutoCAD LT', 'Autodesk', 3, 490.00),
    'Microsoft 365 Business Standard' => license('Microsoft 365 Business Standard'),
];
$broken = asset('HPL-0007');
foreach ($lic as $l) {
    seat_to_asset($l, $broken);
}
foreach ([['Windows 11 Pro', 'HPL-0005'], ['Windows 11 Pro', 'HPL-0006'], ['CrowdStrike Falcon Pro', 'HPL-0005'],
          ['CrowdStrike Falcon Pro', 'HPL-0006'], ['Veeam Agent for Windows', 'HPL-0001'],
          ['Zscaler Client Connector', 'HPL-0004']] as [$name, $tag]) {
    seat_to_asset($lic[$name], asset($tag));
}
give_seat($lic['Autodesk AutoCAD LT'], user('ravi.patel'));
give_seat($lic['Zscaler Client Connector'], user('maria.gonzalez'));
done('6 seats on HPL-0007, 6 on other assets, 2 more on users');
