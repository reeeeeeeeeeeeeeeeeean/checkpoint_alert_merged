r"""
priority_queue.py - Min-Heap (Priority Queue) written by hand.

WHY A HEAP?
Dijkstra's algorithm must always ask: "Which intersection is the CLOSEST (fastest to
reach) among all the ones I have found so far?"
A heap answers that question quickly:

    push (add an item)         -> O(log n)
    pop  (take the smallest)   -> O(log n)
    peek (look at the smallest)-> O(1)

If we used a plain list and searched for the smallest item every time, each
question would cost O(n). The heap is what makes the route search efficient.

HOW IT IS STORED
A heap is a binary tree, but we keep it inside an ordinary Python list:

              index 0            <- the root = the SMALLEST item
             /       \
        index 1     index 2
        /    \      /    \
     idx 3  idx 4  idx 5  idx 6

    parent of index i      = (i - 1) // 2
    left child of index i  = 2 * i + 1
    right child of index i = 2 * i + 2

HEAP RULE (min-heap): every parent is smaller than or equal to its children.

Items are tuples like (priority, value). Python compares tuples from left to right,
so the item with the smallest priority is the smallest item.
"""


class MinHeap:
    def __init__(self):
        """INITIALIZE: create an empty heap."""
        self.items = []

    # ---- simple helpers ----
    def __len__(self):
        return len(self.items)

    def is_empty(self):
        return len(self.items) == 0

    def peek(self):
        """Look at the smallest item WITHOUT removing it. Returns None if empty."""
        if self.is_empty():
            return None
        return self.items[0]

    # ---- ADD ----
    def push(self, item):
        """Add an item, then move it UP until the heap rule is true again."""
        self.items.append(item)                    # 1. put it at the end
        self._sift_up(len(self.items) - 1)         # 2. fix the order

    def _sift_up(self, index):
        while index > 0:
            parent = (index - 1) // 2
            if self.items[index] < self.items[parent]:      # smaller than its parent?
                self._swap(index, parent)                   # then swap upward
                index = parent
            else:
                break                                       # heap rule is fine

    # ---- REMOVE SMALLEST ----
    def pop(self):
        """Remove and return the smallest item. Returns None if the heap is empty."""
        if self.is_empty():
            return None
        smallest = self.items[0]
        last = self.items.pop()                    # take the last item off the end
        if self.items:                             # if something is still left ...
            self.items[0] = last                   # ... put it at the root
            self._sift_down(0)                     # ... and move it DOWN into place
        return smallest

    def _sift_down(self, index):
        size = len(self.items)
        while True:
            left = 2 * index + 1
            right = 2 * index + 2
            smallest = index
            if left < size and self.items[left] < self.items[smallest]:
                smallest = left
            if right < size and self.items[right] < self.items[smallest]:
                smallest = right
            if smallest == index:                  # parent is already smaller than both children
                break
            self._swap(index, smallest)
            index = smallest

    def _swap(self, i, j):
        self.items[i], self.items[j] = self.items[j], self.items[i]
