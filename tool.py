import argparse
import json
from datetime import datetime, timezone


def _money(x):
    return round(float(x), 6)


def parse_time(value, field="timestamp"):
    if not isinstance(value, str) or not value:
        raise ValueError(f"{field} must be a non-empty ISO timestamp")
    try:
        if value.endswith("Z"):
            value = value[:-1] + "+00:00"
        dt = datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"{field} is not a valid ISO timestamp: {value!r}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def load_json(path, label):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label} JSON is malformed at line {exc.lineno}: {exc.msg}") from exc


def load_rates(path):
    data = load_json(path, "rate card")
    if not isinstance(data, dict) or not data:
        raise ValueError("rate card must be a non-empty object keyed by model")
    out = {}
    for model, row in data.items():
        if not isinstance(row, dict):
            raise ValueError(f"rate card for {model!r} must be an object")
        try:
            inp = float(row["input_per_1k"])
            outp = float(row["output_per_1k"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"rate card for {model!r} needs numeric input_per_1k and output_per_1k") from exc
        if inp < 0 or outp < 0:
            raise ValueError(f"rate card for {model!r} cannot contain negative prices")
        out[model] = (inp, outp)
    return out


def load_budgets(path):
    data = load_json(path, "budget")
    if not isinstance(data, dict) or not data:
        raise ValueError("budget file must be a non-empty object keyed by workflow")
    out = {}
    for workflow, value in data.items():
        try:
            amount = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"budget for {workflow!r} must be numeric") from exc
        if amount < 0:
            raise ValueError(f"budget for {workflow!r} cannot be negative")
        out[workflow] = amount
    return out


def read_usage(path, rates):
    rows = []
    saw_content = False
    with open(path, "r", encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            saw_content = True
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"usage JSONL line {n} is malformed: {exc.msg}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"usage JSONL line {n} must be an object")
            for key in ("workflow", "model", "timestamp", "input_tokens", "output_tokens"):
                if key not in row:
                    raise ValueError(f"usage JSONL line {n} missing {key!r}")
            if row["model"] not in rates:
                raise ValueError(f"usage JSONL line {n} uses unknown model {row['model']!r}")
            try:
                itok = int(row["input_tokens"]); otok = int(row["output_tokens"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"usage JSONL line {n} token fields must be integers") from exc
            if itok < 0 or otok < 0:
                raise ValueError(f"usage JSONL line {n} token fields cannot be negative")
            ts = parse_time(row["timestamp"], f"usage JSONL line {n} timestamp")
            ip, op = rates[row["model"]]
            rows.append((str(row["workflow"]), ts, _money(itok * ip / 1000 + otok * op / 1000)))
    if not saw_content:
        raise ValueError("usage JSONL is empty; provide at least one usage object")
    return rows


def summarize(rows, budgets, as_of):
    today = as_of.date().isoformat()
    grouped = {}
    for workflow, ts, cost in rows:
        if ts > as_of:
            continue
        day = ts.date().isoformat()
        grouped.setdefault((workflow, day), 0.0)
        grouped[(workflow, day)] += cost
    elapsed = (as_of.hour * 3600 + as_of.minute * 60 + as_of.second) / 86400
    result = []
    for (workflow, day), cost in sorted(grouped.items()):
        budget = budgets.get(workflow)
        assumption = {"forecast_method": "none", "reason": "not current day"}
        forecast = cost
        if day == today:
            if elapsed > 0:
                forecast = cost / elapsed
                assumption = {"forecast_method": "linear day pace", "elapsed_day_fraction": round(elapsed, 6)}
            else:
                assumption = {"forecast_method": "none", "reason": "as_of is day boundary"}
        result.append({"workflow": workflow, "date": day, "observed_cost": _money(cost), "daily_budget": None if budget is None else _money(budget), "forecast_cost": _money(forecast), "over_budget_observed": None if budget is None else cost > budget, "assumption": assumption})
    return result


def run(usage_path, rates_path, budgets_path, as_of_text):
    as_of = parse_time(as_of_text, "as_of")
    rates = load_rates(rates_path)
    budgets = load_budgets(budgets_path)
    rows = read_usage(usage_path, rates)
    return {"as_of": as_of.isoformat(), "workflows": summarize(rows, budgets, as_of)}


def main(argv=None):
    p = argparse.ArgumentParser(description="Price local model-usage JSONL against workflow daily budgets.")
    p.add_argument("usage_jsonl"); p.add_argument("rate_card_json"); p.add_argument("budgets_json")
    p.add_argument("--as-of", required=True, help="ISO timestamp used for same-day forecast")
    args = p.parse_args(argv)
    try:
        print(json.dumps(run(args.usage_jsonl, args.rate_card_json, args.budgets_json, args.as_of), indent=2, sort_keys=True))
    except (OSError, ValueError) as exc:
        raise SystemExit(f"error: {exc}")


if __name__ == "__main__":
    main()
