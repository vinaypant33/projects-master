"""Preprocessing and augmentation on (n, 1, H, W) tensors."""
from __future__ import annotations

import math

import numpy as np
import torch
import torch.nn.functional as F

# mean and std of all load_digits pixels at 16x16, fixed so every split uses the same scaling
PIXEL_MEAN = 0.3
PIXEL_STD = 0.32


def to_tensor(images: np.ndarray) -> torch.Tensor:
    x = torch.as_tensor(images, dtype=torch.float32)
    if x.dim() == 3:
        x = x.unsqueeze(1)
    return (x - PIXEL_MEAN) / PIXEL_STD


def random_affine(x: torch.Tensor, max_rotate: float = 12.0, max_shift: float = 0.1,
                  max_scale: float = 0.1, generator: torch.Generator | None = None) -> torch.Tensor:
    """Small random rotations, shifts and zooms. No flips: a mirrored 7 is not a 7."""
    n = x.shape[0]
    r = torch.rand(n, 4, generator=generator) * 2 - 1
    angle = r[:, 0] * math.radians(max_rotate)
    scale = 1 + r[:, 1] * max_scale
    cos, sin = torch.cos(angle) / scale, torch.sin(angle) / scale
    theta = torch.stack([torch.stack([cos, -sin, r[:, 2] * max_shift * 2], 1),
                         torch.stack([sin, cos, r[:, 3] * max_shift * 2], 1)], 1)
    grid = F.affine_grid(theta, x.shape, align_corners=False)
    background = (0 - PIXEL_MEAN) / PIXEL_STD
    out = F.grid_sample(x - background, grid, align_corners=False, padding_mode="zeros")
    return out + background
