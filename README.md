# budgetwatch

`budgetwatch` is a small offline Python tool for an individual developer who wants to catch workflow-level model spend before a daily budget is exceeded.

It reads local JSONL usage, an explicit JSON rate card, and per-workflow daily budgets. It reports observed cost and a same-day forecast while keeping assumptions separate from observations.

## Demo

```bash
python tool.py examples/usage.jsonl examples/rates.json examples/budgets.json --as-of 2026-01-02T12:00:00Z
```

The example has one observed `nightly-summary` run at 06:00. At noon the linear forecast is double the observed cost, because half the day has elapsed.

## Input shape

Usage JSONL rows require: `workflow`, `model`, `timestamp`, `input_tokens`, `output_tokens`.

Rate card JSON maps model names to `input_per_1k` and `output_per_1k` prices.

Budget JSON maps workflow names to a daily currency amount.

Rows with timestamps later than `--as-of` are ignored so that `observed_cost` only reflects events observable at the forecast time.

## Metrics

- `observed_cost`: priced usage at or before `--as-of`.
- `forecast_cost`: for the current day only, observed cost divided by elapsed-day fraction.
- `assumption`: explains whether the forecast used linear day pace, no forecast for past days, or no forecast at the day boundary.
- `over_budget_observed`: true only when observed cost already exceeds the configured daily budget.

## Tradeoffs and non-goals

This first version is intentionally local-only, standard-library-only, and single-currency. It does not fetch provider prices, infer missing models, allocate shared prompts, or store history. Empty and malformed inputs fail with line-oriented errors instead of best-effort guesses.

AI assistance was used to draft this implementation and tests. Review the rate card and outputs before using them for financial decisions.
