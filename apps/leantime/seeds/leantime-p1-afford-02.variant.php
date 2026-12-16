<?php
// Variant of leantime-p1-afford-02 (checked by task validation): next round, other project,
// milestone, tag and shift.
require __DIR__.'/_lib.php';
require __DIR__.'/_p1_bulk.php';

gb_bulk_world('Card Issuing', 'Statements', 'Disputes', 12, 3, 5, [
    'Monthly statement PDF', 'Statement email', 'Interest calculation', 'Fee breakdown',
    'Statement archive page', 'Minimum payment line', 'Rewards summary', 'Statement CSV export',
]);
