from supermarket.basket_repository import BasketRepository
from supermarket.data_cleaner import normalise_item_name
from supermarket.sorting import quick_sort


def validate_top_k(top_k: int):
    if type(top_k) is not int or top_k < 0:
        raise ValueError("Top K must be a non-negative integer.")


class ItemGraph:
    def __init__(self):
        self.adjacency: dict[str, dict[str, int]] = {}

    def add_basket(self, items):
        # A pair contributes one point per basket. / 每个商品对在一篮中计一次。
        unique_items = list(dict.fromkeys(items))
        for index, item in enumerate(unique_items):
            neighbours = self.adjacency.setdefault(item, {})
            for other in unique_items[index + 1:]:
                weight = neighbours.get(other, 0) + 1
                neighbours[other] = weight
                self.adjacency.setdefault(other, {})[item] = weight

    def recommend(self, item: str, top_k: int = 5):
        validate_top_k(top_k)
        neighbours = self.adjacency.get(normalise_item_name(item), {})
        ordered = quick_sort(neighbours.items(), key=lambda row: (-row[1], row[0]))
        return [
            {"description": description, "shared_baskets": weight}
            for description, weight in ordered[:top_k]
        ]

    def common_pairs(self, top_k: int = 10):
        validate_top_k(top_k)
        edges = [
            (first, second, weight)
            for first, neighbours in self.adjacency.items()
            for second, weight in neighbours.items()
            if first < second
        ]
        ordered = quick_sort(edges, key=lambda row: (-row[2], row[0], row[1]))
        return [
            {"item_a": first, "item_b": second, "shared_baskets": weight}
            for first, second, weight in ordered[:top_k]
        ]


def build_item_graph(repository: BasketRepository, **filters) -> ItemGraph:
    baskets = {}
    for row in repository.find_basket_items(**filters):
        baskets.setdefault(row["basket_id"], []).append(row["description"])

    graph = ItemGraph()
    for items in baskets.values():
        graph.add_basket(items)
    return graph
