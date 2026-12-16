<?php
// Missing affordance (natural, upstream #1778/#3148, still open in the GUI): no bulk edit
// of To-Dos. 18 open To-Dos in the Billing milestone each need a tag and a due date one
// week later, one To-Do dialog at a time.
require __DIR__.'/_lib.php';
require __DIR__.'/_p1_bulk.php';

gb_bulk_world('Payments Platform', 'Billing', 'Payouts', 18, 4, 6, [
    'Proration on plan change', 'Invoice PDF layout', 'Tax ID validation', 'Dunning emails',
    'Credit notes', 'Usage-based line items', 'Invoice numbering per entity', 'Billing address form',
    'Refund to original card', 'Annual plan discounts', 'Currency rounding rules', 'Billing webhooks',
    'Trial expiry handling', 'Coupon stacking rules',
]);
