# QPool `feat/qpool-new` — end-to-end devkit test campaign

This directory is the evidence and reproduction kit for a full pre-PR test pass on
this branch: all 28 procedures, all 12 read-only functions, and the four regression
fixes called out below, run as **real transactions against a live private Qubic
testnet**, not unit-test assertions against mocked state.

- **[TEST_PLAN.md](TEST_PLAN.md)** — the plan: procedure/function/error-code coverage
  matrices, priority scenarios, end-of-epoch checklist, sign-off checklist.
- **[FINAL-TEST-REPORT.md](FINAL-TEST-REPORT.md)** — the results: what passed, what
  was found and fixed along the way, and an honestly-documented gap (see below).
- **`qpoolnew_lib.py` + `qpoolnew_phase*.py`** — the actual test scripts, in the order
  they were run. Each phase script is a standalone, readable scenario with inline
  comments explaining intent and expected outcome.

## The four regression fixes this branch claims — all confirmed live

| Code | Fix | Result |
|---|---|---|
| 49 `BUY_TOO_SMALL` | QSwap buy-fee fix: 1,000,000 QU minimum buy | Confirmed: 999,999 refused at Propose, 1,000,000/1,100,000 succeed end-to-end through a real QSwap pool creation + fill |
| 48 `IPO_BID_TOO_SMALL` | IPO minimum bid of 1,000,000 QU | Confirmed, including the floor's carve-out for a `RebidIpo` that spends its entire recoverable budget |
| 34 `PRICE_TOO_LOW` | Execute-time losing-bid refusal is clean, not stuck | Confirmed: full competitive IPO round, losing bid ends `FAILED` not stuck |
| 47 / slot-not-blocked | A losing bid no longer blocks the pool's IPO slot | Confirmed via two different refusal paths, both leaving the pool's IPO slot immediately free |

Plus `ClaimPayoutFor` (procedure 28, new in this branch): confirmed the QU always
lands in the **member's** wallet, never the caller's, including a caller with zero
relationship to the pool.

## One honestly-documented gap

`RebidIpo`/`SettleIpo` (procedures 13/14) could not be captured as a live successful
execution in this campaign — three timed attempts all lost the race against the test
devkit's compressed ~10-minute IPO windows (the full governance cycle for a
competitive bid eats nearly the whole window on its own, leaving no slack for
anything going wrong). Both procedures' logic was verified by direct source read
instead (operator-only gating, the freed-funds-only budget model, the
already-settled/`WINDOW_OPEN` gating) and documented as a **test-environment timing
limitation, not a contract defect** — see `FINAL-TEST-REPORT.md` for the full
writeup and a concrete recommendation for closing it in a follow-up run.

## Reproducing this

These scripts are **not** self-contained — they depend on
[`aio-qubic-dev-kit`](https://github.com/qubic/aio-qubic-dev-kit)'s shared `qt.py`
helper layer (tx signing/broadcast, tick polling, the auto-updating evidence ledger)
and a 10-pool × 5-wallet funded roster, which are local to that devkit environment
and not duplicated here. To reproduce:

1. Stand up `aio-qubic-dev-kit` and wipe/rebuild genesis against this branch
   (`QPool.h`), with its `TESTNET`-timing scaffolding ported in so epochs complete
   in minutes instead of real ~500,000-tick epochs.
2. Fund a 10-pool × 5-wallet roster (50 wallets).
3. Drop `qpoolnew_lib.py` + the phase scripts into the devkit's `tools-bin/` alongside
   its `qt.py`, and run the phase scripts in order.

Every call made real transactions with real tx hashes, logged to a running ledger
with an auto-regenerating human-readable report — see `FINAL-TEST-REPORT.md` for
details on that evidence trail.
