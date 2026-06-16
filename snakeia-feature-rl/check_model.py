import torch
from models.dqn_model import DQN

model_path = "models/dqn.pt"

net = DQN()
try:
    data = torch.load(model_path, map_location="cpu")
    net.load_state_dict(data)
    net.eval()
    sample = torch.randn(1, 12)
    out = net(sample)
    print("Loaded model. Sample output:", out)
    # inspect weights stats
    all_params = torch.cat([p.flatten() for p in net.parameters()])
    print(f"params: count={all_params.numel()} mean={all_params.mean():.6f} std={all_params.std():.6f} min={all_params.min():.6f} max={all_params.max():.6f}")
except Exception as e:
    print("Failed to load model:", e)
    raise
