SCREEN_WIDTH = 1200
SCREEN_HEIGHT = 640
SIDEBAR_WIDTH = 240
GRID_WIDTH = SCREEN_WIDTH - SIDEBAR_WIDTH

CELL_SIZE = 40
COLS = GRID_WIDTH // CELL_SIZE
ROWS = SCREEN_HEIGHT // CELL_SIZE

FPS = 60

START_GOLD = 180
BASE_HP = 20

TOWER_TYPES = {
	# Piercing tower. Default weapon/projectile faces upper-right.
	"balista": {
		"label": "Balista",
		"cost": 60,
		"range": 155,
		"damage": 16,
		"fire_rate": 1.35,
		"weapon_angle": 45,
		"projectile_angle": 45,
	},
	# Fast single-target tower. Weapon stays fixed.
	"mage": {
		"label": "Mage",
		"cost": 90,
		"range": 132,
		"damage": 12,
		"fire_rate": 2.5,
		"weapon_angle": None,
		"projectile_angle": 45,
	},
	# Slow splash tower. Default weapon/projectile faces upward.
	"cannon": {
		"label": "Cannon",
		"cost": 115,
		"range": 145,
		"damage": 28,
		"fire_rate": 0.8,
		"splash_radius": 54,
		"weapon_angle": 90,
		"projectile_angle": 90,
	},
}

TOWER_UPGRADE_MAX = 5
TOWER_UPGRADE_COST_MULTIPLIER = 0.75

PIERCE_WIDTH = 8

ENEMY_TIERS = {
	0: {
		"label": "Goblin",
		"hp": 45,
		"speed": 74,
		"reward": 12,
		"sprite_key": "enemy_0",
	},
	1: {
		"label": "Goblin Veteran",
		"hp": 70,
		"speed": 78,
		"reward": 17,
		"sprite_key": "enemy_1",
	},
	2: {
		"label": "Goblin Brute",
		"hp": 100,
		"speed": 83,
		"reward": 22,
		"sprite_key": "enemy_2",
	},
	3: {
		"label": "Goblin Chieftain",
		"hp": 145,
		"speed": 90,
		"reward": 30,
		"sprite_key": "enemy_3",
	},
}

ENEMY_MAX_TIER = max(ENEMY_TIERS)
ENEMY_HP = ENEMY_TIERS[0]["hp"]
ENEMY_SPEED = ENEMY_TIERS[0]["speed"]
ENEMY_REWARD = ENEMY_TIERS[0]["reward"]

PROJECTILE_SPEED = 320

WAVE_SIZE_BASE = 7
WAVE_INTERVAL = 5.0
SPAWN_INTERVAL = 1.0
