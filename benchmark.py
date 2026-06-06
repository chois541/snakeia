import argparse
import random
import statistics

import numpy as np
import torch

from agents.agent_factory import create_agent
from agents.rl_agent import RLAgent
from game.environment import Environment


def parse_csv(raw_value):
    return [part.strip() for part in raw_value.split(",") if part.strip()]


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def build_agent(agent_name, model_path):
    if agent_name == "rl":
        return RLAgent(model_path=model_path)
    return create_agent(agent_name)


def run_single_game(agent_name, map_name, max_steps, model_path, seed):
    set_seed(seed)
    env = Environment(map_name)
    agent = build_agent(agent_name, model_path)

    steps = 0
    while not env.game_over and steps < max_steps:
        action = agent.get_action(env)
        env.step(action)
        steps += 1

    return env.score, steps


def run_benchmark(agents, maps, n_games, max_steps, seed, model_path):
    print("===== BENCHMARK CONFIG =====")
    print(f"Agents: {agents}")
    print(f"Maps: {maps}")
    print(f"Games per pair: {n_games}")
    print(f"Max steps: {max_steps}")
    print(f"Base seed: {seed}")
    print()

    results = {}
    for map_idx, map_name in enumerate(maps):
        for agent_name in agents:
            scores = []
            steps_list = []

            for game in range(n_games):
                game_seed = seed + map_idx * 10000 + game
                score, steps = run_single_game(
                    agent_name=agent_name,
                    map_name=map_name,
                    max_steps=max_steps,
                    model_path=model_path,
                    seed=game_seed,
                )
                scores.append(score)
                steps_list.append(steps)

            key = (agent_name, map_name)
            results[key] = {
                "avg_score": statistics.mean(scores),
                "std_score": statistics.pstdev(scores),
                "max_score": max(scores),
                "min_score": min(scores),
                "avg_steps": statistics.mean(steps_list),
            }

    print("===== SUMMARY =====")
    for map_name in maps:
        print(f"Map: {map_name}")
        for agent_name in agents:
            row = results[(agent_name, map_name)]
            print(
                f"  Agent={agent_name:6s} "
                f"avg={row['avg_score']:.2f} std={row['std_score']:.2f} "
                f"max={row['max_score']:3d} min={row['min_score']:3d} "
                f"avg_steps={row['avg_steps']:.1f}"
            )
        print()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--agents", type=str, default="bfs,simple,rl")
    parser.add_argument("--maps", type=str, default="empty,obstacles,random")
    parser.add_argument("--games", type=int, default=20)
    parser.add_argument("--max-steps", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=123)
    parser.add_argument("--model-path", type=str, default="models/dqn.pt")
    args = parser.parse_args()

    selected_agents = parse_csv(args.agents)
    selected_maps = parse_csv(args.maps)

    valid_agents = {"bfs", "simple", "rl"}
    valid_maps = {"empty", "obstacles", "random"}

    invalid_agents = [a for a in selected_agents if a not in valid_agents]
    invalid_maps = [m for m in selected_maps if m not in valid_maps]
    if invalid_agents:
        raise ValueError(f"Invalid agents: {invalid_agents}. Valid: {sorted(valid_agents)}")
    if invalid_maps:
        raise ValueError(f"Invalid maps: {invalid_maps}. Valid: {sorted(valid_maps)}")

    run_benchmark(
        agents=selected_agents,
        maps=selected_maps,
        n_games=args.games,
        max_steps=args.max_steps,
        seed=args.seed,
        model_path=args.model_path,
    )