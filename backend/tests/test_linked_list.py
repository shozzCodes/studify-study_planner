import random
import unittest

from backend.structures.linked_list import SinglyLinkedList


def build(*values):
    """Build a list whose front-to-back order is the order given."""
    chain = SinglyLinkedList()
    for value in reversed(values):
        chain.push_front(value)
    return chain


def equals(target):
    return lambda value: value == target


class TestSinglyLinkedList(unittest.TestCase):
    def test_new_list_is_empty(self):
        chain = SinglyLinkedList()
        self.assertEqual((len(chain), chain.to_list()), (0, []))

    def test_push_front_puts_newest_first(self):
        chain = SinglyLinkedList()
        for value in (1, 2, 3):
            chain.push_front(value)
        self.assertEqual(chain.to_list(), [3, 2, 1])
        self.assertEqual(len(chain), 3)

    def test_find_returns_first_match(self):
        chain = build(("a", 1), ("b", 2), ("a", 3))
        self.assertEqual(chain.find(lambda e: e[0] == "a"), ("a", 1))

    def test_find_returns_default_when_missing(self):
        chain = build(1, 2)
        self.assertIsNone(chain.find(equals(9)))
        self.assertEqual(chain.find(equals(9), default="none"), "none")

    def test_find_on_empty_list(self):
        self.assertIsNone(SinglyLinkedList().find(equals(1)))

    def test_remove_head(self):
        chain = build(1, 2, 3)
        self.assertEqual(chain.remove_first(equals(1)), 1)
        self.assertEqual(chain.to_list(), [2, 3])

    def test_remove_middle(self):
        chain = build(1, 2, 3)
        chain.remove_first(equals(2))
        self.assertEqual(chain.to_list(), [1, 3])

    def test_remove_tail(self):
        chain = build(1, 2, 3)
        chain.remove_first(equals(3))
        self.assertEqual(chain.to_list(), [1, 2])

    def test_remove_only_item(self):
        chain = build(7)
        chain.remove_first(equals(7))
        self.assertEqual((len(chain), chain.to_list()), (0, []))

    def test_remove_first_removes_only_one_duplicate(self):
        chain = build(5, 1, 5)
        chain.remove_first(equals(5))
        self.assertEqual(chain.to_list(), [1, 5])

    def test_remove_missing_raises(self):
        chain = build(1, 2)
        with self.assertRaises(LookupError):
            chain.remove_first(equals(9))
        self.assertEqual(chain.to_list(), [1, 2])

    def test_remove_from_empty_raises(self):
        with self.assertRaises(LookupError):
            SinglyLinkedList().remove_first(equals(1))

    def test_pop_last_returns_oldest(self):
        chain = build(1, 2, 3)
        self.assertEqual(chain.pop_last(), 3)
        self.assertEqual(chain.to_list(), [1, 2])

    def test_pop_last_single_item(self):
        chain = build(7)
        self.assertEqual(chain.pop_last(), 7)
        self.assertEqual((len(chain), chain.to_list()), (0, []))

    def test_pop_last_empty_raises(self):
        with self.assertRaises(IndexError):
            SinglyLinkedList().pop_last()

    def test_list_works_again_after_being_emptied(self):
        chain = build(1)
        chain.pop_last()
        chain.push_front(2)
        self.assertEqual(chain.to_list(), [2])

    def test_matches_python_list_on_random_operations(self):
        random.seed(2)
        chain, reference = SinglyLinkedList(), []
        for step in range(500):
            action = random.choice(["push", "remove", "pop_last"])
            if action == "push":
                value = random.randint(0, 9)
                chain.push_front(value)
                reference.insert(0, value)
            elif action == "remove":
                target = random.randint(0, 9)
                if target in reference:
                    self.assertEqual(chain.remove_first(equals(target)), target)
                    reference.remove(target)
                else:
                    with self.assertRaises(LookupError):
                        chain.remove_first(equals(target))
            elif reference:
                self.assertEqual(chain.pop_last(), reference.pop())
            self.assertEqual(chain.to_list(), reference)
            self.assertEqual(len(chain), len(reference))


if __name__ == "__main__":
    unittest.main()