import json
import math
import unittest
from clientradar.futureagi_export import aggregate_evaluation, evaluate_json, MAX_INPUT_BYTES, MAX_ROWS


class FutureAgiExportTests(unittest.TestCase):
    def test_aggregate_and_denominators(self):
        rows = [
            {"expected":"qualified","observed":"qualified","latency_ms":3},
            {"expected":"qualified","observed":"pending","latency_ms":7},
            {"expected":"excluded","observed":"qualified","latency_ms":11},
            {"expected":"excluded","observed":"excluded","latency_ms":19},
            {"expected":"unknown","observed":"qualified"},
        ]
        r = aggregate_evaluation(rows)
        self.assertEqual(r["known_gold_exact_accuracy"], .5)
        self.assertEqual(r["qualified_precision_known_gold"], .5)
        self.assertEqual(r["qualified_recall_known_gold"], .5)
        self.assertEqual(r["decision_coverage"], .8)
        self.assertEqual(r["known_gold_decision_coverage"], .75)
        self.assertEqual(r["unknown_gold_qualified_predictions"], 1)
        self.assertEqual(r["latency_p50_ms_nearest_rank"], 7)
        self.assertEqual(r["latency_p95_ms_nearest_rank"], 19)
        self.assertEqual(r["gold_qualified_pred_unknown"], 1)

    def test_unknown_gold_does_not_prove_accuracy(self):
        r = aggregate_evaluation([{"expected":"unknown","observed":"qualified"}])
        self.assertIsNone(r["known_gold_exact_accuracy"])
        self.assertIsNone(r["qualified_precision_known_gold"])
        self.assertIsNone(r["qualified_recall_known_gold"])
        self.assertIsNone(r["latency_p95_ms_nearest_rank"])

    def test_no_positive_is_not_perfect_precision(self):
        r = aggregate_evaluation([{"expected":"excluded","observed":"excluded"}])
        self.assertEqual(r["known_gold_exact_accuracy"], 1)
        self.assertIsNone(r["qualified_precision_known_gold"])
        self.assertIsNone(r["qualified_recall_known_gold"])

    def test_no_private_fields_or_values_permitted(self):
        for bad in [
            {"expected":"qualified","observed":"qualified","name":"PRIVATE"},
            {"expected":"unknown","observed":"https://example.invalid/person"},
            {"expected":"unknown","observed":"hold","latency_ms":True},
            {"expected":"unknown","observed":"hold","latency_ms":float("nan")},
            {"expected":"unknown","observed":"hold","latency_ms":float("inf")},
            {"expected":"unknown","observed":"hold","latency_ms":-1},
            {"expected":"unknown","observed":"hold","latency_ms":100_000_000},
            {"expected":["private"],"observed":"unknown"},
        ]:
            with self.subTest(bad=type(bad)), self.assertRaises(ValueError):
                aggregate_evaluation([bad])

    def test_bounded_rows_and_json(self):
        for rows in [[], {}, [{"expected":"unknown","observed":"hold"}]*(MAX_ROWS+1)]:
            with self.assertRaises(ValueError): aggregate_evaluation(rows)
        for data in [b"a"*(MAX_INPUT_BYTES+1), b"\xff", b'[{"expected":"qualified","expected":"unknown","observed":"unknown"}]',
                     b'[{"expected":"unknown","observed":"unknown","latency_ms":NaN}]']:
            with self.assertRaises(ValueError): evaluate_json(data)

    def test_deterministic_one_jsonl_row(self):
        data=b'[{"expected":"excluded","observed":"hold"}]'
        one=evaluate_json(data)
        self.assertEqual(one,evaluate_json(data))
        self.assertEqual(len(one.splitlines()),1)
        self.assertEqual(json.loads(one)["mode"], "local_aggregate_only")
        with self.assertRaisesRegex(ValueError, "^invalid evaluation input$"):
            evaluate_json(b'[{"expected":"excluded","observed":"PRIVATE_VALUE"}]')
