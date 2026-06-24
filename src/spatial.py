from collections import defaultdict
from math import ceil


class SpatialHash:
    def __init__(self, cell_size: int) -> None:
        self.cell_size = cell_size
        self.buckets: dict[tuple[int, int], list[object]] = defaultdict(list)

    def clear(self) -> None:
        self.buckets.clear()

    def _cell(self, x: float, y: float) -> tuple[int, int]:
        return int(x // self.cell_size), int(y // self.cell_size)

    def insert(self, x: float, y: float, obj: object) -> None:
        self.buckets[self._cell(x, y)].append(obj)

    def query_radius(self, x: float, y: float, radius: float) -> list[object]:
        cx, cy = self._cell(x, y)
        reach = max(1, ceil(radius / self.cell_size))
        result: list[object] = []

        for dy in range(-reach, reach + 1):
            for dx in range(-reach, reach + 1):
                result.extend(self.buckets.get((cx + dx, cy + dy), []))
        return result
