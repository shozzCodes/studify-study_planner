"""Hash table with separate chaining, built from DynamicArray and SinglyLinkedList."""
from backend.structures.dynamic_array import DynamicArray
from backend.structures.linked_list import SinglyLinkedList

INITIAL_CAPACITY = 8
MAX_LOAD_FACTOR = 0.75
_MASK = 0xFFFFFFFF          # keep hashes within 32 bits


def hash_key(key):
    """Hash an int or str key to a non-negative 32-bit number. O(length of key).

    Strings use the djb2 method: h = h * 33 + character code. The result is the
    same on every run, unlike Python's built-in hash for strings.
    """
    if isinstance(key, bool) or not isinstance(key, (int, str)):
        raise TypeError("keys must be int or str")
    if isinstance(key, int):
        return key & _MASK
    h = 5381
    for ch in key:
        h = (h * 33 + ord(ch)) & _MASK
    return h


class _Entry:
    __slots__ = ("key", "value")

    def __init__(self, key, value):
        self.key = key
        self.value = value


class HashTable:
    """Hash table. Space: O(n + capacity).

    put/get/remove: average O(1), worst case O(n) if all keys collide.
    Resize doubles the capacity when size/capacity exceeds 0.75 (amortized O(1)).
    """

    def __init__(self, capacity=INITIAL_CAPACITY):
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        self._buckets = self._make_buckets(capacity)
        self._size = 0
        self._resize_count = 0
        self.last_lookup_steps = 0      # entries examined by the latest lookup

    @staticmethod
    def _make_buckets(capacity):
        buckets = DynamicArray(capacity)
        for _ in range(capacity):
            buckets.append(None)        # a chain is created only when needed
        return buckets

    @property
    def capacity(self):
        return len(self._buckets)

    @property
    def load_factor(self):
        return self._size / self.capacity

    def __len__(self):
        return self._size

    def put(self, key, value):
        """Insert a key, or update its value if it exists. Average O(1)."""
        index, entry = self._locate(key)
        if entry is not None:
            entry.value = value
            return
        chain = self._buckets[index]
        if chain is None:
            chain = SinglyLinkedList()
            self._buckets[index] = chain
        chain.push_front(_Entry(key, value))
        self._size += 1
        if self._size > MAX_LOAD_FACTOR * self.capacity:
            self._grow()

    def get(self, key, default=None):
        """Return the value for key, or default if absent. Average O(1)."""
        _, entry = self._locate(key)
        return default if entry is None else entry.value

    def __getitem__(self, key):
        _, entry = self._locate(key)
        if entry is None:
            raise KeyError(key)
        return entry.value

    def __contains__(self, key):
        return self._locate(key)[1] is not None

    def remove(self, key):
        """Remove a key and return its value. Raises KeyError if absent. Average O(1)."""
        index, entry = self._locate(key)
        if entry is None:
            raise KeyError(key)
        chain = self._buckets[index]
        chain.remove_first(lambda e: e.key == key)
        if len(chain) == 0:
            self._buckets[index] = None
        self._size -= 1
        return entry.value

    def items(self):
        """Yield (key, value) pairs in bucket order. O(n + capacity)."""
        for chain in self._buckets:
            if chain is not None:
                for entry in chain:
                    yield entry.key, entry.value

    def keys(self):
        for key, _ in self.items():
            yield key

    def values(self):
        for _, value in self.items():
            yield value

    def stats(self):
        """Summary for the DSA Inspector. O(capacity)."""
        longest = 0
        empty = 0
        for chain in self._buckets:
            if chain is None:
                empty += 1
            else:
                longest = max(longest, len(chain))
        return {"size": self._size, "capacity": self.capacity,
                "load_factor": self.load_factor, "resize_count": self._resize_count,
                "longest_chain": longest, "empty_buckets": empty}

    def bucket_snapshot(self):
        """Keys in each bucket, front of chain first (for the Inspector). O(n + capacity)."""
        return [[] if chain is None else [entry.key for entry in chain]
                for chain in self._buckets]

    def _locate(self, key):
        """Return (bucket index, matching entry or None); record the steps taken."""
        index = hash_key(key) % self.capacity
        chain = self._buckets[index]
        steps = 0
        found = None
        if chain is not None:
            def matches(entry):
                nonlocal steps
                steps += 1
                return entry.key == key
            found = chain.find(matches)
        self.last_lookup_steps = steps
        return index, found

    def _grow(self):
        """Double the capacity and rehash every entry. O(n)."""
        new_capacity = self.capacity * 2
        new_buckets = self._make_buckets(new_capacity)
        for chain in self._buckets:
            if chain is not None:
                for entry in chain:
                    index = hash_key(entry.key) % new_capacity
                    target = new_buckets[index]
                    if target is None:
                        target = SinglyLinkedList()
                        new_buckets[index] = target
                    target.push_front(entry)
        self._buckets = new_buckets
        self._resize_count += 1