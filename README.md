# CoW fill check

Do the fills reported by the CoW Order Book API match what Ethereum recorded?

## Run
Python 3.9 or newer, no packages to install.

    python3 -m unittest -v        # offline tests
    python3 check.py              # offline example (invented data)
    python3 onchain.py ORDER_UID  # live check; accepts several UIDs

## Method
1. Fetch the order and its fills from the API.
2. Check the fill totals against the order's executed totals.
3. Fetch each transaction receipt from a public RPC node.
4. Decode the settlement contract's Trade events and compare them with the
   API fills in SQLite, joined on transaction hash and log index.

Exit codes: 0 match, 1 could not check, 2 needs review.

## Results
Not yet run on live data.

## Limits
- Ethereum mainnet only, and it trusts a single RPC node.
- It only reads transactions the API lists, so a whole transaction missing
  from the API shows up only if the order totals disagree.
- No check for block finality, prices or why an order failed to fill.

## AI use
Built with help from Claude, starting from a guided mini-project.
