import json
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from check import EXAMPLE, public_order, reconcile


class TestReconciliation(unittest.TestCase):
    def setUp(self):
        data = json.loads(EXAMPLE.read_text())
        self.order = data["order"]
        self.fills = data["trades"]

    def test_different_logs_in_one_transaction_are_valid(self):
        self.assertTrue(reconcile(self.order, self.fills).startswith("MATCH"))

    def test_same_log_twice_needs_review(self):
        self.fills.append(self.fills[0])
        self.assertIn("appears 2 times", reconcile(self.order, self.fills))

    def test_missing_trade_changes_both_totals(self):
        self.assertIn("40/100", reconcile(self.order, self.fills[:1]))

    def test_one_unit_difference_at_high_precision(self):
        big = 10**22
        self.fills[0]["buyAmount"] = str(big)
        self.order["executedBuyAmount"] = str(big + 61)
        self.assertIn(str(big + 60), reconcile(self.order, self.fills))

    def test_no_trades_on_a_fulfilled_order(self):
        self.assertTrue(reconcile(self.order, []).startswith("REVIEW"))

    def test_different_buy_token(self):
        self.fills[0]["buyToken"] = "token-C"
        self.assertIn("buyToken differs", reconcile(self.order, self.fills))

    @patch("check.time.sleep")
    @patch("check.read_api")
    def test_read_more_than_one_page(self, read, sleep):
        uid = "0x" + "ab" * 56
        read.side_effect = [{"uid": uid}, [{}] * 100, [{}]]
        order, fills = public_order(uid)
        self.assertEqual(len(fills), 101)
        self.assertIn("offset=100", read.call_args.args[0])

    def test_review_result_exits_with_code_2(self):
        self.order["executedBuyAmount"] = "99"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "bad.json")
            path.write_text(json.dumps({"order": self.order, "trades": self.fills}))
            run = subprocess.run(
                [sys.executable, str(EXAMPLE.with_name("check.py")), "--file", str(path)],
                capture_output=True)
        self.assertEqual(run.returncode, 2)
