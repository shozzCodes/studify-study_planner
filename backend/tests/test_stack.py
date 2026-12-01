import random
import unittest

from backend.structures.stack import Stack


class TestStack(unittest.TestCase):
    def test_new_stack_is_empty(self):
        stack = Stack()
        self.assertEqual((len(stack), stack.is_empty()), (0, True))

    def test_pop_returns_items_in_reverse_order(self):
        stack = Stack()
        for item in (1, 2, 3):
            stack.push(item)
        self.assertEqual([stack.pop(), stack.pop(), stack.pop()], [3, 2, 1])
        self.assertTrue(stack.is_empty())

    def test_peek_does_not_remove(self):
        stack = Stack()
        stack.push("a")
        stack.push("b")
        self.assertEqual((stack.peek(), stack.peek(), len(stack)), ("b", "b", 2))

    def test_pop_on_empty_raises(self):
        with self.assertRaises(IndexError):
            Stack().pop()

    def test_peek_on_empty_raises(self):
        with self.assertRaises(IndexError):
            Stack().peek()

    def test_len_tracks_pushes_and_pops(self):
        stack = Stack()
        stack.push(1)
        stack.push(2)
        self.assertEqual(len(stack), 2)
        stack.pop()
        self.assertEqual(len(stack), 1)

    def test_can_store_none_and_duplicates(self):
        stack = Stack()
        for item in (None, 5, 5):
            stack.push(item)
        self.assertEqual([stack.pop(), stack.pop(), stack.pop()], [5, 5, None])

    def test_clear(self):
        stack = Stack()
        for item in range(10):
            stack.push(item)
        stack.clear()
        self.assertEqual((len(stack), stack.is_empty()), (0, True))
        stack.push("new")                          # still usable afterwards
        self.assertEqual(stack.pop(), "new")

    def test_snapshot_is_top_first_and_independent(self):
        stack = Stack()
        for item in (1, 2, 3):
            stack.push(item)
        shot = stack.snapshot()
        self.assertEqual(shot, [3, 2, 1])
        shot.append(99)
        self.assertEqual((len(stack), stack.peek()), (3, 3))

    def test_survives_growth(self):
        stack = Stack()
        for i in range(1000):
            stack.push(i)
        self.assertEqual([stack.pop() for _ in range(1000)], list(range(999, -1, -1)))

    def test_two_stacks_model_undo_and_redo(self):
        undo, redo = Stack(), Stack()
        for action in ("add", "edit", "delete"):
            undo.push(action)                      # new actions go on the undo stack
        redo.push(undo.pop())                      # undo: move top across
        self.assertEqual((undo.snapshot(), redo.snapshot()), (["edit", "add"], ["delete"]))
        undo.push(redo.pop())                      # redo: move it back
        self.assertEqual((undo.snapshot(), len(redo)), (["delete", "edit", "add"], 0))
        redo.push("x")                             # a new action clears redo
        redo.clear()
        self.assertTrue(redo.is_empty())

    def test_matches_python_list_on_random_operations(self):
        random.seed(4)
        stack, reference = Stack(), []
        for step in range(1000):
            if reference and random.random() < 0.45:
                self.assertEqual(stack.pop(), reference.pop())
            else:
                stack.push(step)
                reference.append(step)
            self.assertEqual(len(stack), len(reference))
            if reference:
                self.assertEqual(stack.peek(), reference[-1])


if __name__ == "__main__":
    unittest.main()