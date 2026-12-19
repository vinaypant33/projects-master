# Method notes

## Data and preprocessing

scikit-learn's bundled `load_digits`: 1,797 8x8 grayscale handwritten digits
(values 0-16). They are scaled to [0, 1], upsampled to 16x16 with bilinear
interpolation so two pooling stages fit, and normalized with one fixed pixel
mean and standard deviation (0.30 / 0.32, measured over the whole set) so
every split is scaled the same way. Splits are stratified: 50% train, 20%
validation, 30% test.

Augmentation during training: random rotation (up to 12 degrees), shift (up to
10%) and zoom (up to 10%) via an affine grid. No flips: a mirrored 2 or 7 is not
the same digit.

## Model

Two conv blocks (3x3 conv, BatchNorm, ReLU, twice, then 2x2 max pool; 32 and 64
channels), global average pooling, a 64-d ReLU projection (the embedding) and
a linear head with dropout: 70k parameters.

Training: AdamW with a one-cycle learning-rate schedule, cross-entropy. Every
epoch logs train loss/accuracy (on augmented batches), validation
loss/accuracy, learning rate and time; the weights with the lowest validation
loss are restored and training stops after 8 epochs without improvement.
`python -m imgfeat train` writes `out/history.json` and `out/curves.png`.

## Feature extraction

`imgfeat/features.py` treats the trained backbone as a fixed feature extractor
and scores the features three ways: a logistic-regression linear probe, cosine
5-nearest-neighbours, and the silhouette score of the classes. Two layers are
available: the 64-d embedding and the last conv block average-pooled to 2x2
(256-d), which keeps coarse spatial layout.

## Transfer learning without downloaded weights

The plan called for transfer learning from a pretrained network. ImageNet
weights cannot be downloaded here, so the transfer is built inside the dataset:
the backbone is pretrained on digits 0-4 (all labels) and adapted to digits 5-9
with only 5, 10 or 20 labelled images per class. Four approaches are compared:
logistic regression on pixels, the CNN from scratch, a linear probe on frozen
pretrained conv features, and two-stage fine-tuning (head only, then all layers
at a lower learning rate).

Two things that mattered, both found by running it:

- The pretrained 64-d embedding is shaped by the five source classes and
  transfers poorly to new ones; a head on the pooled conv features does much
  better. Fine-tuning therefore puts the new head on the conv features.
- With 25-50 training images an epoch is one or two optimizer steps. The first
  fine-tuning runs did far too few steps and lost to training from scratch; the
  few-shot runs now use batches of 16 and give the scratch and fine-tuned models
  the same total number of steps.

## Results

See [`results.md`](results.md). Fine-tuning is the most accurate and the most
stable option at 5 and 10 labels per class; at 20 per class the CNN approaches
are level. Source and target here are the same kind of image (handwritten
digits), which is the easy case for transfer; the gain from a generic
pretrained network on a different domain may be smaller.
