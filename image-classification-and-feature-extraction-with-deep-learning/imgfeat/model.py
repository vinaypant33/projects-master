"""CNN backbone (feature extractor) and a replaceable classification head."""
from __future__ import annotations

import torch
import torch.nn.functional as F
from torch import nn


class Backbone(nn.Module):
    """16x16x1 -> 64-d embedding.

    conv(32) -> conv(32) -> pool -> conv(64) -> conv(64) -> pool -> global average pool
    """

    def __init__(self, width: int = 32, embed_dim: int = 64):
        super().__init__()

        def block(c_in, c_out):
            return nn.Sequential(
                nn.Conv2d(c_in, c_out, 3, padding=1, bias=False), nn.BatchNorm2d(c_out), nn.ReLU(inplace=True),
                nn.Conv2d(c_out, c_out, 3, padding=1, bias=False), nn.BatchNorm2d(c_out), nn.ReLU(inplace=True),
                nn.MaxPool2d(2))

        self.blocks = nn.Sequential(block(1, width), block(width, 2 * width))
        self.proj = nn.Sequential(nn.Linear(2 * width, embed_dim), nn.ReLU(inplace=True))
        self.embed_dim = embed_dim

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.proj(self.blocks(x).mean(dim=(2, 3)))

    def features(self, x: torch.Tensor, grid: int = 2) -> torch.Tensor:
        """Mid-level features for transfer: the last conv block's map average-pooled
        to grid x grid (64 x 2 x 2 = 256-d by default). They keep coarse spatial layout
        and are less tied to the training classes than the projected embedding."""
        return F.adaptive_avg_pool2d(self.blocks(x), grid).flatten(1)


class Classifier(nn.Module):
    """Backbone + linear head.

    head_input="embedding" puts the head on the 64-d projected embedding (used
    when training from scratch); "conv" puts it on the 256-d pooled conv features
    (used for fine-tuning a pretrained backbone, whose embedding is shaped by the
    old classes).
    """

    def __init__(self, n_classes: int, backbone: Backbone | None = None, dropout: float = 0.3,
                 head_input: str = "embedding", grid: int = 2):
        super().__init__()
        self.backbone = backbone or Backbone()
        self.head_input = head_input
        self.grid = grid
        if head_input == "conv":
            in_dim = self.backbone.blocks[-1][3].out_channels * grid * grid
        else:
            in_dim = self.backbone.embed_dim
        self.head = nn.Sequential(nn.Dropout(dropout), nn.Linear(in_dim, n_classes))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        if self.head_input == "conv":
            return self.head(self.backbone.features(x, self.grid))
        return self.head(self.backbone(x))

    @torch.no_grad()
    def embed(self, x: torch.Tensor, batch: int = 512) -> torch.Tensor:
        self.eval()
        return torch.cat([self.backbone(x[i:i + batch]) for i in range(0, len(x), batch)])
