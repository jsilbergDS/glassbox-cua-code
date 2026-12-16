<?php
// snipe-it-p1-afford-02: 54 loaner laptops ("Loaner 01".."Loaner 54", HPL-0014..HPL-0067,
// home Boston Warehouse) are checked out to the Denver Office location; two conference-room
// displays (HPL-0068, HPL-0069) are also checked out there and must stay.
require __DIR__ . '/_lib.php';
require __DIR__ . '/_loaners.php';

loaner_seed('Loaner', 54, 'Latitude 5440', 'LNR5440', 'Boston Warehouse', 'Denver Office',
    [['Denver Conference Room Display A', 'P2423D 24" Monitor', 'CN0P2423D91'],
     ['Denver Conference Room Display B', 'P2423D 24" Monitor', 'CN0P2423D92']], 14);
done('54 loaners checked out to Denver Office');
