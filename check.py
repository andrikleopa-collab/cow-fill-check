"""Compare one CoW Ethereum order with the fills reported by the Order Book API."""
import argparse
import json
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from urllib.request import urlopen

BASE = "https://api.cow.fi/mainnet/api"
EXAMPLE = Path(__file__).with_name("example.json")


def read_api(path):
    with urlopen(BASE + path, timeout=15) as response:
        return json.load(response)


def public_order(uid):
    if not re.fullmatch(r"0x[0-9a-fA-F]{112}", uid):
        raise ValueError("Copy the full Ethereum order UID, not a transaction hash.")
    order = read_api("/v1/orders/" + uid)
    if order["uid"].lower() != uid.lower():
        raise ValueError("Order UID differs from the requested UID.")
    fills = []
    for offset in range(0, 1000, 100):
        time.sleep(0.3)
        page = read_api(f"/v2/trades?orderUid={uid}&offset={offset}&limit=100")
        if not isinstance(page, list):
            raise ValueError("Expected a list of trades.")
        fills.extend(page)
        if len(page) < 100:
            return order, fills
    raise ValueError("Too many trades for this demo. Stopped before comparing partial data.")


def amount(value):
    # Token amounts can exceed SQLite's integer range. Never convert to float.
    if not re.fullmatch(r"[0-9]+", str(value)):
        raise ValueError("Expected a non-negative integer token amount.")
    return int(value)


def reconcile(order, fills):
    """Check recorded buy and sell amounts separately, in raw units."""
    if not fills:
        if order["status"] == "fulfilled" or any(
            amount(order[k]) for k in ("executedBuyAmount", "executedSellAmount")
        ):
            return "REVIEW: order reports execution but no trades were returned."
        return "NO FILLS: no execution recorded in this snapshot."

    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE fills (tx TEXT, log_index INTEGER, buy TEXT, sell TEXT)")
        for fill in fills:
            if fill["orderUid"].lower() != order["uid"].lower():
                return "REVIEW: trade belongs to a different order."
            for token in ("buyToken", "sellToken"):
                if fill[token].lower() != order[token].lower():
                    return f"REVIEW: {token} differs from the order."
            if not fill.get("txHash") or fill.get("logIndex") is None:
                return "REVIEW: missing transaction hash or log index."
            db.execute("INSERT INTO fills VALUES (?, ?, ?, ?)", (
                fill["txHash"].lower(), amount(fill["logIndex"]),
                str(amount(fill["buyAmount"])), str(amount(fill["sellAmount"])),
            ))

        # A single transaction can contain multiple legitimate trades.
        duplicate = db.execute("""
            SELECT tx, log_index, COUNT(*) FROM fills
            GROUP BY tx, log_index HAVING COUNT(*) > 1 LIMIT 1
        """).fetchone()
        if duplicate:
            tx, index, count = duplicate
            return f"REVIEW: transaction {tx}, log {index} appears {count} times."
        rows = db.execute("SELECT buy, sell FROM fills").fetchall()

    bought = sum(int(buy) for buy, sell in rows)
    sold = sum(int(sell) for buy, sell in rows)
    expected = amount(order["executedBuyAmount"]), amount(order["executedSellAmount"])
    if (bought, sold) != expected:
        return (f"REVIEW: buy/sell totals from trades = {bought}/{sold}; "
                f"order reports {expected[0]}/{expected[1]}.")
    if order["status"] == "fulfilled" and (not bought or not sold):
        return "REVIEW: fulfilled order has a zero total."
    return f"MATCH: {len(rows)} trades; bought {bought}, sold {sold} (raw units)."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--uid", help="Read one public Ethereum mainnet order")
    source.add_argument("--file", type=Path, default=EXAMPLE, help="Local JSON snapshot")
    args = parser.parse_args()
    try:
        if args.uid:
            order, fills = public_order(args.uid)
            print("CoW Order Book API | Ethereum mainnet")
        else:
            data = json.loads(args.file.read_text(encoding="utf-8"))
            order, fills = data["order"], data["trades"]
            print("Local snapshot:", args.file.name)
        print("Order status:", order["status"])
        result = reconcile(order, fills)
        print(result)
        if result.startswith("REVIEW"):
            raise SystemExit(2)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        parser.exit(1, f"Could not complete check: {error}\n")
