# Attendance and payroll rules

All the numbers below are defaults in `ShiftPolicy`, `PayPolicy` and
`StatutoryRules`; change them there, not in the calculators. The statutory
values are a simplified version of Indian payroll practice for demonstration
and are not tax advice.

## A working day

| Rule | Default |
|---|---|
| Shift | 09:30 to 18:30 |
| Unpaid break | 60 min, deducted when the punches span more than 5 h |
| Late | clock-in more than 10 min after shift start; late minutes count from 09:30 |
| Present | at least 6 h worked |
| Half day | at least 4 h worked |
| Absent | under 4 h, or no record on a working day |
| Missing punch | clock-in without clock-out; costs half a day until corrected |
| Overtime | time beyond 8 h, in whole 15-minute blocks (rounded down) |
| Weekly off / holiday work | every minute worked is overtime, paid at the off-day rate |

Clock times that cross midnight are measured correctly (22:00 to 06:00 is 8 h
on the clock, 7 h worked after the break).

## Loss of pay (LOP)

```
LOP days = days before joining
         + absent days + unpaid leave days
         + 0.5 x (half days + missing-punch days)
         + 0.5 x floor(late marks / 3)
payable days = calendar days - LOP days
```

Paid leave, weekly offs and holidays are paid. If several records exist for the
same employee and date, the last one wins (a correction replaces the punch).

## Earnings

**Monthly staff** are paid on calendar days:

```
factor    = payable days / calendar days
basic     = monthly basic x factor
HRA       = monthly basic x HRA rate x factor
allowance = fixed allowance x factor
hourly    = monthly basic / (26 days x 8 h)
overtime  = OT hours x hourly x 1.5  +  off-day hours x hourly x 2.0
```

**Hourly staff** are paid for regular hours worked (worked minus overtime),
8 h per paid-leave day, and the same overtime multipliers on their own rate.
Holidays they do not work are unpaid.

Every line is rounded to 2 decimals, half away from zero.

## Deductions

| Deduction | Rule |
|---|---|
| Provident fund | 12% of earned basic, capped at a 15,000 wage ceiling (max 1,800). Monthly staff only |
| Professional tax | 200 when monthly gross is 25,000 or more |
| Income tax (TDS) | this month's gross x 12, less 75,000 standard deduction, taxed on the new-regime slabs, plus 4% cess, divided by 12 |

Slabs (annual taxable income): up to 4 L nil, 4-8 L 5%, 8-12 L 10%, 12-16 L 15%,
16-20 L 20%, 20-24 L 25%, above 24 L 30%. Taxable income up to 12 L is fully
rebated, and just above 12 L the tax is capped at the income above 12 L
(marginal relief), so a small raise can never cost more than it pays.

Annualising one month is a simplification: real TDS uses year-to-date earnings
and declared investments.

## Worked example

Monthly basic 30,000, HRA 40%, allowance 3,000, July (31 days) with one unpaid
leave, one absence, two half days and four late marks:

- LOP = 1 + 1 + 0.5 x 2 + 0.5 x floor(4 / 3) = 3.5 days, payable 27.5
- basic 26,612.90, HRA 10,645.16, allowance 2,661.29, gross 39,919.35
- PF 1,800.00 (basic is above the ceiling), professional tax 200, TDS 0
- net pay 37,919.35

`Absences_half_days_and_late_marks_add_up_to_loss_of_pay` and
`Worked_example_from_the_rules_document` in the test project check these figures.
