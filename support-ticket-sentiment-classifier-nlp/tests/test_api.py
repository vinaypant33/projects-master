import pytest

from ticketclf.api import create_app, priority
from ticketclf.baseline import BaselineClassifier
from ticketclf.data import generate


@pytest.fixture(scope="module")
def client():
    clf = BaselineClassifier().fit(generate(n=800, seed=2))
    app = create_app(clf)
    app.config["TESTING"] = True
    return app.test_client()


def test_health(client):
    assert client.get("/health").get_json()["model"] == "baseline"


def test_classify_single_and_batch(client):
    one = client.post("/classify", json={"text": "the checkout is down, this is urgent"}).get_json()
    assert one["results"][0]["urgency"]["label"] == "high"
    assert one["results"][0]["priority"] == "P1"
    many = client.post("/classify", json={"texts": ["no rush", "love it, great job"]}).get_json()
    assert len(many["results"]) == 2
    probs = many["results"][1]["sentiment"]["probabilities"]
    assert abs(sum(probs.values()) - 1) < 1e-3


@pytest.mark.parametrize("body", [{}, {"text": ""}, {"texts": []}, {"texts": ["ok", 3]}])
def test_bad_requests(client, body):
    assert client.post("/classify", json=body).status_code == 400


def test_too_many_texts(client):
    assert client.post("/classify", json={"texts": ["hi"] * 101}).status_code == 413


def test_priority_rules():
    assert priority("positive", "high") == "P1"
    assert priority("negative", "low") == "P2"
    assert priority("neutral", "medium") == "P2"
    assert priority("positive", "low") == "P3"


def test_saved_models_round_trip(tmp_path):
    from ticketclf import persist
    from ticketclf.data import split
    from ticketclf.train import TransformerClassifier

    tr, va, te = split(generate(n=400, seed=4))
    texts = list(te["text"][:20])
    for clf in (BaselineClassifier().fit(tr), TransformerClassifier(epochs=1).fit(tr, va)):
        loaded = persist.load(persist.save(clf, tmp_path / clf.name))
        assert loaded.predict(texts) == clf.predict(texts)
