# Model comparison

Test-split macro F1, mean and sd over 3 generated datasets of 6,000 tickets (70/15/15 split). CPU only. Regenerate with `python -m ticketclf compare --write`.

| Model | Sentiment F1 | Urgency F1 | Fit time (s) |
|---|---|---|---|
| baseline | 0.970 +/- 0.006 | 0.855 +/- 0.013 | 0.6 |
| transformer | 0.966 +/- 0.003 | 0.853 +/- 0.004 | 29.4 |

Per run:

| Model | Seed | Sentiment F1 | Urgency F1 | Epochs |
|---|---|---|---|---|
| baseline | 0 | 0.971 | 0.859 |  |
| transformer | 0 | 0.964 | 0.851 | 10 |
| baseline | 1 | 0.976 | 0.865 |  |
| transformer | 1 | 0.970 | 0.857 | 5 |
| baseline | 2 | 0.964 | 0.840 |  |
| transformer | 2 | 0.964 | 0.850 | 6 |

Sample urgency errors from the transformer (seed 0):

| Ticket | True | Predicted |
|---|---|---|
| what are the limits on the checkout for the basic plan. let me know. thank you | high | low |
| I have a question about the web dashboard documentation. thank you | low | medium |
| hi. I cannot reset my password on the invioce export. this is the third time. best | high | medium |
| hey. I was charged twice through the billing portal. this is not ok. low priority. thank you | medium | low |
| good morning. I acnnot reset my password on the web dashboard. thanks | high | medium |
| dear support. could you send me a copy of last month's invoice. best | medium | low |
| hello support. I cannot erset my password on the notifications. very disappointed. thanks | low | high |
| hi team. my data disappeared after using the sync service. I am not happy with this. best | medium | high |
