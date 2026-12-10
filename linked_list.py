"""
linked_list.py - Singly linked list for checkpoint reports.

Every road owns ONE ReportList. Each report is stored in a Node:

    [ report data | next ] -> [ report data | next ] -> None
      ^ head

Operations (from Chapter 3): insert, search, update, delete, display (to_list), count.
"""


class Node:
    def __init__(self, data):
        self.data = data    # a dictionary with the report information
        self.next = None    # the next node (None means "end of the list")


class ReportList:
    def __init__(self):
        """INITIALIZE: create an empty list."""
        self.head = None
        self.size = 0

    def insert(self, report):
        """ADD: put a new report at the END of the list."""
        new_node = Node(report)
        if self.head is None:            # empty list: new node becomes the head
            self.head = new_node
        else:
            current = self.head
            while current.next is not None:   # walk to the last node
                current = current.next
            current.next = new_node
        self.size += 1

    def search(self, report_id):
        """Find the node with this report id. Returns the node or None."""
        current = self.head
        while current is not None:
            if current.data["id"] == report_id:
                return current
            current = current.next
        return None

    def update(self, report_id, **changes):
        """EDIT: change fields of an existing report. Returns True if found."""
        node = self.search(report_id)
        if node is None:
            return False
        node.data.update(changes)
        return True

    def delete(self, report_id):
        """DELETE: unlink the node with this id. Returns True if found."""
        previous = None
        current = self.head
        while current is not None:
            if current.data["id"] == report_id:
                if previous is None:             # deleting the head
                    self.head = current.next
                else:                            # skip over the node
                    previous.next = current.next
                self.size -= 1
                return True
            previous = current
            current = current.next
        return False

    def to_list(self):
        """DISPLAY: return all reports as a normal Python list (head to tail)."""
        items = []
        current = self.head
        while current is not None:
            items.append(current.data)
            current = current.next
        return items

    def count(self):
        """COUNT: how many reports are in the list."""
        return self.size
