# Snake AI 🐍

A modular Snake AI platform built with Python and Pygame.

The project evolved from a simple Snake implementation into a flexible environment for experimenting with:

- Multiple agents
- Graph search algorithms
- Benchmarking
- Random map generation
- Reinforcement Learning (DQN)

---

# Features

## Agents

- Human Agent
- Simple Agent
- BFS Agent (tail-aware safe path fallback)
- RL Agent (trained DQN model)

## Maps

- Empty Map
- Obstacle Map
- Random Map Generation

## Additional Features

- Dynamic FPS controls
- Path visualization
- Agent selection menu
- Map selection menu
- Benchmark mode
- Multiple game environments

---

# Project Structure

```text
snake-ai/

├── agents/
│   ├── agent_factory.py
│   ├── bfs_agent.py
│   ├── human_agent.py
│   ├── rl_agent.py
│   └── simple_agent.py
│
├── game/
│   ├── environment.py
│   ├── food.py
│   ├── input_handler.py
│   ├── maps.py
│   ├── renderer.py
│   ├── settings.py
│   └── snake.py
│
├── benchmark.py
├── check_model.py
├── evaluate_rl.py
├── main.py
├── menu.py
├── train_rl.py
├── models/
│   ├── dqn_model.py
│   └── dqn.pt
└── requirements.txt
```

---

# Installation

Clone repository:

```bash
git clone https://github.com/dscastillol/snake-ia.git

cd snake-ia
```

Create virtual environment:

```bash
python -m venv venv
```

Activate:

Windows:

```bash
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

---

# Run Game

```bash
python main.py
```

You will be prompted to select:

- Agent
- Map

Example:

```text
Choose Agent

1 Human
2 Simple
3 BFS
4 RL (trained model)

Choose Map

1 Empty
2 Obstacles
3 Random
```

---

# Controls

## Human Agent

Arrow Keys:

```text
↑ ↓ ← →
```

## FPS Controls

Increase speed:

```text
SPACE
```

Decrease speed:

```text
LEFT SHIFT
```

---

# Benchmark Mode

Run:

```bash
python benchmark.py --agents bfs,simple,rl --maps empty,obstacles,random --games 20 --seed 123
```

This benchmark is reproducible and compares all selected agents under the same map and seed setup.

---

# Train RL (DQN)

Train on multiple maps with curriculum:

```bash
python train_rl.py --episodes 1000 --maps empty,obstacles,random --seed 42 --metrics-csv logs/train_curriculum.csv
```

Disable curriculum and sample maps uniformly:

```bash
python train_rl.py --episodes 1000 --maps empty,obstacles,random --no-curriculum --metrics-csv logs/train_uniform.csv
```

Save checkpoints every 100 episodes:

```bash
python train_rl.py --episodes 1000 --maps empty,obstacles,random --checkpoint-interval 100
```

Evaluate trained model:

```bash
python evaluate_rl.py --episodes 100 --map random --model-path models/dqn.pt
```

---

# Current Status

- BFS works well on random maps and provides stable baseline behavior.
- RL (DQN) is integrated in gameplay and evaluation scripts.
- Current RL baseline performs strongly on empty maps and can be improved further for random-map generalization.

---


# Technologies

- Python
- Pygame
- Graph Search Algorithms (BFS)
- PyTorch (DQN)