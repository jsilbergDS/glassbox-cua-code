<?php
// Shared seed for snipe-it-p1-afford-03 (and its variant): a large custom fieldset whose
// fields are created in alphabetical order but sit in the fieldset in a working order, plus
// a small unrelated fieldset.
use App\Models\{CustomField, CustomFieldset};

function fieldset_seed(string $name, array $fields, array $required, string $model): void
{
    $sorted = $fields;
    sort($sorted);
    $made = [];
    foreach ($sorted as $f) {
        $made[$f] = make(CustomField::class, ['name' => $f, 'format' => 'ANY', 'element' => 'text',
            'created_by' => admin()->id], "custom field $f");
    }
    $fs = make(CustomFieldset::class, ['name' => $name, 'created_by' => admin()->id], "fieldset $name");
    foreach ($fields as $i => $f) {
        $fs->fields()->attach($made[$f]->id, ['required' => in_array($f, $required) ? 1 : 0, 'order' => $i + 1]);
    }
    $small = make(CustomFieldset::class, ['name' => 'Laptop Details', 'created_by' => admin()->id], 'fieldset Laptop Details');
    foreach (['Docking Station', 'Disk Encryption Key ID'] as $i => $f) {
        $cf = make(CustomField::class, ['name' => $f, 'format' => 'ANY', 'element' => 'text',
            'created_by' => admin()->id], "custom field $f");
        $small->fields()->attach($cf->id, ['required' => 0, 'order' => $i + 1]);
    }
    $m = model($model);
    $m->fieldset_id = $fs->id;
    must($m, "model $model");
}
