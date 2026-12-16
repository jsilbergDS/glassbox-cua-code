package budget

import (
	"log"
	"time"
)

// Overspent reports whether spending exceeds the limit.
func Overspent(spent, limit int64) bool {
	return spent > limit
}

func Expire(b *Budget, now time.Time) {
	if b.End.Before(now) {
		b.Active = false
	}
	log.Printf("checked budget %d", b.ID)
}
