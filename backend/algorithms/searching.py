"""Linear search (any order) and binary search (sorted input) for date ranges."""
from backend.structures.dynamic_array import DynamicArray


def linear_search(items, predicate, counter=None):
    """Return a new DynamicArray of the items accepted by predicate, in original order.

    Time: O(n) in every case: each item is examined once. Extra space: O(k) for k matches.
    counter: optional Counter, +1 per item examined.
    """
    matches = DynamicArray()
    for item in items:
        if counter is not None:
            counter.comparisons += 1
        if predicate(item):
            matches.append(item)
    return matches


def keyword_search(tasks, query, counter=None):
    """Tasks whose title or subject contains the text, ignoring case. O(n).

    Raises ValueError if the text is blank.
    """
    needle = query.strip().casefold() if isinstance(query, str) else ""
    if not needle:
        raise ValueError("search text must not be empty")

    def matches(task):
        return needle in task.title.casefold() or needle in task.subject.casefold()

    return linear_search(tasks, matches, counter)


def lower_bound(items, target, key=None, counter=None):
    """Index of the first item whose key is >= target, or len(items) if none. O(log n).

    PRECONDITION: items are sorted ascending by key (not checked: that would cost O(n)).
    Invariant: every item before `low` has key < target; every item from `high`
    onward has key >= target.
    """
    key = key if key is not None else (lambda item: item)
    low, high = 0, len(items)
    while low < high:
        mid = (low + high) // 2
        if counter is not None:
            counter.comparisons += 1
        if key(items[mid]) < target:
            low = mid + 1
        else:
            high = mid
    return low


def upper_bound(items, target, key=None, counter=None):
    """Index of the first item whose key is > target, or len(items) if none. O(log n).

    Same loop as lower_bound; the only difference is `<=` instead of `<`.
    PRECONDITION: items are sorted ascending by key.
    """
    key = key if key is not None else (lambda item: item)
    low, high = 0, len(items)
    while low < high:
        mid = (low + high) // 2
        if counter is not None:
            counter.comparisons += 1
        if key(items[mid]) <= target:
            low = mid + 1
        else:
            high = mid
    return low


def date_range(items, start, end, key, counter=None):
    """New DynamicArray of items whose key is between start and end, both inclusive.

    Every item sharing the start or end date is included exactly once.
    Time: O(log n + k) for k results. Raises ValueError if start > end.
    PRECONDITION: items are sorted ascending by key.
    """
    if start > end:
        raise ValueError("start must not be after end")
    first = lower_bound(items, start, key, counter)
    stop = upper_bound(items, end, key, counter)
    result = DynamicArray()
    for i in range(first, stop):
        result.append(items[i])
    return result