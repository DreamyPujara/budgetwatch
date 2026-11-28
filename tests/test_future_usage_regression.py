import json
import os
import tempfile
import unittest

import tool


class FutureUsageRegressionTest(unittest.TestCase):
    def write(self, directory, name, text):
        path = os.path.join(directory, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path

    def test_usage_after_as_of_is_not_observed_or_forecast(self):
        with tempfile.TemporaryDirectory() as d:
            rates = self.write(d, "rates.json", json.dumps({
                "tiny": {"input_per_1k": 1.0, "output_per_1k": 1.0}
            }))
            budgets = self.write(d, "budgets.json", json.dumps({"job": 10.0}))
            usage = self.write(d, "usage.jsonl", "\n".join([
                json.dumps({
                    "workflow": "job", "model": "tiny",
                    "timestamp": "2026-01-02T06:00:00Z",
                    "input_tokens": 1000, "output_tokens": 0,
                }),
                json.dumps({
                    "workflow": "job", "model": "tiny",
                    "timestamp": "2026-01-02T18:00:00Z",
                    "input_tokens": 9000, "output_tokens": 0,
                }),
            ]))

            result = tool.run(usage, rates, budgets, "2026-01-02T12:00:00Z")

        self.assertEqual(len(result["workflows"]), 1)
        row = result["workflows"][0]
        self.assertEqual(row["observed_cost"], 1.0)
        self.assertEqual(row["forecast_cost"], 2.0)
        self.assertFalse(row["over_budget_observed"])


if __name__ == "__main__":
    unittest.main()
