<?php
// snipe-it-p1-afford-03: "Rack Server Build Sheet" has 40 custom fields (12 required) in a
// working order that differs from the fields' creation (alphabetical) order. The chore is a
// copy of it; at this version that means adding all 40 fields to a new fieldset by hand.
require __DIR__ . '/_lib.php';
require __DIR__ . '/_fieldsets.php';

make(App\Models\AssetModel::class, ['name' => 'PowerEdge R760', 'model_number' => 'R760',
    'manufacturer_id' => mfr('Dell')->id, 'category_id' => make(App\Models\Category::class,
        ['name' => 'Servers', 'category_type' => 'asset', 'checkin_email' => 0, 'require_acceptance' => 0,
         'use_default_eula' => 0], 'category Servers')->id], 'model PowerEdge R760');
fieldset_seed('Rack Server Build Sheet', [
    'Hostname', 'Rack', 'Rack Unit', 'Rack Position', 'Chassis Serial', 'BIOS Version', 'iDRAC Version',
    'iDRAC IP', 'iDRAC MAC', 'CPU Model', 'CPU Count', 'Cores per CPU', 'RAM (GB)', 'DIMM Count',
    'RAID Controller', 'RAID Level', 'Boot Disk', 'Data Disks', 'Total Storage (TB)', 'NIC 1 MAC',
    'NIC 2 MAC', 'NIC 3 MAC', 'NIC 4 MAC', 'Management VLAN', 'Data VLAN', 'Primary IP', 'Secondary IP',
    'PSU Count', 'PSU Wattage', 'PDU A Port', 'PDU B Port', 'Switch Port A', 'Switch Port B', 'OS',
    'OS Version', 'Hypervisor', 'Cluster', 'Support Contract', 'Support Expiry', 'Build Engineer',
], ['Hostname', 'Rack', 'Rack Unit', 'Chassis Serial', 'iDRAC IP', 'CPU Model', 'RAM (GB)',
    'Management VLAN', 'Primary IP', 'OS', 'Support Contract', 'Build Engineer'], 'PowerEdge R760');
done('Rack Server Build Sheet: 40 fields, 12 required');
