"""Colors, gesture thresholds, and sizing settings for the Mark 85 HUD."""

ICE_CYAN = (255, 220, 95)
ELECTRIC_CYAN = (255, 250, 190)
GOLD = (35, 185, 255)
CRIMSON = (55, 55, 245)
WHITE = (235, 250, 255)
DIM_CYAN = (105, 105, 45)
PANEL_BG = (18, 27, 24)

PALETTES = (
    {
        "name": "ARC CYAN",
        "core": ICE_CYAN,
        "bright": ELECTRIC_CYAN,
        "structure": GOLD,
        "alert": CRIMSON,
        "dim": DIM_CYAN,
    },
    {
        "name": "CRIMSON",
        "core": (70, 75, 255),
        "bright": (190, 210, 255),
        "structure": (35, 155, 255),
        "alert": (30, 30, 200),
        "dim": (75, 55, 110),
    },
    {
        "name": "EMERALD",
        "core": (115, 255, 145),
        "bright": (220, 255, 230),
        "structure": (45, 220, 195),
        "alert": (35, 105, 255),
        "dim": (50, 105, 75),
    },
    {
        "name": "VIOLET",
        "core": (255, 125, 245),
        "bright": (255, 220, 255),
        "structure": (225, 155, 255),
        "alert": (65, 75, 255),
        "dim": (110, 70, 120),
    },
)

CAMERA_INDEX = 0
MAX_HANDS = 2
CAMERA_WIDTH = 1280
CAMERA_HEIGHT = 720
WINDOW_NAME = "MARK 85 // NANOTECH HUD"

CHARGING_SPREAD_RATIO = 2.45
SPREAD_FULL_RATIO = 3.35
PINCH_START_RATIO = 0.42
PINCH_RELEASE_RATIO = 0.72
PINCH_MAX_DURATION = 0.65
DISCHARGE_COOLDOWN = 1.4
DISCHARGE_DURATION = 0.55
FIST_HOLD_DURATION = 0.12
CLAP_DISTANCE_RATIO = 1.15
CLAP_MIN_APPROACH_SPEED = 1.8
CLAP_COOLDOWN = 0.9
PULL_RECTANGLE_CLOSE_RATIO = 0.72
PULL_RECTANGLE_OPEN_RATIO = 1.35
PULL_RECTANGLE_MAX_GESTURE_TIME = 0.9
PULL_RECTANGLE_MIN_SPEED = 2.0
PULL_RECTANGLE_COOLDOWN = 1.2
PULL_RECTANGLE_DURATION = 1.5

REALITY_BEND_RADIUS_SCALE = 3.2
REALITY_BEND_MIN_RADIUS = 70
REALITY_BEND_MAX_RADIUS = 210
REALITY_BEND_STRENGTH = 3.0
REALITY_BEND_SPEED = 2.4
REALITY_BEND_TRANSITION_SPEED = 7.0
REALITY_BEND_PALM_RADIUS_SCALE = 0.34

ASSEMBLY_DURATION = 0.35
RING_BASE_SPEED = 38.0
RING_CHARGE_SPEED = 150.0
MIN_HUD_RADIUS = 62
MAX_HUD_RADIUS = 245
HUD_RADIUS_PALM_SCALE = 2.0
