# Money, budget and category rules

All of these live in `core/` and are covered by its tests. The Android app
only displays them.

## Money

Amounts are `Long` paise (`Money`), never `Double` rupees, so 1,000 entries of
₹0.10 add up to exactly ₹100.00. Room stores the same `Long`. Parsing accepts
`1,234.50`, `₹ 1,234.5` and `-99`; more than two decimals is an error.
Formatting uses Indian grouping (`12,34,567.89`).

## Category suggestions

1. **Learned**: the category last chosen for the same payee. Payees are
   normalised first, so `SWIGGY*ORDER 81723` and `Swiggy order 1234` are one payee.
2. **Keyword rules**: the longest matching keyword wins (`youtube premium`
   beats `prime`). Keywords shorter than five letters only match whole words,
   so `bus` does not fire on "Business lunch".
3. **Default**: Other (spending) or Other income.

Every save stores the chosen category for that payee, so a corrected
suggestion is right the next time.

## Budgets

For a category budget in a month:

```
available   = monthly limit + carry-over (rollover budgets only)
carry-over  = sum over earlier months since the budget started of (limit - spent)
projected   = spent / days elapsed x days in month          (current month)
level       = OVER                  spent > available
              ON_PACE_TO_OVERSPEND  projected > available, month not over
              WARNING               spent >= 80% of available
              OK
safe daily  = remaining / days left (today included)
```

Spending in categories without a budget is shown separately as "outside any
budget".

## Recurring entries

Monthly rules on the 29th-31st fall on the last day of shorter months and go
back to the original day afterwards (31 Jan, 29 Feb, 31 Mar). Generated
entries get the id `rec-<rule>-<date>`, so generating again creates nothing
new, and an occurrence the user deleted is remembered and never re-created.

## Charts

- Category donut: top six categories, the rest merged into "Everything else";
  percentages are whole tenths that add up to exactly 100.0 (largest remainder).
- Trend: income and spending for the last six months, empty months included.
- Changes: categories whose spending moved most against last month.

## Import and export

Export is CSV with `id,date,kind,amount,category,payee,note,recurring_id`;
reading it back gives identical entries. Bank statement import accepts
`Date, Description/Narration, Debit/Withdrawal, Credit/Deposit` columns in any
order and dates as `dd/MM/yyyy`, `yyyy-MM-dd`, `dd-MM-yyyy` or `dd MMM yyyy`,
parsed strictly (31/06 is an error, not 30/06). Rows matching an existing entry
(same date, amount and payee) are set aside as duplicates.
