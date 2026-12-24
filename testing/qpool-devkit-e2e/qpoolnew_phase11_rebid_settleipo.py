#!/usr/bin/env python3
"""Phase 11: RebidIpo + manual SettleIpo on K6W3 (index 54, bid window = epoch 234,
current epoch per contract_def.h constructionEpoch=235). Two bidders so RebidIpo has
something real to do: RebidIpo only lets you redeploy a bid's "freed" money (ipoAvailable,
money evicted out of a filled price slot) -- a holding with its ENTIRE budget still
committed at one live price has nothing available to rebid with (INSUFFICIENT_BALANCE).
So: P06 bids 600 @ 2000 (1,200,000, clears the 1,000,000 min-bid floor) first, filling
600 of the 676-seat book; P01 then bids 200 @ 2500 (500,000, ALSO clears the floor) on
top, which evicts 200 of P06's seats at the lower price, freeing 200*2000=400,000 of
P06's committed QU back into ipoAvailable. P06 then RebidIpo's at a new price using
that freed money -- below the 1,000,000 floor in absolute terms, but it's testing the
specific carve-out: a rebid that spends its *entire* recoverable budget is allowed under
the floor (the contract comment: "a partly outbid small pool can always bid its money
again"). Then SettleIpo: called early on both holdings (expect WINDOW_OPEN, auction
still live), then again after the epoch rolls over and BEGIN_EPOCH auto-settles (expect
IPO_NOT_ACTIVE on the already-settled holding)."""
import json, time
from qpoolnew_lib import *

def wait_ticks(n=30, label=""):
    target = cur_tick() + n
    print(f"  waiting {n} ticks (~{n*0.43:.0f}s) {label}...")
    while cur_tick() < target:
        time.sleep(5)

K6W3 = 54
POOL_ID = json.load(open(f"{SC}/qpoolnew_pool_ids.json"))
p06, p01 = POOL_ID["P06"], POOL_ID["P01"]
w1_p06, w1_p01 = W["P06_W1"], W["P01_W1"]

print("tick before:", tickinfo())

def propose_ipo(pool_id, w, price, shares, label):
    qu = price * shares
    send(w["seed"], QPOOL, ACTION_FEE, P_PROPOSE,
         pay_propose(pool_id, KIND_BUY_IPO, NULL_ID, 0, qu, shares, price, K6W3),
         f"{label} Propose BUY_IPO target=K6W3({K6W3}) price={price} shares={shares} (qu={qu:,})")

propose_ipo(p06, w1_p06, 2000, 600, "P06")
propose_ipo(p01, w1_p01, 2500, 200, "P01")
wait_ticks()

def find_proposal(pool_id, qu_amount):
    for cand in range(0, 20):
        g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(cand)))
        if g["found"] and g["poolId"] == pool_id and g["kind"] == KIND_BUY_IPO and g["quAmount"] == qu_amount and g["status"] == PROP_OPEN:
            return cand
    return None

pid06 = find_proposal(p06, 2000 * 600)
pid01 = find_proposal(p01, 2500 * 200)
print("P06 BUY_IPO(K6W3) proposal id:", pid06, " P01 BUY_IPO(K6W3) proposal id:", pid01)
check("both BUY_IPO proposals found OPEN", pid06 is not None and pid01 is not None, f"{pid06},{pid01}")
if pid06 is None or pid01 is None:
    raise SystemExit("cannot continue without valid proposal ids")

txs = [(W[f"P06_W{i}"]["seed"], QPOOL, ACTION_FEE, P_VOTE, pay_vote(pid06, True), f"P06_W{i} vote YES") for i in range(1, 6)]
txs += [(W[f"P01_W{i}"]["seed"], QPOOL, ACTION_FEE, P_VOTE, pay_vote(pid01, True), f"P01_W{i} vote YES") for i in range(1, 6)]
batch(txs, "P06+P01 vote YES on BUY_IPO(K6W3)")
wait_ticks(VOTE_WINDOW + 30, "for vote window")

send(w1_p06["seed"], QPOOL, ACTION_FEE, P_TALLY, pay_tally(pid06), "P06 Tally BUY_IPO")
send(w1_p01["seed"], QPOOL, ACTION_FEE, P_TALLY, pay_tally(pid01), "P01 Tally BUY_IPO")
wait_ticks()
g06 = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid06)))
g01 = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid01)))
check("both BUY_IPO(K6W3) PASSED", g06["status"] == PROP_PASSED and g01["status"] == PROP_PASSED,
      f"P06={g06['status']} P01={g01['status']}")

# Execute P06 first (fills 600 of 676 seats @ 2000), then P01 (200 @ 2500, evicts 124 of P06's)
send(w1_p06["seed"], QPOOL, ACTION_FEE, P_EXECUTE, pay_execute(pid06), "P06 Execute BUY_IPO")
wait_ticks()
send(w1_p01["seed"], QPOOL, ACTION_FEE, P_EXECUTE, pay_execute(pid01), "P01 Execute BUY_IPO")
wait_ticks()
g06 = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid06)))
g01 = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid01)))
print("after Execute: P06 status=", g06["status"], " P01 status=", g01["status"])
check("both BUY_IPO(K6W3) EXECUTED", g06["status"] == PROP_EXECUTED and g01["status"] == PROP_EXECUTED,
      f"P06={g06['status']} P01={g01['status']}")

def find_holding(pool_id):
    for hid in range(0, 25):
        gh = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(hid)))
        if gh["found"] and gh["poolId"] == pool_id and gh["ipoContractIndex"] == K6W3:
            return hid, gh
    return None, None

h06, gh06 = find_holding(p06)
h01, gh01 = find_holding(p01)
print(f"P06 K6W3 holding {h06}:", gh06)
print(f"P01 K6W3 holding {h01}:", gh01)
check("both K6W3 IPO holdings created", h06 is not None and h01 is not None)

ib = parse_get_ipo_bids(query(QPOOL, F_GET_IPO_BIDS, pay_get_ipo_bids(K6W3)))
print("GetIpoBids(K6W3) after both executes:", {k: v for k, v in ib.items() if k not in ("prices", "seatsAt")},
      "prices=", ib["prices"][:5], "seatsAt=", ib["seatsAt"][:5])
ils = parse_get_ipo_live_standing(query(QPOOL, F_GET_IPO_LIVE_STANDING, pay_get_ipo_live_standing(K6W3)))
print("GetIpoLiveStanding(K6W3):", ils)

print()
print("=" * 72)
print("RebidIpo: P06 redeploys money freed by being partly evicted by P01's higher bid")
print("=" * 72)
rebid_price = 2100
send(w1_p06["seed"], QPOOL, ACTION_FEE, P_REBID_IPO, pay_rebid_ipo(h06, rebid_price, 0),
     f"P06_W1 RebidIpo holding={h06} price={rebid_price} qty=0 (max affordable from freed funds)")
wait_ticks()
ib2 = parse_get_ipo_bids(query(QPOOL, F_GET_IPO_BIDS, pay_get_ipo_bids(K6W3)))
print("GetIpoBids(K6W3) after P06 rebid:", {k: v for k, v in ib2.items() if k not in ("prices", "seatsAt")},
      "prices=", ib2["prices"][:6], "seatsAt=", ib2["seatsAt"][:6])
check("new rebid price appears in the K6W3 book", rebid_price in ib2["prices"], f"prices={ib2['prices'][:10]}")

# Negative: RebidIpo from a non-operator should be refused NOT_AUTHORIZED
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
print("=" * 72)
print("Waiting for epoch to roll past 234 so K6W3's auction closes and auto-settles")
print("=" * 72)
while cur_epoch() <= 234:
    print(f"  epoch {cur_epoch()}, tick {cur_tick()}, waiting...")
    time.sleep(15)
print("epoch now:", cur_epoch())
wait_ticks(60, "for BEGIN_EPOCH auto-settle to run")

gh06_settled = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(h06)))
gh01_settled = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(h01)))
print("P06 holding after epoch roll:", gh06_settled)
print("P01 holding after epoch roll:", gh01_settled)
check("both K6W3 holdings auto-settled by BEGIN_EPOCH",
      gh06_settled["ipoSettled"] == 1 and gh01_settled["ipoSettled"] == 1,
      f"P06 ipoSettled={gh06_settled['ipoSettled']} P01 ipoSettled={gh01_settled['ipoSettled']}")
check("P01's higher bid (2500) won seats", gh01_settled["shares"] > 0, f"P01 shares={gh01_settled['shares']}")
check("P06 won seats at its original + rebid prices combined", gh06_settled["shares"] > 0, f"P06 shares={gh06_settled['shares']}")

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
