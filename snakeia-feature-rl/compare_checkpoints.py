import argparse
import csv
import glob
import os
import random
import re
import statistics

import numpy as np
import torch

from agents.bfs_agent import BFSAgent
from agents.rl_agent import RLAgent
from game.environment import Environment


def set_seed(seed):
	random.seed(seed)
	np.random.seed(seed)
	torch.manual_seed(seed)


def run_episode(agent, map_name, max_steps, seed):
	set_seed(seed)
	env = Environment(map_name)
	steps = 0

	while not env.game_over and steps < max_steps:
		action = agent.get_action(env)
		env.step(action)
		steps += 1

	return env.score, steps


def evaluate_agent(agent_factory, episodes, map_name, max_steps, base_seed):
	scores = []
	steps = []

	for ep in range(episodes):
		agent = agent_factory()
		score, step_count = run_episode(
			agent=agent,
			map_name=map_name,
			max_steps=max_steps,
			seed=base_seed + ep,
		)
		scores.append(score)
		steps.append(step_count)

	return {
		"mean_score": statistics.mean(scores),
		"std_score": statistics.pstdev(scores),
		"max_score": max(scores),
		"min_score": min(scores),
		"mean_steps": statistics.mean(steps),
	}


def parse_episode_from_name(path):
	name = os.path.basename(path)
	match = re.search(r"_ep(\d+)\.pt$", name)
	if not match:
		return None
	return int(match.group(1))


def list_checkpoints(checkpoint_dir):
	pattern = os.path.join(checkpoint_dir, "*.pt")
	found = glob.glob(pattern)

	def sort_key(path):
		episode = parse_episode_from_name(path)
		if episode is None:
			return (1, os.path.basename(path))
		return (0, episode)

	return sorted(found, key=sort_key)


def maybe_plot(rows, output_png):
	if not output_png:
		return

	try:
		import matplotlib.pyplot as plt
	except ImportError:
		print("matplotlib not installed; skipping plot generation.")
		return

	rl_points = []
	bfs_value = None

	for row in rows:
		if row["label"] == "bfs":
			bfs_value = row["mean_score"]
			continue

		episode = row["episode"]
		if episode is None:
			continue
		rl_points.append((episode, row["mean_score"]))

	rl_points.sort(key=lambda item: item[0])

	plt.figure(figsize=(9, 5))
	if rl_points:
		x, y = zip(*rl_points)
		plt.plot(x, y, marker="o", label="RL checkpoints")

	if bfs_value is not None:
		plt.axhline(bfs_value, linestyle="--", label="BFS baseline")

	plt.title("RL Checkpoint Progress vs BFS")
	plt.xlabel("Episode checkpoint")
	plt.ylabel("Average score")
	plt.legend()
	plt.grid(alpha=0.3)

	out_dir = os.path.dirname(output_png)
	if out_dir:
		os.makedirs(out_dir, exist_ok=True)
	plt.tight_layout()
	plt.savefig(output_png)
	print(f"Saved plot: {output_png}")


def main():
	parser = argparse.ArgumentParser()
	parser.add_argument("--checkpoint-dir", type=str, default="models/checkpoints")
	parser.add_argument("--latest-model", type=str, default="models/dqn.pt")
	parser.add_argument("--episodes", type=int, default=40)
	parser.add_argument("--map", type=str, default="random")
	parser.add_argument("--max-steps", type=int, default=5000)
	parser.add_argument("--seed", type=int, default=123)
	parser.add_argument("--output-csv", type=str, default="logs/checkpoint_comparison.csv")
	parser.add_argument("--output-plot", type=str, default="logs/checkpoint_comparison.png")
	args = parser.parse_args()

	if args.map not in {"empty", "obstacles", "random"}:
		raise ValueError("--map must be one of: empty, obstacles, random")

	checkpoints = list_checkpoints(args.checkpoint_dir) if os.path.isdir(args.checkpoint_dir) else []

	rows = []

	bfs_result = evaluate_agent(
		agent_factory=BFSAgent,
		episodes=args.episodes,
		map_name=args.map,
		max_steps=args.max_steps,
		base_seed=args.seed,
	)
	rows.append(
		{
			"label": "bfs",
			"episode": None,
			"path": "",
			**bfs_result,
		}
	)

	for path in checkpoints:
		result = evaluate_agent(
			agent_factory=lambda p=path: RLAgent(model_path=p),
			episodes=args.episodes,
			map_name=args.map,
			max_steps=args.max_steps,
			base_seed=args.seed,
		)
		rows.append(
			{
				"label": os.path.basename(path),
				"episode": parse_episode_from_name(path),
				"path": path,
				**result,
			}
		)

	if os.path.exists(args.latest_model):
		latest_result = evaluate_agent(
			agent_factory=lambda: RLAgent(model_path=args.latest_model),
			episodes=args.episodes,
			map_name=args.map,
			max_steps=args.max_steps,
			base_seed=args.seed,
		)
		rows.append(
			{
				"label": "rl_latest",
				"episode": None,
				"path": args.latest_model,
				**latest_result,
			}
		)

	output_dir = os.path.dirname(args.output_csv)
	if output_dir:
		os.makedirs(output_dir, exist_ok=True)

	with open(args.output_csv, "w", newline="", encoding="utf-8") as f:
		writer = csv.writer(f)
		writer.writerow(
			[
				"label",
				"episode",
				"model_path",
				"mean_score",
				"std_score",
				"max_score",
				"min_score",
				"mean_steps",
			]
		)
		for row in rows:
			writer.writerow(
				[
					row["label"],
					"" if row["episode"] is None else row["episode"],
					row["path"],
					round(row["mean_score"], 6),
					round(row["std_score"], 6),
					row["max_score"],
					row["min_score"],
					round(row["mean_steps"], 6),
				]
			)

	print(f"Saved comparison CSV: {args.output_csv}")
	print(f"Rows: {len(rows)}")
	for row in rows:
		print(
			f"{row['label']}: mean={row['mean_score']:.2f} std={row['std_score']:.2f} "
			f"max={row['max_score']} min={row['min_score']}"
		)

	maybe_plot(rows, args.output_plot)


if __name__ == "__main__":
	main()
