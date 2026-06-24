import json
from dataclasses import dataclass
from pathlib import Path

from .config import COLS, ROWS


@dataclass(frozen=True)
class LevelData:
    level_id: str
    name: str
    tiles: list[list[int]]
    spawn: tuple[int, int]
    goal: tuple[int, int]


def load_levels(levels_dir: str | Path) -> list[LevelData]:
    directory = Path(levels_dir)
    if not directory.exists():
        raise FileNotFoundError(f"Levels directory not found: {directory}")

    result: list[LevelData] = []
    for path in sorted(directory.glob("*.json")):
        with path.open("r", encoding="utf-8") as f:
            raw = json.load(f)

        level_id = str(raw.get("id") or path.stem)
        name = str(raw.get("name") or level_id)
        rows = raw.get("rows", [])
        if len(rows) != ROWS:
            raise ValueError(f"{path.name}: expected {ROWS} rows, got {len(rows)}")

        tiles: list[list[int]] = []
        for i, row in enumerate(rows):
            if not isinstance(row, str):
                raise ValueError(f"{path.name}: row {i} must be a string")
            if len(row) != COLS:
                raise ValueError(
                    f"{path.name}: row {i} expected width {COLS}, got {len(row)}"
                )
            tiles.append([char_to_tile(ch) for ch in row])

        spawn = parse_cell(raw.get("spawn"), "spawn", path.name)
        goal = parse_cell(raw.get("goal"), "goal", path.name)

        if tiles[spawn[1]][spawn[0]] != 1:
            raise ValueError(f"{path.name}: spawn must be on road tile 'r'")
        if tiles[goal[1]][goal[0]] != 1:
            raise ValueError(f"{path.name}: goal must be on road tile 'r'")

        result.append(LevelData(level_id, name, tiles, spawn, goal))

    if not result:
        raise ValueError("No level files found")
    return result


def char_to_tile(ch: str) -> int:
    if ch == ".":
        return 0  # buildable ground
    if ch == "r":
        return 1  # walkable road
    if ch == "#":
        return 2  # blocked obstacle
    raise ValueError(f"Unknown tile char: {ch}")


def parse_cell(raw: object, field_name: str, file_name: str) -> tuple[int, int]:
    if not isinstance(raw, list) or len(raw) != 2:
        raise ValueError(f"{file_name}: {field_name} must be [x, y]")

    x, y = raw
    if not isinstance(x, int) or not isinstance(y, int):
        raise ValueError(f"{file_name}: {field_name} coordinates must be integers")
    if not (0 <= x < COLS and 0 <= y < ROWS):
        raise ValueError(f"{file_name}: {field_name} out of bounds")
    return (x, y)
