# Support Ticket Sentiment Classifier (NLP)

Classifies customer support tickets by **sentiment** (negative / neutral /
positive) and **urgency** (low / medium / high), and suggests a queue priority.
Two models are compared on the same data: a TF-IDF + logistic regression
baseline and a small multi-task transformer encoder written in PyTorch. A Flask
API serves either one.

**My role:** NLP Engineer

## What it does

1. **Generates** a labelled ticket dataset (6,000 tickets by default). The text
   is synthetic, with dropped cues, negations, typos and 4% label noise so the
   task is not a lookup ([details](docs/model_card.md#data)).
2. **Tokenizes** with negation marking (`not happy` -> `not not_happy`; the
   scope ends at punctuation).
3. **Trains**
   - `baseline`: word 1-2 gram TF-IDF, one logistic regression per label
   - `transformer`: 2-layer encoder (d=64, 4 heads, ~100k parameters) with a
     shared body and one head per label, early stopping on validation macro F1
4. **Evaluates** macro F1, per-class precision/recall and confusion matrices.
5. **Serves** `POST /classify` with labels, probabilities and a P1/P2/P3 priority.

The original plan was to fine-tune a pretrained Hugging Face transformer.
`transformers` and pretrained weights are not available in this environment,
so the encoder is trained from scratch instead. It has the same multi-head
structure, but not the language knowledge pretraining would add.

## Run it

Python 3.9+ with numpy, pandas, scikit-learn and torch (CPU); Flask for the API.

```bash
python -m ticketclf generate                    # out/tickets.csv
python -m ticketclf train --model baseline      # out/baseline/
python -m ticketclf train                       # out/transformer/ (about 30 s on CPU)
python -m ticketclf evaluate                    # report on the test split
python -m ticketclf predict "checkout is down, we are losing sales" "no rush, how do I export invoices"
python -m ticketclf compare --write             # both models, 3 datasets -> docs/results.md
python -m ticketclf serve                       # API on http://127.0.0.1:5000
python -m pytest -q
```

```bash
curl -s localhost:5000/classify -H 'content-type: application/json' \
     -d '{"text": "the billing portal charged me twice, please fix this asap"}'
```

## Layout

```
ticketclf/data.py       synthetic ticket generator and train/val/test split
ticketclf/text.py       tokenizer with negation marking, vocabulary
ticketclf/baseline.py   TF-IDF + logistic regression
ticketclf/model.py      transformer encoder with two classification heads
ticketclf/train.py      training loop, early stopping, prediction
ticketclf/evaluate.py   macro F1, per-class report, confusion matrices
ticketclf/persist.py    save / load models
ticketclf/compare.py    multi-seed model comparison
ticketclf/api.py        Flask API and priority rule
tests/                  pytest suite (18 tests)
docs/                   model card and results
```

## Results on the synthetic data

Test-split macro F1, mean over three generated datasets
([`docs/results.md`](docs/results.md)):

| Model | Sentiment F1 | Urgency F1 | Fit time |
|---|---|---|---|
| TF-IDF + logistic regression | 0.970 | 0.855 | 0.6 s |
| Transformer (from scratch) | 0.966 | 0.853 | 29 s |

- Sentiment is at the ceiling set by the 4% label noise.
- Urgency errors are mostly tickets with no urgency phrase (the model falls
  back on how angry the ticket is) and noisy labels.
- The transformer does not beat the baseline here: the phrase-pool text is
  fully described by bigrams. That says more about the synthetic data than
  about transformers; real tickets would be the real test.

## Next steps

- Train and evaluate on a real, consented ticket sample
- Fine-tune a pretrained encoder (e.g. DistilBERT) where Hugging Face can be installed
- Calibrate probabilities and set per-class thresholds for routing
- Track drift in the predicted label mix per week
