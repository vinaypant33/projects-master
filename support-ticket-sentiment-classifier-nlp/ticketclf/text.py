"""Tokenizer and vocabulary shared by the baseline and the neural model."""
from __future__ import annotations

import re
from collections import Counter

TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?|[.!?;,]")
CLAUSE_END = set(".!?;,")
NEGATORS = {"not", "no", "never", "nothing", "cannot", "don't", "doesn't", "isn't", "can't", "won't"}
NEGATION_SCOPE = 2

PAD, UNK = "<pad>", "<unk>"


def tokenize(text: str, mark_negation: bool = True) -> list[str]:
    """Lowercase word tokens. With mark_negation, the two words after a negator
    get a "not_" prefix, so "not happy" and "happy" become different features.
    Punctuation ends the negation scope and is then dropped."""
    tokens = TOKEN_RE.findall(text.lower())
    if not mark_negation:
        return [t for t in tokens if t not in CLAUSE_END]
    out, scope = [], 0
    for tok in tokens:
        if tok in CLAUSE_END:
            scope = 0
        elif tok in NEGATORS:
            out.append(tok)
            scope = NEGATION_SCOPE
        elif scope:
            out.append("not_" + tok)
            scope -= 1
        else:
            out.append(tok)
    return out


class Vocab:
    def __init__(self, tokens: list[str]):
        self.itos = [PAD, UNK] + tokens
        self.stoi = {t: i for i, t in enumerate(self.itos)}

    @classmethod
    def build(cls, texts, min_freq: int = 2, max_size: int = 5000) -> "Vocab":
        counts = Counter(tok for text in texts for tok in tokenize(text))
        common = [t for t, c in counts.most_common(max_size) if c >= min_freq]
        return cls(sorted(common))

    def __len__(self) -> int:
        return len(self.itos)

    def encode(self, text: str, max_len: int = 48) -> list[int]:
        ids = [self.stoi.get(t, 1) for t in tokenize(text)][:max_len]
        return ids + [0] * (max_len - len(ids))
