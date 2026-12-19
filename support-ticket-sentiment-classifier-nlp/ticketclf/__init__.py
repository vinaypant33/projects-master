"""Sentiment and urgency classification for customer support tickets."""

# On Windows, importing torch after scikit-learn/scipy can fail with
# "WinError 1114: A dynamic link library (DLL) initialization routine failed"
# (the two ship different OpenMP runtimes). Loading torch first avoids it.
try:
    import torch  # noqa: F401
except ImportError:  # the TF-IDF baseline still works without torch
    pass

__version__ = "0.1.0"
