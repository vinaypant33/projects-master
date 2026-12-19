# Transfer experiment: digits 0-4 -> digits 5-9

Backbone pretrained on digits 0-4 (source test accuracy 0.996). Target: digits 5-9, test split of 269 images; mean +/- sd over 3 seeds (different labelled subsets, 10 validation images per class). Whole run 1.0 min on CPU. Regenerate with `python -m imgfeat experiment --write`.

| Labels per class | Pixels + logistic | CNN from scratch | Frozen features + logistic | Fine-tuned |
|---|---|---|---|---|
| 5 | 0.850 +/- 0.032 | 0.903 +/- 0.026 | 0.879 +/- 0.011 | 0.910 +/- 0.019 |
| 10 | 0.942 +/- 0.030 | 0.929 +/- 0.049 | 0.957 +/- 0.015 | 0.976 +/- 0.009 |
| 20 | 0.968 +/- 0.006 | 0.984 +/- 0.006 | 0.986 +/- 0.002 | 0.984 +/- 0.006 |
