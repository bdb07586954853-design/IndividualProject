import unittest

from supermarket.sorting import quick_sort


class TestQuickSort(unittest.TestCase):
    def test_sorts_without_changing_the_input(self):
        values = [6, 1, 4, 1, 9, -2, 6]
        self.assertEqual(quick_sort(values), [-2, 1, 1, 4, 6, 6, 9])
        self.assertEqual(values, [6, 1, 4, 1, 9, -2, 6])

    def test_empty_singleton_equal_and_reverse_order(self):
        for values in ([], [1], [7] * 1500, list(range(1500, -1, -1))):
            with self.subTest(size=len(values)):
                self.assertEqual(quick_sort(values), sorted(values))

    def test_supports_weight_then_label_ranking(self):
        values = [("milk", 2), ("bread", 2), ("apples", 5)]
        self.assertEqual(quick_sort(values, key=lambda row: (-row[1], row[0])),
                         [("apples", 5), ("bread", 2), ("milk", 2)])
