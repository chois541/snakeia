import argparse
import random
import statistics
from agents.rl_agent import RLAgent
from game.environment import Environment

ACTIONS = [
    (1, 0),
    (-1, 0),
    (0, -1),
    (0, 1)
]


def evaluate(agent, episodes=100, map_name="empty"):
    scores = []
    steps = []
    for ep in range(episodes):
        env = Environment(map_name)
        while not env.game_over:
            action = agent.get_action(env)
            env.step(action)
        scores.append(env.score)
        steps.append(env.snake)
    return scores


class RandomAgent:
    def get_action(self, env):
        return random.choice(ACTIONS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--episodes", type=int, default=100)
    parser.add_argument("--model-path", type=str, default="models/dqn.pt")
    parser.add_argument("--map", type=str, default="empty")
    args = parser.parse_args()

    rl = RLAgent(model_path=args.model_path)
    rand = RandomAgent()

    print(f"Evaluating RL agent for {args.episodes} episodes on map '{args.map}'...")
    rl_scores = evaluate(rl, episodes=args.episodes, map_name=args.map)
    print("RL scores: count=", len(rl_scores))
    print(f"mean={statistics.mean(rl_scores):.3f} median={statistics.median(rl_scores):.3f} max={max(rl_scores)} min={min(rl_scores)} stdev={statistics.pstdev(rl_scores):.3f}")

    print(f"Evaluating random agent for {args.episodes} episodes on map '{args.map}'...")
    rand_scores = evaluate(rand, episodes=args.episodes, map_name=args.map)
    print("Random scores: count=", len(rand_scores))
    print(f"mean={statistics.mean(rand_scores):.3f} median={statistics.median(rand_scores):.3f} max={max(rand_scores)} min={min(rand_scores)} stdev={statistics.pstdev(rand_scores):.3f}")

    # simple comparison
    better = sum(1 for a, b in zip(rl_scores, rand_scores) if a > b)
    tie = sum(1 for a, b in zip(rl_scores, rand_scores) if a == b)
    print(f"RL better than random in {better}/{args.episodes} episodes, ties {tie}.")
