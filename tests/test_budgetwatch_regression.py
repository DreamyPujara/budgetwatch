import json
import os
import tempfile
import unittest

import tool


class BudgetwatchRegressionTests(unittest.TestCase):
    def write(self, d, name, text):
        path = os.path.join(d, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def fixture(self, d, usage):
        rates = self.write(d, "rates.json", json.dumps({"m": {"input_per_1k": 1, "output_per_1k": 2}}))
        budgets = self.write(d, "budgets.json", json.dumps({"wf": 1.0}))
        return self.write(d, "usage.jsonl", usage), rates, budgets

    def test_observed_and_forecast_are_separate(self):
        with tempfile.TemporaryDirectory() as d:
            usage, rates, budgets = self.fixture(d, '{"workflow":"wf","model":"m","timestamp":"2026-01-02T01:00:00Z","input_tokens":100,"output_tokens":100}\n')
            out = tool.run(usage, rates, budgets, "2026-01-02T12:00:00Z")
            row = out["workflows"][0]
            self.assertEqual(row["observed_cost"], 0.3)
            self.assertEqual(row["forecast_cost"], 0.6)
            self.assertEqual(row["assumption"]["forecast_method"], "linear day pace")
            self.assertFalse(row["over_budget_observed"])

    def test_empty_usage_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            usage, rates, budgets = self.fixture(d, "\n")
            with self.assertRaisesRegex(ValueError, "empty"):
                tool.run(usage, rates, budgets, "2026-01-02T12:00:00Z")

    def test_malformed_jsonl_reports_line(self):
        with tempfile.TemporaryDirectory() as d:
            usage, rates, budgets = self.fixture(d, '{"workflow":"wf"\n')
            with self.assertRaisesRegex(ValueError, "line 1"):
                tool.run(usage, rates, budgets, "2026-01-02T12:00:00Z")

    def test_adversarial_negative_tokens_are_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            bad = '{"workflow":"wf","model":"m","timestamp":"2026-01-02T00:00:00Z","input_tokens":-1,"output_tokens":0}\n'
            usage, rates, budgets = self.fixture(d, bad)
            with self.assertRaisesRegex(ValueError, "cannot be negative"):
                tool.run(usage, rates, budgets, "2026-01-02T12:00:00Z")

    def test_day_boundary_does_not_divide_by_zero(self):
        with tempfile.TemporaryDirectory() as d:
            usage, rates, budgets = self.fixture(d, '{"workflow":"wf","model":"m","timestamp":"2026-01-02T00:00:00Z","input_tokens":1,"output_tokens":0}\n')
            row = tool.run(usage, rates, budgets, "2026-01-02T00:00:00Z")["workflows"][0]
            self.assertEqual(row["forecast_cost"], row["observed_cost"])
            self.assertIn("day boundary", row["assumption"]["reason"])


if __name__ == "__main__":
    unittest.main()
