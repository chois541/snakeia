import os
import random
import csv
import torch
import torch.nn as nn
import torch.optim as optim
import numpy as np
from collections import deque
import argparse

try:
    from tqdm import trange
except ImportError:
    def trange(total, desc=None):
        return range(total)

from game.environment import Environment
from models.dqn_model import DQN


class ReplayBuffer:
    def __init__(self, capacity=10000):
        self.buffer = deque(maxlen=capacity)

    def push(self, state, action, reward, next_state, done):
        self.buffer.append((state, action, reward, next_state, done))

    def sample(self, batch_size):
        batch = random.sample(self.buffer, batch_size)
        states, actions, rewards, next_states, dones = zip(*batch)
        return (
            np.array(states, dtype=np.float32),
            np.array(actions, dtype=np.int64),
            np.array(rewards, dtype=np.float32),
            np.array(next_states, dtype=np.float32),
            np.array(dones, dtype=np.uint8)
        )

    def __len__(self):
        return len(self.buffer)


def state_from_env(env):
    s = env.snake.get_state(env.food, env.map)
    return np.array([float(x) for x in s], dtype=np.float32)


def set_global_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def parse_maps(raw_value):
    maps = [part.strip() for part in raw_value.split(",") if part.strip()]
    valid = {"empty", "obstacles", "random"}
    invalid = [name for name in maps if name not in valid]
    if invalid:
        raise ValueError(f"Invalid map names: {invalid}. Valid maps: {sorted(valid)}")
    if not maps:
        raise ValueError("At least one map name is required in --maps")
    return maps


def choose_map_name(episode_idx, total_episodes, maps, use_curriculum):
    if not use_curriculum:
        return random.choice(maps)

    # If all three maps are available, progressively increase difficulty.
    if all(name in maps for name in ("empty", "obstacles", "random")):
        progress = (episode_idx + 1) / max(1, total_episodes)
        if progress < 0.4:
            weighted = ["empty"] * 7 + ["obstacles"] * 2 + ["random"]
        elif progress < 0.75:
            weighted = ["empty"] * 2 + ["obstacles"] * 5 + ["random"] * 3
        else:
            weighted = ["empty"] + ["obstacles"] * 3 + ["random"] * 6
        return random.choice(weighted)

    return random.choice(maps)


def train(
    episodes=500,
    lr=1e-3,
    gamma=0.99,
    batch_size=64,
    eps_start=1.0,
    eps_end=0.01,
    eps_decay=0.995,
    model_path="models/dqn.pt",
    update_target_steps=1000,
    log_interval=50,
    maps=("empty", "obstacles", "random"),
    seed=42,
    curriculum=True,
    checkpoint_interval=50,
    checkpoint_dir="",
    metrics_csv_path="",
):

    model_dir = os.path.dirname(model_path)
    if model_dir:
        os.makedirs(model_dir, exist_ok=True)
    set_global_seed(seed)

    model_base_name = os.path.splitext(os.path.basename(model_path))[0]
    resolved_checkpoint_dir = ""
    if checkpoint_interval > 0:
        resolved_checkpoint_dir = checkpoint_dir or os.path.join(model_dir or ".", "checkpoints")
        os.makedirs(resolved_checkpoint_dir, exist_ok=True)

    if metrics_csv_path:
        metrics_dir = os.path.dirname(metrics_csv_path)
        if metrics_dir:
            os.makedirs(metrics_dir, exist_ok=True)
        with open(metrics_csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    "episode",
                    "map",
                    "score",
                    "total_reward",
                    "episode_steps",
                    "epsilon",
                    "global_steps",
                ]
            )

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    net = DQN().to(device)
    target = DQN().to(device)
    target.load_state_dict(net.state_dict())

    optimiz = optim.Adam(net.parameters(), lr=lr)
    buffer = ReplayBuffer(20000)

    ACTIONS = [(1, 0), (-1, 0), (0, -1), (0, 1)]

    eps = eps_start
    update_target_every_steps = update_target_steps
    step_counter = 0
    max_steps_per_episode = 2000
    map_usage = {name: 0 for name in maps}

    for ep in trange(episodes, desc="Episodes"):
        map_name = choose_map_name(ep, episodes, list(maps), curriculum)
        map_usage[map_name] = map_usage.get(map_name, 0) + 1
        env = Environment(map_name)
        state = state_from_env(env)
        total_reward = 0
        episode_steps = 0
        steps_since_food = 0
        recent_heads = deque(maxlen=50)

        while not env.game_over:

            if random.random() < eps:
                action_idx = random.randrange(len(ACTIONS))
            else:
                s_v = torch.tensor(state).unsqueeze(0).to(device)
                q = net(s_v)
                action_idx = int(q.argmax().item())

            action = ACTIONS[action_idx]
            score_before = env.score

            # distance before action
            head = env.snake.get_head()
            food_pos = env.food.position
            prev_dist = abs(head[0] - food_pos[0]) + abs(head[1] - food_pos[1])

            env.step(action)
            next_state = state_from_env(env)

            # reward shaping
            if env.game_over:
                reward = -2.0
            elif env.score > score_before:
                # stronger positive reward for eating to encourage reaching the food
                reward = 5.0
                steps_since_food = 0
            else:
                # larger small-step penalty to discourage circling
                reward = -0.02

            # distance-based reward (encourage moving closer to food), reduced scale
            new_head = env.snake.get_head()
            new_food_pos = env.food.position
            new_dist = abs(new_head[0] - new_food_pos[0]) + abs(new_head[1] - new_food_pos[1])
            dist_reward = 0.05 * (prev_dist - new_dist)
            reward += dist_reward

            # penalize long sequences without food to avoid orbiting behavior
            reward -= 0.002 * steps_since_food

            # loop detection: penalize repeated head positions more aggressively
            recent_heads.append(new_head)
            if recent_heads.count(new_head) > 4:
                reward -= 1.0
                env.game_over = True

            episode_steps += 1
            steps_since_food += 1
            if episode_steps >= max_steps_per_episode:
                reward -= 0.5
                env.game_over = True

            buffer.push(state, action_idx, reward, next_state, env.game_over)
            state = next_state
            total_reward += reward
            step_counter += 1

            if len(buffer) >= batch_size:
                states, actions, rewards, next_states, dones = buffer.sample(batch_size)

                states_v = torch.tensor(states).to(device)
                next_v = torch.tensor(next_states).to(device)
                actions_v = torch.tensor(actions).to(device)
                rewards_v = torch.tensor(rewards).to(device)
                dones_v = torch.tensor(dones, dtype=torch.float32).to(device)

                q_vals = net(states_v)
                q_val = q_vals.gather(1, actions_v.unsqueeze(1)).squeeze(1)

                with torch.no_grad():
                    # Double DQN: select best actions with online network, evaluate with target
                    best_actions = net(next_v).argmax(1, keepdim=True)
                    max_next = target(next_v).gather(1, best_actions).squeeze(1)
                    expected = rewards_v + gamma * max_next * (1 - dones_v)

                loss = nn.functional.mse_loss(q_val, expected)

                optimiz.zero_grad()
                loss.backward()
                optimiz.step()

        eps = max(eps_end, eps * eps_decay)

        if metrics_csv_path:
            with open(metrics_csv_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(
                    [
                        ep,
                        map_name,
                        env.score,
                        round(total_reward, 6),
                        episode_steps,
                        round(eps, 6),
                        step_counter,
                    ]
                )

        # update target network based on total steps
        if step_counter and step_counter % update_target_every_steps == 0:
            target.load_state_dict(net.state_dict())

        if ep % log_interval == 0:
            print(
                f"Episode {ep}: map={map_name} total_reward={total_reward:.2f} "
                f"eps={eps:.3f} steps={step_counter}"
            )

        if checkpoint_interval > 0 and (ep + 1) % checkpoint_interval == 0:
            torch.save(net.state_dict(), model_path)
            checkpoint_path = os.path.join(
                resolved_checkpoint_dir,
                f"{model_base_name}_ep{ep + 1:05d}.pt",
            )
            torch.save(net.state_dict(), checkpoint_path)

    torch.save(net.state_dict(), model_path)
    print(f"Training finished. Map usage: {map_usage}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=int, default=500)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--model-path", type=str, default="models/dqn.pt")
    parser.add_argument("--update-target-steps", type=int, default=1000)
    parser.add_argument("--log-interval", type=int, default=50)
    parser.add_argument(
        "--maps",
        type=str,
        default="empty,obstacles,random",
        help="Comma-separated map names. Options: empty, obstacles, random",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--checkpoint-interval",
        type=int,
        default=50,
        help="Save model every N episodes. Set 0 to disable intermediate saves.",
    )
    parser.add_argument(
        "--checkpoint-dir",
        type=str,
        default="",
        help="Optional directory for named checkpoints (default: <model_dir>/checkpoints).",
    )
    parser.add_argument(
        "--metrics-csv",
        type=str,
        default="",
        help="Optional CSV path to store episode metrics.",
    )
    parser.add_argument(
        "--no-curriculum",
        action="store_true",
        help="Disable curriculum and sample maps uniformly",
    )
    args = parser.parse_args()

    selected_maps = parse_maps(args.maps)

    train(
        episodes=args.episodes,
        lr=args.lr,
        batch_size=args.batch_size,
        model_path=args.model_path,
        update_target_steps=args.update_target_steps,
        log_interval=args.log_interval,
        maps=selected_maps,
        seed=args.seed,
        curriculum=not args.no_curriculum,
        checkpoint_interval=args.checkpoint_interval,
        checkpoint_dir=args.checkpoint_dir,
        metrics_csv_path=args.metrics_csv,
    )
