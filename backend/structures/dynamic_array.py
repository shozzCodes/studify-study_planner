"""Dynamic array built on a fixed-size block of slots.

The Python list inside is used only as a fixed block: we read and write slots by
index and never call its own append/insert/pop. Growth and shifting are ours.
"""

MIN_CAPACITY = 4


class DynamicArray:
    """Growable array. Capacity doubles when full and never shrinks.

    Space: O(capacity), which is at most about 2x the number of items.
    """

    def __init__(self, capacity=MIN_CAPACITY):
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        self._slots = [None] * capacity
        self._size = 0
        self._resize_count = 0

    @classmethod
    def from_iterable(cls, items):
        """Build an array from any iterable. O(n)."""
        array = cls()
        for item in items:
            array.append(item)
        return array

    @property
    def size(self):
        return self._size

    @property
    def capacity(self):
        return len(self._slots)

    @property
    def resize_count(self):
        """How many times the array has grown (shown in the Inspector)."""
        return self._resize_count

    def __len__(self):
        return self._size

    def __getitem__(self, index):
        """Read item at index. O(1). Raises IndexError outside 0..size-1."""
        self._check_index(index, self._size)
        return self._slots[index]

    def __setitem__(self, index, value):
        """Replace item at index. O(1). Raises IndexError outside 0..size-1."""
        self._check_index(index, self._size)
        self._slots[index] = value

    def append(self, value):
        """Add at the end. Amortized O(1); O(n) in the worst case (a resize)."""
        if self._size == self.capacity:
            self._grow()
        self._slots[self._size] = value
        self._size += 1

    def insert(self, index, value):
        """Insert so the value ends up at index. O(n): later items shift right."""
        if not 0 <= index <= self._size:
            raise IndexError(f"insert index {index} out of range 0..{self._size}")
        if self._size == self.capacity:
            self._grow()
        for i in range(self._size, index, -1):
            self._slots[i] = self._slots[i - 1]
        self._slots[index] = value
        self._size += 1

    def remove_at(self, index):
        """Remove and return the item at index. O(n): later items shift left."""
        self._check_index(index, self._size)
        removed = self._slots[index]
        for i in range(index, self._size - 1):
            self._slots[i] = self._slots[i + 1]
        self._slots[self._size - 1] = None      # drop the stale reference
        self._size -= 1
        return removed

    def __iter__(self):
        """Visit items in order. O(n). Do not change the array while iterating."""
        for i in range(self._size):
            yield self._slots[i]

    def to_list(self):
        """Return the items as a new Python list. O(n)."""
        return [self._slots[i] for i in range(self._size)]

    def __repr__(self):
        return f"DynamicArray({self.to_list()})"

    def _grow(self):
        """Double the capacity and copy the items over. O(n)."""
        bigger = [None] * (self.capacity * 2)
        for i in range(self._size):
            bigger[i] = self._slots[i]
        self._slots = bigger
        self._resize_count += 1

    @staticmethod
    def _check_index(index, upper):
        if not 0 <= index < upper:
            raise IndexError(f"index {index} out of range 0..{upper - 1}")