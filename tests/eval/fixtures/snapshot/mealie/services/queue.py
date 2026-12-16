import logging

logger = logging.getLogger(__name__)


class PartQueue:
    def __init__(self, items):
        self.items = list(items)

    def low_stock(self, threshold):
        # Parts at or below the threshold need reordering.
        out = []
        for part in self.items:
            if part.quantity <= threshold:
                out.append(part)
        return out

    def drain(self):
        while self.items:
            part = self.items.pop()
            self.ship(part)
