import argparse
import random
import statistics

import numpy as np
import torch
import os
import json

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


def run_single_game(agent_name, map_name, max_steps, model_path, seed, collect_replay=False):
    set_seed(seed)
    env = Environment(map_name)
    agent = build_agent(agent_name, model_path)

    steps = 0

    # for replay and heatmap
    replay = [] if collect_replay else None
    width = len(env.map[0])
    height = len(env.map)
    heat = np.zeros((height, width), dtype=np.int32)

    while not env.game_over and steps < max_steps:
        action = agent.get_action(env)

        # record current state
        if collect_replay:
            replay.append({
                "snake": list(env.snake.body),
                "food": tuple(env.food.position),
                "action": action,
            })

        # accumulate head position
        hx, hy = env.snake.body[0]
        heat[hy, hx] += 1

        env.step(action)
        steps += 1

    # final state
    if collect_replay and replay is not None:
        replay.append({
            "snake": list(env.snake.body),
            "food": tuple(env.food.position),
            "action": None,
        })

    # normalize return values (replay may be None)
    return env.score, steps, (replay or []), heat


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
            all_replays = []
            # initialize agg_heat with proper shape to avoid conditional logic
            # use the map to determine dimensions
            tmp_env = Environment(map_name)
            h = len(tmp_env.map)
            w = len(tmp_env.map[0])
            agg_heat = np.zeros((h, w), dtype=np.int32)

            for game in range(n_games):
                game_seed = seed + map_idx * 10000 + game
                score, steps, replay, heat = run_single_game(
                    agent_name=agent_name,
                    map_name=map_name,
                    max_steps=max_steps,
                    model_path=model_path,
                    seed=game_seed,
                    collect_replay=True,
                )
                scores.append(score)
                steps_list.append(steps)
                # store replays keyed by string seed for JSON friendliness
                all_replays.append((str(game_seed), replay))

                agg_heat += heat

            key = (agent_name, map_name)
            # robust std handling: use sample stdev when possible, fallback to 0.0
            try:
                std_score = statistics.stdev(scores) if len(scores) > 1 else 0.0
            except Exception:
                std_score = 0.0

            results[key] = {
                "avg_score": statistics.mean(scores),
                "std_score": std_score,
                "max_score": max(scores),
                "min_score": min(scores),
                "avg_steps": statistics.mean(steps_list),
                "scores": scores,
                "steps": steps_list,
                "heatmap": agg_heat.tolist(),
                "replays": {s: r for s, r in all_replays},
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

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--agents", type=str, default="bfs,simple,rl")
    parser.add_argument("--maps", type=str, default="empty,obstacles,random")
    parser.add_argument("--games", type=int, default=20)
    parser.add_argument("--max-steps", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=123)
    parser.add_argument("--model-path", type=str, default="models/dqn.pt")
    parser.add_argument("--save-dir", type=str, default="benchmark_results")
    parser.add_argument("--save-replays", action="store_true")
    parser.add_argument("--save-heatmaps", action="store_true")
    parser.add_argument("--save-json", action="store_true", help="Save aggregated results as JSON")
    args = parser.parse_args()

    selected_agents = parse_csv(args.agents)
    selected_maps = parse_csv(args.maps)

    valid_agents = {"bfs", "simple", "rl", "astar"}
    valid_maps = {"empty", "obstacles", "random"}

    invalid_agents = [a for a in selected_agents if a not in valid_agents]
    invalid_maps = [m for m in selected_maps if m not in valid_maps]
    if invalid_agents:
        raise ValueError(f"Invalid agents: {invalid_agents}. Valid: {sorted(valid_agents)}")
    if invalid_maps:
        raise ValueError(f"Invalid maps: {invalid_maps}. Valid: {sorted(valid_maps)}")

    results = run_benchmark(
        agents=selected_agents,
        maps=selected_maps,
        n_games=args.games,
        max_steps=args.max_steps,
        seed=args.seed,
        model_path=args.model_path,
    )

    # save outputs if requested
    os.makedirs(args.save_dir, exist_ok=True)

    if args.save_json:
        out_path = os.path.join(args.save_dir, "results.json")
        # convert tuple keys to strings for JSON
        serializable = {}
        for (a, m), v in results.items():
            key = f"{a}_{m}"
            # ensure nested structures are plain Python types
            entry = dict(v)
            # heatmap is already a list; replays keys are strings
            serializable[key] = entry

        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(serializable, f, indent=2)
        print(f"Saved results JSON to {out_path}")

    if args.save_heatmaps:
        for (agent_name, map_name), row in results.items():
            heat = row.get("heatmap")
            if heat is None:
                continue
            arr = np.array(heat, dtype=np.int32)
            np.savez_compressed(os.path.join(args.save_dir, f"heat_{agent_name}_{map_name}.npz"), heat=arr)
        print(f"Saved heatmaps to {args.save_dir}")

    if args.save_replays:
        # save each replay as JSON per agent/map/seed
        for (agent_name, map_name), row in results.items():
            replays = row.get("replays", {})
            subdir = os.path.join(args.save_dir, "replays", f"{agent_name}_{map_name}")
            os.makedirs(subdir, exist_ok=True)
            for seed, replay in replays.items():
                fname = os.path.join(subdir, f"replay_{seed}.json")
                with open(fname, "w", encoding="utf-8") as f:
                    json.dump(replay, f)
        print(f"Saved replays to {os.path.join(args.save_dir, 'replays')}")