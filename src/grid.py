from heapq import heappop, heappush

from .config import COLS, ROWS
from .levels import LevelData


class Grid:
    def __init__(self, level: LevelData | None = None) -> None:
        if level is None:
            self.tiles = [[0 for _ in range(COLS)] for _ in range(ROWS)]
            self.spawn = (0, ROWS // 2)
            self.goal = (COLS - 1, ROWS // 2)
            for x in range(COLS):
                self.tiles[ROWS // 2][x] = 1
        else:
            self.tiles = [row[:] for row in level.tiles]
            self.spawn = level.spawn
            self.goal = level.goal

        self.rows = len(self.tiles)
        self.cols = len(self.tiles[0]) if self.rows else 0

    def in_bounds(self, cell: tuple[int, int]) -> bool:
        x, y = cell
        return 0 <= x < self.cols and 0 <= y < self.rows

    def is_buildable(self, cell: tuple[int, int]) -> bool:
        x, y = cell
        return self.in_bounds(cell) and self.tiles[y][x] == 0

    def neighbors(self, cell: tuple[int, int]) -> list[tuple[int, int]]:
        x, y = cell
        candidates = [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
        return [c for c in candidates if self.in_bounds(c)]

    def is_walkable(self, cell: tuple[int, int], blocked: set[tuple[int, int]]) -> bool:
        if not self.in_bounds(cell):
            return False
        if cell in blocked and cell not in (self.spawn, self.goal):
            return False
        return self.tiles[cell[1]][cell[0]] == 1

    def astar(
        self,
        start: tuple[int, int],
        goal: tuple[int, int],
        blocked: set[tuple[int, int]],
    ) -> list[tuple[int, int]]:
        if not self.is_walkable(start, blocked) or not self.is_walkable(goal, blocked):
            return []

        open_heap: list[tuple[int, tuple[int, int]]] = []
        heappush(open_heap, (0, start))

        came_from: dict[tuple[int, int], tuple[int, int] | None] = {start: None}
        g_cost: dict[tuple[int, int], int] = {start: 0}

        while open_heap:
            _, current = heappop(open_heap)
            if current == goal:
                break

            for nxt in self.neighbors(current):
                if not self.is_walkable(nxt, blocked):
                    continue
                tentative = g_cost[current] + 1
                if nxt not in g_cost or tentative < g_cost[nxt]:
                    g_cost[nxt] = tentative
                    priority = tentative + manhattan(nxt, goal)
                    heappush(open_heap, (priority, nxt))
                    came_from[nxt] = current

        if goal not in came_from:
            return []

        path = []
        node: tuple[int, int] | None = goal
        while node is not None:
            path.append(node)
            node = came_from[node]
        path.reverse()
        return path


def manhattan(a: tuple[int, int], b: tuple[int, int]) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])
