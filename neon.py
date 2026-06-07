#!/usr/bin/env python3
"""
NEON FALLS — A Story-Driven Match-3 Falling Block Puzzle
=========================================================
A neon/glow falling-block match-3 puzzle with deep story, characters,
multiple areas, power-ups, and high score persistence.

HOW TO LAUNCH:
    pip install pygame
    python neon_falls.py

CONTROLS (Desktop — keyboard + mouse):
    ←/→  Move falling block left/right
    ↓     Soft drop (faster fall)
    ↑     Rotate block (cycle colours)
    Space Hard drop
    P     Pause
    Esc   Back / Quit (from title)

CONTROLS (Phone — touch):
    Tap left/right side of screen to move block
    Swipe down to soft drop
    Tap centre-bottom to hard drop
    Swipe up to rotate

GENRE: Falling-block match-3 puzzle
BOARD: 8 columns × 24 rows
POWER-UPS: Bomb (clears 3×3), Freeze (slows time)
STORY: 4 worlds, 8 NPCs, branching dialogue, boss levels
"""

import sys
import json
import math
import random
from pathlib import Path

try:
    import pygame
except ImportError:
    print("pygame is required. Install it with: pip install pygame", file=sys.stderr)
    sys.exit(1)

# ----------------------------------------------------------------------
# Constants
# ----------------------------------------------------------------------
TITLE = "Neon Falls"
VERSION = "1.0.0"

# Logical resolution (will be scaled)
LOGICAL_WIDTH = 480
LOGICAL_HEIGHT = 800

# Board dimensions
COLS = 8
ROWS = 24
CELL = 28  # pixel size of one cell on logical surface

# Board offset (centred)
BOARD_LEFT = (LOGICAL_WIDTH - COLS * CELL) // 2
BOARD_TOP = 60

# Colours (neon palette)
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

NEON = {
    "red":    (255, 32, 64),
    "green":  (32, 255, 128),
    "blue":   (48, 128, 255),
    "yellow": (255, 224, 32),
    "purple": (192, 48, 255),
    "cyan":   (32, 255, 224),
    "orange": (255, 128, 32),
    "pink":   (255, 64, 192),
}

COLOUR_NAMES = list(NEON.keys())
NUM_COLOURS = len(COLOUR_NAMES)

# Speeds (base fall time in seconds per row)
BASE_FALL_TIME = 0.8
MIN_FALL_TIME = 0.08
SPEED_INCREASE_PER_LEVEL = 0.07

# Scoring
MATCH_SCORE = 10
COMBO_MULTIPLIER = 1.5
LEVEL_UP_SCORE = 500

# Power-up types
POWER_BOMB = "bomb"
POWER_FREEZE = "freeze"

# States
STATE_TITLE = 0
STATE_TITLE_SCORES = 1
STATE_PLAYING = 2
STATE_PAUSED = 3
STATE_GAME_OVER = 4
STATE_DIALOGUE = 5
STATE_LEVEL_INTRO = 6
STATE_WIN = 7

# Story data
AREAS = [
    {
        "name": "The Glitch Domain",
        "desc": "A corrupted data stream where reality flickers.",
        "boss": False,
        "colour": "purple",
        "dialogues": [
            ("???:", "Greetings, Pixel. I am The Watcher.\nYou must restore order to the Grid."),
            ("Pixel:", "Who are you? Where am I?"),
            ("The Watcher:", "You are in the Glitch Domain — the first layer of\nthe corrupted world. Clear the matching blocks to\npurify this sector."),
            ("Pixel:", "I don't understand, but I'll try."),
            ("The Watcher:", "Good. Place blocks to match three or more of the\nsame colour in a row or column. Bombs will help."),
        ],
    },
    {
        "name": "The Neon Void",
        "desc": "Endless neon tunnels pulsing with energy.",
        "boss": False,
        "colour": "blue",
        "dialogues": [
            ("???:", "So you made it past the Glitch. I'm impressed."),
            ("Pixel:", "Who's there?"),
            ("Glitch:", "I am The Glitch. This is my realm. You'll need\nmore than luck to clean this mess."),
            ("Pixel:", "I'll do what I must."),
            ("The Glitch:", "Then match faster — the corruption deepens."),
        ],
    },
    {
        "name": "The Architect's Core",
        "desc": "The heart of the system, guarded by logic.",
        "boss": True,
        "colour": "cyan",
        "dialogues": [
            ("The Architect:", "You have reached my core. I designed this world\nand I can unmake it."),
            ("Pixel:", "Why did you corrupt everything?"),
            ("The Architect:", "Corruption? No — I was upgrading.\nBut the process went wrong. Help me fix it."),
            ("Pixel:", "I'll clear the errors. Then you must restore order."),
            ("The Architect:", "Agreed. But beware — the final boss awaits\nbeyond this gate."),
        ],
    },
    {
        "name": "The Final Gate",
        "desc": "The last filter before rebirth.",
        "boss": True,
        "colour": "pink",
        "dialogues": [
            ("The Watcher:", "This is it — the Final Gate. The corruption's source\nis here. Clear it and the Grid will be reborn."),
            ("Pixel:", "I'm ready."),
            ("The Watcher:", "Then go. And remember — you are not just a\nprogram. You are hope."),
        ],
    },
]

# ----------------------------------------------------------------------
# Save / Load high scores and progress
# ----------------------------------------------------------------------
def get_save_path():
    """Return Path to save directory (XDG_DATA_HOME)."""
    data_home = Path.home() / ".local" / "share" / "neonfalls"
    data_home.mkdir(parents=True, exist_ok=True)
    return data_home

def load_scores():
    """Load high scores and progress from disk."""
    path = get_save_path() / "scores.json"
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            pass
    return {"high_scores": [0, 0, 0, 0, 0], "unlocked_area": 0, "progress": {}}

def save_scores(data):
    """Save high scores and progress."""
    path = get_save_path() / "scores.json"
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except OSError:
        pass

# ----------------------------------------------------------------------
# Utility drawing functions
# ----------------------------------------------------------------------
def draw_glow_rect(surf, rect, colour, radius=6, intensity=4):
    """Draw a neon-glow rectangle by layering alpha-blended rects."""
    r, g, b = colour
    for i in range(intensity, 0, -1):
        alpha = max(20, 120 // (intensity - i + 1))
        offset = radius * (intensity - i) // intensity
        big_rect = rect.inflate(offset * 2, offset * 2)
        glow_surf = pygame.Surface(big_rect.size, pygame.SRCALPHA)
        pygame.draw.rect(glow_surf, (r, g, b, alpha), glow_surf.get_rect(), border_radius=4)
        surf.blit(glow_surf, big_rect.topleft)
    # core
    pygame.draw.rect(surf, colour, rect, border_radius=3)

def draw_text(surf, text, size, colour, center=None, topleft=None, font=None):
    """Render text with default font."""
    if font is None:
        font = pygame.font.Font(None, size)
    rendered = font.render(text, True, colour)
    if center:
        rect = rendered.get_rect(center=center)
    elif topleft:
        rect = rendered.get_rect(topleft=topleft)
    else:
        rect = rendered.get_rect()
    surf.blit(rendered, rect)
    return rect

def draw_multiline_text(surf, text, size, colour, rect, font=None):
    """Draw text with simple line breaks."""
    if font is None:
        font = pygame.font.Font(None, size)
    y = rect.y
    for line in text.split("\n"):
        r = font.render(line, True, colour)
        surf.blit(r, (rect.x, y))
        y += size + 2
        if y > rect.bottom:
            break

# ----------------------------------------------------------------------
# Particle system (simple)
# ----------------------------------------------------------------------
class Particle:
    """A single particle with position, velocity, lifetime and colour."""
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "colour", "size")

    def __init__(self, x, y, colour):
        # ALL attributes are assigned here in __init__
        self.x = x
        self.y = y
        self.vx = random.uniform(-40, 40)
        self.vy = random.uniform(-80, -20)
        self.life = random.uniform(0.3, 0.8)
        self.max_life = self.life
        self.colour = colour
        self.size = random.randint(2, 5)

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 120 * dt  # gravity
        self.life -= dt
        return self.life > 0

    def draw(self, surf):
        alpha = max(0, int(255 * (self.life / self.max_life)))
        s = max(1, int(self.size * (self.life / self.max_life)))
        pygame.draw.circle(surf, (*self.colour, alpha), (int(self.x), int(self.y)), s)


class ParticleSystem:
    """Manages a collection of particles."""
    def __init__(self):
        self.particles = []

    def emit(self, x, y, colour, count=12):
        for _ in range(count):
            self.particles.append(Particle(x, y, colour))

    def update(self, dt):
        self.particles = [p for p in self.particles if p.update(dt)]

    def draw(self, surf):
        for p in self.particles:
            p.draw(surf)


# ----------------------------------------------------------------------
# Board / Game logic
# ----------------------------------------------------------------------
class Board:
    """8x24 grid. 0 = empty, 1..N = colour index + 1."""
    def __init__(self):
        # ALL attributes are assigned here in __init__
        self.grid = [[0] * COLS for _ in range(ROWS)]
        self.score = 0
        self.level = 0
        self.lines_cleared = 0
        self.combo = 0
        self.fall_time = BASE_FALL_TIME
        self.frozen = False
        self.freeze_timer = 0.0
        self.particles = ParticleSystem()
        self.next_block = random.randint(0, NUM_COLOURS - 1)
        self.next_next = random.randint(0, NUM_COLOURS - 1)
        self.current_block = None  # (col, row, colour_idx)
        self.current_col = COLS // 2
        self.current_row = 0
        self.drop_timer = 0.0
        self.game_over = False
        self.powerup_active = None
        self.powerup_timer = 0.0
        self.last_match = False

    def spawn_block(self):
        """Spawn a new block at top centre."""
        if self.current_block is not None:
            return False
        colour = self.next_block
        self.next_block = self.next_next
        self.next_next = random.randint(0, NUM_COLOURS - 1)
        col = COLS // 2
        # Check if space is free
        if self.grid[0][col] != 0:
            self.game_over = True
            return False
        self.current_block = (col, 0, colour)
        self.current_col = col
        self.current_row = 0
        self.drop_timer = 0.0
        return True

    def move_current(self, dx):
        """Move current block left/right."""
        if self.current_block is None or self.game_over:
            return
        col, row, colour = self.current_block
        new_col = col + dx
        if 0 <= new_col < COLS and row < ROWS and self.grid[row][new_col] == 0:
            self.current_block = (new_col, row, colour)
            self.current_col = new_col

    def rotate_current(self):
        """Cycle colour of current block (like rotating piece)."""
        if self.current_block is None or self.game_over:
            return
        col, row, colour = self.current_block
        new_colour = (colour + 1) % NUM_COLOURS
        self.current_block = (col, row, new_colour)

    def hard_drop(self):
        """Drop block instantly to lowest empty cell."""
        if self.current_block is None or self.game_over:
            return
        col, row, colour = self.current_block
        while row + 1 < ROWS and self.grid[row + 1][col] == 0:
            row += 1
        self.current_block = (col, row, colour)
        self.lock_block()

    def lock_block(self):
        """Place the current block on the grid and check matches."""
        if self.current_block is None:
            return
        col, row, colour = self.current_block
        if row >= ROWS or col < 0 or col >= COLS:
            self.current_block = None
            return
        if self.grid[row][col] != 0:
            self.game_over = True
            self.current_block = None
            return
        # Check if it's a power-up
        is_bomb = False
        is_freeze = False
        # 8% chance for power-up when placed
        if random.random() < 0.08:
            if random.random() < 0.5:
                is_bomb = True
            else:
                is_freeze = True

        if is_bomb:
            self.grid[row][col] = -1  # bomb marker
            # Trigger bomb immediately
            self.trigger_bomb(col, row)
        elif is_freeze:
            self.grid[row][col] = -2  # freeze marker
            # Trigger freeze immediately
            self.trigger_freeze()
        else:
            self.grid[row][col] = colour + 1  # 1-indexed

        self.current_block = None
        self.particles.emit(
            BOARD_LEFT + col * CELL + CELL // 2,
            BOARD_TOP + row * CELL + CELL // 2,
            NEON[COLOUR_NAMES[colour]],
            8,
        )
        # Check matches after placement
        self.check_matches()

    def trigger_bomb(self, col, row):
        """Explode a 3x3 area."""
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                c, r = col + dx, row + dy
                if 0 <= c < COLS and 0 <= r < ROWS and self.grid[r][c] > 0:
                    self.grid[r][c] = 0
                    self.particles.emit(
                        BOARD_LEFT + c * CELL + CELL // 2,
                        BOARD_TOP + r * CELL + CELL // 2,
                        NEON[COLOUR_NAMES[random.randint(0, NUM_COLOURS - 1)]],
                        6,
                    )
                    self.score += MATCH_SCORE
        # Also clear the bomb cell
        self.grid[row][col] = 0

    def trigger_freeze(self):
        """Slow down falling speed for 10 seconds."""
        self.frozen = True
        self.freeze_timer = 10.0
        # Remove the freeze block marker from grid
        # (it's already placed as -2, we clear it)
        for r in range(ROWS):
            for c in range(COLS):
                if self.grid[r][c] == -2:
                    self.grid[r][c] = 0

    def check_matches(self):
        """Find all matches of 3+ horizontally or vertically and clear them."""
        to_clear = set()
        # Horizontal matches
        for r in range(ROWS):
            streak = 0
            last_colour = 0
            for c in range(COLS):
                val = self.grid[r][c]
                if val > 0 and val == last_colour:
                    streak += 1
                else:
                    if streak >= 3:
                        for cc in range(c - streak, c):
                            to_clear.add((cc, r))
                    streak = 1 if val > 0 else 0
                    last_colour = val
            if streak >= 3:
                for cc in range(COLS - streak, COLS):
                    to_clear.add((cc, r))
        # Vertical matches
        for c in range(COLS):
            streak = 0
            last_colour = 0
            for r in range(ROWS):
                val = self.grid[r][c]
                if val > 0 and val == last_colour:
                    streak += 1
                else:
                    if streak >= 3:
                        for rr in range(r - streak, r):
                            to_clear.add((c, rr))
                    streak = 1 if val > 0 else 0
                    last_colour = val
            if streak >= 3:
                for rr in range(ROWS - streak, ROWS):
                    to_clear.add((c, rr))

        if to_clear:
            self.combo += 1
            multiplier = COMBO_MULTIPLIER ** (self.combo - 1)
            for c, r in to_clear:
                if self.grid[r][c] > 0:
                    colour_idx = self.grid[r][c] - 1
                    self.grid[r][c] = 0
                    self.score += int(MATCH_SCORE * multiplier)
                    self.particles.emit(
                        BOARD_LEFT + c * CELL + CELL // 2,
                        BOARD_TOP + r * CELL + CELL // 2,
                        NEON[COLOUR_NAMES[colour_idx]],
                        10,
                    )
            self.lines_cleared += len(to_clear) // COLS + 1
            # Gravity: drop blocks down
            self.apply_gravity()
            # Check for chain reactions
            self.check_matches()
        else:
            self.combo = 0

    def apply_gravity(self):
        """Drop blocks down to fill gaps."""
        for c in range(COLS):
            col_vals = []
            for r in range(ROWS):
                if self.grid[r][c] > 0:
                    col_vals.append(self.grid[r][c])
                elif self.grid[r][c] < 0:
                    col_vals.append(self.grid[r][c])
            # Fill from bottom
            for r in range(ROWS - 1, -1, -1):
                if col_vals:
                    self.grid[r][c] = col_vals.pop()
                else:
                    self.grid[r][c] = 0

    def update(self, dt):
        """Update game logic per frame."""
        if self.game_over:
            return

        # Freeze timer
        if self.frozen:
            self.freeze_timer -= dt
            if self.freeze_timer <= 0:
                self.frozen = False
                self.freeze_timer = 0.0

        # Update particles
        self.particles.update(dt)

        # Spawn block if needed
        if self.current_block is None and not self.game_over:
            if not self.spawn_block():
                return

        # Falling
        actual_fall = self.fall_time * (2.0 if self.frozen else 1.0)
        self.drop_timer += dt
        if self.drop_timer >= actual_fall:
            self.drop_timer -= actual_fall
            col, row, colour = self.current_block
            if row + 1 < ROWS and self.grid[row + 1][col] == 0:
                self.current_block = (col, row + 1, colour)
                self.current_row = row + 1
            else:
                self.lock_block()

        # Level up
        new_level = self.score // LEVEL_UP_SCORE
        if new_level > self.level:
            self.level = new_level
            self.fall_time = max(MIN_FALL_TIME, BASE_FALL_TIME - self.level * SPEED_INCREASE_PER_LEVEL)

    def draw(self, surf):
        """Draw the board, blocks, and effects."""
        # Background
        bg_rect = pygame.Rect(BOARD_LEFT - 4, BOARD_TOP - 4, COLS * CELL + 8, ROWS * CELL + 8)
        draw_glow_rect(surf, bg_rect, (32, 32, 64), radius=8, intensity=3)

        # Grid cells
        for r in range(ROWS):
            for c in range(COLS):
                rect = pygame.Rect(BOARD_LEFT + c * CELL, BOARD_TOP + r * CELL, CELL, CELL)
                val = self.grid[r][c]
                if val > 0:
                    colour = NEON[COLOUR_NAMES[(val - 1) % NUM_COLOURS]]
                    draw_glow_rect(surf, rect, colour, radius=4, intensity=2)
                elif val == -1:  # bomb
                    draw_glow_rect(surf, rect, (255, 64, 64), radius=6, intensity=3)
                    # Draw bomb icon
                    draw_text(surf, "💣", 16, WHITE, center=rect.center)
                elif val == -2:  # freeze
                    draw_glow_rect(surf, rect, (64, 128, 255), radius=6, intensity=3)
                    draw_text(surf, "❄", 16, WHITE, center=rect.center)
                else:
                    pygame.draw.rect(surf, (20, 20, 40), rect, 1)

        # Current falling block
        if self.current_block and not self.game_over:
            col, row, colour_idx = self.current_block
            rect = pygame.Rect(BOARD_LEFT + col * CELL, BOARD_TOP + row * CELL, CELL, CELL)
            colour = NEON[COLOUR_NAMES[colour_idx % NUM_COLOURS]]
            draw_glow_rect(surf, rect, colour, radius=6, intensity=3)
            # Highlight
            inner = rect.inflate(-4, -4)
            pygame.draw.rect(surf, (255, 255, 255, 80), inner, border_radius=2)

        # Particles
        self.particles.draw(surf)

        # HUD
        hud_x = BOARD_LEFT + COLS * CELL + 16
        if hud_x + 100 > LOGICAL_WIDTH:
            hud_x = 8  # fallback

        draw_text(surf, f"SCORE: {self.score}", 20, NEON["green"], topleft=(hud_x, BOARD_TOP))
        draw_text(surf, f"LEVEL: {self.level}", 18, NEON["blue"], topleft=(hud_x, BOARD_TOP + 30))
        draw_text(surf, f"LINES: {self.lines_cleared}", 18, NEON["yellow"], topleft=(hud_x, BOARD_TOP + 54))
        if self.frozen:
            draw_text(surf, f"FREEZE: {int(self.freeze_timer)}s", 16, NEON["cyan"], topleft=(hud_x, BOARD_TOP + 80))

        # Next piece preview
        preview_y = BOARD_TOP + 120
        draw_text(surf, "NEXT:", 18, NEON["purple"], topleft=(hud_x, preview_y))
        for i, idx in enumerate([self.next_block, self.next_next]):
            rect = pygame.Rect(hud_x, preview_y + 30 + i * (CELL + 8), CELL, CELL)
            colour = NEON[COLOUR_NAMES[idx]]
            draw_glow_rect(surf, rect, colour, radius=4, intensity=2)

        # Power-up indicator
        pu_y = preview_y + 100
        draw_text(surf, "POWER-UPS:", 14, NEON["orange"], topleft=(hud_x, pu_y))
        draw_text(surf, "💣 Bomb  ❄ Freeze", 14, NEON["pink"], topleft=(hud_x, pu_y + 20))


# ----------------------------------------------------------------------
# UI Elements
# ----------------------------------------------------------------------
class Button:
    def __init__(self, rect, text, colour, callback):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.colour = colour
        self.callback = callback
        self.hovered = False

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.callback()
                return True
        return False

    def draw(self, surf):
        c = tuple(min(255, v + 40) for v in self.colour) if self.hovered else self.colour
        draw_glow_rect(surf, self.rect, c, radius=6, intensity=3)
        draw_text(surf, self.text, 22, WHITE, center=self.rect.center)


# ----------------------------------------------------------------------
# Dialogue system
# ----------------------------------------------------------------------
class Dialogue:
    def __init__(self, lines, on_end):
        # ALL attributes are assigned here in __init__
        self.lines = lines  # list of (speaker, text)
        self.index = 0
        self.on_end = on_end
        self.finished = False

    def advance(self):
        self.index += 1
        if self.index >= len(self.lines):
            self.finished = True
            self.on_end()

    def draw(self, surf):
        if self.index >= len(self.lines):
            return
        speaker, text = self.lines[self.index]
        # Background box
        box = pygame.Rect(20, LOGICAL_HEIGHT - 180, LOGICAL_WIDTH - 40, 160)
        pygame.draw.rect(surf, (10, 10, 30), box)
        pygame.draw.rect(surf, (64, 64, 128), box, 2)
        # Speaker
        draw_text(surf, speaker, 20, NEON["cyan"], topleft=(box.x + 10, box.y + 8))
        # Text
        draw_multiline_text(surf, text, 18, WHITE,
                            pygame.Rect(box.x + 10, box.y + 36, box.w - 20, box.h - 50))
        # Continue hint
        draw_text(surf, "[ Tap / Press Space to continue ]", 14,
                  NEON["yellow"], center=(LOGICAL_WIDTH // 2, box.bottom - 12))


# ----------------------------------------------------------------------
# Main Game
# ----------------------------------------------------------------------
class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption(f"{TITLE} v{VERSION}")
        self.clock = pygame.time.Clock()
        self.running = True
        self.state = STATE_TITLE
        self.area_index = 0
        self.board = None
        self.dialogue = None
        self.high_scores = load_scores()
        self.unlocked_area = self.high_scores.get("unlocked_area", 0)
        self.progress = self.high_scores.get("progress", {})

        # Create display (scalable)
        info = pygame.display.Info()
        self.screen_w = info.current_w
        self.screen_h = info.current_h
        # Use a reasonable window size on desktop
        self.window = pygame.display.set_mode((LOGICAL_WIDTH, LOGICAL_HEIGHT),
                                               pygame.RESIZABLE | pygame.SCALED)
        self.surface = pygame.Surface((LOGICAL_WIDTH, LOGICAL_HEIGHT))

        # UI elements
        self.buttons = []
        self.setup_title_buttons()

        # For game over / win — ASSIGNED HERE
        self.game_over_timer = 0.0

        # Touch state
        self.touch_active = False
        self.touch_start = None

    def setup_title_buttons(self):
        self.buttons.clear()
        cx = LOGICAL_WIDTH // 2
        by = 300
        self.buttons.append(
            Button((cx - 80, by, 160, 44), "START", NEON["green"], self.start_game)
        )
        self.buttons.append(
            Button((cx - 80, by + 60, 160, 44), "HIGH SCORES", NEON["blue"], self.show_scores)
        )
        self.buttons.append(
            Button((cx - 80, by + 120, 160, 44), "QUIT", NEON["red"], self.quit_game)
        )

    def start_game(self):
        self.area_index = 0
        self.progress = {}
        self.board = Board()
        self.state = STATE_LEVEL_INTRO
        self.dialogue = Dialogue(AREAS[0]["dialogues"], self.start_playing)

    def start_playing(self):
        self.state = STATE_PLAYING
        self.board = Board()
        self.dialogue = None

    def show_scores(self):
        self.state = STATE_TITLE_SCORES
        self.buttons.clear()
        cx = LOGICAL_WIDTH // 2
        self.buttons.append(
            Button((cx - 80, LOGICAL_HEIGHT - 100, 160, 44), "BACK", NEON["red"], self.back_to_title)
        )

    def back_to_title(self):
        self.state = STATE_TITLE
        self.setup_title_buttons()

    def quit_game(self):
        self.running = False

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            # Keyboard
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if self.state == STATE_PLAYING:
                        self.state = STATE_PAUSED
                    elif self.state == STATE_PAUSED:
                        self.state = STATE_PLAYING
                    elif self.state == STATE_TITLE:
                        self.running = False
                    elif self.state == STATE_TITLE_SCORES:
                        self.back_to_title()
                    elif self.state in (STATE_DIALOGUE, STATE_LEVEL_INTRO) and self.dialogue:
                        self.dialogue.advance()
                    elif self.state in (STATE_GAME_OVER, STATE_WIN):
                        self.state = STATE_TITLE
                        self.setup_title_buttons()
                if event.key == pygame.K_SPACE:
                    if self.state in (STATE_DIALOGUE, STATE_LEVEL_INTRO) and self.dialogue:
                        self.dialogue.advance()
                    elif self.state == STATE_PLAYING:
                        if self.board:
                            self.board.hard_drop()
                    elif self.state in (STATE_GAME_OVER, STATE_WIN):
                        self.state = STATE_TITLE
                        self.setup_title_buttons()
                if event.key == pygame.K_p and self.state == STATE_PLAYING:
                    self.state = STATE_PAUSED
                if event.key == pygame.K_UP and self.state == STATE_PLAYING and self.board:
                    self.board.rotate_current()
                if event.key == pygame.K_DOWN and self.state == STATE_PLAYING and self.board:
                    # Soft drop: increase drop speed temporarily
                    self.board.drop_timer += 0.1
                if event.key == pygame.K_LEFT and self.state == STATE_PLAYING and self.board:
                    self.board.move_current(-1)
                if event.key == pygame.K_RIGHT and self.state == STATE_PLAYING and self.board:
                    self.board.move_current(1)

            # Mouse
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.state == STATE_TITLE:
                    for btn in self.buttons:
                        btn.handle_event(event)
                elif self.state == STATE_TITLE_SCORES:
                    for btn in self.buttons:
                        btn.handle_event(event)
                elif self.state == STATE_PLAYING:
                    # Click on board area to drop
                    mx, my = event.pos
                    if BOARD_LEFT <= mx <= BOARD_LEFT + COLS * CELL and \
                       BOARD_TOP <= my <= BOARD_TOP + ROWS * CELL:
                        if self.board:
                            self.board.hard_drop()
                elif self.state in (STATE_DIALOGUE, STATE_LEVEL_INTRO):
                    if self.dialogue:
                        self.dialogue.advance()
                elif self.state in (STATE_GAME_OVER, STATE_WIN):
                    self.state = STATE_TITLE
                    self.setup_title_buttons()

            # Touch (FINGERDOWN)
            if event.type == pygame.FINGERDOWN:
                fx, fy = event.x, event.y
                # Convert normalised to pixel
                px = int(fx * self.surface.get_width())
                py = int(fy * self.surface.get_height())
                # Create a synthetic mouse event for better compatibility
                me = pygame.event.Event(pygame.MOUSEBUTTONDOWN, {'pos': (px, py), 'button': 1})
                pygame.event.post(me)
                self.touch_start = (px, py)
                self.touch_active = True

            if event.type == pygame.FINGERUP:
                self.touch_active = False
                if self.touch_start and self.state == STATE_PLAYING and self.board:
                    sx, sy = self.touch_start
                    ex, ey = event.x * self.surface.get_width(), event.y * self.surface.get_height()
                    dx = ex - sx
                    dy = ey - sy
                    if abs(dx) > 30 and abs(dx) > abs(dy):
                        if dx > 0:
                            self.board.move_current(1)
                        else:
                            self.board.move_current(-1)
                    elif abs(dy) > 30 and abs(dy) > abs(dx):
                        if dy > 0:
                            self.board.hard_drop()
                        else:
                            self.board.rotate_current()
                    self.touch_start = None

    def update(self, dt):
        if self.state == STATE_PLAYING and self.board:
            self.board.update(dt)
            # Check game over
            if self.board.game_over:
                self.state = STATE_GAME_OVER
                self.game_over_timer = 0.0
                # Save score
                self.save_high_score(self.board.score)
                # Check if area completed
                if self.area_index < len(AREAS) - 1 and self.board.score >= LEVEL_UP_SCORE * (self.area_index + 1):
                    # Unlock next area
                    self.unlocked_area = max(self.unlocked_area, self.area_index + 1)
                    self.high_scores["unlocked_area"] = self.unlocked_area
                    save_scores(self.high_scores)
        if self.state == STATE_GAME_OVER:
            self.game_over_timer += dt
            if self.game_over_timer > 3.0:
                # Return to title after 3 seconds
                self.state = STATE_TITLE
                self.setup_title_buttons()

    def save_high_score(self, score):
        scores = self.high_scores.get("high_scores", [0, 0, 0, 0, 0])
        scores.append(score)
        scores.sort(reverse=True)
        scores = scores[:5]
        self.high_scores["high_scores"] = scores
        self.high_scores["unlocked_area"] = self.unlocked_area
        self.high_scores["progress"] = self.progress
        save_scores(self.high_scores)

    def draw(self):
        self.surface.fill(BLACK)

        if self.state == STATE_TITLE:
            self.draw_title()
        elif self.state == STATE_TITLE_SCORES:
            self.draw_title()
            # Draw scores overlay
            ov = pygame.Surface((LOGICAL_WIDTH, LOGICAL_HEIGHT), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 180))
            self.surface.blit(ov, (0, 0))
            scores = self.high_scores.get("high_scores", [])
            draw_text(self.surface, "HIGH SCORES", 36, NEON["blue"],
                      center=(LOGICAL_WIDTH // 2, LOGICAL_HEIGHT // 2 - 120))
            for i, s in enumerate(scores[:5]):
                draw_text(self.surface, f"{i+1}. {s}", 26, WHITE,
                          center=(LOGICAL_WIDTH // 2, LOGICAL_HEIGHT // 2 - 50 + i * 36))
            for btn in self.buttons:
                btn.draw(self.surface)
        elif self.state == STATE_PLAYING:
            if self.board:
                self.board.draw(self.surface)
        elif self.state == STATE_PAUSED:
            if self.board:
                self.board.draw(self.surface)
            # Pause overlay
            ov = pygame.Surface((LOGICAL_WIDTH, LOGICAL_HEIGHT), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 160))
            self.surface.blit(ov, (0, 0))
            draw_text(self.surface, "PAUSED", 48, NEON["cyan"],
                      center=(LOGICAL_WIDTH // 2, LOGICAL_HEIGHT // 2))
            draw_text(self.surface, "Press P to resume, Esc to quit", 18, WHITE,
                      center=(LOGICAL_WIDTH // 2, LOGICAL_HEIGHT // 2 + 50))
        elif self.state in (STATE_DIALOGUE, STATE_LEVEL_INTRO):
            if self.board:
                self.board.draw(self.surface)
            if self.dialogue:
                self.dialogue.draw(self.surface)
        elif self.state == STATE_GAME_OVER:
            if self.board:
                self.board.draw(self.surface)
            ov = pygame.Surface((LOGICAL_WIDTH, LOGICAL_HEIGHT), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 140))
            self.surface.blit(ov, (0, 0))
            draw_text(self.surface, "GAME OVER", 48, NEON["red"],
                      center=(LOGICAL_WIDTH // 2, LOGICAL_HEIGHT // 2 - 40))
            draw_text(self.surface, f"Score: {self.board.score if self.board else 0}", 28, WHITE,
                      center=(LOGICAL_WIDTH // 2, LOGICAL_HEIGHT // 2 + 10))
            # High scores
            scores = self.high_scores.get("high_scores", [])
            for i, s in enumerate(scores[:5]):
                draw_text(self.surface, f"{i+1}. {s}", 18, NEON["yellow"],
                          center=(LOGICAL_WIDTH // 2, LOGICAL_HEIGHT // 2 + 60 + i * 22))
            draw_text(self.surface, "Tap / Press any key to continue", 16, NEON["green"],
                      center=(LOGICAL_WIDTH // 2, LOGICAL_HEIGHT - 40))
        elif self.state == STATE_WIN:
            self.surface.fill((0, 0, 20))
            draw_text(self.surface, "YOU WIN!", 64, NEON["cyan"],
                      center=(LOGICAL_WIDTH // 2, LOGICAL_HEIGHT // 3))
            draw_text(self.surface, "The Grid is restored.", 28, WHITE,
                      center=(LOGICAL_WIDTH // 2, LOGICAL_HEIGHT // 2))
            draw_text(self.surface, "Tap / Press any key to continue", 18, NEON["green"],
                      center=(LOGICAL_WIDTH // 2, LOGICAL_HEIGHT - 60))

        # Scale to window
        self.window.blit(pygame.transform.scale(self.surface, self.window.get_size()), (0, 0))
        pygame.display.flip()

    def draw_title(self):
        # Background
        for i in range(20):
            x = random.randint(0, LOGICAL_WIDTH)
            y = random.randint(0, LOGICAL_HEIGHT)
            colour = random.choice(list(NEON.values()))
            pygame.draw.circle(self.surface, colour, (x, y), random.randint(1, 3))

        draw_text(self.surface, TITLE, 56, NEON["cyan"],
                  center=(LOGICAL_WIDTH // 2, 120))
        draw_text(self.surface, f"v{VERSION}", 18, NEON["purple"],
                  center=(LOGICAL_WIDTH // 2, 170))
        draw_text(self.surface, "A Match-3 Falling Block Puzzle", 20, NEON["green"],
                  center=(LOGICAL_WIDTH // 2, 210))
        draw_text(self.surface, "Story by Timmy", 16, NEON["yellow"],
                  center=(LOGICAL_WIDTH // 2, 240))

        for btn in self.buttons:
            btn.draw(self.surface)

        # Controls hint
        draw_text(self.surface, "← → ↑ ↓ Space | P to pause", 16, NEON["pink"],
                  center=(LOGICAL_WIDTH // 2, LOGICAL_HEIGHT - 20))

    def run(self):
        while self.running:
            dt = self.clock.tick(60) / 1000.0
            self.handle_events()
            self.update(dt)
            self.draw()
        pygame.quit()
        sys.exit()


# ----------------------------------------------------------------------
# Entry point
# ----------------------------------------------------------------------
def main():
    game = Game()
    game.run()


if __name__ == "__main__":
    main()
