"""A small multi-task transformer encoder, trained from scratch.

Hugging Face transformers and pretrained checkpoints are not available here,
so instead of fine-tuning a pretrained model this is a 2-layer encoder
(learned token + position embeddings, multi-head self-attention, masked mean
pooling) with one classification head per label. It shares the encoder between
sentiment and urgency, which is what a fine-tuned multi-head BERT would do.
"""
from __future__ import annotations

import torch
from torch import nn


class TicketEncoder(nn.Module):
    def __init__(self, vocab_size: int, n_sentiment: int = 3, n_urgency: int = 3,
                 d_model: int = 64, n_heads: int = 4, n_layers: int = 2,
                 max_len: int = 48, dropout: float = 0.1):
        super().__init__()
        self.tok = nn.Embedding(vocab_size, d_model, padding_idx=0)
        self.pos = nn.Embedding(max_len, d_model)
        layer = nn.TransformerEncoderLayer(d_model, n_heads, dim_feedforward=2 * d_model,
                                           dropout=dropout, batch_first=True)
        self.encoder = nn.TransformerEncoder(layer, n_layers, enable_nested_tensor=False)
        self.norm = nn.LayerNorm(d_model)
        self.drop = nn.Dropout(dropout)
        self.heads = nn.ModuleDict({
            "sentiment": nn.Linear(d_model, n_sentiment),
            "urgency": nn.Linear(d_model, n_urgency),
        })

    def encode(self, ids: torch.Tensor) -> torch.Tensor:
        """Pooled sentence vector for a batch of token id sequences."""
        pad = ids == 0
        positions = torch.arange(ids.shape[1], device=ids.device)
        h = self.tok(ids) + self.pos(positions)[None]
        h = self.encoder(h, src_key_padding_mask=pad)
        keep = (~pad).unsqueeze(-1).float()
        pooled = (h * keep).sum(1) / keep.sum(1).clamp(min=1.0)
        return self.norm(pooled)

    def forward(self, ids: torch.Tensor) -> dict[str, torch.Tensor]:
        z = self.drop(self.encode(ids))
        return {task: head(z) for task, head in self.heads.items()}
