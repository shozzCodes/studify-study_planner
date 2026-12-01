import math
import random
import unittest
from datetime import date

from backend.algorithms.counter import Counter
from backend.algorithms.searching import (date_range, keyword_search, linear_search,
                                          lower_bound, upper_bound)
from backend.models.task import Task
from backend.structures.dynamic_array import DynamicArray


def task(title="T", subject="S", day=1):
    return Task(user_id=1, title=title, subject=subject, deadline=date(2026, 12, day),
                priority=3, est_hours=1)


def deadline(t):
    return t.deadline


def day(n):
    return date(2026, 12, n)


class TestLinearSearch(unittest.TestCase):
    def test_returns_matches_in_original_order(self):
        result = linear_search([5, 2, 8, 2, 9], lambda x: x > 4)
        self.assertEqual(result.to_list(), [5, 8, 9])

    def test_no_match_returns_empty(self):
        self.assertEqual(linear_search([1, 2], lambda x: x > 5).to_list(), [])

    def test_counter_counts_every_item(self):
        counter = Counter()
        linear_search(list(range(10)), lambda x: x == 3, counter)
        self.assertEqual(counter.comparisons, 10)

    def test_empty_input(self):
        self.assertEqual(linear_search([], lambda x: True).to_list(), [])


class TestKeywordSearch(unittest.TestCase):
    def setUp(self):
        self.tasks = [task("Read Chapter 3", "Algebra"), task("Essay draft", "History"),
                      task("Algebra quiz", "Maths")]

    def titles(self, query):
        return [t.title for t in keyword_search(self.tasks, query)]

    def test_matches_title(self):
        self.assertEqual(self.titles("essay"), ["Essay draft"])

    def test_matches_subject(self):
        self.assertEqual(self.titles("history"), ["Essay draft"])

    def test_matches_title_or_subject_and_ignores_case(self):
        self.assertEqual(self.titles("ALGEBRA"), ["Read Chapter 3", "Algebra quiz"])

    def test_no_match(self):
        self.assertEqual(self.titles("chemistry"), [])

    def test_blank_query_raises(self):
        for query in ("", "   ", None):
            with self.subTest(query=query):
                with self.assertRaises(ValueError):
                    keyword_search(self.tasks, query)

    def test_counter_counts_every_task(self):
        counter = Counter()
        keyword_search(self.tasks, "essay", counter)
        self.assertEqual(counter.comparisons, 3)


class TestBounds(unittest.TestCase):
    DATA = [3, 5, 5, 5, 8, 9]

    def test_example_from_the_srs(self):
        self.assertEqual(lower_bound(self.DATA, 5), 1)
        self.assertEqual(upper_bound(self.DATA, 5), 4)
        self.assertEqual(lower_bound(self.DATA, 8), 4)
        self.assertEqual(upper_bound(self.DATA, 8), 5)

    def test_target_between_values(self):
        self.assertEqual((lower_bound(self.DATA, 6), upper_bound(self.DATA, 6)), (4, 4))

    def test_targets_outside_the_data(self):
        self.assertEqual((lower_bound(self.DATA, 1), upper_bound(self.DATA, 1)), (0, 0))
        self.assertEqual((lower_bound(self.DATA, 99), upper_bound(self.DATA, 99)), (6, 6))

    def test_empty_array(self):
        self.assertEqual((lower_bound([], 5), upper_bound([], 5)), (0, 0))

    def test_all_values_equal(self):
        data = DynamicArray.from_iterable([7] * 5)
        self.assertEqual((lower_bound(data, 7), upper_bound(data, 7)), (0, 5))
        self.assertEqual((lower_bound(data, 6), upper_bound(data, 6)), (0, 0))
        self.assertEqual((lower_bound(data, 8), upper_bound(data, 8)), (5, 5))

    def test_key_function(self):
        pairs = [("a", 1), ("b", 3), ("c", 3), ("d", 6)]
        self.assertEqual(lower_bound(pairs, 3, key=lambda p: p[1]), 1)
        self.assertEqual(upper_bound(pairs, 3, key=lambda p: p[1]), 3)

    def test_matches_brute_force_on_random_arrays(self):
        random.seed(7)
        for n in range(0, 30):
            data = sorted(random.randint(0, 9) for _ in range(n))
            for target in range(-1, 11):
                with self.subTest(n=n, target=target):
                    self.assertEqual(lower_bound(data, target),
                                     sum(1 for x in data if x < target))
                    self.assertEqual(upper_bound(data, target),
                                     sum(1 for x in data if x <= target))

    def test_comparisons_are_logarithmic(self):
        data = list(range(1000))
        limit = math.ceil(math.log2(len(data) + 1))
        for finder in (lower_bound, upper_bound):
            counter = Counter()
            finder(data, 617, counter=counter)
            with self.subTest(function=finder.__name__):
                self.assertLessEqual(counter.comparisons, limit)


class TestDateRange(unittest.TestCase):
    def setUp(self):
        # deadlines (day numbers): 3, 5, 5, 5, 8, 9, titled a to f
        self.tasks = [task(title, day=d) for title, d in
                      zip("abcdef", (3, 5, 5, 5, 8, 9))]

    def titles(self, start, end, counter=None):
        result = date_range(self.tasks, day(start), day(end), deadline, counter)
        return "".join(t.title for t in result)

    def test_example_from_the_srs(self):
        self.assertEqual(self.titles(5, 8), "bcde")          # three 5s and the 8

    def test_duplicates_at_the_start_are_all_included(self):
        self.assertEqual(self.titles(5, 5), "bcd")

    def test_single_day_at_both_ends(self):
        self.assertEqual(self.titles(3, 3), "a")
        self.assertEqual(self.titles(9, 9), "f")

    def test_whole_range(self):
        self.assertEqual(self.titles(1, 31), "abcdef")

    def test_ranges_with_no_tasks(self):
        for start, end in ((1, 2), (10, 20), (4, 4), (6, 7)):
            with self.subTest(start=start, end=end):
                self.assertEqual(self.titles(start, end), "")

    def test_range_that_starts_and_ends_in_gaps(self):
        self.assertEqual(self.titles(4, 6), "bcd")

    def test_empty_task_list(self):
        self.assertEqual(date_range([], day(1), day(9), deadline).to_list(), [])

    def test_start_after_end_raises(self):
        with self.assertRaises(ValueError):
            date_range(self.tasks, day(9), day(3), deadline)

    def test_result_is_a_new_array(self):
        result = date_range(self.tasks, day(1), day(31), deadline)
        self.assertEqual(len(result), 6)
        self.assertEqual(len(self.tasks), 6)

    def test_comparisons_stay_small(self):
        counter = Counter()
        self.titles(5, 8, counter)
        self.assertLessEqual(counter.comparisons, 2 * math.ceil(math.log2(7)))


if __name__ == "__main__":
    unittest.main()