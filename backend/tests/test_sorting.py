import math
import random
import unittest
from datetime import date

from backend.algorithms.counter import Counter
from backend.algorithms.sorting import merge_sort, multi_sort
from backend.models.task import Task
from backend.structures.dynamic_array import DynamicArray


def task(title, day, priority):
    return Task(user_id=1, title=title, subject="S", deadline=date(2026, 12, day),
                priority=priority, est_hours=1)


class TestMergeSort(unittest.TestCase):
    def test_empty_and_single(self):
        self.assertEqual(merge_sort([]).to_list(), [])
        self.assertEqual(merge_sort([7]).to_list(), [7])

    def test_two_items_both_orders(self):
        self.assertEqual(merge_sort([2, 1]).to_list(), [1, 2])
        self.assertEqual(merge_sort([1, 2]).to_list(), [1, 2])

    def test_sorted_reversed_and_all_equal_input(self):
        cases = [list(range(20)), list(range(20, 0, -1)), [5] * 10]
        for data in cases:
            with self.subTest(data=data[:3]):
                self.assertEqual(merge_sort(data).to_list(), sorted(data))

    def test_odd_length_and_duplicates(self):
        data = [5, 3, 5, 1, 3, 9, 1]
        self.assertEqual(merge_sort(data).to_list(), [1, 1, 3, 3, 5, 5, 9])

    def test_input_is_not_modified(self):
        original = DynamicArray.from_iterable([3, 1, 2])
        result = merge_sort(original)
        self.assertEqual(original.to_list(), [3, 1, 2])
        self.assertIsNot(result, original)

    def test_accepts_plain_list(self):
        self.assertEqual(merge_sort([3, 1, 2]).to_list(), [1, 2, 3])

    def test_key_function(self):
        words = ["pear", "fig", "banana", "kiwi"]
        self.assertEqual(merge_sort(words, key=len).to_list(),
                         ["fig", "pear", "kiwi", "banana"])

    def test_descending(self):
        self.assertEqual(merge_sort([2, 9, 4], reverse=True).to_list(), [9, 4, 2])

    def test_stability_ascending(self):
        data = [("a", 2), ("b", 1), ("c", 2), ("d", 1)]
        result = merge_sort(data, key=lambda pair: pair[1]).to_list()
        self.assertEqual(result, [("b", 1), ("d", 1), ("a", 2), ("c", 2)])

    def test_stability_descending(self):
        data = [("a", 2), ("b", 1), ("c", 2), ("d", 1)]
        result = merge_sort(data, key=lambda pair: pair[1], reverse=True).to_list()
        self.assertEqual(result, [("a", 2), ("c", 2), ("b", 1), ("d", 1)])

    def test_multi_sort_gives_study_next_order(self):
        tasks = [task("a", 5, 2), task("b", 3, 5), task("c", 5, 4),
                 task("d", 3, 5), task("e", 5, 2), task("f", 1, 1)]
        criteria = [(lambda t: t.deadline, False), (lambda t: t.priority, True)]
        result = multi_sort(tasks, criteria)
        self.assertEqual([t.title for t in result], ["f", "b", "d", "c", "a", "e"])

    def test_multi_sort_without_criteria_returns_a_copy(self):
        original = DynamicArray.from_iterable([3, 1, 2])
        result = multi_sort(original, [])
        self.assertEqual(result.to_list(), [3, 1, 2])
        self.assertIsNot(result, original)

    def test_comparison_counts(self):
        for data, expected in (([1], 0), ([2, 1], 1), (list(range(8)), 12)):
            with self.subTest(n=len(data)):
                counter = Counter()
                merge_sort(data, counter=counter)
                self.assertEqual(counter.comparisons, expected)

    def test_comparisons_stay_within_n_log_n(self):
        random.seed(5)
        for n in (10, 100, 1000):
            data = [random.randint(0, 50) for _ in range(n)]
            counter = Counter()
            merge_sort(data, counter=counter)
            with self.subTest(n=n):
                self.assertLessEqual(counter.comparisons, n * math.ceil(math.log2(n)))

    def test_matches_python_sorted_on_random_input(self):
        random.seed(6)
        for n in (0, 1, 2, 3, 10, 50, 200):
            data = [(random.randint(0, 9), i) for i in range(n)]   # i tracks original order
            for reverse in (False, True):
                with self.subTest(n=n, reverse=reverse):
                    expected = sorted(data, key=lambda pair: pair[0], reverse=reverse)
                    result = merge_sort(data, key=lambda pair: pair[0], reverse=reverse)
                    self.assertEqual(result.to_list(), expected)


if __name__ == "__main__":
    unittest.main()