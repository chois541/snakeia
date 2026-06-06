import os
import random
import torch
import torch.nn as nn
import torch.optim as optim
import numpy as np
from collections import deque
from tqdm import trange
import argparse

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
):

    os.makedirs(os.path.dirname(model_path), exist_ok=True)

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

    for ep in trange(episodes, desc="Episodes"):
        env = Environment("empty")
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

        # update target network based on total steps
        if step_counter and step_counter % update_target_every_steps == 0:
            target.load_state_dict(net.state_dict())

        if ep % log_interval == 0:
            print(f"Episode {ep}: total_reward={total_reward:.2f} eps={eps:.3f} steps={step_counter}")

        if ep % 50 == 0:
            torch.save(net.state_dict(), model_path)

    torch.save(net.state_dict(), model_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=int, default=500)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--model-path", type=str, default="models/dqn.pt")
    parser.add_argument("--update-target-steps", type=int, default=1000)
    parser.add_argument("--log-interval", type=int, default=50)
    args = parser.parse_args()

    train(
        episodes=args.episodes,
        lr=args.lr,
        batch_size=args.batch_size,
        model_path=args.model_path,
        update_target_steps=args.update_target_steps,
        log_interval=args.log_interval,
    )
