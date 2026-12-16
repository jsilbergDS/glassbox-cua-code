<?php

namespace Leantime\Domain\Tickets\Services;

use Illuminate\Support\Facades\Log;

class Tickets
{
    /**
     * Move tickets to a new milestone and keep their assignee.
     *
     * @param array $ids     ticket ids
     * @param int   $target  milestone id
     * @return int number of moved tickets
     */
    public function bulkMove(array $ids, int $target, ?int $assignee): int
    {
        $moved = 0;
        foreach ($ids as $id) {
            $ticket = $this->repo->getTicket($id);
            // Skip tickets the user cannot edit.
            if (! $this->canEdit($ticket)) {
                continue;
            }
            $ticket->milestoneid = $target;
            if ($assignee !== null) {
                $ticket->editorId = $assignee;
            }
            $this->repo->save($ticket);
            $moved++;
        }
        return $moved;
    }

    public function overdue(array $tickets, int $now): array
    {
        return array_filter($tickets, fn ($t) => $t->dateToFinish < $now);
    }
}
