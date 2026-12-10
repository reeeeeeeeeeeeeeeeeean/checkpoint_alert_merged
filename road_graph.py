"""
road_graph.py - Graph of the road network + route searching.

Graph: intersections are the nodes (vertices), roads are the edges.
We store it as an ADJACENCY LIST, a dictionary like this:

    {
      1: [(2, 10, 2.5), (3, 11, 4.0)],  # from intersection 1 you can reach 2 via road 10 (2.5 km),
                                        #                                 and 3 via road 11 (4.0 km)
      2: [(1, 10, 2.5)],
      3: []
    }

Each edge is a tuple:  (neighbor_id, road_id, distance_km)

Two route searches are in this file:
  * find_route()     - Breadth-First Search (BFS, uses a Queue): fewest roads.
                       (Kept from the original project.)
  * fastest_route()  - Dijkstra's algorithm (uses the MinHeap from priority_queue.py):
                       smallest total TRAVEL TIME. This is what the Route page uses.
"""
from collections import deque

from priority_queue import MinHeap


class RoadGraph:
    def __init__(self):
        """INITIALIZE: an empty graph."""
        self.adjacency = {}

    # ---- intersections (nodes) ----
    def add_intersection(self, intersection_id):
        if intersection_id not in self.adjacency:
            self.adjacency[intersection_id] = []

    def remove_intersection(self, intersection_id):
        """Only call this after all its roads were removed."""
        self.adjacency.pop(intersection_id, None)

    # ---- roads (edges) ----
    def add_road(self, road_id, start_id, end_id, one_way, distance_km):
        self.adjacency[start_id].append((end_id, road_id, distance_km))
        if not one_way:                       # two-way road: also add the way back
            self.adjacency[end_id].append((start_id, road_id, distance_km))

    def remove_road(self, road_id):
        for intersection_id in self.adjacency:
            self.adjacency[intersection_id] = [
                edge for edge in self.adjacency[intersection_id] if edge[1] != road_id
            ]

    # ---- route searching ----
    def find_route(self, start_id, goal_id):
        """
        BFS (fewest roads). Returns (list_of_intersection_ids, list_of_road_ids) or None.
        """
        if start_id not in self.adjacency or goal_id not in self.adjacency:
            return None

        queue = deque([start_id])
        came_from = {start_id: None}          # remembers how we reached each intersection

        while queue:
            current = queue.popleft()         # dequeue the oldest waiting intersection
            if current == goal_id:
                break
            for neighbor, road_id, _km in self.adjacency[current]:
                if neighbor not in came_from:             # not visited yet
                    came_from[neighbor] = (current, road_id)
                    queue.append(neighbor)                # enqueue

        if goal_id not in came_from:
            return None
        return self._walk_back(came_from, goal_id)

    def fastest_route(self, start_id, goal_id, speed_kmh=30, delay_by_road=None):
        """
        DIJKSTRA'S ALGORITHM (greedy) with a MinHeap (priority queue).

        The "cost" of using a road is its travel time in minutes:

            cost = (distance_km / speed_kmh) * 60  +  delay_by_road[road_id]

        where delay_by_road holds the minutes of delay from ACTIVE checkpoint reports
        on that road (0 if there are none).

        Returns a dictionary:
            {"nodes": [intersection ids from start to goal],
             "roads": [road ids used, in order],
             "total_minutes": total cost of the route}
        or None when the goal cannot be reached.
        """
        if start_id not in self.adjacency or goal_id not in self.adjacency:
            return None
        if delay_by_road is None:
            delay_by_road = {}

        best_cost = {start_id: 0}             # cheapest cost found so far for each intersection
        came_from = {start_id: None}          # how we reached each intersection (for rebuilding the route)
        heap = MinHeap()
        heap.push((0, start_id))              # item = (cost so far, intersection id)

        while not heap.is_empty():
            cost, current = heap.pop()        # GREEDY CHOICE: the cheapest unfinished intersection

            if cost > best_cost[current]:     # an old, worse entry for this intersection: skip it
                continue
            if current == goal_id:            # the cheapest way to the goal is final, so we can stop
                break

            for neighbor, road_id, distance_km in self.adjacency[current]:
                minutes = (distance_km / speed_kmh) * 60 + delay_by_road.get(road_id, 0)
                new_cost = cost + minutes
                if neighbor not in best_cost or new_cost < best_cost[neighbor]:
                    best_cost[neighbor] = new_cost             # found a cheaper way: remember it
                    came_from[neighbor] = (current, road_id)
                    heap.push((new_cost, neighbor))            # and put it in the heap

        if goal_id not in best_cost:
            return None
        nodes, roads = self._walk_back(came_from, goal_id)
        return {"nodes": nodes, "roads": roads, "total_minutes": best_cost[goal_id]}

    def _walk_back(self, came_from, goal_id):
        """Follow came_from from the goal back to the start, then reverse it."""
        nodes, roads = [goal_id], []
        step = goal_id
        while came_from[step] is not None:
            previous, road_id = came_from[step]
            nodes.append(previous)
            roads.append(road_id)
            step = previous
        nodes.reverse()
        roads.reverse()
        return nodes, roads
