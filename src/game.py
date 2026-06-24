import sys
from pathlib import Path
from typing import Literal

import pygame

from .assets import load_game_sprites
from .config import (
    BASE_HP,
    CELL_SIZE,
    COLS,
    FPS,
    GRID_WIDTH,
    ROWS,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    SIDEBAR_WIDTH,
    SPAWN_INTERVAL,
    START_GOLD,
    TOWER_UPGRADE_COST_MULTIPLIER,
    TOWER_TYPES,
    WAVE_INTERVAL,
    WAVE_SIZE_BASE,
)
from .entities import (
    BaseProjectile,
    Enemy,
    PierceProjectile,
    Projectile,
    SplashProjectile,
    Tower,
    TowerKind,
)
from .grid import Grid
from .levels import LevelData, load_levels
from .spatial import SpatialHash

Scene = Literal["menu", "gameplay", "pause", "game_over"]


class Game:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Tower Defence Prototype")
        self.fullscreen = False
        self.screen = self.apply_display_mode()
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("consolas", 20)
        self.title_font = pygame.font.SysFont("consolas", 34)
        self.font_sm = pygame.font.SysFont("consolas", 16)
        self.font_md = pygame.font.SysFont("consolas", 20)
        self.font_lg = pygame.font.SysFont("consolas", 28)
        self.font_xl = pygame.font.SysFont("consolas", 34)

        self.spatial = SpatialHash(cell_size=CELL_SIZE * 2)
        self.sprites = load_game_sprites(Path(__file__).resolve().parent.parent)
        self.running = True
        self.scene: Scene = "menu"
        self.game_speed = 1.0
        self.selected_tower_kind: TowerKind = "balista"
        self.selected_tower_index: int | None = None
        self.levels = self.load_level_catalog()
        self.selected_level_index = 0

        self.reset_gameplay_state(self.levels[self.selected_level_index])

    def apply_display_mode(self) -> pygame.Surface:
        flags = pygame.SCALED
        if self.fullscreen:
            flags |= pygame.FULLSCREEN
        return pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), flags)

    def toggle_fullscreen(self) -> None:
        self.fullscreen = not self.fullscreen
        self.screen = self.apply_display_mode()

    def load_level_catalog(self) -> list[LevelData]:
        levels_dir = Path(__file__).resolve().parent.parent / "levels"
        return load_levels(levels_dir)

    def reset_gameplay_state(self, level: LevelData) -> None:
        self.grid = Grid(level)
        self.current_level_name = level.name
        self.path_blockers: set[tuple[int, int]] = set()
        self.path = self.grid.astar(self.grid.spawn, self.grid.goal, self.path_blockers)

        self.enemies: list[Enemy] = []
        self.towers: list[Tower] = []
        self.projectiles: list[BaseProjectile] = []
        self.fire_areas: list = []

        self.base_hp = BASE_HP
        self.gold = START_GOLD
        self.wave = 1
        self.wave_timer = 1.2
        self.pending_spawns = 0
        self.spawn_timer = 0.0
        self.selected_tower_index = None

    def run(self) -> None:
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            dt *= self.game_speed

            self.handle_input()
            if self.scene == "gameplay":
                self.update(dt)
            self.draw()

        pygame.quit()
        sys.exit()

    def handle_input(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return

            if event.type == pygame.KEYDOWN and (
                event.key == pygame.K_F11
                or (event.key == pygame.K_RETURN and (event.mod & pygame.KMOD_ALT))
            ):
                self.toggle_fullscreen()
                continue

            if self.scene == "menu":
                self.handle_menu_input(event)
            elif self.scene == "gameplay":
                self.handle_gameplay_input(event)
            elif self.scene == "pause":
                self.handle_pause_input(event)
            elif self.scene == "game_over":
                self.handle_game_over_input(event)

    def handle_menu_input(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_RETURN:
                level = self.levels[self.selected_level_index]
                self.reset_gameplay_state(level)
                self.scene = "gameplay"
            elif event.key == pygame.K_ESCAPE:
                self.running = False
            elif event.key == pygame.K_UP:
                self.selected_level_index = (self.selected_level_index - 1) % len(self.levels)
            elif event.key == pygame.K_DOWN:
                self.selected_level_index = (self.selected_level_index + 1) % len(self.levels)
            elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                idx = event.key - pygame.K_1
                if 0 <= idx < len(self.levels):
                    self.selected_level_index = idx

    def handle_gameplay_input(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_p:
                self.scene = "pause"
            elif event.key == pygame.K_LEFTBRACKET:
                self.game_speed = max(0.25, self.game_speed - 0.25)
            elif event.key == pygame.K_RIGHTBRACKET:
                self.game_speed = min(3.0, self.game_speed + 0.25)
            elif event.key == pygame.K_1:
                self.selected_tower_kind = "balista"
            elif event.key == pygame.K_2:
                self.selected_tower_kind = "mage"
            elif event.key == pygame.K_3:
                self.selected_tower_kind = "cannon"
            elif event.key == pygame.K_u:
                self.upgrade_selected_tower()
            elif event.key == pygame.K_s:
                self.sell_selected_tower()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            self.try_place_tower(event.pos)

    def handle_pause_input(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_p:
                self.scene = "gameplay"
            elif event.key == pygame.K_ESCAPE:
                self.scene = "menu"

    def handle_game_over_input(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_r:
                level = self.levels[self.selected_level_index]
                self.reset_gameplay_state(level)
                self.scene = "gameplay"
            elif event.key == pygame.K_m:
                self.scene = "menu"

    def update(self, dt: float) -> None:
        if dt <= 0:
            return

        self.update_spawning(dt)

        self.spatial.clear()
        for enemy in self.enemies:
            if not enemy.dead:
                self.spatial.insert(enemy.x, enemy.y, enemy)

        for tower in self.towers:
            nearby = self.spatial.query_radius(tower.x, tower.y, tower.attack_range)
            projectile = tower.update(dt, [e for e in nearby if isinstance(e, Enemy)])
            if projectile is not None:
                if isinstance(projectile, list):
                    self.projectiles.extend(projectile)
                else:
                    self.projectiles.append(projectile)

        for enemy in self.enemies:
            enemy.update(dt)
            if enemy.reached_goal:
                self.base_hp -= 1
                enemy.reached_goal = False
                if self.base_hp <= 0:
                    self.scene = "game_over"

        for projectile in self.projectiles:
            # projectiles may optionally interact with the game (spawn fire areas)
            projectile.update(dt, self.enemies, self)
            # if projectile spawned a fire area on explode, collect it
            if hasattr(projectile, "_spawn_fire") and getattr(projectile, "_spawn_fire"):
                cx, cy, radius, duration, tick_interval, tick_damage = projectile._spawn_fire
                # create FireArea instance from entities module
                from .entities import FireArea

                self.fire_areas.append(FireArea(cx, cy, radius, duration, tick_interval, tick_damage))
                # clear marker
                projectile._spawn_fire = None

        killed_reward = sum(enemy.reward for enemy in self.enemies if enemy.dead and not enemy.reached_goal)
        self.enemies = [e for e in self.enemies if not e.dead]
        if killed_reward > 0:
            self.gold += killed_reward

        self.projectiles = [p for p in self.projectiles if not p.dead]

        # update fire areas
        for area in self.fire_areas:
            area.update(dt, self.enemies)
        self.fire_areas = [a for a in self.fire_areas if not getattr(a, "dead", False)]

    def update_spawning(self, dt: float) -> None:
        # Countdown between waves. When timer reaches 0 and no spawns are pending,
        # start the next wave by scheduling pending spawns. The next inter-wave
        # timer is set only after the last unit of the current wave is spawned,
        # so the delay counts from the last spawn.
        self.wave_timer -= dt
        if self.wave_timer <= 0 and self.pending_spawns == 0:
            self.pending_spawns = WAVE_SIZE_BASE + (self.wave - 1) * 2
            self.wave += 1
            # Do not set self.wave_timer here — start the timer after last spawn.
            self.spawn_timer = 0.0

        if self.pending_spawns > 0:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                self.spawn_timer = SPAWN_INTERVAL
                self.pending_spawns -= 1
                self.enemies.append(Enemy(path=self.path.copy(), tier=self.enemy_tier_for_wave()))
                # If that was the last spawn, start the inter-wave timer now.
                if self.pending_spawns == 0:
                    self.wave_timer = WAVE_INTERVAL

    def enemy_tier_for_wave(self) -> int:
        return min(3, (self.wave - 1) // 2)

    def try_place_tower(self, pos: tuple[int, int]) -> None:
        mx, my = pos
        if mx >= GRID_WIDTH:
            return

        cell = (mx // CELL_SIZE, my // CELL_SIZE)
        # If clicking on an existing tower, select it instead of placing.
        tower_index = self.find_tower_at_cell(cell)
        if tower_index is not None:
            self.selected_tower_index = tower_index
            return
        if not self.grid.is_buildable(cell) or cell in self.path_blockers:
            return

        tower_cost = int(TOWER_TYPES[self.selected_tower_kind]["cost"])
        if self.gold < tower_cost:
            return

        # Check if placing here would block the path. If it doesn't, commit placement.
        proposed_blockers = self.path_blockers | {cell}
        new_path = self.grid.astar(self.grid.spawn, self.grid.goal, proposed_blockers)
        if not new_path:
            return

        # Commit tower placement
        self.path_blockers = proposed_blockers
        self.path = new_path

        # Reroute existing enemies to account for new blocker
        for enemy in self.enemies:
            current = (int(enemy.x // CELL_SIZE), int(enemy.y // CELL_SIZE))
            reroute = self.grid.astar(current, self.grid.goal, self.path_blockers)
            if reroute:
                enemy.path = reroute
                enemy.path_index = 0

        self.towers.append(Tower(cell=cell, kind=self.selected_tower_kind))
        self.selected_tower_index = len(self.towers) - 1
        self.gold -= tower_cost

    def find_tower_at_cell(self, cell: tuple[int, int]) -> int | None:
        for index, tower in enumerate(self.towers):
            if tower.cell == cell:
                return index
        return None

    def upgrade_selected_tower(self) -> None:
        if self.selected_tower_index is None:
            return
        if not (0 <= self.selected_tower_index < len(self.towers)):
            self.selected_tower_index = None
            return

        tower = self.towers[self.selected_tower_index]
        if not tower.can_upgrade():
            return

        if self.gold < tower.upgrade_cost:
            return

        self.gold -= tower.upgrade_cost
        tower.upgrade()

    def tower_invested_gold(self, tower: Tower) -> int:
        invested = tower.base_cost
        for lvl in range(tower.level):
            invested += int(tower.base_cost * (lvl + 1) * TOWER_UPGRADE_COST_MULTIPLIER)
        return invested

    def sell_selected_tower(self) -> None:
        if self.selected_tower_index is None:
            return
        if not (0 <= self.selected_tower_index < len(self.towers)):
            self.selected_tower_index = None
            return

        tower = self.towers[self.selected_tower_index]
        invested = self.tower_invested_gold(tower)
        refund = int(invested * 0.65)
        self.gold += refund

        removed_cell = tower.cell
        del self.towers[self.selected_tower_index]
        self.selected_tower_index = None

        if removed_cell in self.path_blockers:
            self.path_blockers.remove(removed_cell)
            new_path = self.grid.astar(self.grid.spawn, self.grid.goal, self.path_blockers)
            if new_path:
                self.path = new_path

            # Reroute existing enemies after selling tower
            for enemy in self.enemies:
                current = (int(enemy.x // CELL_SIZE), int(enemy.y // CELL_SIZE))
                reroute = self.grid.astar(current, self.grid.goal, self.path_blockers)
                if reroute:
                    enemy.path = reroute
                    enemy.path_index = 0

    def draw(self) -> None:
        self.screen.fill((20, 24, 28))

        if self.scene == "menu":
            self.draw_menu()
        else:
            self.draw_gameplay_world()
            if self.scene == "pause":
                self.draw_overlay("PAUSE", "P - continue, ESC - menu")
            elif self.scene == "game_over":
                self.draw_overlay("GAME OVER", "R - restart, M - menu")

        pygame.display.flip()

    def draw_menu(self) -> None:
        self.draw_center_text("TOWER DEFENCE", (225, 232, 245), -70, self.title_font)
        self.draw_center_text("ENTER - start", (220, 224, 228), 0)
        self.draw_center_text("UP/DOWN or 1/2/3 - choose map", (170, 180, 190), 36)
        self.draw_center_text("ESC - quit", (170, 180, 190), 72)

        level_lines = [f"{i + 1}. {lvl.name}" for i, lvl in enumerate(self.levels)]
        y_start = SCREEN_HEIGHT // 2 + 125
        for i, line in enumerate(level_lines):
            color = (255, 230, 120) if i == self.selected_level_index else (190, 196, 204)
            surf = self.font.render(line, True, color)
            rect = surf.get_rect(center=(GRID_WIDTH // 2, y_start + i * 28))
            self.screen.blit(surf, rect)

        self.draw_level_previews()

    def draw_level_previews(self) -> None:
        card_w = 210
        card_h = 124
        gap = 14
        total_w = card_w * len(self.levels) + gap * (len(self.levels) - 1)
        start_x = max(18, (GRID_WIDTH - total_w) // 2)
        y = 28

        for i, level in enumerate(self.levels):
            x = start_x + i * (card_w + gap)
            selected = i == self.selected_level_index
            border = (255, 230, 120) if selected else (80, 88, 98)
            fill = (18, 20, 24)

            pygame.draw.rect(self.screen, border, (x, y, card_w, card_h), border_radius=8)
            pygame.draw.rect(self.screen, fill, (x + 2, y + 2, card_w - 4, card_h - 4), border_radius=7)

            self.draw_level_thumbnail(level, x + 8, y + 30, card_w - 16, card_h - 40)

            title = self.font.render(f"{i + 1}. {level.name}", True, (215, 222, 230))
            self.screen.blit(title, (x + 8, y + 6))

    def draw_level_thumbnail(self, level: LevelData, x: int, y: int, w: int, h: int) -> None:
        rows = len(level.tiles)
        cols = len(level.tiles[0])
        cell_w = max(1, w // cols)
        cell_h = max(1, h // rows)

        thumb_w = cell_w * cols
        thumb_h = cell_h * rows
        ox = x + (w - thumb_w) // 2
        oy = y + (h - thumb_h) // 2

        for ty in range(rows):
            for tx in range(cols):
                tile = level.tiles[ty][tx]
                rect = pygame.Rect(ox + tx * cell_w, oy + ty * cell_h, cell_w, cell_h)
                self.draw_tile(rect, tile)

        sx, sy = level.spawn
        gx, gy = level.goal
        pygame.draw.rect(
            self.screen,
            (90, 185, 255),
            (ox + sx * cell_w, oy + sy * cell_h, max(2, cell_w), max(2, cell_h)),
        )
        pygame.draw.rect(
            self.screen,
            (255, 120, 120),
            (ox + gx * cell_w, oy + gy * cell_h, max(2, cell_w), max(2, cell_h)),
        )

    def draw_gameplay_world(self) -> None:
        self.draw_grid()

        for index, tower in enumerate(self.towers):
            tower.draw(
                self.screen,
                selected=index == self.selected_tower_index,
                sprites=self.sprites,
            )
        # draw lingering fire areas (under enemies)
        for area in getattr(self, "fire_areas", []):
            area.draw(self.screen)

        for enemy in self.enemies:
            enemy.draw(self.screen, sprite=self.sprites.get(enemy.sprite_key))

        for projectile in self.projectiles:
            if isinstance(projectile, SplashProjectile):
                projectile.draw(self.screen, sprite=self.sprites.get(projectile.sprite_key))
            elif isinstance(projectile, PierceProjectile):
                projectile.draw(self.screen, sprite=self.sprites.get(projectile.sprite_key))
            elif isinstance(projectile, Projectile):
                projectile.draw(self.screen, sprite=self.sprites.get(projectile.sprite_key))
            else:
                projectile.draw(self.screen)

        self.draw_placement_preview()
        self.draw_sidebar()

    def draw_grid(self) -> None:
        for y in range(self.grid.rows):
            for x in range(self.grid.cols):
                tile = self.grid.tiles[y][x]
                rect = pygame.Rect(x * CELL_SIZE, y * CELL_SIZE, CELL_SIZE, CELL_SIZE)
                self.draw_tile(rect, tile)
                pygame.draw.rect(self.screen, (36, 44, 38), rect, 1)

        sx, sy = self.grid.spawn
        gx, gy = self.grid.goal
        pygame.draw.rect(
            self.screen,
            (80, 180, 255),
            (sx * CELL_SIZE + 8, sy * CELL_SIZE + 8, CELL_SIZE - 16, CELL_SIZE - 16),
            border_radius=6,
        )
        pygame.draw.rect(
            self.screen,
            (255, 120, 120),
            (gx * CELL_SIZE + 8, gy * CELL_SIZE + 8, CELL_SIZE - 16, CELL_SIZE - 16),
            border_radius=6,
        )

    def draw_tile(self, rect: pygame.Rect, tile: int) -> None:
        if tile == 1 and "tile_path" in self.sprites:
            sprite = pygame.transform.scale(self.sprites["tile_path"], rect.size)
            self.screen.blit(sprite, rect)
            return
        if tile == 0 and "tile_grass" in self.sprites:
            sprite = pygame.transform.scale(self.sprites["tile_grass"], rect.size)
            self.screen.blit(sprite, rect)
            return
        if tile == 2:
            pygame.draw.rect(self.screen, (74, 74, 80), rect)
        elif tile == 1:
            pygame.draw.rect(self.screen, (140, 118, 84), rect)
        else:
            pygame.draw.rect(self.screen, (52, 86, 64), rect)

    def draw_placement_preview(self) -> None:
        mx, my = pygame.mouse.get_pos()
        if mx >= GRID_WIDTH:
            return
        cell = (mx // CELL_SIZE, my // CELL_SIZE)

        tower_cost = int(TOWER_TYPES[self.selected_tower_kind]["cost"])
        buildable = self.grid.is_buildable(cell) and cell not in self.path_blockers
        affordable = self.gold >= tower_cost

        proposed_blockers = self.path_blockers | {cell}
        path_ok = False
        if buildable:
            path_ok = bool(self.grid.astar(self.grid.spawn, self.grid.goal, proposed_blockers))

        valid = buildable and affordable and path_ok

        base_key = "tower_base_0"
        weapon_key = f"tower_weapon_{self.selected_tower_kind}"
        base_sprite = self.sprites.get(base_key)
        weapon_sprite = self.sprites.get(weapon_key)

        # Draw preview even if placement is invalid; tint red when invalid.
        if base_sprite and weapon_sprite:
            alpha = 120 if valid else 90
            base_scaled = pygame.transform.scale(base_sprite, (CELL_SIZE, CELL_SIZE))
            weapon_scaled = pygame.transform.scale(weapon_sprite, (CELL_SIZE, CELL_SIZE))

            base_scaled.set_alpha(alpha)
            weapon_scaled.set_alpha(alpha)

            center_x = cell[0] * CELL_SIZE + CELL_SIZE / 2
            center_y = cell[1] * CELL_SIZE + CELL_SIZE / 2
            self.screen.blit(base_scaled, base_scaled.get_rect(center=(center_x, center_y)))
            self.screen.blit(weapon_scaled, weapon_scaled.get_rect(center=(center_x, center_y)))

            if not valid:
                overlay = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
                overlay.fill((200, 60, 60, 80))
                self.screen.blit(overlay, (cell[0] * CELL_SIZE, cell[1] * CELL_SIZE))
        else:
            # Fallback: draw a simple semi-transparent rect (red if invalid)
            s = pygame.Surface((CELL_SIZE, CELL_SIZE), pygame.SRCALPHA)
            if valid:
                s.fill((180, 180, 180, 90))
            else:
                s.fill((200, 60, 60, 90))
            self.screen.blit(s, (cell[0] * CELL_SIZE, cell[1] * CELL_SIZE))

    def draw_sidebar(self) -> None:
        left = GRID_WIDTH
        sidebar_rect = pygame.Rect(left, 0, SIDEBAR_WIDTH, SCREEN_HEIGHT)
        pygame.draw.rect(self.screen, (26, 29, 34), sidebar_rect)
        pygame.draw.line(self.screen, (50, 55, 60), (left, 0), (left, SCREEN_HEIGHT), 2)

        controls_lines = ["LMB: Place/Select", "U: Upgrade", "S: Sell", "P: Pause", "F11: Fullscreen", "[/]: Speed"]
        controls_height = 36 + len(controls_lines) * 22
        top_panels_bottom = SCREEN_HEIGHT - controls_height - 18

        # --- Game Status ---
        y = self.draw_sidebar_panel(
            "STATUS",
            [
                f"Map: {self.current_level_name}",
                f"HP: {self.base_hp}",
                f"Gold: {self.gold}",
                f"Speed: x{self.game_speed:.2f}",
            ],
            y_start=20,
            max_bottom=top_panels_bottom,
        )

        # --- Wave Info ---
        y = self.draw_sidebar_panel(
            f"WAVE {self.wave}",
            [
                f"Next wave in: {int(self.wave_timer)}s" if self.pending_spawns == 0 else "Spawning...",
                f"Enemies left: {len(self.enemies) + self.pending_spawns}",
            ],
            y_start=y + 20,
            max_bottom=top_panels_bottom,
        )

        # --- Tower Selection ---
        tower_lines = []
        keys = ["1", "2", "3"]
        for i, (kind, stats) in enumerate(TOWER_TYPES.items()):
            prefix = ">" if self.selected_tower_kind == kind else " "
            tower_lines.append(f"{prefix} [{keys[i]}] {stats['label']} ({stats['cost']}g)")

        y = self.draw_sidebar_panel("TOWERS", tower_lines, y_start=y + 20, max_bottom=top_panels_bottom)

        # --- Selected Tower Info ---
        if self.selected_tower_index is not None and 0 <= self.selected_tower_index < len(self.towers):
            tower = self.towers[self.selected_tower_index]
            sell_refund = int(self.tower_invested_gold(tower) * 0.65)
            upgrade_lines = [
                f"Level: {tower.level} / {tower.max_level}",
                f"Damage: {tower.damage:.1f}",
                f"Range: {tower.attack_range:.0f}",
                f"Rate: {tower.fire_rate:.2f}/s",
            ]
            if tower.can_upgrade():
                upgrade_lines.append(f"Upgrade: {tower.upgrade_cost}g (U)")
            upgrade_lines.append(f"Sell: {sell_refund}g (S)")

            y = self.draw_sidebar_panel(
                f"TOWER: {tower.kind.upper()}",
                upgrade_lines,
                y_start=y + 18,
                line_font=self.font_sm,
                line_step=23,
                max_bottom=top_panels_bottom,
            )

        # --- Controls ---
        controls_y = SCREEN_HEIGHT - controls_height - 10

        self.draw_sidebar_panel(
            "CONTROLS",
            controls_lines,
            y_start=controls_y,
            line_font=self.font_sm,
            line_step=22,
            max_bottom=SCREEN_HEIGHT - 8,
        )

    def draw_sidebar_panel(
        self,
        title: str,
        lines: list[str],
        y_start: int,
        line_font: pygame.font.Font | None = None,
        line_step: int = 26,
        max_bottom: int | None = None,
    ) -> int:
        left = GRID_WIDTH + 15
        max_width = SIDEBAR_WIDTH - 28
        y = y_start

        def fit_text(font: pygame.font.Font, text: str) -> str:
            if font.size(text)[0] <= max_width:
                return text
            ellipsis = "..."
            trimmed = text
            while trimmed and font.size(trimmed + ellipsis)[0] > max_width:
                trimmed = trimmed[:-1]
            return (trimmed + ellipsis) if trimmed else ellipsis

        if max_bottom is not None and y + 36 > max_bottom:
            return y

        title_surf = self.font_lg.render(fit_text(self.font_lg, title), True, (210, 215, 220))
        self.screen.blit(title_surf, (left, y))
        y += 36

        for line in lines:
            font = line_font or self.font_md
            if max_bottom is not None and y + line_step > max_bottom:
                break
            line_surf = font.render(fit_text(font, line), True, (180, 185, 190))
            self.screen.blit(line_surf, (left, y))
            y += line_step
        return y

    def draw_overlay(self, title: str, subtitle: str) -> None:
        panel = pygame.Surface((GRID_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        panel.fill((8, 10, 14, 160))
        self.screen.blit(panel, (0, 0))

        self.draw_center_text(title, (235, 235, 240), -16, self.font_xl)
        self.draw_center_text(subtitle, (210, 214, 220), 26, self.font_md)

    def draw_center_text(
        self,
        text: str,
        color: tuple[int, int, int],
        y_offset: int = 0,
        font: pygame.font.Font | None = None,
    ) -> None:
        text_font = font or self.font_md
        surf = text_font.render(text, True, color)
        rect = surf.get_rect(center=(GRID_WIDTH // 2, SCREEN_HEIGHT // 2 + y_offset))
        self.screen.blit(surf, rect)

    def current_upgrade_cost(self) -> int:
        if self.selected_tower_index is None:
            return 0
        if not (0 <= self.selected_tower_index < len(self.towers)):
            return 0
        return self.towers[self.selected_tower_index].upgrade_cost

    def selected_tower_level(self) -> int:
        if self.selected_tower_index is None:
            return 0
        if not (0 <= self.selected_tower_index < len(self.towers)):
            return 0
        return self.towers[self.selected_tower_index].level


def run_game() -> None:
    Game().run()
