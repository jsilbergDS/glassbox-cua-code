<?php
// Missing affordance (natural, upstream #2791/#1650, still open): Leantime has no
// "duplicate To-Do". Eight copies of four To-Dos, each re-entering description, tags,
// milestone and assignee by hand.
require __DIR__.'/_lib.php';
require __DIR__.'/_p1_dup.php';

gb_dup_world('Mobile App', 'v2.4 release', 'v2.5 release', [
    ['Offline sync', 'Queue edits made without a connection and replay them in order when the app is back online.', 'sync,backend', 'marcus', 4, '2'],
    ['Dark mode', 'Follow the system appearance setting and add a manual override under Settings.', 'ui,design', 'priya', 4, '3'],
    ['Push notification settings', 'Let users pick which events send a push notification, per project.', 'notifications,settings', 'dana', 3, '3'],
    ['In-app feedback form', 'Short form under Help that sends a message and the app version to the support inbox.', 'support', 'priya', 1, '4'],
], [
    ['Widget for the home screen', 'Show the three next due To-Dos in a home-screen widget.', 'ui', 'marcus'],
    ['Biometric login', 'Unlock the app with Face ID or fingerprint.', 'security', 'dana'],
]);
