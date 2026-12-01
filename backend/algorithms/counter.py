"""A tiny counter that algorithms update, so the Inspector can show real work done."""


class Counter:
    """Counts key comparisons made by a sort or search."""

    def __init__(self):
        self.comparisons = 0