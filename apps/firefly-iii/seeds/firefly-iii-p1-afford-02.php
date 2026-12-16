<?php
// Missing feature (natural, at the default pin; upstream discussion #5766): transactions can
// only be cloned one at a time. Tess's September Lisbon trip (12 transactions, tagged
// 'lisbon-trip'); she wants copies dated the same days in December 2026.
require __DIR__.'/_p1_trip.php';

$w = ff_world();
p1_everyday($w['checking'], 10, '2026-08');
p1_trip($w['checking'], 'lisbon-trip', [
    ['Flight to Lisbon', 'TAP Air Portugal', '412.60', '2026-09-04'],
    ['Airport shuttle', 'Aerobus Lisboa', '8.00', '2026-09-04'],
    ['Hotel deposit', 'Hotel Avenida Palace', '180.00', '2026-09-04'],
    ['Dinner Bairro Alto', 'Tasca do Chico', '46.30', '2026-09-05'],
    ['Tram 28 day pass', 'Carris', '10.80', '2026-09-05'],
    ['Pasteis de nata', 'Pasteis de Belem', '7.50', '2026-09-06'],
    ['Museum tickets', 'MAAT Lisboa', '22.00', '2026-09-06'],
    ['Sintra day trip', 'CP Comboios', '9.20', '2026-09-07'],
    ['Lunch Time Out Market', 'Time Out Market', '31.40', '2026-09-07'],
    ['Fado night', 'Clube de Fado', '65.00', '2026-09-08'],
    ['Hotel balance', 'Hotel Avenida Palace', '540.00', '2026-09-09'],
    ['Flight home', 'TAP Air Portugal', '398.90', '2026-09-09'],
]);
p1_everyday($w['checking'], 10, '2026-09');
