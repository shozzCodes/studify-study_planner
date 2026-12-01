"""Stack (last in, first out) built on DynamicArray. The top is the end of the array."""
from backend.structures.dynamic_array import DynamicArray


class Stack:
    """Stack. Space: O(n).

    push: amortized O(1). pop, peek, len, clear: O(1).
    Used for undo and redo history.
    """

    def __init__(self):
        self._items = DynamicArray()

    def __len__(self):
        return len(self._items)

    def is_empty(self):
        return len(self._items) == 0

    def push(self, item):
        """Put an item on top. Amortized O(1)."""
        self._items.append(item)

    def pop(self):
        """Remove and return the top item. O(1). Raises IndexError if empty."""
        if self.is_empty():
            raise IndexError("pop from empty stack")
        return self._items.remove_at(len(self._items) - 1)

    def peek(self):
        """Return the top item without removing it. O(1). Raises IndexError if empty."""
        if self.is_empty():
            raise IndexError("peek at empty stack")
        return self._items[len(self._items) - 1]

    def clear(self):
        """Remove everything. O(1)."""
        self._items = DynamicArray()

    def snapshot(self):
        """Return a new list of the items, top first (for the Inspector). O(n)."""
        return list(reversed(self._items.to_list()))

    def __repr__(self):
        return f"Stack(top first: {self.snapshot()})"