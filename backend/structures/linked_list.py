"""Singly linked list: a chain of nodes with a head pointer and a size counter."""


class _Node:
    __slots__ = ("value", "next")

    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node


class SinglyLinkedList:
    """Singly linked list. Space: O(n), one node per item.

    Used as the collision chain in the hash table and as the activity log.
    """

    def __init__(self):
        self._head = None
        self._size = 0

    def __len__(self):
        """Number of items. O(1)."""
        return self._size

    def push_front(self, value):
        """Add at the front. O(1)."""
        self._head = _Node(value, self._head)
        self._size += 1

    def find(self, predicate, default=None):
        """Return the first value for which predicate(value) is true. O(n)."""
        node = self._head
        while node is not None:
            if predicate(node.value):
                return node.value
            node = node.next
        return default

    def remove_first(self, predicate):
        """Remove and return the first matching value. O(n).

        Raises LookupError if nothing matches.
        """
        previous = None
        node = self._head
        while node is not None:
            if predicate(node.value):
                if previous is None:
                    self._head = node.next          # removing the first node
                else:
                    previous.next = node.next       # skip over the node
                self._size -= 1
                return node.value
            previous, node = node, node.next
        raise LookupError("no item matches")

    def pop_last(self):
        """Remove and return the last (oldest) item. O(n): must walk to the end.

        Raises IndexError if the list is empty.
        """
        if self._head is None:
            raise IndexError("pop from empty list")
        if self._head.next is None:
            value = self._head.value
            self._head = None
        else:
            previous = self._head
            while previous.next.next is not None:
                previous = previous.next
            value = previous.next.value
            previous.next = None
        self._size -= 1
        return value

    def __iter__(self):
        """Visit values from front to back. O(n). Do not change the list while iterating."""
        node = self._head
        while node is not None:
            yield node.value
            node = node.next

    def to_list(self):
        """Return the values as a new Python list. O(n)."""
        return list(self)

    def __repr__(self):
        return f"SinglyLinkedList({self.to_list()})"