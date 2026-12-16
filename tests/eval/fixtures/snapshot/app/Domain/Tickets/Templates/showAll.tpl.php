<?php
    $tickets = $tpl->get('tickets');
?>
<div class="ticket-list">
    <!-- one row per ticket -->
    <?php foreach ($tickets as $t) { ?>
        <div class="row"><?php echo $tpl->escape($t->headline); ?></div>
    <?php } ?>
    <button id="bulk-move" title="Move selected">Move</button>
</div>
