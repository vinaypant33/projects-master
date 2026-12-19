"""Feature extraction: use a trained backbone as a fixed embedding.

Three ways to judge an embedding on a labelled set:

- linear probe: logistic regression on the embeddings
- k-nearest neighbours (cosine): does each image's neighbourhood share its label?
- silhouette score: how well the classes separate in embedding space
"""
from __future__ import annotations

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import silhouette_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


@torch.no_grad()
def extract(backbone: torch.nn.Module, x: torch.Tensor, layer: str = "conv", grid: int = 2,
            batch: int = 512) -> np.ndarray:
    """Features per image: layer="conv" for pooled conv-block features (default; they
    transfer better to new classes), layer="embedding" for the projected embedding."""
    backbone.eval()
    fn = (lambda b: backbone.features(b, grid)) if layer == "conv" else backbone
    return torch.cat([fn(x[i:i + batch]) for i in range(0, len(x), batch)]).numpy()


def _unit(z: np.ndarray) -> np.ndarray:
    return z / np.maximum(np.linalg.norm(z, axis=1, keepdims=True), 1e-8)


def linear_probe(z_tr, y_tr, z_te, y_te, C: float = 1.0) -> float:
    clf = make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=3000)).fit(z_tr, y_tr)
    return float(clf.score(z_te, y_te))


def knn_accuracy(z_tr, y_tr, z_te, y_te, k: int = 5) -> float:
    k = min(k, len(y_tr))
    clf = KNeighborsClassifier(n_neighbors=k).fit(_unit(z_tr), y_tr)
    return float(clf.score(_unit(z_te), y_te))


def separation(z, y) -> float:
    return float(silhouette_score(_unit(z), y, metric="euclidean"))


def nearest(z_query: np.ndarray, z_gallery: np.ndarray, k: int = 5) -> np.ndarray:
    """Indices of the k most similar gallery embeddings (cosine) for each query."""
    sims = _unit(z_query) @ _unit(z_gallery).T
    return np.argsort(-sims, axis=1)[:, :k]
