<?php
// snipe-it-p1-afford-03 variant: "Network Switch Profile" has 30 custom fields (9 required).
require __DIR__ . '/_lib.php';
require __DIR__ . '/_fieldsets.php';

make(App\Models\AssetModel::class, ['name' => 'Catalyst 9300-48P', 'model_number' => 'C9300-48P',
    'manufacturer_id' => mfr('Cisco')->id, 'category_id' => make(App\Models\Category::class,
        ['name' => 'Network Gear', 'category_type' => 'asset', 'checkin_email' => 0, 'require_acceptance' => 0,
         'use_default_eula' => 0], 'category Network Gear')->id], 'model Catalyst 9300-48P');
fieldset_seed('Network Switch Profile', [
    'Switch Name', 'Site Code', 'Closet', 'Rack Slot', 'Stack ID', 'Stack Member Number', 'Software Image',
    'Software Version', 'License Tier', 'Management IP', 'Management VLAN ID', 'Default Gateway',
    'Uplink 1 Port', 'Uplink 2 Port', 'Uplink Speed', 'Port Count', 'PoE Budget (W)', 'Power Supply A',
    'Power Supply B', 'Console Server Port', 'SNMP Location', 'SNMP Contact', 'NTP Server',
    'Syslog Server', 'RADIUS Group', 'Smart Account', 'SmartNet Contract', 'SmartNet Expiry',
    'Installed By', 'Last Config Backup',
], ['Switch Name', 'Site Code', 'Closet', 'Management IP', 'Management VLAN ID', 'Software Version',
    'Uplink 1 Port', 'SmartNet Contract', 'Installed By'], 'Catalyst 9300-48P');
done('Network Switch Profile: 30 fields, 9 required');
