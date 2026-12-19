"""Synthetic customer support tickets labelled with sentiment and urgency.

Tickets are assembled from phrase pools: an opening, the issue, a sentiment
cue, an urgency cue and a sign-off. To keep the task honest (not a lookup
table) the generator

- drops the sentiment or urgency cue some of the time, so the label has to be
  inferred from weaker evidence such as the issue itself,
- uses negations ("not happy", "not bad", "no complaints"),
- adds polite filler ("thanks") to angry tickets as well as happy ones,
- injects typos, and
- flips a small share of labels to mimic annotator disagreement.
"""
from __future__ import annotations

import random

import pandas as pd

SENTIMENTS = ["negative", "neutral", "positive"]
URGENCIES = ["low", "medium", "high"]

PRODUCTS = ["mobile app", "web dashboard", "billing portal", "api", "invoice export",
            "login page", "sync service", "reporting module", "checkout", "notifications"]

ISSUES = {
    "negative": [
        "the {p} keeps crashing when I open it",
        "I was charged twice through the {p}",
        "the {p} has been down since this morning",
        "my data disappeared after using the {p}",
        "the {p} is extremely slow and times out",
        "the {p} shows the wrong totals again",
        "I cannot reset my password on the {p}",
        "the latest update broke the {p}",
    ],
    "neutral": [
        "how do I change the language in the {p}",
        "can you tell me where to find the settings for the {p}",
        "I would like to update the email on my account",
        "is there a way to export data from the {p} to csv",
        "what are the limits on the {p} for the basic plan",
        "please add my colleague to our account",
        "I have a question about the {p} documentation",
        "could you send me a copy of last month's invoice",
    ],
    "positive": [
        "the new {p} works really well",
        "I wanted to say the {p} redesign is great",
        "your team fixed the {p} issue quickly",
        "the {p} has made our reporting much easier",
        "just a note that the {p} update solved our problem",
        "we are enjoying the {p} so far",
    ],
}

SENTIMENT_CUES = {
    "negative": ["this is unacceptable", "I am really frustrated", "very disappointed",
                 "I am not happy with this", "this is the third time", "worst experience so far",
                 "thanks for nothing", "I am considering cancelling", "this is not ok",
                 "honestly terrible service"],
    "neutral": ["", "just checking", "let me know", "for reference", "not sure if this is expected",
                "any pointers welcome"],
    "positive": ["love it", "great job", "really appreciate it", "no complaints at all",
                 "not bad at all", "keep up the good work", "very happy with the service",
                 "thanks a lot"],
}

URGENCY_CUES = {
    "high": ["please fix this asap", "this is urgent", "our production is down",
             "we are losing sales every hour", "the whole team is blocked", "need this resolved today",
             "customers are complaining right now", "critical issue"],
    "medium": ["please look into it this week", "would be good to sort this soon",
               "can you get back to me in a couple of days", "we need this before month end"],
    "low": ["no rush", "whenever you have time", "not urgent", "low priority",
            "just for future reference", ""],
}

OPENINGS = ["hi", "hello", "hi team", "hello support", "hey", "good morning", "dear support", ""]
SIGNOFFS = ["thanks", "thank you", "regards", "cheers", "best", ""]

# urgency depends on sentiment: angry customers are more often in a hurry
URGENCY_GIVEN_SENTIMENT = {
    "negative": [0.15, 0.35, 0.50],
    "neutral": [0.55, 0.35, 0.10],
    "positive": [0.85, 0.13, 0.02],
}


def _typo(word: str, rng: random.Random) -> str:
    if len(word) < 4:
        return word
    i = rng.randrange(len(word) - 1)
    return word[:i] + word[i + 1] + word[i] + word[i + 2:]


def make_ticket(sentiment: str, urgency: str, rng: random.Random,
                cue_drop: float = 0.25, typo_rate: float = 0.03) -> str:
    parts = [rng.choice(OPENINGS)]
    parts.append(rng.choice(ISSUES[sentiment]).format(p=rng.choice(PRODUCTS)))
    if rng.random() > cue_drop:
        parts.append(rng.choice(SENTIMENT_CUES[sentiment]))
    if rng.random() > cue_drop:
        parts.append(rng.choice(URGENCY_CUES[urgency]))
    parts.append(rng.choice(SIGNOFFS))
    text = ". ".join(p for p in parts if p)
    words = [(_typo(w, rng) if rng.random() < typo_rate else w) for w in text.split()]
    return " ".join(words)


def generate(n: int = 6000, seed: int = 0, label_noise: float = 0.04) -> pd.DataFrame:
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        sentiment = rng.choices(SENTIMENTS, weights=[0.45, 0.35, 0.20])[0]
        urgency = rng.choices(URGENCIES, weights=URGENCY_GIVEN_SENTIMENT[sentiment])[0]
        text = make_ticket(sentiment, urgency, rng)
        if rng.random() < label_noise:
            sentiment = rng.choice(SENTIMENTS)
        if rng.random() < label_noise:
            urgency = rng.choice(URGENCIES)
        rows.append({"ticket_id": f"T{i:05d}", "text": text,
                     "sentiment": sentiment, "urgency": urgency})
    return pd.DataFrame(rows)


def split(df: pd.DataFrame, val: float = 0.15, test: float = 0.15, seed: int = 0):
    """Shuffle and split into train / validation / test frames."""
    df = df.sample(frac=1.0, random_state=seed).reset_index(drop=True)
    n_test, n_val = int(len(df) * test), int(len(df) * val)
    return df[n_test + n_val:], df[n_test:n_test + n_val], df[:n_test]
