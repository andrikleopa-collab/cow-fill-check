"""Check CoW API fills against the Trade events recorded on Ethereum."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from urllib.request import Request, urlopen

from check import amount, public_order, reconcile

RPC_URL = "https://ethereum-rpc.publicnode.com"
# CoW Protocol's GPv2Settlement contract.
SETTLEMENT = "0x9008d19f58aabd9ed0d60971565aa8510560ab41"
# keccak256("Trade(address,address,address,uint256,uint256,uint256,bytes)")
TRADE_TOPIC = "0xa07a543ab8a018198e99ca0184c93fe9050a79400a0a723441f84de1d972cc17"


def get_receipt(tx_hash, url=RPC_URL):
    body = {"jsonrpc": "2.0", "id": 1,
            "method": "eth_getTransactionReceipt", "params": [tx_hash]}
    request = Request(url, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", "User-Agent": "cow-fill-check"})
    with urlopen(request, timeout=15) as response:
        reply = json.load(response)
    if reply.get("error") or not reply.get("result"):
        raise ValueError(f"No receipt for {tx_hash}: {reply.get('error')}")
    return reply["result"]


def decode_trade(log):
    """Data is a list of 32-byte words: sellToken, buyToken, sellAmount,
    buyAmount, feeAmount, offset of orderUid, length of orderUid, orderUid."""
    data = log["data"][2:]
    words = [data[i:i + 64] for i in range(0, len(data), 64)]
    start = int(words[5], 16) * 2          # offset in bytes -> hex characters
    length = int(data[start:start + 64], 16) * 2
    return {
        "tx": log["transactionHash"].lower(),
        "log_index": int(log["logIndex"], 16),
        "uid": "0x" + data[start + 64:start + 64 + length].lower(),
        "sell_token": "0x" + words[0][-40:].lower(),
        "buy_token": "0x" + words[1][-40:].lower(),
        "sell": str(int(words[2], 16)),
        "buy": str(int(words[3], 16)),
    }


def chain_fills(uid, receipts):
    fills = []
    for receipt in receipts:
        if receipt["status"] != "0x1":
            continue
        for log in receipt["logs"]:
            if (log["address"].lower() == SETTLEMENT
                    and log["topics"][0].lower() == TRADE_TOPIC):
                fill = decode_trade(log)
                if fill["uid"] == uid.lower():
                    fills.append(fill)
    return fills


def compare(api_trades, chain):
    """Return one (problem, tx, log_index) row for each disagreement."""
    columns = "tx TEXT, log_index INTEGER, sell_token TEXT, buy_token TEXT, sell TEXT, buy TEXT"
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute(f"CREATE TABLE api ({columns})")
        db.execute(f"CREATE TABLE chain ({columns})")
        insert = "VALUES (:tx, :log_index, :sell_token, :buy_token, :sell, :buy)"
        db.executemany("INSERT INTO api " + insert, [{
            "tx": t["txHash"].lower(), "log_index": int(t["logIndex"]),
            "sell_token": t["sellToken"].lower(), "buy_token": t["buyToken"].lower(),
            "sell": str(amount(t["sellAmount"])), "buy": str(amount(t["buyAmount"])),
        } for t in api_trades])
        db.executemany("INSERT INTO chain " + insert, chain)
        return db.execute("""
            SELECT 'missing on chain' AS problem, a.tx, a.log_index
              FROM api a LEFT JOIN chain c USING (tx, log_index)
             WHERE c.tx IS NULL
            UNION ALL
            SELECT 'missing from API', c.tx, c.log_index
              FROM chain c LEFT JOIN api a USING (tx, log_index)
             WHERE a.tx IS NULL
            UNION ALL
            SELECT 'values differ', a.tx, a.log_index
              FROM api a JOIN chain c USING (tx, log_index)
             WHERE a.sell <> c.sell OR a.buy <> c.buy
                OR a.sell_token <> c.sell_token OR a.buy_token <> c.buy_token
        """).fetchall()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("uids", nargs="+", help="Ethereum order UIDs")
    parser.add_argument("--rpc", default=RPC_URL)
    args = parser.parse_args()
    Path("data").mkdir(exist_ok=True)
    code = 0  # 0 = all match, 1 = could not check, 2 = needs review
    for uid in args.uids:
        try:
            order, trades = public_order(uid)
            hashes = sorted({t["txHash"] for t in trades})
            receipts = [get_receipt(h, args.rpc) for h in hashes]
            # Keep the raw responses so a result can be re-examined later.
            Path("data", uid + ".json").write_text(json.dumps(
                {"order": order, "trades": trades, "receipts": receipts}, indent=1))
            totals = reconcile(order, trades)
            problems = compare(trades, chain_fills(uid, receipts))
            print(f"{uid[:12]}... status={order['status']} fills={len(trades)}")
            print("  API totals:", totals)
            if not trades:
                print("  Chain: nothing to compare")
            else:
                print("  Chain:", problems or "MATCH")
            if problems or totals.startswith("REVIEW"):
                code = max(code, 2)
        except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
            print(f"{uid[:12]}... could not check: {error}")
            code = max(code, 1)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
