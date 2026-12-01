import random
import unittest

from backend.structures.dynamic_array import DynamicArray


def filled(count):
    array = DynamicArray()
    for i in range(count):
        array.append(i)
    return array


class TestDynamicArray(unittest.TestCase):
    def test_new_array_is_empty(self):
        array = DynamicArray()
        self.assertEqual((len(array), array.capacity, array.resize_count), (0, 4, 0))
        self.assertEqual(array.to_list(), [])

    def test_invalid_capacity(self):
        with self.assertRaises(ValueError):
            DynamicArray(0)

    def test_append_and_get(self):
        array = filled(3)
        self.assertEqual([array[0], array[1], array[2]], [0, 1, 2])
        self.assertEqual(len(array), 3)

    def test_capacity_doubles_when_full(self):
        self.assertEqual((filled(4).capacity, filled(4).resize_count), (4, 0))
        self.assertEqual((filled(5).capacity, filled(5).resize_count), (8, 1))
        self.assertEqual(filled(8).capacity, 8)
        self.assertEqual((filled(9).capacity, filled(9).resize_count), (16, 2))

    def test_growth_keeps_order_and_values(self):
        self.assertEqual(filled(100).to_list(), list(range(100)))

    def test_insert_front_middle_end(self):
        array = filled(3)
        array.insert(0, "a")
        self.assertEqual(array.to_list(), ["a", 0, 1, 2])
        array.insert(2, "b")
        self.assertEqual(array.to_list(), ["a", 0, "b", 1, 2])
        array.insert(len(array), "c")
        self.assertEqual(array.to_list(), ["a", 0, "b", 1, 2, "c"])

    def test_insert_into_full_array_grows(self):
        array = filled(4)
        array.insert(1, "x")
        self.assertEqual(array.capacity, 8)
        self.assertEqual(array.to_list(), [0, "x", 1, 2, 3])

    def test_insert_invalid_index(self):
        array = filled(2)
        for bad in (-1, 3):
            with self.subTest(index=bad):
                with self.assertRaises(IndexError):
                    array.insert(bad, "x")
        array.insert(2, "ok")                    # end position is allowed
        self.assertEqual(array.to_list(), [0, 1, "ok"])

    def test_remove_first_middle_last(self):
        array = filled(5)
        self.assertEqual(array.remove_at(0), 0)
        self.assertEqual(array.to_list(), [1, 2, 3, 4])
        self.assertEqual(array.remove_at(1), 2)
        self.assertEqual(array.to_list(), [1, 3, 4])
        self.assertEqual(array.remove_at(2), 4)
        self.assertEqual(array.to_list(), [1, 3])

    def test_remove_clears_the_freed_slot(self):
        array = filled(3)
        array.remove_at(0)
        self.assertIsNone(array._slots[2])       # no stale reference left behind

    def test_remove_invalid_index(self):
        with self.assertRaises(IndexError):
            DynamicArray().remove_at(0)
        array = filled(2)
        for bad in (-1, 2):
            with self.subTest(index=bad):
                with self.assertRaises(IndexError):
                    array.remove_at(bad)

    def test_get_and_set_bounds(self):
        array = filled(2)
        for bad in (-1, 2, 5):
            with self.subTest(index=bad):
                with self.assertRaises(IndexError):
                    array[bad]
                with self.assertRaises(IndexError):
                    array[bad] = "x"

    def test_set_replaces_value(self):
        array = filled(3)
        array[1] = "x"
        self.assertEqual(array.to_list(), [0, "x", 2])

    def test_iteration_and_independent_copy(self):
        array = filled(3)
        self.assertEqual(list(array), [0, 1, 2])
        copy = array.to_list()
        copy.append(99)
        self.assertEqual(len(array), 3)

    def test_from_iterable(self):
        self.assertEqual(DynamicArray.from_iterable("abc").to_list(), ["a", "b", "c"])

    def test_can_store_none(self):
        array = DynamicArray()
        array.append(None)
        self.assertEqual((len(array), array[0]), (1, None))

    def test_capacity_never_shrinks(self):
        array = filled(9)
        for _ in range(9):
            array.remove_at(0)
        self.assertEqual((len(array), array.capacity), (0, 16))

    def test_matches_python_list_on_random_operations(self):
        random.seed(1)
        array, reference = DynamicArray(), []
        for step in range(500):
            action = random.choice(["append", "insert", "remove"])
            if action == "append":
                array.append(step)
                reference.append(step)
            elif action == "insert":
                index = random.randint(0, len(reference))
                array.insert(index, step)
                reference.insert(index, step)
            elif reference:
                index = random.randrange(len(reference))
                self.assertEqual(array.remove_at(index), reference.pop(index))
            self.assertEqual(array.to_list(), reference)


if __name__ == "__main__":
    unittest.main()