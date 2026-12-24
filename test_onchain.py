import unittest

from onchain import SETTLEMENT, TRADE_TOPIC, chain_fills, compare

UID = "0x" + "ab" * 56
SELL, BUY = "0x" + "11" * 20, "0x" + "22" * 20


def word(n):
    return f"{n:064x}"


def receipt(sell=250, address=SETTLEMENT, status="0x1"):
    data = (word(int(SELL, 16)) + word(int(BUY, 16)) + word(sell) + word(100)
            + word(0) + word(192) + word(56) + UID[2:] + "00" * 8)
    return {"status": status, "logs": [{
        "address": address, "topics": [TRADE_TOPIC, word(1)], "data": "0x" + data,
        "transactionHash": "0xaa", "logIndex": "0x7"}]}


API = [{"txHash": "0xAA", "logIndex": 7, "sellToken": SELL, "buyToken": BUY,
        "sellAmount": "250", "buyAmount": "100"}]


class TestOnchain(unittest.TestCase):
    def check(self, api=API, **changes):
        return compare(api, chain_fills(UID, [receipt(**changes)]))

    def test_match(self):
        self.assertEqual(self.check(), [])

    def test_one_unit_difference(self):
        self.assertEqual(self.check(sell=251)[0][0], "values differ")

    def test_event_from_another_contract_is_ignored(self):
        self.assertEqual(self.check(address="0x" + "33" * 20)[0][0], "missing on chain")

    def test_reverted_transaction_is_ignored(self):
        self.assertEqual(self.check(status="0x0")[0][0], "missing on chain")

    def test_fill_the_api_left_out(self):
        self.assertEqual(self.check(api=[])[0][0], "missing from API")


if __name__ == "__main__":
    unittest.main()
