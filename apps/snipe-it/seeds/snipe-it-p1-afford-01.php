<?php
// snipe-it-p1-afford-01: Ravi Patel is leaving; he holds 6 assets, 6 license seats and 6
// accessories. Daniel Okafor (new, nothing assigned) takes over.
require __DIR__ . '/_lib.php';
require __DIR__ . '/_handover.php';

handover_seed('ravi.patel', ['daniel.okafor', 'Daniel', 'Okafor', 'Senior Software Engineer',
    'Engineering', 'Boston HQ', 'E1021'],
    [['HPL-0014', 'P2423D 24" Monitor', 'CN0P2423D84'], ['HPL-0015', 'iPhone 15', 'F2LXQ0A3PLJ9'],
     ['HPL-0016', 'ThinkPad T14 Gen 4', 'PF4B8K23'], ['HPL-0017', 'Latitude 5440', '7QZ4JX6']],
    ['Microsoft 365 Business Standard', 'JetBrains All Products Pack', 'Slack Pro', '1Password Business',
     'Zoom Workplace Pro', 'Figma Professional'],
    ['Logitech MX Keys', 'Logitech MX Master 3S', 'Jabra Evolve2 65 Headset', 'Anker 563 USB-C Dock',
     'Logitech Brio 4K Webcam', 'Rain Design mStand'], 18);
done('ravi.patel holds 6 assets, 6 seats, 6 accessories; daniel.okafor created');
