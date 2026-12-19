# Image Classification & Feature Extraction with Deep Learning

A small PyTorch CNN for handwritten-digit classification with a full training
setup (preprocessing, augmentation, validation monitoring, early stopping,
reports), its backbone reused as a feature extractor, and a transfer-learning
experiment: pretrain on some classes, fine-tune on new classes with only a few
labels each.

**My role:** Deep Learning Engineer

## What it does

1. **Data**: scikit-learn's bundled `load_digits` (1,797 8x8 images), upsampled
   to 16x16 and normalized with fixed statistics. Nothing is downloaded.
2. **Train**: a 70k-parameter CNN with rotation/shift/zoom augmentation,
   AdamW and a one-cycle schedule. Every epoch's train and validation loss and
   accuracy are logged; the best-validation weights are kept and training stops
   early when validation loss stalls.
3. **Report**: per-class precision/recall, confusion matrix and training
   curves as PNG.
4. **Feature extraction**: the trained backbone as a fixed feature extractor,
   scored with a linear probe, cosine k-NN and silhouette, against raw pixels.
5. **Transfer learning**: pretrain on digits 0-4, then solve digits 5-9 with
   5-20 labels per class four ways (pixels + logistic regression, CNN from
   scratch, frozen features + logistic regression, two-stage fine-tuning).

The original description mentions transfer learning from a pretrained network.
Pretrained ImageNet weights cannot be downloaded in this environment, so the
pretraining happens locally on the source classes; see
[`docs/method.md`](docs/method.md).

## Run it

Python 3.9+ with numpy, scikit-learn and torch (CPU); matplotlib for the plots.

```bash
python -m imgfeat train                 # out/model.pt, out/history.json, out/curves.png (~30 s)
python -m imgfeat evaluate              # classification report + out/confusion.png
python -m imgfeat features              # backbone as feature extractor vs raw pixels
python -m imgfeat transfer --per-class 5 10
python -m imgfeat experiment --write    # 3 budgets x 3 seeds -> docs/results.md (~1 min)
python -m pytest -q
```

## Layout

```
imgfeat/data.py         loading, upsampling, source/target tasks, splits, few-shot sampling
imgfeat/transforms.py   normalization and affine augmentation
imgfeat/model.py        backbone (embedding + conv features) and classifier head
imgfeat/train.py        training loop with validation monitoring and early stopping
imgfeat/features.py     feature extraction, linear probe, k-NN, silhouette, retrieval
imgfeat/transfer.py     pretraining, fine-tuning, approach comparison
imgfeat/experiment.py   multi-seed label-budget experiment
imgfeat/plots.py        training curves and confusion matrix
tests/                  pytest suite (8 tests)
docs/                   method notes and results
```

## Results

All ten digits (train 50%, validation 20%, test 30% = 539 images): **98.1% test
accuracy** (10 errors), best validation loss at epoch 20 of 28.

Backbone as a feature extractor on the same split:

| Features | Linear probe | 5-NN | Silhouette |
|---|---|---|---|
| Raw pixels (256) | 0.959 | 0.976 | 0.188 |
| CNN embedding (64) | 0.985 | 0.985 | 0.626 |
| CNN conv features (256) | 0.989 | 0.985 | 0.459 |

Transfer, digits 0-4 -> 5-9, test accuracy, mean of 3 seeds
([`docs/results.md`](docs/results.md)):

| Labels per class | Pixels + logistic | CNN from scratch | Frozen features | Fine-tuned |
|---|---|---|---|---|
| 5 | 0.850 | 0.903 | 0.879 | **0.910** |
| 10 | 0.942 | 0.929 | 0.957 | **0.976** |
| 20 | 0.968 | 0.984 | **0.986** | 0.984 |

Fine-tuning the pretrained backbone is the best option at 5 and 10 labels per
class, and the most consistent across seeds; by 20 labels per class the CNN
approaches are level. Two fixes were needed to get there: putting the new
head on pooled conv features instead of the source-specific embedding, and
giving few-shot runs enough optimizer steps.

These are 8x8 digits; the same code needs a deeper backbone and real
pretrained weights for natural images.

## Next steps

- Swap in a torchvision ResNet with ImageNet weights where they can be downloaded
- Test-time augmentation and probability calibration
- Embedding visualization (PCA / t-SNE) and a nearest-neighbour search demo
- Export the model to TorchScript or ONNX for serving
