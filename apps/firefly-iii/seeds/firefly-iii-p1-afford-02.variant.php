<?php
// Variant (checked by task validation): the same chore for another trip (10 transactions,
// tagged 'porto-weekend', August), copied to the same days in November 2026.
require __DIR__.'/_p1_trip.php';

$w = ff_world();
p1_everyday($w['checking'], 10, '2026-07');
p1_trip($w['checking'], 'porto-weekend', [
    ['Train to Porto', 'CP Comboios', '31.50', '2026-08-14'],
    ['Guesthouse', 'Casa da Ribeira', '210.00', '2026-08-14'],
    ['Francesinha dinner', 'Cafe Santiago', '24.80', '2026-08-14'],
    ['Port cellar tour', 'Graham\'s Lodge', '35.00', '2026-08-15'],
    ['Metro card', 'Metro do Porto', '7.00', '2026-08-15'],
    ['Bookshop', 'Livraria Lello', '15.00', '2026-08-15'],
    ['River cruise', 'Douro Azul', '18.00', '2026-08-16'],
    ['Lunch Bolhao', 'Mercado do Bolhao', '19.60', '2026-08-16'],
    ['Souvenirs', 'A Vida Portuguesa', '27.40', '2026-08-16'],
    ['Train home', 'CP Comboios', '31.50', '2026-08-16'],
]);
p1_everyday($w['checking'], 10, '2026-08');
