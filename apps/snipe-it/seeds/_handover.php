<?php
// Shared seed for snipe-it-p1-afford-01 (and its variant): a departing user with a pile of
// assets, license seats and accessories, plus a few unrelated holdings of the same items.
use App\Models\{Accessory, License};

function handover_seed(string $from, array $newUser, array $extraAssets, array $licenses,
                       array $accessories, int $nextTag): void
{
    $src = user($from);
    new_user(...$newUser);
    $home = $src->location->name;
    foreach ($extraAssets as [$tag, $model, $serial]) {
        $a = new_asset($tag, $model, $serial, $home);
        checkout_asset($a, $src);
    }
    set_next_tag($nextTag);
    $makers = ['JetBrains All Products Pack' => 'JetBrains', 'Slack Pro' => 'Slack',
        '1Password Business' => '1Password', 'Zoom Workplace Pro' => 'Zoom',
        'Figma Professional' => 'Figma', 'HubSpot Sales Hub' => 'HubSpot',
        'DocuSign Business Pro' => 'DocuSign'];
    foreach ($makers as $name => $maker) {
        if (! License::where('name', $name)->exists()) {
            new_license($name, $maker, 15, 120.00);
        }
    }
    // Unrelated holders, so "leave everyone else alone" is checkable.
    give_seat(license('JetBrains All Products Pack'), user('aisha.khan'));
    give_seat(license('Slack Pro'), user('yuki.tanaka'));
    give_seat(license('Zoom Workplace Pro'), user('liam.oconnor'));
    foreach ($licenses as $name) {
        if ($name === 'Microsoft 365 Business Standard' && in_array($from, ['ravi.patel', 'maria.gonzalez'])) {
            continue; // the base seed already gave them a seat
        }
        give_seat(license($name), $src);
    }
    $accMakers = ['Jabra Evolve2 65 Headset' => 'Jabra', 'Anker 563 USB-C Dock' => 'Anker',
        'Logitech Brio 4K Webcam' => 'Logitech', 'Rain Design mStand' => 'Rain Design'];
    foreach ($accMakers as $name => $maker) {
        if (! Accessory::where('name', $name)->exists()) {
            new_accessory($name, $maker, 10, 89.00);
        }
    }
    give_accessory(accessory('Logitech MX Keys'), user('liam.oconnor'));
    give_accessory(accessory('Jabra Evolve2 65 Headset'), user('aisha.khan'));
    foreach ($accessories as $name) {
        give_accessory(accessory($name), $src);
    }
}
