import heapq

from game.settings import *


class AStarAgent:

    def __init__(self):
        self.current_path = []

    def get_neighbors(self, position):
        x, y = position
        return [
            (x + 1, y),
            (x - 1, y),
            (x, y + 1),
            (x, y - 1)
        ]

    def heuristic(self, a, b):
        # Manhattan distance
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    def find_path(self, start, goal, obstacles, game_map):
        width = len(game_map[0])
        height = len(game_map)

        open_heap = []
        heapq.heappush(open_heap, (self.heuristic(start, goal), 0, start))

        came_from = {start: None}
        g_scores = {start: 0}
        in_open = {start}
        visited = set()

        while open_heap:
            f, g, current = heapq.heappop(open_heap)
            in_open.discard(current)

            if current == goal:
                # Reconstruir el path desde came_from
                path = []
                node = current
                while came_from[node] is not None:
                    path.append(node)
                    node = came_from[node]
                path.reverse()
                return path

            if current in visited:
                continue
            visited.add(current)

            for neighbor in self.get_neighbors(current):
                x, y = neighbor

                if x < 0 or x >= width or y < 0 or y >= height:
                    continue

                if game_map[y][x] == 1:
                    continue

                if neighbor in obstacles:
                    continue

                tentative_g = g + 1

                if neighbor not in g_scores or tentative_g < g_scores[neighbor]:
                    g_scores[neighbor] = tentative_g
                    came_from[neighbor] = current

                    if neighbor not in in_open:
                        heapq.heappush(open_heap, (tentative_g + self.heuristic(neighbor, goal), tentative_g, neighbor))
                        in_open.add(neighbor)

        return []

    def get_action(self, env):
        snake = env.snake
        food = env.food

        obstacles = set(snake.body[:-1])

        safe_path = self._choose_path(snake, food, obstacles, env.map)

        self.current_path = safe_path

        if not safe_path:
            return snake.direction

        next_cell = safe_path[0]
        head_x, head_y = snake.body[0]
        nx, ny = next_cell

        return (nx - head_x, ny - head_y)

    def _choose_path(self, snake, food, obstacles, game_map):
        """Decide si ir a la comida es seguro; si no, seguir la cola."""
        food_path = self.find_path(snake.body[0], food.position, obstacles, game_map)

        if food_path:
            simulated_body = self.simulate_body(snake.body, food_path, eating=True)
            if self.can_reach_tail(simulated_body, game_map):
                return food_path

        # Fallback: perseguir la cola para ganar tiempo
        tail_target = snake.body[-1]
        return self.find_path(snake.body[0], tail_target, obstacles, game_map)

    def simulate_body(self, body, path, eating=False):
        """
        Simula el movimiento de la serpiente a lo largo del path.
        Si eating=True, el último paso es la comida y la serpiente crece
        (no se hace pop en ese paso).
        """
        simulated = list(body)

        for i, step in enumerate(path):
            simulated.insert(0, step)
            is_last_step = (i == len(path) - 1)
            if not (eating and is_last_step):
                simulated.pop()

        return simulated

    def can_reach_tail(self, body, game_map):
        head = body[0]
        tail = body[-1]
        obstacles = set(body[:-1])
        path = self.find_path(head, tail, obstacles, game_map)
        return len(path) > 0