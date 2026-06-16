import sys
import os
import json
import argparse

# ensure project root is on sys.path so `import game.*` works when running from tools/
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import pygame

from game.maps import get_map
from game.settings import *


def draw_state(screen, game_map, state):
    screen.fill((0, 0, 0))

    for y, row in enumerate(game_map):
        for x, cell in enumerate(row):
            if cell == 1:
                pygame.draw.rect(screen, (100, 100, 100), (x * CELL_SIZE, y * CELL_SIZE, CELL_SIZE, CELL_SIZE))

    # food
    fx, fy = state["food"]
    pygame.draw.rect(screen, (255, 0, 0), (fx * CELL_SIZE, fy * CELL_SIZE, CELL_SIZE, CELL_SIZE))

    # snake
    for i, (x, y) in enumerate(state["snake"]):
        color = (0, 255, 0)
        if i == 0:
            color = (0, 150, 255)
        elif i == len(state["snake"]) - 1:
            color = (255, 255, 0)

        pygame.draw.rect(screen, color, (x * CELL_SIZE, y * CELL_SIZE, CELL_SIZE, CELL_SIZE))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("replay", type=str, help="Path to replay JSON")
    parser.add_argument("--map", type=str, default="empty")
    parser.add_argument("--fps", type=int, default=10)
    args = parser.parse_args()

    with open(args.replay, "r", encoding="utf-8") as f:
        replay = json.load(f)

    game_map = get_map(args.map)

    pygame.init()
    screen = pygame.display.set_mode((GRID_WIDTH * CELL_SIZE, GRID_HEIGHT * CELL_SIZE))
    clock = pygame.time.Clock()

    running = True
    idx = 0
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_RIGHT:
                    idx = min(idx + 1, len(replay) - 1)
                elif event.key == pygame.K_LEFT:
                    idx = max(0, idx - 1)
                elif event.key == pygame.K_SPACE:
                    # toggle autoplay
                    pass

        state = replay[idx]
        draw_state(screen, game_map, state)
        pygame.display.update()
        clock.tick(args.fps)

        idx += 1
        if idx >= len(replay):
            running = False

    pygame.quit()


if __name__ == "__main__":
    main()
