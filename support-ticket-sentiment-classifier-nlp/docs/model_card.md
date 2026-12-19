# Model card: support ticket sentiment and urgency

## Task

Two labels per ticket:

- **sentiment**: negative / neutral / positive
- **urgency**: low / medium / high

The API also maps them to a queue priority (P1 = high urgency; P2 = medium
urgency or an unhappy customer; P3 otherwise).

## Data

All tickets are synthetic (`ticketclf/data.py`, fixed seed). They are built
from phrase pools, so vocabulary is small (about 600 tokens) and the language
is far more regular than real support mail. Built-in difficulty:

- each sentiment or urgency cue is dropped 25% of the time, so some tickets
  carry no explicit urgency phrase and the label has to come from the issue
- urgency depends on sentiment (angry customers are more often in a hurry),
  which is the main signal left when the urgency cue is missing
- negations ("not happy", "not bad at all", "no complaints at all")
- polite filler in angry tickets ("thanks for nothing")
- 3% of words get a swapped-letter typo
- 4% of each label is replaced by a random class (annotator disagreement)

Because of the label noise, the best possible accuracy is about 97% per label.

## Models

| | Baseline | Transformer |
|---|---|---|
| Input | word 1-2 grams, TF-IDF, negation-marked tokens | negation-marked token ids, max 48 |
| Model | logistic regression per label, balanced class weights | 2-layer encoder, d=64, 4 heads, ~100k parameters, two heads |
| Training | one fit, under a second | AdamW, up to 12 epochs, stop after 3 without validation gain |

The plan was to fine-tune a pretrained transformer with Hugging Face. Neither
the library nor pretrained weights are available in this environment, so the
encoder is trained from scratch on the synthetic tickets. It has the same shape
as a fine-tuned multi-head model (shared encoder, one head per label) but none
of the language knowledge that pretraining brings.

## Results

See [`results.md`](results.md). On this data the two models are level:
sentiment macro F1 about 0.97 (at the label-noise ceiling) and urgency about
0.85. The transformer costs about 50x the training time for no gain, because
the synthetic phrases are fully captured by bigrams. A pretrained model would be
expected to help on real tickets, with their open vocabulary and paraphrases;
that is not something this repo measures.

Most urgency errors are tickets whose urgency cue was dropped (the model falls
back on the sentiment of the issue) or whose label was flipped by the noise
step (e.g. "low priority" labelled medium).

## Limits

- Synthetic English text only; no real customer data has been seen.
- Typos are single swaps; real tickets have far more variety.
- No calibration step: the probabilities are softmax / logistic outputs and
  should not be read as exact confidence.
