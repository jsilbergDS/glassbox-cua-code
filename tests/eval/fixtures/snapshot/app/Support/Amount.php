<?php

namespace FireflyIII\Support;

class Amount
{
    /**
     * Format an amount for display.
     *
     * Line three of a long docblock.
     * Line four of a long docblock.
     * Line five of a long docblock.
     * Line six of a long docblock.
     * Line seven of a long docblock.
     * Line eight of a long docblock.
     * Line nine of a long docblock.
     * Line ten of a long docblock.
     * Line eleven of a long docblock.
     */
    public function format(string $amount): string
    {
        return number_format((float) $amount, 2);
    }
}
