import numpy as np
import pytest
import torch

from imgfeat.data import SOURCE_CLASSES, TARGET_CLASSES, few_shot, load, split, task
from imgfeat.model import Backbone, Classifier
from imgfeat.train import accuracy, fit
from imgfeat.transforms import random_affine, to_tensor


@pytest.fixture(scope="module")
def digits():
    return load()


def test_load_shapes_and_range(digits):
    X, y = digits
    assert X.shape == (1797, 16, 16) and X.dtype == np.float32
    assert 0 <= X.min() and X.max() <= 1.0 + 1e-6
    assert set(y) == set(range(10))


def test_tasks_are_disjoint_and_reindexed(digits):
    X, y = digits
    _, ys = task(X, y, SOURCE_CLASSES)
    _, yt = task(X, y, TARGET_CLASSES)
    assert set(ys) == set(yt) == set(range(5))
    assert len(ys) + len(yt) == len(y)


def test_split_and_few_shot(digits):
    _, y = digits
    tr, va, te = split(y)
    assert not (set(tr) & set(va)) and not (set(tr) & set(te))
    assert len(tr) + len(va) + len(te) == len(y)
    fs = few_shot(y, tr, 3)
    assert np.bincount(y[fs]).tolist() == [3] * 10


def test_augmentation_is_identity_with_zero_ranges(digits):
    x = to_tensor(digits[0][:8])
    assert torch.allclose(random_affine(x, 0, 0, 0), x, atol=1e-5)
    moved = random_affine(x, generator=torch.Generator().manual_seed(1))
    assert moved.shape == x.shape and not torch.allclose(moved, x)


def test_model_shapes():
    m = Classifier(7, Backbone(embed_dim=16))
    x = torch.zeros(2, 1, 16, 16)
    assert m(x).shape == (2, 7) and m.embed(x).shape == (2, 16)


def test_short_training_learns(digits):
    X, y = digits
    tr, va, te = split(y)
    x = to_tensor(X)
    m = Classifier(10)
    history = fit(m, x[tr], y[tr], x[va], y[va], epochs=3, patience=3)
    assert len(history) == 3
    assert {"train_loss", "val_loss", "val_acc", "lr"} <= set(history[0])
    assert accuracy(m, x[te], y[te]) > 0.6


def test_feature_extraction_and_probes():
    from imgfeat.features import extract, knn_accuracy, linear_probe, nearest, separation

    bb = Backbone()
    x = torch.randn(40, 1, 16, 16)
    assert extract(bb, x).shape == (40, 256)
    assert extract(bb, x, layer="embedding").shape == (40, 64)

    rng = np.random.default_rng(0)
    y = np.repeat([0, 1], 50)
    # kNN compares directions (cosine), so the classes differ in direction, not just offset
    centers = np.array([[4.0, 0, 0, 0, 0, 0, 0, 0], [0, 4.0, 0, 0, 0, 0, 0, 0]])
    z = rng.normal(size=(100, 8)) + centers[y]
    assert linear_probe(z[::2], y[::2], z[1::2], y[1::2]) == 1.0
    assert knn_accuracy(z[::2], y[::2], z[1::2], y[1::2]) == 1.0
    assert separation(z, y) > 0.3
    assert nearest(z[:1], z, k=1)[0, 0] == 0


def test_conv_head_and_finetune_keep_the_source_backbone():
    from imgfeat.transfer import finetune

    bb = Backbone()
    m = Classifier(5, bb, head_input="conv")
    assert m(torch.zeros(2, 1, 16, 16)).shape == (2, 5)
    before = [p.clone() for p in bb.parameters()]
    x = torch.randn(20, 1, 16, 16)
    y = np.repeat(np.arange(5), 4)
    tuned = finetune(bb, x, y, x, y, 5, head_epochs=1, full_epochs=1)
    assert tuned.backbone is not bb
    assert all(torch.equal(a, b) for a, b in zip(before, bb.parameters()))
