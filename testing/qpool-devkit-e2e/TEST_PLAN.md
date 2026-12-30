# QPool — Final Pre-PR Test Plan (10-Pool × 5-Wallet Cross Test)

Source under test: `double-k-3033/core`, branch `feat/qpool-new` — `src/contracts/QPool.h` (28 procedures, 12 functions, ~50 return codes).
Registration schedule given by dev: proposal epoch 247 / IPO epoch 248 / construction epoch 249. Timing assumption: ~500,000 ticks per epoch (`QPOOL_EPOCH_TICKS_ESTIMATE`). Vote window = Execute window = 125,000 ticks each; a proposal's total lifetime (Propose → Execute deadline) is 250,000 ticks.

This is the last pass before the dev opens the PR. Goal: every procedure and function exercised multiple ways, with 10 pools competing/interacting so cross-pool effects (refunds, shared dividends, IPO contention, seat trading) are forced to surface, **5 named wallets per pool so every dividend credit can be traced to the exact wallet, not just the pool aggregate**, and a complete, inspectable record of every transaction — including both end-of-epoch system calls — kept for the report.

## 0. A gap to flag before testing starts

**QPool.h has no on-chain logging or event emission** (no `LOG`, no event table — confirmed by reading the full file). Every "record" is just contract state (`Pools`, `Holdings`, `Proposals`, `Ownership`, `SourceLedger`, running totals) plus whatever the node/explorer records as the tx's own receipt. The contract will not give you a built-in audit trail.

So "all records of txs saved, including end of epoch" has to be built at the **execution layer**, not read out of the contract. Section 9 gives the ledger format. Every call in this plan — including the two bare `BEGIN_EPOCH`/`END_EPOCH` system calls per epoch — gets appended to that ledger the instant it happens, with real tx hashes that resolve in a live explorer (see Section 10 on the execution vehicle).

## 1. The 10-pool × 5-wallet roster

Ten pools, each with a distinct primary purpose, each with exactly 5 member wallets (`W1`–`W5`) so every payout — dividend, IPO refund, seat-market sale proceeds — can be attributed to one specific wallet in one specific pool, not just a pool-level total. `W1` is the pool's creator/operator in every pool unless noted. 50 wallets total.

| Pool | Name | Type | Primary purpose |
|---|---|---|---|
| P01 | `QXVENUE` | open | QX buy (`BUY_QX`) + sell (`SELL_QX`/`SELL_QX_LIMIT`), resting + fill, `CancelQxBid`/`CancelQxAsk`, `WithdrawUncommitted` |
| P02 | `SWAPVENUE` | open | `BUY_QSWAP` boundary (999,999 / 1,000,000 / 1,100,000 QU) → `BUY_TOO_SMALL`(49) then success; `SELL_QSWAP` of the resulting holding |
| P03 | `IPOWIN` | open | IPO bidder — wins a seat in the shared competitive IPO round |
| P04 | `IPOLOSE` | open | IPO bidder — fully outbid, book fills around it |
| P05 | `IPOFLOOR` | open | IPO bidder — bids at/below the current floor on a full book → `PRICE_TOO_LOW`(34) at Execute, proposal FAILED, slot freed |
| P06 | `IPOMIN_BUSY` | open | IPO bid below `QPOOL_IPO_MIN_BID`(1,000,000) → `IPO_BID_TOO_SMALL`(48); `RebidIpo` on its own earlier losing bid; then, while P03–P06's target is still live (unsnapshotted), tries a **second, different** IPO target → `IPO_TARGET_BUSY`(47) |
| P07 | `GOVCLUB` | permissioned | `SetPermissioned`, `SetAdmission` allow/revoke, `SetPoolAdmins` (3 of its wallets as admins), `JoinPool` vs `Contribute`, `ALREADY_MEMBER`; `W5` is the non-admitted probe; also creates+closes a throwaway 11th empty pool for `CloseEmptyPool` |
| P08 | `DIVPAYER` | open | `RegisterDividendPayer` two-step handoff, `PayDividend`, `ReconcileHolding`, `RescaleHolding`, `ReleaseManagedShares`, `DepositHoldingAsset` |
| P09 | `SEATMARKET` | open | `OfferPosition` → `BuyPosition` happy path + `OFFER_CHANGED`(35) race, `CancelOffer` |
| P10 | `UTILITY` | open | Its 5 wallets are the **callers** of permissionless `BuyAndBurnQpay`, and of `ClaimPayoutFor` on behalf of members sitting in P01–P09 |

All 10 pools (all 50 wallets) additionally hold a slice of **one shared TOKEN asset from one dividend payer** — this extends the existing `OneDividendReachesTenPoolsAndEveryHolder` pattern from 10 pools/aggregate to 10 pools **and** wallet-level attribution within each: one `CreditSourceArrival` must fan out correctly across 10 holdings, and then across 5 members per holding, 50 destinations total. This is the single scenario most likely to expose a `SourceLedger` pro-rata rounding bug.

## 2. Procedure test matrix (all 28)

"Pools" references the roster above; a scenario run on only one pool is a fluke risk, so anything not pool-specific by nature (governance, seat market, etc.) is still cross-checked against a second pool's happy path inside the shared-dividend scenario.

| # | Procedure | Test angles | Pools |
|---|---|---|---|
| 1 | CreatePool | happy path (open + permissioned); fee `QPOOL_CREATE_POOL_FEE` short → refused + refunded; duplicate name → `DUPLICATE_NAME`(42) | P01, P07 (+ its throwaway 11th pool) |
| 2 | Contribute | happy path (all 5 wallets per pool); below `QPOOL_MIN_CONTRIBUTION`; join fee charged only on first contribution; permissioned pool non-admitted → `NOT_ADMITTED`(20) | all 10, P07 for the negative case |
| 3 | WithdrawUncommitted | full + partial withdraw; withdraw more than uncommitted → `INSUFFICIENT_BALANCE`(6); withdraw while funds are locked in an open vote → only the locked portion is blocked | P01, P05 |
| 4 | Propose | one BUY_QX, one BUY_QSWAP (at/under the 1M floor), one BUY_IPO (at/under/above `QPOOL_IPO_MIN_BID`), one SELL_QX, one SELL_QX_LIMIT, one SELL_QSWAP; non-member propose → `NOT_MEMBER`(4); second open proposal by same member → open-proposal limit; `quAmount` ≠ `price×shares` on BUY_IPO → `INVALID_INPUT`(1) | P01–P06 |
| 5 | Vote | yes/no on each proposal kind, from multiple wallets per pool; vote after window closes → `WINDOW_CLOSED`(9)/`WRONG_STATUS`; double vote → `ALREADY_VOTED`(10); QU deposited after `openTick` → `DEPOSIT_AFTER_OPEN`(31); non-member vote → `NOT_MEMBER` | P01–P06 |
| 6 | Tally | before vote window elapses → refused; quorum not met → REJECTED; quorum met + majority yes → PASSED; majority no → REJECTED; `ReleaseVotes` state checked after REJECTED | P01–P06 |
| 7 | Execute | full BUY_QX/BUY_QSWAP/BUY_IPO/SELL_* matrix (Section 6 has the IPO-specific angles); non-operator caller → `NOT_AUTHORIZED`(21); execute after `PROPOSAL_LIFETIME` elapsed → self-expires, `WINDOW_CLOSED`(9), votes released; **`IPO_TARGET_BUSY`(47)**; **`PRICE_TOO_LOW`(34)**, proposal FAILED not stuck, slot freed | all 10 |
| 8 | ReconcileHolding | permissionless sync of resting QX fills into a holding; nothing-to-reconcile no-op; called by a non-member (should still work) | P01, P02, P08 |
| 9 | ClaimPayout | self-claim happy path, each of the 5 wallets per pool; zero owed → `NOTHING_OWED`(13) | all 10 |
| 10 | OfferPosition | whole seat; partial seat ≥ `QPOOL_MIN_OFFER_UNITS`; below minimum on both sides → refused; unsettled IPO/offer-pending → `SETTLEMENT_PENDING`(23); vote-locked seat → `SEAT_LOCKED`(30) | P09 |
| 11 | CancelOffer | happy path; cancel someone else's offer → refused; cancel non-existent offer → `NO_OFFER`(15) | P09 |
| 12 | BuyPosition | happy path with correct `expectedCostUnits`/`expectedShares`; stale snapshot → `OFFER_CHANGED`(35); buyer new to a permissioned pool not admitted → `NOT_ADMITTED`; buyer new to pool pays join fee once | P09, P07 (permissioned case) |
| 13 | RebidIpo | raise a losing bid on a still-open target; past the 16-price-slot cap → `CAPACITY`(2); below the min-bid floor while not spending the full available budget → `IPO_BID_TOO_SMALL`(48)/`PRICE_TOO_LOW`(34); on an already-settled holding → `IPO_NOT_ACTIVE`(18) | P04, P05, P06 |
| 14 | SettleIpo | before snapshot/reconciliation ready → `WINDOW_OPEN`(8); no snapshot at all → `IPO_NO_SNAPSHOT`(33); before chain name-pairing → `NAME_PENDING`(38); happy path after BEGIN_EPOCH auto-settle; mismatched bound name → `NAME_UNPROVEN`(32) | P03–P06 |
| 15 | DepositHoldingAsset | creator-only deposit of an externally-managed asset at 100% seats, no QU; non-creator → `NOT_AUTHORIZED` | P08 |
| 16 | SetAdmission | admit then revoke; revoke doesn't claw back existing seats; non-creator → `NOT_AUTHORIZED` | P07 |
| 17 | SetPermissioned | toggle on/off; only gates *future* joins; non-creator → `NOT_AUTHORIZED` | P07 |
| 18 | ReleaseManagedShares | caller reclaims their own externally-managed shares; never touches pool accounting | P08 |
| 19 | CloseEmptyPool | happy path on a truly empty pool; refused while any count is nonzero → `WRONG_STATUS`(7); non-creator → `NOT_AUTHORIZED` | P07's throwaway 11th pool |
| 20 | BuyAndBurnQpay | happy path, multiple price levels (up to 8); pot empty + no carryover → `NOTHING_TO_BUY`(36); called by any of P10's wallets (permissionless); burn verified via transfer-to-`NULL_ID` | P10 (caller), contract-wide pot |
| 21 | CancelQxBid | cancel a resting BUY_QX bid before fill; after full fill → `NO_PENDING_BID`(37); partial fill then cancel remainder | P01 |
| 22 | SetPoolAdmins | set 3 distinct admins (from P07's W2–W4); duplicate/self/creator-as-admin rejected per contract rules; non-creator → `NOT_AUTHORIZED`; each admin independently exercises operator-gated procedures | P07 |
| 23 | CancelQxAsk | cancel a resting SELL_QX_LIMIT ask before fill; after full sale → `NO_PENDING_ASK`(39); partial fill then cancel remainder | P01 |
| 24 | RegisterDividendPayer | issuer names a payer; payer must separately accept; change attempt after a `SourceLedger` exists → `PAYER_LOCKED`(45) | P08 |
| 25 | JoinPool | zero-capital join; join fee charged once; already-joined → `ALREADY_MEMBER`(43); permissioned non-admitted → `NOT_ADMITTED` | P07 |
| 26 | RescaleHolding | rescale factor in [2, 1,000,000]; `payoutPerCostX64` compensates so no accrued claim changes; offer resting → `OFFERS_PENDING`(44); SELL proposal not yet expired → `PROPOSAL_OPEN`(46); unsettled IPO/QX bid live → refused | P08 |
| 27 | PayDividend | explicit named-asset dividend via existing `SourceLedger`; below `QPOOL_MIN_DIVIDEND` or unknown ledger → `NOTHING_OWED`(13)/`NOT_FOUND`(3) | P08, shared 10-pool/50-wallet scenario |
| 28 | **ClaimPayoutFor** (new) | any non-member caller triggers another member's claim; QU lands in the **member's** wallet, never the caller's; zero owed → `NOTHING_OWED`; repeated call same epoch is idempotent/safe | P10's wallets → members across P01–P09 |

## 3. Function (read-only) verification matrix

These aren't separately "tested" — they're the verification instrument for the procedure tests above. Confirm each is checked **before and after** every state-changing scenario in Section 2, and straddling both `BEGIN_EPOCH` and `END_EPOCH`.

| # | Function | Used to verify |
|---|---|---|
| 1 | GetPool | counts (contributors, holdings, offers, ownership rows, ipoHoldings), `uncommittedTotal`, permissioned flag, admins |
| 2 | GetMember | per-member (per-wallet) uncommitted QU, membership flags, admission status |
| 3 | GetHolding | costBasis, shares, payout accumulator, escrow/settlement-pending state |
| 4 | GetPosition | a wallet's seat cost-units in a given holding (pre/post `BuyPosition`/`RescaleHolding`) |
| 5 | GetProposal | status transitions OPEN→PASSED/REJECTED→EXECUTED/FAILED/EXPIRED exactly as expected at each step |
| 6 | GetStats | contract-wide totals: `totalRevenue`, `totalDeployed`, `totalDistributedToShareholders`, `totalBurned` — reconciled against the revenue split at every `END_EPOCH` |
| 7 | GetSource | `SourceLedger` state per (payer, asset) — the shared-dividend scenario's main assertion surface |
| 8 | GetIpoTarget | per-price seat/value snapshot, `snapshotEpoch`, `reconciled` flag |
| 9 | GetIpoBids | the live price ladder for a target, before/after `RebidIpo` |
| 10 | GetNameRegistry | contract-index ↔ asset-name pairing after `PairNames` runs in BEGIN_EPOCH |
| 11 | GetPoolOffers | open seat offers per pool, before/after `OfferPosition`/`CancelOffer`/`BuyPosition` |
| 12 | GetIpoLiveStanding | live seats/value for a target mid-auction — tells you *who's currently outbid* before the epoch snapshot locks it in |

## 4. Error-code coverage matrix (target: all ~50 codes hit at least once)

| Code | Meaning | Hit by |
|---|---|---|
| 0 | OK | every happy path |
| 1 | INVALID_INPUT | malformed Propose inputs (§2.4) |
| 2 | CAPACITY | RebidIpo price-slot cap, pool/ownership capacity edges |
| 3 | NOT_FOUND | WithdrawUncommitted on a nonexistent pool, PayDividend on unknown ledger |
| 4 | NOT_MEMBER | Propose/Vote by a non-member |
| 5 | INSUFFICIENT_FEE | any action-fee-gated call underpaid |
| 6 | INSUFFICIENT_BALANCE | WithdrawUncommitted over balance, Execute funded quantity → 0 |
| 7 | WRONG_STATUS | Tally/Execute on a non-PASSED proposal, CloseEmptyPool on non-empty pool |
| 8 | WINDOW_OPEN | SettleIpo before ready |
| 9 | WINDOW_CLOSED | Execute past `PROPOSAL_LIFETIME`, Vote past vote window |
| 10 | ALREADY_VOTED | double Vote |
| 11 | EXTERNAL_CALL | QSWAP/QX read failure during Execute |
| 12 | TRANSFER_FAILED | fee transfer forced to fail (stress-only) |
| 13 | NOTHING_OWED | ClaimPayout/ClaimPayoutFor/PayDividend with zero owed |
| 14 | PRICE_TOO_HIGH | BuyPosition `maxPrice` exceeded |
| 15 | NO_OFFER | CancelOffer on a nonexistent offer |
| 16 | IPO_REJECTED | BUY_IPO Execute outside the target's live auction window |
| 17 | IPO_PRICE_TAKEN | BUY_IPO price collides with an existing live bid |
| 18 | IPO_NOT_ACTIVE | RebidIpo on an already-settled holding |
| 19 | PROPOSAL_PENDING | second open proposal by same member |
| 20 | NOT_ADMITTED | Contribute/JoinPool/BuyPosition into a permissioned pool, not on the allow-list |
| 21 | NOT_AUTHORIZED | Execute by non-operator, creator-only procedures by non-creator |
| 22 | SOURCE_CONFLICT | binding a payer already bound to a different asset |
| 23 | SETTLEMENT_PENDING | OfferPosition/RescaleHolding while IPO/escrow unsettled |
| 24 | QX_BID_PENDING | second BUY_QX on a side that already rests the max orders |
| 25 | QX_ONLY | SELL_QSWAP attempted on contract shares |
| 26 | CONTRACT_MISMATCH | asset/paying-contract-index pairing mismatch |
| 27 | CONTRACT_NOT_LIVE | paying contract nonexistent or still mid-IPO |
| 28 | NO_FILL | SELL_QX against an empty/too-low bid book |
| 29 | BOOKS_INCONSISTENT | defense-in-depth assertion (should never trigger — a hit here is a bug to report, not a test to force) |
| 30 | SEAT_LOCKED | OfferPosition on a vote-locked seat |
| 31 | DEPOSIT_AFTER_OPEN | Vote with QU deposited after proposal openTick |
| 32 | NAME_UNPROVEN | SettleIpo with a mismatched bound name |
| 33 | IPO_NO_SNAPSHOT | SettleIpo with no snapshot at all |
| 34 | **PRICE_TOO_LOW** | **BUY_IPO Execute, bid at/below the floor on a full book — P05** |
| 35 | OFFER_CHANGED | BuyPosition against a stale offer/holding snapshot — P09 |
| 36 | NOTHING_TO_BUY | BuyAndBurnQpay with empty pot and no carryover |
| 37 | NO_PENDING_BID | CancelQxBid with nothing resting |
| 38 | NAME_PENDING | SettleIpo before chain name-pairing |
| 39 | NO_PENDING_ASK | CancelQxAsk with nothing resting |
| 40 | SELF_CROSS | BUY_QX priced at/above QPOOL's own resting ask |
| 41 | POOL_SLOTS | pool already at max resting orders for a side |
| 42 | DUPLICATE_NAME | CreatePool with a name already in use |
| 43 | ALREADY_MEMBER | JoinPool on an existing member |
| 44 | OFFERS_PENDING | RescaleHolding while an offer rests |
| 45 | PAYER_LOCKED | RegisterDividendPayer change attempt after a SourceLedger exists |
| 46 | PROPOSAL_OPEN | RescaleHolding while a SELL proposal hasn't expired |
| 47 | **IPO_TARGET_BUSY** | **second IPO target proposed while one is still live — P06** |
| 48 | **IPO_BID_TOO_SMALL** | **BUY_IPO below 1,000,000 QU — P06** |
| 49 | **BUY_TOO_SMALL** | **BUY_QSWAP below 1,000,000 QU — P02** |

The four bolded codes are exactly the dev's "what changed" list — regression-critical, with the most redundant coverage (hit at more than one boundary value: one tick under the threshold, exactly at it, one tick over).

## 5. Priority scenarios (what the dev explicitly asked for)

1. **QSwap buy fee fix.** BUY_QSWAP at `quAmount` = 999,999 (→ 49, Propose-time), 1,000,000 exactly (succeeds), and 1,100,000 (succeeds; confirm the 100,000 QU fee is deducted and min-out scales off `quAmount − 100,000`, not raw `quAmount`). On P02, and again inside the shared 10-pool/50-wallet scenario so a real competing buy at the boundary is exercised, not just an isolated case.
2. **IPO min bid.** BUY_IPO at 999,999 and 1,000,000 exactly (P06 and P03/P04).
3. **Execute-time seat-loss refusal no longer blocking the IPO slot (error 34).** Run P03–P06 all bidding into the **same** target in the **same** epoch, book filling to capacity so P05's bid can't win. Confirm:
   - P05's proposal ends FAILED (not stuck) and returns 34 at Execute.
   - The pool's IPO slot is immediately free for P06's *different*-target attempt **after** P03–P05 are done, not blocked by P05's failed attempt — this is the dev's claim that a losing bid "no longer blocks the pool's IPO slot."
   - P06, attempting a different target while P03–P05's target is still live (unsnapshotted), correctly gets `IPO_TARGET_BUSY`(47) — "busy" is about an unsettled live target, not about any failed proposal.
4. **Refunds route to the right pool and the right wallet, and can be withdrawn.** For every outbid pool in the P03–P06 round, trace the refund through `SettleIpo`'s pro-rata credit back to `uncommitted`, confirm with `GetPool`/`GetMember` that the QU landed in the **correct pool and correct wallet**, and that `WithdrawUncommitted` by that wallet actually pays out. Do this across both the BEGIN_EPOCH auto-settle path and a manual `SettleIpo` call.
5. **ClaimPayoutFor.** Have P10's wallets call `ClaimPayoutFor` on behalf of specific wallets in several other pools (P01, P03, P08 at minimum) holding different asset types (QX-sourced, QSwap-sourced, IPO-won shares with accrued dividends), and confirm in every case the QU lands in the target wallet, never the caller's — including once where the caller has zero relationship to that pool at all.
6. **Epoch schedule / timing.** Run the sequence across the actual proposal(247)/IPO(248)/construction(249) epoch boundaries at least once, and separately confirm the 500,000-tick/epoch assumption holds for vote-window (125,000) and execute-window (125,000) timing.

## 6. End-of-epoch verification checklist

Run after **every** `BEGIN_EPOCH` and **every** `END_EPOCH` in the run, not just once at the end:

**END_EPOCH:**
- [ ] `pendingRevenue` split correctly (shareholders / QTREAT / QPAYHUB / QPAY pot / QDOGE buy-burn / burned remainder), with any `revenueDeficit` repaid first.
- [ ] Fee reserve topped up toward `QPOOL_FEE_RESERVE_TARGET` from the shareholder cut before shareholders are paid, if below target.
- [ ] IPO snapshot taken for every live, un-snapshotted target whose auction just closed: seats-per-price-level, final clearing price, which seats are QPOOL's own.
- [ ] "Success queue" built correctly for contracts whose book just filled.
- [ ] No orphaned state left behind (`GetStats`/direct state checks before vs. after).

**BEGIN_EPOCH:**
- [ ] `PairNames` correctly pairs newly finished IPO contract indices to their asset names.
- [ ] `ReconcileIpoTarget` catches any late eviction/refund from a lower-indexed contract's own END_EPOCH after QPOOL's snapshot.
- [ ] Auto-settle processes ready IPO holdings via the resuming cursor.
- [ ] Idempotency: BEGIN_EPOCH logic doesn't double-settle anything if provoked twice.

## 7. Transaction ledger (the actual deliverable for "all records of txs saved")

Since the contract logs nothing itself, every call — including the two bare system calls — gets one row with at minimum:

| Field | Example |
|---|---|
| Tick / epoch | 1,004,812 / 248 |
| Call type | procedure \| function \| BEGIN_EPOCH \| END_EPOCH |
| Procedure/function # and name | 7, Execute |
| Pool / wallet | P05 / W3 |
| Real tx hash | (from the live node, clickable in the explorer) |
| Input (decoded) | proposalId=… |
| QU amount sent | 1,000 (action fee) |
| Return code (expected vs. actual) | 34 expected / 34 actual |
| State snapshot refs (before/after) | GetProposal(before), GetProposal(after), GetPool(before/after) |
| Pass/fail | PASS |

This is the dev's own "Reporting" convention (tick, tx id, procedure number + input, QU sent, expected vs. actual) — one format for both.

## 8. Execution vehicle: live testnet (`aio-qubic-dev-kit`)

A native GTest build of this codebase on Linux is blocked by the base `qubic/core` repo being MSVC/Windows-only at its foundation (confirmed: its CI only builds via `windows-latest`) — unrelated to QPool itself, but not fixable without a multi-day, high-risk port of concurrency-critical code. Real execution instead runs against a locally-hosted private Qubic testnet (`~/aio-qubic-dev-kit`: core-lite node + core-bob indexer + explorer), which gives **real transaction hashes clickable in a real explorer** — a stronger evidence standard than a unit-test assertion.

This requires: porting the devkit's `TESTNET`-timing scaffolding (shrunk tick/epoch constants) onto `feat/qpool-new`'s `QPool.h` so epochs complete in a test session rather than real 500k-tick mainnet epochs; patching it into `core-lite/src/contracts/`; a full genesis wipe + rebuild (contracts are compile-time only on this devkit); funding the 50 wallets; then running the roster above with every call logged live (tx hash, tick, epoch) to a running ledger, auto-regenerating a human-readable evidence report exactly like prior sessions' work on this same devkit (BITEDAO/LOCQ/QID, QTREAT) already does.

## 9. Sign-off checklist

- [ ] All 28 procedures exercised, each with ≥1 happy path + ≥1 negative path.
- [ ] All 12 functions used as the verification instrument for the above, both pre/post each call and straddling both epoch system calls.
- [ ] All ~50 return codes observed at least once, with the four regression codes (34, 47, 48, 49) hit at exact boundary values.
- [ ] The competitive IPO round (P03–P06) run with refunds traced to the correct pool/wallet and a successful `WithdrawUncommitted` after.
- [ ] `ClaimPayoutFor` confirmed to pay the member wallet, not the caller, across ≥3 different holding types.
- [ ] Shared-dividend scenario run across all 10 pools/50 wallets, pro-rata math verified within rounding tolerance for every single wallet.
- [ ] Full BEGIN_EPOCH/END_EPOCH checklist (Section 6) passed on every epoch boundary crossed during the run.
- [ ] Transaction ledger (Section 7) exported with real tx hashes, attached to the report.
