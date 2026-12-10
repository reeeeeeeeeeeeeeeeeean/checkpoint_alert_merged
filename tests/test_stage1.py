"""
Stage 1 tests: MinHeap and Dijkstra.

Run from the project folder with:
    python -m unittest discover -s tests -v
"""
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from priority_queue import MinHeap
from road_graph import RoadGraph


# ---------------------------------------------------------------- MinHeap
class MinHeapTests(unittest.TestCase):
    def test_new_heap_is_empty(self):
        heap = MinHeap()
        self.assertTrue(heap.is_empty())
        self.assertEqual(len(heap), 0)
        self.assertIsNone(heap.pop())
        self.assertIsNone(heap.peek())

    def test_pop_returns_items_smallest_first(self):
        heap = MinHeap()
        for value in [5, 3, 8, 1, 9, 2]:
            heap.push((value, "x"))
        popped = []
        while not heap.is_empty():
            popped.append(heap.pop()[0])
        self.assertEqual(popped, [1, 2, 3, 5, 8, 9])

    def test_peek_does_not_remove(self):
        heap = MinHeap()
        heap.push((4, "a"))
        heap.push((2, "b"))
        self.assertEqual(heap.peek(), (2, "b"))
        self.assertEqual(len(heap), 2)

    def test_duplicates_and_tuple_tiebreak(self):
        heap = MinHeap()
        for item in [(1, 7), (1, 3), (1, 5)]:
            heap.push(item)
        self.assertEqual([heap.pop(), heap.pop(), heap.pop()], [(1, 3), (1, 5), (1, 7)])

    def test_heap_rule_holds_after_random_use(self):
        rng = random.Random(1)
        heap, shadow = MinHeap(), []
        for _ in range(2000):
            if shadow and rng.random() < 0.4:
                self.assertEqual(heap.pop(), min(shadow))
                shadow.remove(min(shadow))
            else:
                value = (rng.randint(0, 100), rng.randint(0, 100))
                heap.push(value)
                shadow.append(value)
            for i in range(1, len(heap.items)):           # every parent <= its child
                self.assertLessEqual(heap.items[(i - 1) // 2], heap.items[i])


# ---------------------------------------------------------------- Dijkstra
def make_graph(roads, nodes=None):
    """roads = [(road_id, a, b, km, one_way)]"""
    g = RoadGraph()
    for n in (nodes or sorted({x for r in roads for x in r[1:3]})):
        g.add_intersection(n)
    for road_id, a, b, km, one_way in roads:
        g.add_road(road_id, a, b, one_way, km)
    return g


class DijkstraTests(unittest.TestCase):
    def test_simple_line(self):
        g = make_graph([(1, 1, 2, 15, False), (2, 2, 3, 15, False)])
        result = g.fastest_route(1, 3, speed_kmh=30)
        self.assertEqual(result["nodes"], [1, 2, 3])
        self.assertEqual(result["roads"], [1, 2])
        self.assertAlmostEqual(result["total_minutes"], 60)       # 30 km at 30 km/h

    def test_faster_route_beats_fewer_roads(self):
        # direct road is 1 road but 40 km; the detour is 2 roads but only 10 km
        g = make_graph([(1, 1, 3, 40, False), (2, 1, 2, 5, False), (3, 2, 3, 5, False)])
        self.assertEqual(g.find_route(1, 3)[0], [1, 3])            # BFS: fewest roads
        result = g.fastest_route(1, 3, speed_kmh=60)
        self.assertEqual(result["nodes"], [1, 2, 3])               # Dijkstra: fastest
        self.assertAlmostEqual(result["total_minutes"], 10)

    def test_checkpoint_delay_changes_the_route(self):
        g = make_graph([(1, 1, 2, 5, False), (2, 2, 4, 5, False),      # short way, 10 km
                        (3, 1, 3, 8, False), (4, 3, 4, 8, False)])     # long way, 16 km
        self.assertEqual(g.fastest_route(1, 4, 60)["nodes"], [1, 2, 4])
        result = g.fastest_route(1, 4, 60, delay_by_road={1: 20})      # 20 min checkpoint on road 1
        self.assertEqual(result["nodes"], [1, 3, 4])
        self.assertAlmostEqual(result["total_minutes"], 16)

    def test_delay_included_in_total(self):
        g = make_graph([(1, 1, 2, 30, False)])
        result = g.fastest_route(1, 2, 30, delay_by_road={1: 12})
        self.assertAlmostEqual(result["total_minutes"], 72)

    def test_one_way_road_is_respected(self):
        g = make_graph([(1, 1, 2, 1, True)])
        self.assertIsNotNone(g.fastest_route(1, 2))
        self.assertIsNone(g.fastest_route(2, 1))

    def test_unreachable_and_unknown_nodes(self):
        g = make_graph([(1, 1, 2, 1, False)], nodes=[1, 2, 3])
        self.assertIsNone(g.fastest_route(1, 3))
        self.assertIsNone(g.fastest_route(1, 99))
        self.assertIsNone(g.fastest_route(99, 1))

    def test_start_equals_goal(self):
        g = make_graph([(1, 1, 2, 1, False)])
        result = g.fastest_route(1, 1)
        self.assertEqual(result["nodes"], [1])
        self.assertEqual(result["roads"], [])
        self.assertEqual(result["total_minutes"], 0)

    def test_edit_and_remove_road_update_the_graph(self):
        g = make_graph([(1, 1, 2, 10, False), (2, 2, 3, 10, False), (3, 1, 3, 50, False)])
        self.assertEqual(g.fastest_route(1, 3, 60)["nodes"], [1, 2, 3])
        g.remove_road(2)
        self.assertEqual(g.fastest_route(1, 3, 60)["nodes"], [1, 3])

    def test_matches_brute_force_on_random_graphs(self):
        """Compare against an independent method (Bellman-Ford style relaxation)."""
        rng = random.Random(7)
        for _ in range(200):
            n = rng.randint(2, 9)
            roads = []
            for road_id in range(1, rng.randint(1, 20) + 1):
                a, b = rng.sample(range(n), 2)
                roads.append((road_id, a, b, rng.randint(1, 30), rng.random() < 0.3))
            delays = {r[0]: rng.choice([0, 0, 5, 10]) for r in roads}
            g = make_graph(roads, nodes=range(n))
            start, goal = rng.sample(range(n), 2)

            best = {i: float("inf") for i in range(n)}
            best[start] = 0
            for _ in range(n):
                for road_id, a, b, km, one_way in roads:
                    cost = km / 30 * 60 + delays[road_id]
                    best[b] = min(best[b], best[a] + cost)
                    if not one_way:
                        best[a] = min(best[a], best[b] + cost)

            result = g.fastest_route(start, goal, 30, delays)
            if best[goal] == float("inf"):
                self.assertIsNone(result)
            else:
                self.assertAlmostEqual(result["total_minutes"], best[goal])


# ---------------------------------------------------------------- the real web page
class RoutePageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import database
        cls.tmp = tempfile.TemporaryDirectory()
        database.DB_FILE = os.path.join(cls.tmp.name, "test.db")     # never touch the real database
        import app as app_module
        cls.app_module = app_module
        cls.database = database
        cls.client = app_module.app.test_client()

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.client.post("/load-sample")
        self.ids = {i["name"]: i["id"] for i in self.database.get_intersections()}

    def route(self, a, b):
        return self.client.get(f"/route?start_id={self.ids[a]}&end_id={self.ids[b]}")

    def test_route_page_shows_fastest_route(self):
        page = self.route("PUP Santa Maria Gate", "Marilao Interchange").get_data(as_text=True)
        self.assertIn("Fastest route", page)
        self.assertIn("Bocaue Exit", page)

    def test_new_checkpoint_report_changes_the_route(self):
        gate, town = "PUP Santa Maria Gate", "Bocaue Town Proper"
        before = self.route(gate, town).get_data(as_text=True)
        self.assertIn("Bocaue Exit", before)                          # usual way
        pulong_exit = [r for r in self.database.get_roads()
                       if r["start_name"] == "Pulong Buhangin Junction" and r["end_name"] == "Bocaue Exit"][0]
        self.client.post("/checkpoints/add", data={
            "road_id": pulong_exit["id"], "description": "Heavy inspection",
            "delay_minutes": 30, "status": "Active"})
        after = self.route(gate, town).get_data(as_text=True)
        self.assertIn("Balagtas Crossing", after)                      # now the other way is faster
        self.assertNotIn("Bocaue Exit", after.split("<table>")[1])

    def test_cleared_report_does_not_count(self):
        road = self.database.get_roads()[0]
        before = self.app_module.active_delay_by_road()[road["id"]]
        self.client.post("/checkpoints/add", data={
            "road_id": road["id"], "description": "Gone", "delay_minutes": 99, "status": "Cleared"})
        self.assertEqual(self.app_module.active_delay_by_road()[road["id"]], before)   # unchanged
        self.client.post("/checkpoints/add", data={
            "road_id": road["id"], "description": "Here", "delay_minutes": 7, "status": "Active"})
        self.assertEqual(self.app_module.active_delay_by_road()[road["id"]], before + 7)

    def test_same_start_and_end_and_no_route_messages(self):
        page = self.route("PUP Santa Maria Gate", "PUP Santa Maria Gate").get_data(as_text=True)
        self.assertIn("same place", page)
        self.client.post("/intersections/add", data={"name": "Island", "description": ""})
        self.ids = {i["name"]: i["id"] for i in self.database.get_intersections()}
        self.assertIn("No route found", self.route("PUP Santa Maria Gate", "Island").get_data(as_text=True))

    def test_adding_and_editing_roads_keeps_working(self):
        self.client.post("/intersections/add", data={"name": "New Place", "description": ""})
        self.ids = {i["name"]: i["id"] for i in self.database.get_intersections()}
        self.client.post("/roads/add", data={"start_id": self.ids["Marilao Interchange"],
                                             "end_id": self.ids["New Place"], "distance_km": "3"})
        self.assertIn("Fastest route", self.route("PUP Santa Maria Gate", "New Place").get_data(as_text=True))
        new_road = self.database.get_roads()[-1]
        self.client.post(f"/roads/{new_road['id']}/edit", data={
            "start_id": new_road["start_id"], "end_id": new_road["end_id"], "distance_km": "9"})
        page = self.route("PUP Santa Maria Gate", "New Place").get_data(as_text=True)
        self.assertIn("9.0 km", page)

    def test_other_pages_still_load(self):
        for url in ["/", "/roads", "/checkpoints", "/route"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)


if __name__ == "__main__":
    unittest.main()
