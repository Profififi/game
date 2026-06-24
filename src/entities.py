from dataclasses import dataclass, field
from math import atan2, cos, degrees, hypot, sin
from typing import Literal

import pygame

from .config import (
    CELL_SIZE,
    ENEMY_HP,
    ENEMY_REWARD,
    ENEMY_SPEED,
    ENEMY_TIERS,
    PIERCE_WIDTH,
    PROJECTILE_SPEED,
    TOWER_TYPES,
    TOWER_UPGRADE_COST_MULTIPLIER,
    TOWER_UPGRADE_MAX,
)

TowerKind = Literal["balista", "mage", "cannon"]


def cell_center(cell: tuple[int, int]) -> tuple[float, float]:
    """Return the pixel center of a grid cell."""
    return (cell[0] * CELL_SIZE + CELL_SIZE / 2, cell[1] * CELL_SIZE + CELL_SIZE / 2)


def rotate_sprite(sprite: pygame.Surface, angle: float, default_angle_deg: float = 0.0) -> pygame.Surface:
    """Rotate a sprite based on angle in radians."""
    angle_deg = degrees(angle) + default_angle_deg
    return pygame.transform.rotate(sprite, -angle_deg)


@dataclass
class Enemy:
    path: list[tuple[int, int]]
    tier: int = 0
    hp: float = ENEMY_HP
    speed: float = ENEMY_SPEED
    radius: int = 11
    reward: int = ENEMY_REWARD
    sprite_key: str = "enemy_0"
    angle: float = 0.0

    def __post_init__(self) -> None:
        tier_data = ENEMY_TIERS[min(self.tier, max(ENEMY_TIERS))]
        self.hp = float(tier_data["hp"])
        self.max_hp = float(tier_data["hp"])
        self.speed = float(tier_data["speed"])
        self.reward = int(tier_data["reward"])
        self.sprite_key = str(tier_data["sprite_key"])
        self.path_index = 0
        self.x, self.y = cell_center(self.path[0])
        self.reached_goal = False
        self.dead = False
        self._set_initial_angle()

    def _set_initial_angle(self) -> None:
        if len(self.path) > 1:
            tx, ty = cell_center(self.path[1])
            self.angle = atan2(ty - self.y, tx - self.x)

    def update(self, dt: float) -> None:
        if self.dead:
            return
        if self.path_index >= len(self.path) - 1:
            self.reached_goal = True
            self.dead = True
            return

        tx, ty = cell_center(self.path[self.path_index + 1])
        dx = tx - self.x
        dy = ty - self.y
        distance = hypot(dx, dy)

        if distance < 1e-5:
            self.path_index += 1
            self._set_initial_angle()  # Recalculate angle for the new segment
            return

        self.angle = atan2(dy, dx)
        step = self.speed * dt
        if step >= distance:
            self.x, self.y = tx, ty
            self.path_index += 1
        else:
            self.x += dx / distance * step
            self.y += dy / distance * step

    def path_progress(self) -> float:
        """Return a continuous progress value along the path.

        Larger values mean the enemy is further along the route.
        """
        return -self.distance_to_goal()

    def distance_to_goal(self) -> float:
        """Return remaining distance to the goal along the current path."""
        if not self.path:
            return 0.0
        if self.path_index >= len(self.path) - 1:
            return 0.0

        distance = 0.0

        # distance from current position to next waypoint
        nx, ny = cell_center(self.path[self.path_index + 1])
        distance += hypot(nx - self.x, ny - self.y)

        # remaining path segments to the goal
        for index in range(self.path_index + 1, len(self.path) - 1):
            ax, ay = cell_center(self.path[index])
            bx, by = cell_center(self.path[index + 1])
            distance += hypot(bx - ax, by - ay)

        return distance

    def draw(self, surface: pygame.Surface, sprite: pygame.Surface | None = None) -> None:
        if sprite is not None:
            scaled = pygame.transform.scale(sprite, (CELL_SIZE, CELL_SIZE))
            rotated = rotate_sprite(scaled, self.angle, 0)
            rect = rotated.get_rect(center=(int(self.x), int(self.y)))
            surface.blit(rotated, rect)
        else:
            pygame.draw.circle(surface, (210, 70, 70), (int(self.x), int(self.y)), self.radius)

        hp_w = 24
        hp_h = 4
        # Use this enemy's max HP (tier-specific) to compute ratio
        hp_ratio = max(0.0, min(1.0, (self.hp / getattr(self, "max_hp", 1))))
        left = int(self.x - hp_w / 2)
        top = int(self.y - self.radius - 9)
        pygame.draw.rect(surface, (40, 40, 40), (left, top, hp_w, hp_h))
        pygame.draw.rect(surface, (80, 220, 120), (left, top, int(hp_w * hp_ratio), hp_h))

        # (No numeric text shown — only the bar.)

    def apply_damage(self, amount: float) -> bool:
        self.hp -= amount
        if self.hp <= 0 and not self.dead:
            self.dead = True
            return True
        return False


@dataclass
class Tower:
    cell: tuple[int, int]
    kind: TowerKind = "balista"
    level: int = 0
    cooldown: float = 0.0
    fire_rate: float = field(init=False)
    damage: float = field(init=False)
    attack_range: float = field(init=False)
    weapon_angle_offset: float | None = field(init=False)
    projectile_angle_offset: float = field(init=False)

    def __post_init__(self) -> None:
        self.x, self.y = cell_center(self.cell)
        self.refresh_stats()
        self.facing_angle = 0.0

    @property
    def max_level(self) -> int:
        return TOWER_UPGRADE_MAX

    @property
    def base_cost(self) -> int:
        return int(TOWER_TYPES[self.kind]["cost"])

    @property
    def upgrade_cost(self) -> int:
        return int(self.base_cost * (self.level + 1) * TOWER_UPGRADE_COST_MULTIPLIER)

    def can_upgrade(self) -> bool:
        return self.level < self.max_level

    def upgrade(self) -> bool:
        if not self.can_upgrade():
            return False
        self.level += 1
        self.refresh_stats()
        return True

    def refresh_stats(self) -> None:
        stats = TOWER_TYPES[self.kind]
        level_factor = 1.0 + 0.14 * self.level
        range_factor = 1.0 + 0.05 * self.level
        rate_factor = 1.0 + 0.10 * self.level

        self.fire_rate = stats["fire_rate"] * rate_factor
        self.damage = stats["damage"] * level_factor
        self.attack_range = stats["range"] * range_factor
        self.weapon_angle_offset = stats["weapon_angle"]
        self.projectile_angle_offset = stats["projectile_angle"]

    def update(self, dt: float, possible_targets: list[Enemy]) -> BaseProjectile | None:
        self.cooldown -= dt
        if self.cooldown > 0:
            return None
        # collect targets in range
        in_range: list[Enemy] = []
        for enemy in possible_targets:
            if enemy.dead:
                continue
            if hypot(enemy.x - self.x, enemy.y - self.y) <= self.attack_range:
                in_range.append(enemy)

        if not in_range:
            return None

        # primary target is the enemy closest to the goal along the path
        target = min(in_range, key=lambda e: e.distance_to_goal())
        self.facing_angle = atan2(target.y - self.y, target.x - self.x)
        self.cooldown = 1.0 / self.fire_rate

        muzzle_offset = 10.0 if self.kind != "cannon" else 16.0
        spawn_x = self.x + cos(self.facing_angle) * muzzle_offset
        spawn_y = self.y + sin(self.facing_angle) * muzzle_offset

        if self.kind == "balista":
            # level 5: enable ricochet up to 5 times with damage falloff
            ric_max = 5 if self.level >= 5 else 0
            ric_factor = 0.6 if self.level >= 5 else 1.0
            proj = PierceProjectile(
                x=spawn_x,
                y=spawn_y,
                damage=self.damage,
                angle=self.facing_angle,
                max_range=self.attack_range,
                speed=PROJECTILE_SPEED,
                width=PIERCE_WIDTH,
                radius=4,
                sprite_angle_offset=self.projectile_angle_offset,
                sprite_key="projectile_balista",
            )
            # attach ricochet params
            proj.ricochet_left = ric_max
            proj.ricochet_factor = ric_factor
            return proj

        if self.kind == "mage":
            # level 5: shoot two projectiles at top two targets (split damage slightly)
            if self.level >= 5:
                sorted_targets = sorted(in_range, key=lambda e: e.distance_to_goal())
                targets = sorted_targets[:2]
                projs: list[Projectile] = []
                for i, t in enumerate(targets):
                    p = Projectile(
                        spawn_x,
                        spawn_y,
                        t,
                        self.damage * 0.75,
                        PROJECTILE_SPEED * 1.05,
                        4,
                        self.projectile_angle_offset,
                        sprite_key="projectile_mage",
                    )
                    projs.append(p)
                return projs
            return Projectile(
                spawn_x,
                spawn_y,
                target,
                self.damage,
                PROJECTILE_SPEED * 1.05,
                4,
                self.projectile_angle_offset,
                sprite_key="projectile_mage",
            )

        splash_radius = TOWER_TYPES["cannon"]["splash_radius"]
        # level 5: leave fire area with periodic damage
        if self.level >= 5:
            # fire parameters scaled to tower damage for balance
            fire_duration = 3.0
            fire_tick_interval = 0.75
            fire_tick_damage = max(1.0, self.damage * 0.15)
            return SplashProjectile(
                spawn_x,
                spawn_y,
                target,
                self.damage,
                splash_radius,
                PROJECTILE_SPEED * 0.78,
                5,
                self.projectile_angle_offset,
                sprite_key="projectile_cannon",
                leave_fire=True,
                fire_duration=fire_duration,
                fire_tick_interval=fire_tick_interval,
                fire_tick_damage=fire_tick_damage,
            )

        return SplashProjectile(
            spawn_x,
            spawn_y,
            target,
            self.damage,
            splash_radius,
            PROJECTILE_SPEED * 0.78,
            5,
            self.projectile_angle_offset,
            sprite_key="projectile_cannon",
        )

    def pick_target(self, enemies: list[Enemy]) -> Enemy | None:
        in_range: list[Enemy] = []
        for enemy in enemies:
            if enemy.dead:
                continue
            if hypot(enemy.x - self.x, enemy.y - self.y) <= self.attack_range:
                in_range.append(enemy)

        if not in_range:
            return None
        return min(in_range, key=lambda e: e.distance_to_goal())

    def draw(
        self,
        surface: pygame.Surface,
        selected: bool = False,
        sprites: dict[str, pygame.Surface] | None = None,
    ) -> None:
        base_key = f"tower_base_{min(self.level, TOWER_UPGRADE_MAX)}"
        weapon_key = f"tower_weapon_{self.kind}"

        base_sprite = sprites.get(base_key) if sprites else None
        weapon_sprite = sprites.get(weapon_key) if sprites else None

        if base_sprite is not None:
            scaled = pygame.transform.scale(base_sprite, (CELL_SIZE, CELL_SIZE))
            rect = scaled.get_rect(center=(int(self.x), int(self.y)))
            surface.blit(scaled, rect)
        else:
            pygame.draw.rect(
                surface,
                (100, 100, 100),
                (self.x - CELL_SIZE/2, self.y - CELL_SIZE/2, CELL_SIZE, CELL_SIZE),
                border_radius=3,
            )

        if weapon_sprite is not None:
            weapon_scaled = pygame.transform.scale(weapon_sprite, (CELL_SIZE, CELL_SIZE))
            if self.kind == "balista":
                weapon = rotate_sprite(weapon_scaled, self.facing_angle, self.weapon_angle_offset or -45)
            elif self.kind == "cannon":
                weapon = rotate_sprite(weapon_scaled, self.facing_angle, self.weapon_angle_offset or -90)
            else:
                weapon = weapon_scaled
            rect = weapon.get_rect(center=(int(self.x), int(self.y)))
            surface.blit(weapon, rect)
        else:
            self.draw_weapon_fallback(surface)

        if selected:
            rect = pygame.Rect(int(self.x - CELL_SIZE/2), int(self.y - CELL_SIZE/2), CELL_SIZE, CELL_SIZE)
            pygame.draw.rect(surface, (255, 245, 165), rect, 2, border_radius=4)

    def draw_weapon_fallback(self, surface: pygame.Surface) -> None:
        if self.kind == "balista":
            end_x = self.x + cos(self.facing_angle) * 8
            end_y = self.y + sin(self.facing_angle) * 8
            pygame.draw.line(surface, (60, 40, 25), (self.x, self.y), (end_x, end_y), 3)
        elif self.kind == "mage":
            pygame.draw.circle(surface, (130, 80, 220), (int(self.x), int(self.y)), 4)
        else:
            end_x = self.x + cos(self.facing_angle) * 8
            end_y = self.y + sin(self.facing_angle) * 8
            pygame.draw.line(surface, (70, 70, 80), (self.x, self.y), (end_x, end_y), 3)


@dataclass
class BaseProjectile:
    dead: bool = field(default=False, init=False)

    def update(self, dt: float, enemies: list[Enemy], game=None) -> None:
        raise NotImplementedError

    def draw(self, surface: pygame.Surface, sprite: pygame.Surface | None = None) -> None:
        raise NotImplementedError


@dataclass
class Projectile(BaseProjectile):
    x: float = 0.0
    y: float = 0.0
    target: Enemy | None = None
    damage: float = 0.0
    speed: float = PROJECTILE_SPEED
    radius: int = 4
    sprite_angle_offset: float = 45.0
    angle: float = 0.0
    sprite_key: str = "projectile_mage"

    def __post_init__(self) -> None:
        self.angle = atan2((self.target.y if self.target else self.y) - self.y, (self.target.x if self.target else self.x) - self.x)

    def update(self, dt: float, enemies: list[Enemy], game=None) -> None:
        if self.target is None or self.dead or self.target.dead:
            self.dead = True
            return

        dx = self.target.x - self.x
        dy = self.target.y - self.y
        distance = hypot(dx, dy)
        if distance < self.radius + self.target.radius:
            self.target.apply_damage(self.damage)
            self.dead = True
            return

        step = self.speed * dt
        if distance < 1e-5:
            self.dead = True
            return

        self.x += dx / distance * step
        self.y += dy / distance * step
        self.angle = atan2(dy, dx)

    def draw(self, surface: pygame.Surface, sprite: pygame.Surface | None = None) -> None:
        if sprite is not None:
            scaled = pygame.transform.scale(sprite, (CELL_SIZE, CELL_SIZE))
            rotated = rotate_sprite(scaled, self.angle, self.sprite_angle_offset)
            rect = rotated.get_rect(center=(int(self.x), int(self.y)))
            surface.blit(rotated, rect)
            return
        end_x = self.x + cos(self.angle) * 6
        end_y = self.y + sin(self.angle) * 6
        pygame.draw.line(surface, (255, 230, 120), (self.x, self.y), (end_x, end_y), 2)


@dataclass
class SplashProjectile(BaseProjectile):
    x: float = 0.0
    y: float = 0.0
    target: Enemy | None = None
    damage: float = 0.0
    splash_radius: float = 40.0
    speed: float = PROJECTILE_SPEED * 0.8
    radius: int = 5
    sprite_angle_offset: float = 180.0
    angle: float = 0.0
    sprite_key: str = "projectile_cannon"

    # leave_fire: whether to create a lingering fire area on explosion
    leave_fire: bool = False
    fire_duration: float = 0.0
    fire_tick_interval: float = 0.0
    fire_tick_damage: float = 0.0

    def __post_init__(self) -> None:
        self.angle = atan2((self.target.y if self.target else self.y) - self.y, (self.target.x if self.target else self.x) - self.x)
        # reuse provided values or defaults
    def update(self, dt: float, enemies: list[Enemy], game=None) -> None:
        if self.dead:
            return
        if self.target is None:
            self.dead = True
            return
        if self.target.dead:
            self.explode(self.x, self.y, enemies)
            return

        dx = self.target.x - self.x
        dy = self.target.y - self.y
        distance = hypot(dx, dy)
        if distance < self.radius + self.target.radius:
            self.explode(self.target.x, self.target.y, enemies)
            return
        if distance < 1e-5:
            self.explode(self.x, self.y, enemies)
            return

        step = self.speed * dt
        self.x += dx / distance * step
        self.y += dy / distance * step
        self.angle = atan2(dy, dx)

    def explode(self, cx: float, cy: float, enemies: list[Enemy]) -> None:
        for enemy in enemies:
            if enemy.dead:
                continue
            if hypot(enemy.x - cx, enemy.y - cy) <= self.splash_radius:
                enemy.apply_damage(self.damage)
        # create lingering fire area if requested
        if self.leave_fire and hasattr(enemies, "__iter__"):
            # We cannot append to game here; the caller should handle creation.
            # Instead, store the fire params on this projectile so the caller
            # (Game) can inspect the projectile after explode and spawn the area.
            self._spawn_fire = (cx, cy, self.splash_radius, self.fire_duration, self.fire_tick_interval, self.fire_tick_damage)
        self.dead = True

    def draw(self, surface: pygame.Surface, sprite: pygame.Surface | None = None) -> None:
        if sprite is not None:
            scaled = pygame.transform.scale(sprite, (CELL_SIZE, CELL_SIZE))
            rotated = rotate_sprite(scaled, self.angle, self.sprite_angle_offset)
            rect = rotated.get_rect(center=(int(self.x), int(self.y)))
            surface.blit(rotated, rect)
            return
        pygame.draw.circle(surface, (255, 170, 80), (int(self.x), int(self.y)), self.radius)


@dataclass
class FireArea:
    def __init__(self, x: float, y: float, radius: float, duration: float, tick_interval: float, tick_damage: float) -> None:
        self.x = x
        self.y = y
        self.radius = radius
        self.duration = duration
        self.tick_interval = tick_interval
        self.tick_damage = tick_damage
        self._timer = 0.0
        self._tick_acc = 0.0
        self.dead = False

    def update(self, dt: float, enemies: list[Enemy], game=None) -> None:
        if self.dead:
            return
        self.duration -= dt
        if self.duration <= 0:
            self.dead = True
            return
        self._tick_acc += dt
        while self._tick_acc >= self.tick_interval:
            self._tick_acc -= self.tick_interval
            # apply damage to enemies inside radius
            for enemy in enemies:
                if enemy.dead:
                    continue
                if hypot(enemy.x - self.x, enemy.y - self.y) <= self.radius + enemy.radius:
                    enemy.apply_damage(self.tick_damage)

    def draw(self, surface: pygame.Surface) -> None:
        # semi-transparent orange circle
        s = pygame.Surface((int(self.radius * 2), int(self.radius * 2)), pygame.SRCALPHA)
        pygame.draw.circle(s, (255, 120, 40, 110), (int(self.radius), int(self.radius)), int(self.radius))
        surface.blit(s, (int(self.x - self.radius), int(self.y - self.radius)))


class PierceProjectile(BaseProjectile):
    """Projectile that pierces/ricochets between enemies.

    Explicit __init__ used to avoid dataclass init issues when inheriting
    from a dataclass base.
    """

    def __init__(
        self,
        x: float = 0.0,
        y: float = 0.0,
        damage: float = 0.0,
        angle: float = 0.0,
        max_range: float = 120.0,
        speed: float = PROJECTILE_SPEED,
        width: float = 4.0,
        radius: int = 4,
        sprite_angle_offset: float = 45.0,
        sprite_key: str = "projectile_balista",
    ) -> None:
        self.x = x
        self.y = y
        self.damage = damage
        self.angle = angle
        self.max_range = max_range
        self.speed = speed
        self.width = width
        self.radius = radius
        self.sprite_angle_offset = sprite_angle_offset
        self.sprite_key = sprite_key
        self.dead = False

        self.dx = cos(self.angle)
        self.dy = sin(self.angle)
        self.remaining = self.max_range
        self.hit_ids: set[int] = set()
        # ricochet behaviour (can be attached afterward)
        self.ricochet_left = 0
        self.ricochet_factor = 1.0

    def update(self, dt: float, enemies: list[Enemy], game=None) -> None:
        if self.dead:
            return

        hit_occurred = False
        step = self.speed * dt
        self.x += self.dx * step
        self.y += self.dy * step
        self.remaining -= step

        expired = self.remaining <= 0

        for enemy in enemies:
            if enemy.dead or id(enemy) in self.hit_ids:
                continue
            if hypot(enemy.x - self.x, enemy.y - self.y) <= self.width + enemy.radius:
                hit_occurred = True
                enemy.apply_damage(self.damage)
                self.hit_ids.add(id(enemy))
                # attempt ricochet: pick the nearest enemy that lies roughly on the
                # current projectile line and is in front of it.
                if self.ricochet_left and self.ricochet_left > 0:
                    self.ricochet_left -= 1
                    # reduce damage for next leg
                    self.damage *= self.ricochet_factor
                    next_enemy = self.find_ricochet_target(enemies)
                    if next_enemy is not None:
                        dx = next_enemy.x - self.x
                        dy = next_enemy.y - self.y
                        dist = hypot(dx, dy)
                        if dist > 1e-5:
                            self.dx = dx / dist
                            self.dy = dy / dist
                            # extend remaining range a bit to reach new target
                            self.remaining = self.max_range * 0.6
                            self.angle = atan2(self.dy, self.dx)
                            # move the projectile a bit forward so it does not keep
                            # intersecting the previous target on the next frame
                            self.x += self.dx * (self.width + 1)
                            self.y += self.dy * (self.width + 1)
                            expired = False
                        else:
                            self.dead = True
                # No ricochet left: keep flying through enemies and continue piercing.

        if expired and not hit_occurred:
            self.dead = True

    def find_ricochet_target(self, enemies: list[Enemy]) -> Enemy | None:
        best_enemy: Enemy | None = None
        best_distance = float("inf")

        for enemy in enemies:
            if enemy.dead or id(enemy) in self.hit_ids:
                continue
            distance = hypot(enemy.x - self.x, enemy.y - self.y)
            if distance < best_distance:
                best_distance = distance
                best_enemy = enemy

        return best_enemy

    def draw(self, surface: pygame.Surface, sprite: pygame.Surface | None = None) -> None:
        if sprite is not None:
            scaled = pygame.transform.scale(sprite, (CELL_SIZE, CELL_SIZE))
            rotated = rotate_sprite(scaled, self.angle, self.sprite_angle_offset)
            rect = rotated.get_rect(center=(int(self.x), int(self.y)))
            surface.blit(rotated, rect)
            return
        end_x = self.x + cos(self.angle) * 6
        end_y = self.y + sin(self.angle) * 6
        pygame.draw.line(surface, (196, 140, 255), (self.x, self.y), (end_x, end_y), 2)
