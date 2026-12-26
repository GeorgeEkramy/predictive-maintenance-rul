"""Two small networks over the last 30 cycles: one convolutional, one recurrent. Training only (PyTorch)."""

import numpy as np
import torch
from torch import nn

from .features import WINDOW


class Cnn(nn.Module):
    def __init__(self, channels: int):
        super().__init__()
        layers, width = [], channels
        for filters, kernel in ((32, 7), (48, 5), (64, 5), (64, 3)):
            layers += [nn.Conv1d(width, filters, kernel, padding="same"), nn.BatchNorm1d(filters), nn.SiLU()]
            width = filters
        self.body = nn.Sequential(*layers)
        self.head = nn.Sequential(
            nn.Flatten(), nn.Dropout(0.4), nn.Linear(width * WINDOW, 128), nn.SiLU(), nn.Linear(128, 1)
        )

    def forward(self, x):
        return self.head(self.body(x.transpose(1, 2))).squeeze(1)


class Gru(nn.Module):
    def __init__(self, channels: int):
        super().__init__()
        self.local = nn.Sequential(nn.Conv1d(channels, 48, 5, padding="same"), nn.SiLU())
        self.rnn = nn.GRU(48, 64, 2, batch_first=True, dropout=0.2)
        self.head = nn.Sequential(nn.Dropout(0.3), nn.Linear(64, 64), nn.SiLU(), nn.Linear(64, 1))

    def forward(self, x):
        states, _ = self.rnn(self.local(x.transpose(1, 2)).transpose(1, 2))
        return self.head(states[:, -1]).squeeze(1)


NETWORKS = {"cnn": Cnn, "gru": Gru}


def fit(kind: str, x: np.ndarray, y: np.ndarray, train: np.ndarray, seed: int, settings: dict) -> nn.Module:
    """Train for the whole one-cycle schedule. Targets are scaled by `clip` so that 1 means "like new"."""
    torch.manual_seed(seed)
    model = NETWORKS[kind](x.shape[2])
    inputs, targets = torch.from_numpy(x), torch.from_numpy(y / settings["clip"]).float()
    rows, batch, epochs = torch.from_numpy(train), settings["batch"], settings["epochs"]
    optimiser = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-2)
    schedule = torch.optim.lr_scheduler.OneCycleLR(
        optimiser, settings["max_lr"], total_steps=epochs * len(rows.split(batch))
    )
    beta = 8.0 / settings["clip"]
    for _ in range(epochs):
        model.train()
        for part in rows[torch.randperm(len(rows))].split(batch):
            optimiser.zero_grad()
            nn.functional.smooth_l1_loss(model(inputs[part]), targets[part], beta=beta).backward()
            nn.utils.clip_grad_norm_(model.parameters(), 5)
            optimiser.step()
            schedule.step()
    return model.eval()


@torch.no_grad()
def predict(model: nn.Module, x: np.ndarray, clip: float) -> np.ndarray:
    return np.concatenate([(model(part) * clip).numpy() for part in torch.from_numpy(x).split(4096)])


def export(model: nn.Module, channels: int, path: str) -> None:
    """To ONNX, so that serving needs no PyTorch."""
    torch.onnx.export(
        model,
        (torch.zeros(2, WINDOW, channels),),
        path,
        input_names=["x"],
        output_names=["y"],
        dynamic_axes={"x": {0: "n"}, "y": {0: "n"}},
        dynamo=False,
    )
