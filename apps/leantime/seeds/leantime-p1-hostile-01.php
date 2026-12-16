<?php
// Hostile UI (natural, upstream #3732): attachment names are cut to 10 characters in the
// file lists ("Contract_d(...).pdf"), with no tooltip. "Vendor onboarding" carries three
// contract PDFs whose names share their first 10 characters; the outdated one must go.
require __DIR__.'/_lib.php';

use Illuminate\Support\Facades\DB;

$w = gb_world();
$p = $w['harbor'];

/** A one-page PDF showing $lines (enough for a browser's PDF viewer). */
function gb_pdf(array $lines): string
{
    $text = "BT /F1 14 Tf 72 720 Td 18 TL\n";
    foreach ($lines as $line) {
        $text .= '('.str_replace(['\\', '(', ')'], ['\\\\', '\\(', '\\)'], $line).") '\n";
    }
    $text .= 'ET';
    $objs = [
        '<< /Type /Catalog /Pages 2 0 R >>',
        '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
        '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
        '<< /Length '.strlen($text)." >>\nstream\n".$text."\nendstream",
        '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    ];
    $pdf = "%PDF-1.4\n";
    $offsets = [];
    foreach ($objs as $i => $obj) {
        $offsets[] = strlen($pdf);
        $pdf .= ($i + 1)." 0 obj\n".$obj."\nendobj\n";
    }
    $xref = strlen($pdf);
    $pdf .= "xref\n0 ".(count($objs) + 1)."\n0000000000 65535 f \n";
    foreach ($offsets as $off) {
        $pdf .= sprintf("%010d 00000 n \n", $off);
    }
    $pdf .= 'trailer << /Size '.(count($objs) + 1)." /Root 1 0 R >>\nstartxref\n".$xref."\n%%EOF\n";

    return $pdf;
}

$vendor = gb_ticket($p, 'Vendor onboarding', [
    'editorId' => (string) $w['dana'], 'status' => 4,
    'description' => '<p>Onboard Northwind Logistics as our new shipping vendor. Contract versions are attached.</p>',
], 20);
$other = gb_ticket($p, 'Press kit review', ['editorId' => (string) $w['priya']], 21);

// The episode's runtime is assembled from the source tree, so stored uploads live in
// <src>/userfiles (Leantime's default local disk).
$dir = '/workspace/product/userfiles';
@mkdir($dir, 0777, true);
$files = [
    // [ticket, realName (no extension), encName, lines, minutes after seed time]
    [$vendor, 'Contract_draft_v1', 'a3f1c9e07b2d4c55e8a1f0b6d93c7e21',
        ['Northwind Logistics - Shipping contract', 'DRAFT version 1 (outdated)', 'Rates: 4.20 EUR per parcel']],
    [$vendor, 'Contract_draft_v2', '5be08d6c21f94a7e9c3b1d2e40f6a8c7',
        ['Northwind Logistics - Shipping contract', 'DRAFT version 2', 'Rates: 3.95 EUR per parcel']],
    [$vendor, 'Contract_draft_final', 'c7d2e9a14f0b3e86d5a1c2b7e9f04d33',
        ['Northwind Logistics - Shipping contract', 'FINAL draft for signature', 'Rates: 3.90 EUR per parcel']],
    [$vendor, 'Insurance_certificate', '0e9b7c3d5a2f4e18b6c9d1a7f3e52b40',
        ['Northwind Logistics', 'Certificate of insurance 2026']],
    [$other, 'Contract_draft_v1', '9d4c2b7e1a0f3e65c8b2d7a1e4f90c56',
        ['Harbor press kit', 'Photographer contract, draft version 1']],
];
foreach ($files as $i => [$ticket, $real, $enc, $lines]) {
    file_put_contents("{$dir}/{$enc}.pdf", gb_pdf($lines));
    DB::table('zp_file')->insert([
        'module' => 'ticket', 'moduleId' => $ticket, 'userId' => $w['dana'], 'extension' => 'pdf',
        'encName' => $enc, 'realName' => $real,
        'date' => date('Y-m-d H:i:s', strtotime(GB_SEEDED_AT) + 60 * $i),
    ]);
}
@chmod($dir, 0777);
