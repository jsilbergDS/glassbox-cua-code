<?php
// snipe-it-p1-afford-01 variant: Maria Gonzalez is leaving; she holds 5 assets, 5 license
// seats and 5 accessories. Sofia Reyes (new, nothing assigned) takes over.
require __DIR__ . '/_lib.php';
require __DIR__ . '/_handover.php';

handover_seed('maria.gonzalez', ['sofia.reyes', 'Sofia', 'Reyes', 'Account Executive',
    'Sales', 'Denver Office', 'E1024'],
    [['HPL-0014', 'P2423D 24" Monitor', 'CN0P2423D85'], ['HPL-0015', 'Latitude 5440', '7QZ4JX7'],
     ['HPL-0016', 'iPhone 15', 'F2LXQ0A4PLJ9']],
    ['Microsoft 365 Business Standard', 'Slack Pro', 'Zoom Workplace Pro', 'HubSpot Sales Hub',
     'DocuSign Business Pro'],
    ['Logitech MX Master 3S', 'Jabra Evolve2 65 Headset', 'Anker 563 USB-C Dock',
     'Logitech Brio 4K Webcam', 'Rain Design mStand'], 17);
done('maria.gonzalez holds 5 assets, 5 seats, 5 accessories; sofia.reyes created');
