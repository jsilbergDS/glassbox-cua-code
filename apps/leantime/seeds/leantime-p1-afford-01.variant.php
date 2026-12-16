<?php
// Variant of leantime-p1-afford-01 (checked by task validation): the next release round,
// other project and names.
require __DIR__.'/_lib.php';
require __DIR__.'/_p1_dup.php';

gb_dup_world('Web Portal', 'Q1 launch', 'Q2 launch', [
    ['SSO login', 'Sign in with the company identity provider over SAML.', 'auth,backend', 'dana', 4, '2'],
    ['Invoice export', 'Download invoices for a date range as one ZIP of PDFs.', 'billing', 'marcus', 3, '3'],
    ['Audit log', 'Record who changed which setting and when, visible to admins.', 'security,admin', 'priya', 4, '3'],
], [
    ['Team directory', 'Searchable list of everyone in the workspace.', 'ui', 'priya'],
]);
