import random
import unittest

from backend.structures.hash_table import HashTable, hash_key


class TestHashKey(unittest.TestCase):
    def test_known_values(self):
        self.assertEqual(hash_key(""), 5381)
        self.assertEqual(hash_key("a"), 5381 * 33 + 97)
        self.assertEqual(hash_key("math"), hash_key("math"))      # repeatable
        self.assertNotEqual(hash_key("math"), hash_key("amth"))   # order matters

    def test_integer_keys(self):
        self.assertEqual(hash_key(7), 7)
        self.assertEqual(hash_key(-1), 0xFFFFFFFF)                # never negative

    def test_unsupported_key_types(self):
        for key in (None, 1.5, True, (1,)):
            with self.subTest(key=key):
                with self.assertRaises(TypeError):
                    hash_key(key)
                with self.assertRaises(TypeError):
                    HashTable().put(key, 1)


class TestHashTable(unittest.TestCase):
    def test_new_table_is_empty(self):
        table = HashTable()
        self.assertEqual((len(table), table.capacity), (0, 8))

    def test_invalid_capacity(self):
        with self.assertRaises(ValueError):
            HashTable(0)

    def test_put_and_get(self):
        table = HashTable()
        table.put(1, "one")
        table.put("two", 2)
        self.assertEqual((table.get(1), table.get("two"), len(table)), ("one", 2, 2))

    def test_put_existing_key_updates_value(self):
        table = HashTable()
        table.put("a", 1)
        table.put("a", 2)
        self.assertEqual((len(table), table.get("a")), (1, 2))
        self.assertEqual(table.bucket_snapshot().count(["a"]), 1)

    def test_get_missing_returns_default(self):
        table = HashTable()
        self.assertIsNone(table.get(5))
        self.assertEqual(table.get(5, "none"), "none")

    def test_getitem_missing_raises(self):
        with self.assertRaises(KeyError):
            HashTable()[5]

    def test_contains(self):
        table = HashTable()
        table.put(3, None)                       # a stored None still counts
        self.assertIn(3, table)
        self.assertNotIn(4, table)

    def test_string_and_int_keys_are_distinct(self):
        table = HashTable()
        table.put(1, "int")
        table.put("1", "str")
        self.assertEqual((table.get(1), table.get("1"), len(table)), ("int", "str", 2))

    def test_keys_are_case_sensitive(self):
        table = HashTable()
        table.put("Math", 1)
        self.assertNotIn("math", table)

    def test_remove(self):
        table = HashTable()
        table.put(1, "a")
        self.assertEqual(table.remove(1), "a")
        self.assertEqual((len(table), 1 in table), (0, False))

    def test_remove_missing_raises(self):
        with self.assertRaises(KeyError):
            HashTable().remove(1)

    def test_removing_last_entry_frees_the_bucket(self):
        table = HashTable()
        table.put(1, "a")
        table.remove(1)
        self.assertEqual(table.bucket_snapshot(), [[] for _ in range(8)])

    def test_collisions_form_a_chain(self):
        table = HashTable()
        for key in (1, 9, 17):                   # all map to bucket 1 when capacity is 8
            table.put(key, str(key))
        self.assertEqual(table.bucket_snapshot()[1], [17, 9, 1])
        self.assertEqual([table.get(k) for k in (1, 9, 17)], ["1", "9", "17"])

    def test_remove_from_middle_of_chain(self):
        table = HashTable()
        for key in (1, 9, 17):
            table.put(key, key)
        table.remove(9)
        self.assertEqual(table.bucket_snapshot()[1], [17, 1])
        self.assertEqual((table.get(1), table.get(17), len(table)), (1, 17, 2))

    def test_lookup_steps(self):
        table = HashTable()
        for key in (1, 9, 17):
            table.put(key, key)                  # chain is [17, 9, 1]
        for key, steps in ((17, 1), (9, 2), (1, 3), (25, 3), (2, 0)):
            with self.subTest(key=key):
                table.get(key)
                self.assertEqual(table.last_lookup_steps, steps)

    def test_resize_at_load_factor(self):
        table = HashTable()
        for i in range(6):
            table.put(i, i)
        self.assertEqual((table.capacity, table.stats()["resize_count"]), (8, 0))
        table.put(6, 6)                          # 7 > 0.75 * 8
        self.assertEqual((table.capacity, table.stats()["resize_count"]), (16, 1))
        self.assertEqual([table.get(i) for i in range(7)], list(range(7)))

    def test_all_entries_survive_many_resizes(self):
        table = HashTable()
        for i in range(1000):
            table.put(i, i * 2)
            table.put("s" + str(i), i)
        self.assertEqual(len(table), 2000)
        self.assertTrue(all(table.get(i) == i * 2 for i in range(1000)))
        self.assertTrue(all(table.get("s" + str(i)) == i for i in range(1000)))
        self.assertLessEqual(table.load_factor, 0.75)

    def test_tiny_capacity_works(self):
        table = HashTable(1)
        for i in range(20):
            table.put(i, i)
        self.assertEqual([table.get(i) for i in range(20)], list(range(20)))

    def test_items_keys_values(self):
        table = HashTable()
        for i in (1, 2, 3):
            table.put(i, i * 10)
        self.assertEqual(sorted(table.items()), [(1, 10), (2, 20), (3, 30)])
        self.assertEqual(sorted(table.keys()), [1, 2, 3])
        self.assertEqual(sorted(table.values()), [10, 20, 30])

    def test_stats(self):
        table = HashTable()
        for key in (1, 9, 17):
            table.put(key, key)
        self.assertEqual(table.stats(), {"size": 3, "capacity": 8, "load_factor": 0.375,
                                         "resize_count": 0, "longest_chain": 3,
                                         "empty_buckets": 7})

    def test_matches_dict_on_random_operations(self):
        random.seed(3)
        table, reference = HashTable(), {}
        keys = list(range(60)) + ["k" + str(i) for i in range(20)]
        for step in range(2000):
            key = random.choice(keys)
            action = random.choice(["put", "remove", "get"])
            if action == "put":
                table.put(key, step)
                reference[key] = step
            elif action == "remove":
                if key in reference:
                    self.assertEqual(table.remove(key), reference.pop(key))
                else:
                    with self.assertRaises(KeyError):
                        table.remove(key)
            else:
                self.assertEqual(table.get(key), reference.get(key))
            self.assertEqual(len(table), len(reference))
        self.assertEqual(dict(table.items()), reference)


if __name__ == "__main__":
    unittest.main()