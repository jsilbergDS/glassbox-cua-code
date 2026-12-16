<?php
// Shared seed for snipe-it-p1-afford-02: a batch of loaner assets checked
// out to a location, plus two non-loaner assets checked out to the same location.
function loaner_seed(string $prefix, int $count, string $model, string $serialPrefix,
                     string $home, string $lentTo, array $decoys, int $firstTag): void
{
    $to = loc($lentTo);
    $tag = $firstTag;
    for ($i = 1; $i <= $count; $i++) {
        $a = new_asset(sprintf('HPL-%04d', $tag++), $model, sprintf('%s%03d', $serialPrefix, $i), $home,
            sprintf('%s %02d', $prefix, $i));
        checkout_asset($a, $to, 'Lent for the event', $to->id);
    }
    foreach ($decoys as [$name, $dmodel, $serial]) {
        $a = new_asset(sprintf('HPL-%04d', $tag++), $dmodel, $serial, $lentTo, $name);
        checkout_asset($a, $to, 'Installed in the room', $to->id);
    }
    set_next_tag($tag);
}
