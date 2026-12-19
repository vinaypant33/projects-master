"""Image data: scikit-learn's bundled handwritten digits, prepared for transfer learning.

`load_digits` ships inside scikit-learn (1,797 8x8 grayscale images), so
nothing is downloaded. To mimic a transfer-learning setting, the ten classes
are split into two disjoint tasks:

- source task: digits 0-4, all their labels available (stands in for the large
  generic dataset a backbone is pretrained on)
- target task: digits 5-9, only a few labelled images per class (the new
  problem the model is adapted to)
"""
from __future__ import annotations

import numpy as np
import torch
import torch.nn.functional as F
from sklearn.datasets import load_digits

SOURCE_CLASSES = (0, 1, 2, 3, 4)
TARGET_CLASSES = (5, 6, 7, 8, 9)


def load(size: int = 16) -> tuple[np.ndarray, np.ndarray]:
    """Images as float32 (n, size, size) in [0, 1] and integer labels."""
    d = load_digits()
    x = torch.tensor(d.images / 16.0, dtype=torch.float32).unsqueeze(1)
    if size != 8:
        x = F.interpolate(x, size=(size, size), mode="bilinear", align_corners=False)
    return x.squeeze(1).numpy(), d.target.astype(np.int64)


def task(images: np.ndarray, labels: np.ndarray, classes) -> tuple[np.ndarray, np.ndarray]:
    """Images of the given classes, labels re-indexed to 0..len(classes)-1."""
    mask = np.isin(labels, classes)
    remap = {c: i for i, c in enumerate(classes)}
    return images[mask], np.array([remap[v] for v in labels[mask]], dtype=np.int64)


def split(labels: np.ndarray, val: float = 0.2, test: float = 0.3, seed: int = 0):
    """Stratified index split (train, val, test)."""
    rng = np.random.default_rng(seed)
    parts = ([], [], [])
    for c in np.unique(labels):
        idx = rng.permutation(np.flatnonzero(labels == c))
        n_test, n_val = int(round(len(idx) * test)), int(round(len(idx) * val))
        parts[2].append(idx[:n_test])
        parts[1].append(idx[n_test:n_test + n_val])
        parts[0].append(idx[n_test + n_val:])
    return tuple(np.sort(np.concatenate(p)) for p in parts)


def few_shot(labels: np.ndarray, idx: np.ndarray, per_class: int, seed: int = 0) -> np.ndarray:
    """At most `per_class` indices of each class from idx."""
    rng = np.random.default_rng(seed)
    return np.sort(np.concatenate([rng.permutation(idx[labels[idx] == c])[:per_class]
                                   for c in np.unique(labels[idx])]))
