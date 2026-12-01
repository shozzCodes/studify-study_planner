"""Merge sort (stable, O(n log n)) and multi-key sorting built on it."""
from backend.structures.dynamic_array import DynamicArray


def merge_sort(items, key=None, reverse=False, counter=None):
    """Return a NEW DynamicArray with the items sorted. The input is not changed.

    key:     function giving the value to sort by (default: the item itself).
    reverse: True for descending order. Ties still keep their original order.
    counter: optional Counter; its .comparisons grows by one per key comparison.

    Time: O(n log n) in every case. Extra space: O(n) for the buffer plus
    O(log n) for the recursion. Stable.
    """
    key = key if key is not None else (lambda item: item)
    work = DynamicArray.from_iterable(items)         # copy, so the input is untouched
    if len(work) < 2:
        return work
    buffer = DynamicArray.from_iterable(work)        # scratch space for merging
    _sort(work, buffer, 0, len(work), key, reverse, counter)
    return work


def multi_sort(items, criteria, counter=None):
    """Sort by several keys. criteria is a list of (key, reverse), most important first.

    Applies one stable sort per criterion, from the least to the most important, so
    ties on an important key keep the order given by the less important ones.
    Time: O(c * n log n) for c criteria.
    """
    result = DynamicArray.from_iterable(items)
    for key, reverse in reversed(criteria):
        result = merge_sort(result, key=key, reverse=reverse, counter=counter)
    return result


def _sort(work, buffer, low, high, key, reverse, counter):
    """Sort work[low:high] in place."""
    if high - low < 2:
        return
    mid = (low + high) // 2
    _sort(work, buffer, low, mid, key, reverse, counter)
    _sort(work, buffer, mid, high, key, reverse, counter)
    _merge(work, buffer, low, mid, high, key, reverse, counter)


def _merge(work, buffer, low, mid, high, key, reverse, counter):
    """Merge the sorted runs work[low:mid] and work[mid:high]."""
    i, j, k = low, mid, low
    while i < mid and j < high:
        if counter is not None:
            counter.comparisons += 1
        left_key, right_key = key(work[i]), key(work[j])
        # Take from the right run only if strictly "before" the left item.
        # Ties take the left item, which keeps the sort stable.
        take_right = right_key > left_key if reverse else right_key < left_key
        if take_right:
            buffer[k] = work[j]
            j += 1
        else:
            buffer[k] = work[i]
            i += 1
        k += 1
    while i < mid:                                   # leftovers from the left run
        buffer[k] = work[i]
        i += 1
        k += 1
    while j < high:                                  # leftovers from the right run
        buffer[k] = work[j]
        j += 1
        k += 1
    for p in range(low, high):                       # copy the merged run back
        work[p] = buffer[p]