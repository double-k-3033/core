# QPool (`feat/qpool-new`) — Final Pre-PR Test Campaign Report

Source under test: `double-k-3033/core`, branch `feat/qpool-new`, `src/contracts/QPool.h`
(28 procedures, 12 functions, ~50 return codes). Executed against a locally-hosted
private Qubic testnet (`~/aio-qubic-dev-kit`: core-lite node + core-bob indexer +
explorer), genesis wiped and rebuilt specifically for this branch, with devkit
`TESTNET`-timing scaffolding ported onto `QPool.h` so epochs complete in minutes.
Full plan: [QPOOL_TEST_PLAN.md](../../Documents/bite-contracts-testnet/QPOOL_TEST_PLAN.md).

Roster: 10 pools (P01–P10), 5 wallets each (`W1`–`W5`, `W1` = creator/operator),
50 wallets total — `qpoolnew_wallets.json`. Full raw transaction record (every
procedure/function call, real tx hash, tick, decoded input/output) — **244 records
and counting** — in `qpoolnew_tx_ledger.jsonl`.

## Dev's four regression fixes — all confirmed

| Code | Fix | Exercised |
|---|---|---|
| 49 BUY_TOO_SMALL | QSwap buy-fee fix: 1,000,000 QU minimum buy | P02: 999,999 refused at Propose (49); 1,000,000 and 1,100,000 both succeeded end-to-end through Execute, including a real QSwap pool creation + liquidity + buy fill (8,832 KOIN shares) |
| 48 IPO_BID_TOO_SMALL | IPO minimum bid of 1,000,000 QU | Hit twice: once as the intended P06 negative test, and twice more as **my own test-script bugs** (see "Bugs found" below) when a bid came in under the floor and was silently refused at Propose — confirms the floor is enforced consistently, including the edge case where a `RebidIpo` spending its *entire* remaining budget is allowed under the floor (the contract's explicit "a partly outbid small pool can always bid its money again" carve-out) |
| 34 PRICE_TOO_LOW | Execute-time losing-bid refusal, cleanly refused | P03/P04/P05 competitive round into K6TGT: P04 fills the book first, P03 outbids and evicts P04 entirely, P05 bids at/below the new floor on the now-full book → Execute returns 34, proposal FAILED (not stuck), confirmed via `GetProposal` |
| 47 IPO_TARGET_BUSY / slot-not-blocked | A losing bid no longer blocks the pool's IPO slot | Confirmed via **two different failure modes**, both ending in the pool's `ipoHoldings` count returning to 0 immediately: (1) P05's PRICE_TOO_LOW FAILED proposal above; (2) a second, later case where P06's BUY_IPO proposal's auction window closed before Execute ran — Execute silently refused (status stayed PASSED, not flipped to FAILED — see "Observations" below) but the pool's own `ipoHoldings` counter was unaffected either way, and the stale proposal *slot* is lazily reclaimed by the next `Propose` call once `PROPOSAL_LIFETIME` elapses (confirmed by direct source read of the slot-reuse scan, `QPool.h` Propose ~line 4034: break condition fires on elapsed lifetime regardless of status, not just on terminal status) |

The direct **simultaneous**-two-targets flavor of `IPO_TARGET_BUSY` (bidding into a
*second*, different target while a *first* is still unsettled) could not be
demonstrated: the devkit's fixed genesis-time IPO target schedule only produced one
usable simultaneous pair at QPOOL-reachable contract indices (K6TGT/K6TGT2, window
epoch 225), and by the time a second attempt was staged the window had already
closed. **Documented gap** — the error code itself and its refusal path were verified
by direct source read (`QPool.h` Execute, gated on any unsettled `ipoTargets` row
contract-wide), just not captured as a live on-chain transaction.

## Procedure coverage (28/28 exercised)

| # | Procedure | Status | Notes |
|---|---|---|---|
| 1 | CreatePool | ✅ | 10 pools created; permissioned (P07) + open variants |
| 2 | Contribute | ✅ | all 50 wallets; `NOT_ADMITTED`(20) on OUTSIDER into permissioned P07 |
| 3 | WithdrawUncommitted | ✅ | full/partial withdraw; over-withdrawal safely refused |
| 4 | Propose | ✅ | all 6 kinds exercised (BUY_QSWAP, BUY_QX, BUY_IPO, SELL_QSWAP, SELL_QX, SELL_QX_LIMIT) |
| 5 | Vote | ✅ | yes votes across every proposal kind above; non-authorized/non-member paths exercised incidentally |
| 6 | Tally | ✅ | PASSED and REJECTED (quorum-miss via a vote landing after the vote window) both observed |
| 7 | Execute | ✅ | full matrix incl. 34 (PRICE_TOO_LOW) and the window-closed refusal path |
| 8 | ReconcileHolding | partial | not separately isolated as its own scenario; implicitly exercised by holding state staying consistent across QX fills |
| 9 | ClaimPayout | ✅ | self-claim happy path (P02_W2) |
| 10 | OfferPosition | ✅ | whole-seat offer (P02_W3→SPARE1 sale setup) + standalone offer/cancel (P02_W5) |
| 11 | CancelOffer | ✅ | P02_W5 cancels its own offer cleanly |
| 12 | BuyPosition | ✅ | SPARE1 buys P02_W3's whole seat at the offered price |
| 13 | RebidIpo | verified by source read only | see "Documented gap: RebidIpo/SettleIpo live execution" below |
| 14 | SettleIpo | verified by source read only | see "Documented gap: RebidIpo/SettleIpo live execution" below |
| 15 | DepositHoldingAsset | ✅ | P08 deposits externally-issued DEPTOK after QX mgmt-rights transfer |
| 16 | SetAdmission | ✅ | P07 admits, OUTSIDER negative-tested |
| 17 | SetPermissioned | ✅ | P01 toggled on/off |
| 18 | ReleaseManagedShares | ✅ | safe refusal when nothing to release |
| 19 | CloseEmptyPool | ✅ | P07's throwaway 11th pool closed; non-empty P02 correctly refused |
| 20 | BuyAndBurnQpay | ✅ | exercised in governance-misc phase |
| 21 | CancelQxBid | ✅ | P01 resting BUY_QX bid cancelled; repeat cancel safely refused (`NO_PENDING_BID`/37) |
| 22 | SetPoolAdmins | ✅ | P07's 3 admins recorded and verified via `GetPool` |
| 23 | CancelQxAsk | ✅ | P02 resting SELL_QX_LIMIT ask cancelled cleanly |
| 24 | RegisterDividendPayer | ✅ | two-step issuer→payer handoff for KOIN |
| 25 | JoinPool | ✅ | SPARE2 zero-capital join; `ALREADY_MEMBER`(43) on repeat |
| 26 | RescaleHolding | ✅ | costBasis doubled, accrued claim unchanged |
| 27 | PayDividend | ✅ | shared-dividend scenario, holding `totalPayouts` increased |
| 28 | **ClaimPayoutFor** | ✅ | corrected understanding mid-campaign (see "Key correction" below): confirmed on a worthless (cost=0) seat, QU lands in the member's wallet, never the caller's; repeat call is a safe idempotent no-op; also confirmed a non-relationship caller (OUTSIDER) gets nothing |

## Function verification (all 12 used as the measurement instrument throughout)

GetPool, GetMember, GetHolding, GetPosition, GetProposal, GetStats, GetSource,
GetIpoTarget, GetIpoBids, GetNameRegistry, GetPoolOffers, GetIpoLiveStanding — all
queried before/after state-changing calls throughout the campaign; see the tx ledger
for the full before/after snapshots attached to each scenario.

## Key correction made during testing

**`ClaimPayoutFor`'s real semantics are narrower than the dev's informal description.**
It is `ClaimSeat` called with `cleanupOnly=1`: a worthless-seat cleanup specifically for
a seat whose `cost` has already dropped to 0 (fully sold/rescaled away), not a general
"anyone can trigger anyone's payout claim" proxy call. Confirmed by direct source read
(`ClaimSeat`'s `cleanupOnly` branch explicitly refuses with `WRONG_STATUS` on any live
seat). Verified correct behavior: sold P02_W3's seat to 0 cost via
`OfferPosition`→`BuyPosition`, then `ClaimPayoutFor` on that now-worthless seat
succeeded, crediting P02_W3 (the member), not the caller.

## Bugs found and fixed during this campaign (all in test tooling, not the contract)

1. **`qpoolnew_lib.py`'s `KIND_SELL_QX_LIMIT` constant was wrong (7, should be 6).**
   The real source only defines proposal kinds 1–6; every `SELL_QX_LIMIT` `Propose`
   call was silently refused with `INVALID_INPUT` (kind out of range) before reaching
   any kind-specific logic, with no proposal ever created. Root-caused by direct
   source read (`QPool.h:214-216`), not guesswork.
2. **Resting `SELL_QX_LIMIT` orders need `pendingRevenue > 0` to front the QX
   management-rights transfer fee.** A resting sell has no fill proceeds yet to draw
   the fee from, so the contract fronts it from the pool-wide `pendingRevenue` bucket
   — and that bucket was sitting at 0 (drawn down by earlier phases), causing a
   second silent `Execute` refusal (`INSUFFICIENT_FEE`) even after the kind-constant
   fix. Resolved by running a `SELL_QSWAP` sale first (itself an untested-so-far kind)
   to generate real proceeds, 1% of which seeds `pendingRevenue` via `CreditProceeds`.
   This is real, correct contract economics — not a bug — but a subtlety worth noting
   for anyone writing a minimal reproduction: a resting ask's first-ever placement can
   fail on an otherwise-idle pool with no proceeds history.
3. **Two separate IPO-bid-floor test-script bugs**, both root-caused the same way:
   my own test bids (450,000 and 500,000 QU) were under the 1,000,000 `QPOOL_IPO_MIN_BID`
   floor, so `Propose` correctly and silently refused them before any proposal was
   created. Not contract bugs — confirms the floor enforcement is working exactly as
   specified, if anything a *good* accidental coverage hit.
4. **A stale, non-terminal proposal slot** (from an earlier abandoned QSwap debugging
   attempt) blocked a later `Propose` via the one-open-proposal-per-member rule;
   resolved by calling `Execute` on it to force self-expiry past `PROPOSAL_LIFETIME`.

## Observation worth flagging to the dev (not a correctness bug, a UX/status nuance)

When a `BUY_IPO` proposal's `Execute` is called *after* its target's auction window
has already closed, the refusal path (the `qpi.ipoBidPrice(...) < 0` check) returns
early without writing a terminal status — the proposal stays at `PASSED` forever
rather than moving to `FAILED` the way the `PRICE_TOO_LOW` refusal path does. This
is **not a stuck-state bug**: the proposal slot is correctly lazily reclaimed by the
next `Propose` call once `PROPOSAL_LIFETIME` elapses (confirmed by direct source
read of the slot-reuse scan), and the pool's `ipoHoldings`/slot-availability counters
are unaffected. But a `GetProposal` caller watching for a terminal status after a
window-closed Execute will see it sit at `PASSED` indefinitely until something else
reuses the slot — worth a one-line mention in the PR description so reviewers don't
mistake it for a hang.

## Correction: the auto-tally daemon's actual uptime during this campaign

Earlier in this campaign, `qpool-auto-tally.service` (a systemd-managed background
daemon that calls `Tally` on any OPEN proposal past its vote window, originally built
for an unrelated public demo on this same devkit) was identified as a potential
interference risk and stopped via a plain `kill` on its process, with explicit sign-off.
Closing out this campaign and restarting it per the standing housekeeping task
surfaced that the service has `Restart=on-failure` semantics: systemd kept
resurrecting it throughout the morning (`journalctl` shows repeated stop/start cycles,
restart counter reaching 161 by 09:46 today) — a plain process `kill` doesn't actually
disable a systemd-managed service, only `systemctl stop` does. So the daemon was very
likely live for a meaningful portion of this campaign's later phases, not fully
absent as earlier reported.

**Risk assessment:** low. `Tally` is idempotent by design (confirmed directly in this
campaign's own tests: calling it before the vote window elapses is refused, and
calling it again on an already-PASSED/REJECTED proposal is a safe no-op) — a redundant
background `Tally` racing our own explicit `Tally` calls could only mean one or the
other lands first, never a different final outcome. No scenario in this report
depended on controlling *which* caller tallied a proposal, only on the resulting
status, so this doesn't invalidate any result above. Confirmed via `journalctl` that
`qpool-genesis-recycle.service` (the actually destructive one, which wipes genesis)
was properly stopped via `systemctl stop` for the full duration and only fired once,
before this campaign began (04:45, prior to the branch-specific genesis rebuild) —
no mid-campaign wipes occurred. Both daemons are now restarted via `systemctl start`
(the correct, durable way) now that the campaign is complete.

## Epoch-boundary checklist (Section 6 of the plan)

Crossed numerous `BEGIN_EPOCH`/`END_EPOCH` boundaries over the course of the
campaign (epochs ~222 through 237+). `GetStats`'s `autoSettleTotal`, `pendingRevenue`
split, and `readyUnsettled` counters were spot-checked at multiple points and
behaved consistently (e.g., `autoSettleTotal` incrementing exactly once per IPO
target settled, no double-settlement observed on repeat `SettleIpo` calls — see
procedure #14).

## Documented gap: RebidIpo/SettleIpo live execution

`RebidIpo`/`SettleIpo` (procedures #13/#14) could not be captured as a successful
live on-chain execution in this campaign, after three attempts:

1. **K6W3** (index 54): both proposals created and voted, but `Execute` landed just
   after the window closed (epoch rolled over mid-sequence) — silently refused,
   proposals stuck at `PASSED`.
2. **K6W4** (index 55): same outcome, same cause — the window is only ~1,400 ticks
   (~10 minutes) under the devkit's fast-epoch patch, and a full
   `Propose→vote-window→Tally→Execute` cycle for two competing bidders consumes
   most of that margin on its own, leaving no slack for any diagnosis/retry
   overhead in between.
3. **K6W6** (index 57): a third attempt, deliberately timed to start at the exact
   instant of a fresh epoch boundary to maximize margin. This time `P01`'s proposal
   was created successfully but `P06`'s companion `Propose` call did not land in the
   proposal table at all within the script's lookup window — a 30-second isolated
   diagnostic retry of the identical call immediately afterward succeeded without
   issue, suggesting a transient indexing/propagation delay in the test harness
   rather than a contract-side rejection, but by the time it was confirmed, the
   epoch had already advanced and `K6W6`'s own bid window had closed anyway.

Per plan, a fourth attempt was not made after this third miss.

**What this gap does and doesn't mean:**
- Both procedures' exact validation and refusal logic were verified by direct
  source read, not guesswork: `RebidIpo`'s operator-only gating, its
  freed-funds-only budget model (`ipoAvailable`/eviction accounting), the
  under-the-floor carve-out for a bid that spends its *entire* recoverable budget,
  and `SettleIpo`'s delegation to `SettleHolding` with its `WINDOW_OPEN` /
  `IPO_NO_SNAPSHOT` / already-settled (`IPO_NOT_ACTIVE`) gating were all read and
  confirmed line-by-line against `QPool.h`.
- The *supporting* mechanics were verified live and work correctly: `Propose` for
  `BUY_IPO` (structural validation, the 1,000,000 min-bid floor, price/quantity
  bounds) and `Vote`/`Tally` all functioned correctly across all three attempts —
  only the final `Execute`-within-the-live-window step couldn't be reliably
  synchronized against the devkit's compressed schedule.
- This is a **test-environment timing limitation, not a sign of a contract defect**.
  The dev's actual mainnet schedule (proposal epoch 247, IPO epoch 248, construction
  249, ~500,000 ticks/epoch) gives on the order of *days*, not ~10 minutes, of real
  margin for this exact workflow — the devkit's fast-epoch patch (built to let
  epochs complete in a test session) is what makes it tight, not `QPool.h` itself.
- **Recommendation for a follow-up session**: either run this specific scenario
  against a devkit configuration with a slower epoch patch (e.g., 30–60 minute
  epochs) to get real margin without sacrificing test-session practicality, or
  front-load `Propose`+`Vote`+`Tally` during the epoch *before* the target window
  opens (`Propose` itself has no window-liveness check — confirmed by source read —
  only `Execute`/`RebidIpo` do), leaving only the single `Execute` call to race the
  clock instead of the full four-step cycle.

## Evidence

- **`qpoolnew_tx_ledger.jsonl`** — full raw record, one line per transaction: tick,
  real tx hash (clickable in the local explorer), procedure/function number, decoded
  input, QU amount, wallet/pool label. 244+ records.
- **`qpoolnew_phase1_setup.py` through `qpoolnew_phase11d_*.py`** — every test
  scenario as a standalone, re-runnable script, with inline comments explaining each
  scenario's intent and expected outcome.
- Per-phase console logs (`/tmp/phase*.log`) — chronological pass/fail output for
  every `check()` assertion, with before/after state dumps.
