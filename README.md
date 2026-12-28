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
On 24 December 2026 I checked 5 recent Ethereum mainnet orders, sampled
from on-chain Trade events. All 5 were fulfilled with one fill each. Order
totals matched the API fills, and the API fills matched the on-chain events.

This is a small sample. It did not cover partially filled or multi-fill
orders, and because the orders were picked from on-chain events, it could
not find orders that the API reports but the chain lacks entirely.


## Limits
- Ethereum mainnet only, and it trusts a single RPC node.
- It only reads transactions the API lists, so a whole transaction missing
  from the API shows up only if the order totals disagree.
- No check for block finality, prices or why an order failed to fill.

## Automated tests
GitHub Actions runs the tests on every push and pull request, both
directly and inside a Docker container with networking turned off.

To run them in Docker yourself:

    docker build -t cow-fill-check .
    docker run --rm --network none cow-fill-check

## Running checks in one go
`run_checks.sh` checks every order listed in `uids.txt` and writes a dated
log to `logs/`. It uses a lock to stop overlapping runs and deletes logs
older than 14 days.

    ./run_checks.sh

Exit codes: 0 match, 1 could not check, 2 needs review.
Test it offline with `./test_run_checks.sh`.

## AI use
Built with help from Claude, starting from a guided mini-project.
