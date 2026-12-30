#!/usr/bin/env python3
"""Phase 11c: continuation after K6W3's window closed mid-sequence (epoch rolled
234->235 while P06's BUY_IPO(K6W3) proposal (slot 0) sat un-executed and P01's
own Propose had separately failed on an undersized bid -- both are now fixed/
exercised here).

Part A: resolve P06's stale K6W3 proposal for real -- vote/tally it to PASSED,
then Execute it AFTER the window has already closed. This is a second,
different flavor of the "Execute-time refusal must not block the pool's IPO
slot" regression (the first flavor, tested in phase3, was PRICE_TOO_LOW on a
full book; this one is the auction window itself closing -- IPO_REJECTED(16)
expected). Confirms the proposal goes FAILED (not stuck) and P06's IPO slot is
immediately free again.

Part B: fresh competitive bid into K6W4 (index 55, window = current epoch 235):
P06 600@2000, P01 500@2500 (both individually clear the 1,000,000 min-bid
floor). P01's higher price evicts part of P06's fill, freeing money for
RebidIpo to redeploy (the actual point of procedure #13). Then SettleIpo early
(expect WINDOW_OPEN), wait for the epoch to roll again, confirm auto-settle,
then SettleIpo again (expect IPO_NOT_ACTIVE).
"""
import json, time
from qpoolnew_lib import *

def wait_ticks(n=30, label=""):
    target = cur_tick() + n
    print(f"  waiting {n} ticks (~{n*0.43:.0f}s) {label}...")
    while cur_tick() < target:
        time.sleep(5)

K6W3, K6W4 = 54, 55
POOL_ID = json.load(open(f"{SC}/qpoolnew_pool_ids.json"))
p06, p01 = POOL_ID["P06"], POOL_ID["P01"]
w1_p06, w1_p01 = W["P06_W1"], W["P01_W1"]

print("tick before:", tickinfo())

print("=" * 72)
print("Part A: resolve P06's stale K6W3 proposal (slot found dynamically)")
print("=" * 72)
pid_stale = None
for cand in range(0, 20):
    g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(cand)))
    if g["found"] and g["poolId"] == p06 and g["kind"] == KIND_BUY_IPO and g["holdingId"] == K6W3 and g["status"] == PROP_OPEN:
        pid_stale = cand
        break
print("P06's stale K6W3 proposal id:", pid_stale)
check("found P06's stale K6W3 proposal", pid_stale is not None)

if pid_stale is not None:
    txs = [(W[f"P06_W{i}"]["seed"], QPOOL, ACTION_FEE, P_VOTE, pay_vote(pid_stale, True), f"P06_W{i} vote YES (stale K6W3)")
           for i in range(1, 6)]
    batch(txs, "P06 votes YES on stale K6W3 proposal")
    wait_ticks(VOTE_WINDOW + 30, "for vote window")
    send(w1_p06["seed"], QPOOL, ACTION_FEE, P_TALLY, pay_tally(pid_stale), "P06 Tally stale K6W3 proposal")
    wait_ticks()
    g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid_stale)))
    check("stale K6W3 proposal PASSED", g["status"] == PROP_PASSED, f"status={g['status']}")

    gp_before = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(p06)))
    send(w1_p06["seed"], QPOOL, ACTION_FEE, P_EXECUTE, pay_execute(pid_stale),
         "P06 Execute stale K6W3 proposal (window closed -- expect IPO_REJECTED, FAILED not stuck)")
    wait_ticks()
    g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid_stale)))
    gp_after = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(p06)))
    print(f"after Execute: status={g['status']}  P06 ipoHoldings {gp_before['ipoHoldings']} -> {gp_after['ipoHoldings']}")
    check("stale K6W3 proposal ends FAILED, not stuck in PASSED", g["status"] == PROP_FAILED, f"status={g['status']}")
    check("P06's IPO slot freed (ipoHoldings back to 0, not blocked by the failed attempt)",
          gp_after["ipoHoldings"] == 0, f"ipoHoldings={gp_after['ipoHoldings']}")

print()
print("=" * 72)
print(f"Part B: fresh competitive bid into K6W4 (index {K6W4}), epoch {cur_epoch()}")
print("=" * 72)

def propose_ipo(pool_id, w, price, shares, label):
    qu = price * shares
    send(w["seed"], QPOOL, ACTION_FEE, P_PROPOSE,
         pay_propose(pool_id, KIND_BUY_IPO, NULL_ID, 0, qu, shares, price, K6W4),
         f"{label} Propose BUY_IPO target=K6W4({K6W4}) price={price} shares={shares} (qu={qu:,})")

propose_ipo(p06, w1_p06, 2000, 600, "P06")
propose_ipo(p01, w1_p01, 2500, 500, "P01")
wait_ticks()

def find_proposal(pool_id, qu_amount):
    for cand in range(0, 20):
        g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(cand)))
        if g["found"] and g["poolId"] == pool_id and g["kind"] == KIND_BUY_IPO and g["quAmount"] == qu_amount and g["status"] == PROP_OPEN:
            return cand
    return None

pid06 = find_proposal(p06, 2000 * 600)
pid01 = find_proposal(p01, 2500 * 500)
print("P06 BUY_IPO(K6W4) proposal id:", pid06, " P01 BUY_IPO(K6W4) proposal id:", pid01)
check("both BUY_IPO(K6W4) proposals found OPEN", pid06 is not None and pid01 is not None, f"{pid06},{pid01}")
if pid06 is None or pid01 is None:
    raise SystemExit("cannot continue without valid proposal ids")

txs = [(W[f"P06_W{i}"]["seed"], QPOOL, ACTION_FEE, P_VOTE, pay_vote(pid06, True), f"P06_W{i} vote YES") for i in range(1, 6)]
txs += [(W[f"P01_W{i}"]["seed"], QPOOL, ACTION_FEE, P_VOTE, pay_vote(pid01, True), f"P01_W{i} vote YES") for i in range(1, 6)]
batch(txs, "P06+P01 vote YES on BUY_IPO(K6W4)")
wait_ticks(VOTE_WINDOW + 30, "for vote window")

send(w1_p06["seed"], QPOOL, ACTION_FEE, P_TALLY, pay_tally(pid06), "P06 Tally BUY_IPO(K6W4)")
send(w1_p01["seed"], QPOOL, ACTION_FEE, P_TALLY, pay_tally(pid01), "P01 Tally BUY_IPO(K6W4)")
wait_ticks()
g06 = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid06)))
g01 = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid01)))
check("both BUY_IPO(K6W4) PASSED", g06["status"] == PROP_PASSED and g01["status"] == PROP_PASSED,
      f"P06={g06['status']} P01={g01['status']}")

send(w1_p06["seed"], QPOOL, ACTION_FEE, P_EXECUTE, pay_execute(pid06), "P06 Execute BUY_IPO(K6W4)")
wait_ticks()
send(w1_p01["seed"], QPOOL, ACTION_FEE, P_EXECUTE, pay_execute(pid01), "P01 Execute BUY_IPO(K6W4)")
wait_ticks()
g06 = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid06)))
g01 = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid01)))
print("after Execute: P06 status=", g06["status"], " P01 status=", g01["status"])
check("both BUY_IPO(K6W4) EXECUTED", g06["status"] == PROP_EXECUTED and g01["status"] == PROP_EXECUTED,
      f"P06={g06['status']} P01={g01['status']}")

def find_holding(pool_id, target):
    for hid in range(0, 25):
        gh = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(hid)))
        if gh["found"] and gh["poolId"] == pool_id and gh["ipoContractIndex"] == target:
            return hid, gh
    return None, None

h06, gh06 = find_holding(p06, K6W4)
h01, gh01 = find_holding(p01, K6W4)
print(f"P06 K6W4 holding {h06}:", gh06)
print(f"P01 K6W4 holding {h01}:", gh01)
check("both K6W4 IPO holdings created", h06 is not None and h01 is not None)

ib = parse_get_ipo_bids(query(QPOOL, F_GET_IPO_BIDS, pay_get_ipo_bids(K6W4)))
print("GetIpoBids(K6W4) after both executes:", {k: v for k, v in ib.items() if k not in ("prices", "seatsAt")},
      "prices=", ib["prices"][:5], "seatsAt=", ib["seatsAt"][:5])

print()
print("=" * 72)
print("RebidIpo: P06 redeploys money freed by P01's higher bid evicting part of it")
print("=" * 72)
rebid_price = 2100
send(w1_p06["seed"], QPOOL, ACTION_FEE, P_REBID_IPO, pay_rebid_ipo(h06, rebid_price, 0),
     f"P06_W1 RebidIpo holding={h06} price={rebid_price} qty=0 (max affordable from freed funds)")
wait_ticks()
ib2 = parse_get_ipo_bids(query(QPOOL, F_GET_IPO_BIDS, pay_get_ipo_bids(K6W4)))
print("GetIpoBids(K6W4) after P06 rebid:", {k: v for k, v in ib2.items() if k not in ("prices", "seatsAt")},
      "prices=", ib2["prices"][:6], "seatsAt=", ib2["seatsAt"][:6])
check("new rebid price appears in the K6W4 book", rebid_price in ib2["prices"], f"prices={ib2['prices'][:10]}")

bal_before = balance(W["P06_W2"]["id"])
send(W["P06_W2"]["seed"], QPOOL, ACTION_FEE, P_REBID_IPO, pay_rebid_ipo(h06, 2200, 10),
     "P06_W2 RebidIpo (expect NOT_AUTHORIZED, not the operator)")
wait_ticks()
bal_after = balance(W["P06_W2"]["id"])
check("non-operator RebidIpo safely refused (just the action fee)", bal_before - bal_after <= 1000, f"delta={bal_after-bal_before}")

print()
print("=" * 72)
print("SettleIpo called early on both holdings: auction still live -> expect WINDOW_OPEN")
print("=" * 72)
send(w1_p06["seed"], QPOOL, ACTION_FEE, P_SETTLE_IPO, pay_settle_ipo(h06), "P06 SettleIpo (expect WINDOW_OPEN)")
send(w1_p01["seed"], QPOOL, ACTION_FEE, P_SETTLE_IPO, pay_settle_ipo(h01), "P01 SettleIpo (expect WINDOW_OPEN)")
wait_ticks()
gh06_early = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(h06)))
gh01_early = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(h01)))
check("early SettleIpo did not settle either holding",
      gh06_early["ipoSettled"] == 0 and gh01_early["ipoSettled"] == 0,
      f"P06 ipoSettled={gh06_early['ipoSettled']} P01 ipoSettled={gh01_early['ipoSettled']}")

print()
print(f"Waiting for epoch to roll past {cur_epoch()} so K6W4's auction closes and auto-settles")
start_epoch = cur_epoch()
while cur_epoch() <= start_epoch:
    print(f"  epoch {cur_epoch()}, tick {cur_tick()}, waiting...")
    time.sleep(15)
print("epoch now:", cur_epoch())
wait_ticks(60, "for BEGIN_EPOCH auto-settle to run")

gh06_settled = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(h06)))
gh01_settled = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(h01)))
print("P06 holding after epoch roll:", gh06_settled)
print("P01 holding after epoch roll:", gh01_settled)
check("both K6W4 holdings auto-settled by BEGIN_EPOCH",
      gh06_settled["ipoSettled"] == 1 and gh01_settled["ipoSettled"] == 1,
      f"P06 ipoSettled={gh06_settled['ipoSettled']} P01 ipoSettled={gh01_settled['ipoSettled']}")
check("P01's higher bid (2500) won seats", gh01_settled["shares"] > 0, f"P01 shares={gh01_settled['shares']}")
check("P06 won seats (original + rebid combined)", gh06_settled["shares"] > 0, f"P06 shares={gh06_settled['shares']}")

gp06 = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(p06)))
gp01 = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(p01)))
print("P06 pool uncommittedTotal (should include any refund):", gp06["uncommittedTotal"])
print("P01 pool uncommittedTotal (should include any refund):", gp01["uncommittedTotal"])

print()
print("=" * 72)
print("SettleIpo called again post-settlement -> expect IPO_NOT_ACTIVE (already settled)")
print("=" * 72)
bal_before2 = balance(w1_p06["id"])
send(w1_p06["seed"], QPOOL, ACTION_FEE, P_SETTLE_IPO, pay_settle_ipo(h06), "P06 SettleIpo again (expect IPO_NOT_ACTIVE)")
wait_ticks()
bal_after2 = balance(w1_p06["id"])
check("second SettleIpo is a safe no-op (just the action fee)", bal_before2 - bal_after2 <= 1000, f"delta={bal_after2-bal_before2}")

st = parse_get_stats(query(QPOOL, F_GET_STATS, pay_get_stats()))
print("final stats:", st)
