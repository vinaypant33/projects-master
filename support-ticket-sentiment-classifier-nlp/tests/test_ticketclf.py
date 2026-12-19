import pytest
import torch

from ticketclf.baseline import BaselineClassifier
from ticketclf.data import SENTIMENTS, URGENCIES, generate, split
from ticketclf.evaluate import evaluate, format_report
from ticketclf.model import TicketEncoder
from ticketclf.text import Vocab, tokenize
from ticketclf.train import TransformerClassifier


@pytest.fixture(scope="module")
def splits():
    return split(generate(n=1500, seed=1), seed=1)


def test_generate_is_deterministic_and_labelled():
    a, b = generate(n=200, seed=3), generate(n=200, seed=3)
    assert a.equals(b)
    assert set(a["sentiment"]) <= set(SENTIMENTS) and set(a["urgency"]) <= set(URGENCIES)
    assert a["ticket_id"].is_unique and (a["text"].str.len() > 10).all()


def test_split_sizes_do_not_overlap():
    df = generate(n=1000)
    tr, va, te = split(df)
    assert (len(tr), len(va), len(te)) == (700, 150, 150)
    assert not set(tr["ticket_id"]) & set(te["ticket_id"])


def test_tokenize_marks_negation_scope():
    assert tokenize("I am not happy at all") == ["i", "am", "not", "not_happy", "not_at", "all"]
    assert tokenize("Happy!", mark_negation=False) == ["happy"]


def test_negation_stops_at_punctuation():
    assert tokenize("this is not ok. please fix it") == [
        "this", "is", "not", "not_ok", "please", "fix", "it"]


def test_vocab_encodes_with_padding_and_unknowns():
    v = Vocab.build(["refund please", "refund now"], min_freq=1)
    ids = v.encode("refund zebra", max_len=4)
    assert ids[0] == v.stoi["refund"] and ids[1] == 1 and ids[2:] == [0, 0]


def test_model_output_shapes():
    m = TicketEncoder(vocab_size=50, max_len=10)
    out = m(torch.randint(1, 50, (3, 10)))
    assert out["sentiment"].shape == (3, 3) and out["urgency"].shape == (3, 3)


def test_padding_does_not_change_the_encoding():
    m = TicketEncoder(vocab_size=50, max_len=12).eval()
    short = torch.tensor([[5, 6, 7, 0, 0, 0, 0, 0]])
    longer = torch.tensor([[5, 6, 7, 0, 0, 0, 0, 0, 0, 0, 0, 0]])
    with torch.no_grad():
        assert torch.allclose(m.encode(short), m.encode(longer), atol=1e-5)


def test_baseline_learns_the_labels(splits):
    tr, _, te = splits
    report = evaluate(te, BaselineClassifier().fit(tr).predict(te["text"]))
    assert report["sentiment"]["macro_f1"] > 0.85
    assert report["urgency"]["macro_f1"] > 0.7
    assert "confusion" in format_report(report)


def test_transformer_trains_and_beats_chance(splits):
    tr, va, te = splits
    clf = TransformerClassifier(epochs=4, patience=2).fit(tr, va)
    report = evaluate(te, clf.predict(te["text"]))
    assert report["sentiment"]["macro_f1"] > 0.8
    probs = clf.predict_proba(["the app keeps crashing, this is urgent"])
    assert abs(sum(probs["urgency"][0].values()) - 1) < 1e-5
    assert len(clf.history_) <= 4
