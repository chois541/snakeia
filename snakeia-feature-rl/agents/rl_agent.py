import os
import logging
import torch
from game.environment import Environment
from models.dqn_model import DQN


class RLAgent:
    """Agente que usa un modelo DQN guardado para inferencia.

    Usa las mismas acciones que los demás agentes: [(1,0), (-1,0), (0,-1), (0,1)].
    """

    ACTIONS = [
        (1, 0),
        (-1, 0),
        (0, -1),
        (0, 1)
    ]

    def __init__(self, model_path="models/dqn.pt"):
        self.model_path = model_path
        self.device = torch.device("cpu")
        self.net = DQN()

        if os.path.exists(self.model_path):
            try:
                data = torch.load(self.model_path, map_location=self.device)
                self.net.load_state_dict(data)
            except Exception as e:
                logging.warning(f"Failed to load model {self.model_path}: {e}")

    def get_action(self, env):
        state = env.snake.get_state(env.food, env.map)
        state_v = torch.tensor([float(x) for x in state], dtype=torch.float32).unsqueeze(0)

        self.net.eval()
        with torch.no_grad():
            qvals = self.net(state_v)

        action_idx = int(qvals.argmax().item())

        return self.ACTIONS[action_idx]
