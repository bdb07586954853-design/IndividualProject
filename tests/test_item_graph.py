from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from supermarket.basket_repository import BasketRepository
from supermarket.database import DatabaseManager
from supermarket.item_graph import ItemGraph, build_item_graph


class TestItemGraph(unittest.TestCase):
    def test_adjacency_contains_symmetric_weights_and_single_item_nodes(self):
        graph = ItemGraph()
        graph.add_basket(["bread", "milk", "milk", "apples"])
        graph.add_basket(["milk", "bread"])
        graph.add_basket(["tea"])
        graph.add_basket([])
        self.assertEqual(graph.adjacency, {
            "apples": {"bread": 1, "milk": 1},
            "bread": {"apples": 1, "milk": 2},
            "milk": {"apples": 1, "bread": 2},
            "tea": {},
        })

    def test_recommendations_and_pairs_are_ranked_with_deterministic_ties(self):
        graph = ItemGraph()
        graph.add_basket(["milk", "bread"])
        graph.add_basket(["milk", "apple"])
        graph.add_basket(["milk", "yoghurt"])
        graph.add_basket(["yoghurt", "milk"])
        self.assertEqual(graph.recommend(" MILK ", 2), [
            {"description": "yoghurt", "shared_baskets": 2},
            {"description": "apple", "shared_baskets": 1},
        ])
        self.assertEqual(graph.common_pairs(4), [
            {"item_a": "milk", "item_b": "yoghurt", "shared_baskets": 2},
            {"item_a": "apple", "item_b": "milk", "shared_baskets": 1},
            {"item_a": "bread", "item_b": "milk", "shared_baskets": 1},
        ])

    def test_empty_unknown_and_top_k_boundaries(self):
        graph = ItemGraph()
        self.assertEqual(graph.common_pairs(), [])
        graph.add_basket(["bread", "milk"])
        graph.add_basket(["tea"])
        self.assertEqual(graph.recommend("coffee"), [])
        self.assertEqual(graph.recommend("tea"), [])
        self.assertEqual(graph.recommend("bread", 0), [])
        self.assertEqual(graph.common_pairs(0), [])
        with self.assertRaises(ValueError):
            graph.recommend("milk", -1)
        with self.assertRaises(ValueError):
            graph.common_pairs(0.5)

    def test_rebuilding_after_crud_uses_current_baskets_and_item_names(self):
        with TemporaryDirectory(dir=".") as temp:
            database = DatabaseManager(Path(temp) / "graph.sqlite3")
            database.initialise()
            repo = BasketRepository(database)
            repo.add_member(5)
            basket = repo.add_basket(5, "2015-07-01")
            bread = repo.add_item("bread")
            milk = repo.add_item("milk")
            repo.add_basket_item(basket, bread, 5)
            repo.add_basket_item(basket, milk, 3)
            filters = {"member_number": 5, "item_description": "milk", "min_size": 2}
            self.assertEqual(build_item_graph(repo, **filters).recommend("milk"), [
                {"description": "bread", "shared_baskets": 1},
            ])

            repo.update_item(bread, "rolls")
            repo.update_basket_item(basket, milk, 8)
            self.assertEqual(build_item_graph(repo, **filters).recommend("milk"), [
                {"description": "rolls", "shared_baskets": 1},
            ])
            repo.delete_basket_item(basket, bread)
            self.assertEqual(build_item_graph(repo, **filters).recommend("milk"), [])
