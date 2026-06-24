from pathlib import Path

import pygame


SPRITE_SIZE = (16, 16)


def load_game_sprites(project_root: Path) -> dict[str, pygame.Surface]:
    # Assets are expected to be present in the repository under assets/.
    # Automatic extraction from a zip archive is disabled.

    sprites: dict[str, pygame.Surface] = {}
    sprites.update(load_tile_sprites(project_root))
    sprites.update(load_tower_sprites(project_root))
    sprites.update(load_projectile_sprites(project_root))
    sprites.update(load_enemy_sprites(project_root))
    return sprites


def load_tile_sprites(project_root: Path) -> dict[str, pygame.Surface]:
    tile_dir = project_root / "assets" / "tiles"
    return {
        **load_image(tile_dir / "grass.png", "tile_grass", SPRITE_SIZE),
        **load_image(tile_dir / "path.png", "tile_path", SPRITE_SIZE),
    }


def load_tower_sprites(project_root: Path) -> dict[str, pygame.Surface]:
    tower_dir = project_root / "assets" / "towers"
    result: dict[str, pygame.Surface] = {}

    base_files = [
        ("tower_base_0", "base.png"),
        ("tower_base_1", "base_1.png"),
        ("tower_base_2", "base_2.png"),
        ("tower_base_3", "base_3.png"),
        ("tower_base_4", "base_4.png"),
        ("tower_base_5", "base_5.png"),
    ]
    for key, filename in base_files:
        result.update(load_image(tower_dir / filename, key, SPRITE_SIZE))

    result.update(load_image(tower_dir / "balista.png", "tower_weapon_balista", SPRITE_SIZE))
    result.update(load_image(tower_dir / "mage.png", "tower_weapon_mage", SPRITE_SIZE))
    result.update(load_image(tower_dir / "cannon.png", "tower_weapon_cannon", SPRITE_SIZE))
    return result


def load_projectile_sprites(project_root: Path) -> dict[str, pygame.Surface]:
    projectile_dir = project_root / "assets" / "projectiles"
    if not projectile_dir.exists():
        return {}

    return {
        **load_image(projectile_dir / "balista_projectile.png", "projectile_balista", SPRITE_SIZE),
        **load_image(projectile_dir / "mage_projectile.png", "projectile_mage", SPRITE_SIZE),
        **load_image(projectile_dir / "cannon_ball.png", "projectile_cannon", SPRITE_SIZE),
    }


def load_enemy_sprites(project_root: Path) -> dict[str, pygame.Surface]:
    enemy_dir = project_root / "assets" / "enemies"
    if not enemy_dir.exists():
        return {}
    return {
        **load_image(enemy_dir / "goblin.png", "enemy_0", SPRITE_SIZE),
        **load_image(enemy_dir / "goblin1.png", "enemy_1", SPRITE_SIZE),
        **load_image(enemy_dir / "goblin2.png", "enemy_2", SPRITE_SIZE),
        **load_image(enemy_dir / "goblin3.png", "enemy_3", SPRITE_SIZE),
    }


def load_image(path: Path, key: str, size: tuple[int, int]) -> dict[str, pygame.Surface]:
    sprite = load_surface(path, size)
    if sprite is None:
        return {}
    return {key: sprite}


def load_surface(path: Path, size: tuple[int, int]) -> pygame.Surface | None:
    if not path.exists():
        return None
    try:
        image = pygame.image.load(str(path)).convert_alpha()
    except Exception:
        return None
    if image.get_size() != size:
        image = pygame.transform.scale(image, size)
    return image


