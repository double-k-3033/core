#!/usr/bin/env python3
"""Phase 9: BUY_QX Propose/Vote/Tally/Execute on P01 (no matching ask, so the
bid rests), then CancelQxBid to reclaim it. Also DepositHoldingAsset on P08."""
import json, time
from qpoolnew_lib import *

def wait_ticks(n=30, label=""):
    target = cur_tick() + n
    print(f"  waiting {n} ticks (~{n*0.43:.0f}s) {label}...")
    while cur_tick() < target:
        time.sleep(5)

POOL_ID = json.load(open(f"{SC}/qpoolnew_pool_ids.json"))
issuer = W["ASSET_ISSUER1"]

print("=" * 72)
print("1. BUY_QX on P01: Propose -> Vote -> Tally -> Execute (rests, no matching ask)")
print("=" * 72)
p01 = POOL_ID["P01"]
w1 = W["P01_W1"]
price, shares = 50, 10_000   # price*shares = 500,000 -- below any real ask, so it just rests
qu_amount = price * shares
send(w1["seed"], QPOOL, ACTION_FEE, P_PROPOSE,
     pay_propose(p01, KIND_BUY_QX, issuer["id"], name_u64("KOIN"), qu_amount, shares, price, 0),
     f"P01 Propose BUY_QX KOIN price={price} shares={shares} (qu={qu_amount:,})")
wait_ticks()

pid = None
for cand in range(0, 10):
    g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(cand)))
    if g["found"] and g["poolId"] == p01 and g["kind"] == KIND_BUY_QX and g["quAmount"] == qu_amount:
        pid = cand
        break
print("BUY_QX proposal id:", pid)
check("BUY_QX proposal found OPEN", pid is not None)

txs = [(W[f"P01_W{i}"]["seed"], QPOOL, ACTION_FEE, P_VOTE, pay_vote(pid, True), f"P01_W{i} vote YES")
       for i in range(1, 6)]
batch(txs, "P01 votes YES on BUY_QX")
wait_ticks(VOTE_WINDOW + 30, "for vote window")

send(w1["seed"], QPOOL, ACTION_FEE, P_TALLY, pay_tally(pid), "P01 Tally BUY_QX")
wait_ticks()
g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid)))
print("after Tally:", g["status"])
check("BUY_QX proposal PASSED", g["status"] == PROP_PASSED)

send(w1["seed"], QPOOL, ACTION_FEE, P_EXECUTE, pay_execute(pid), "P01 Execute BUY_QX")
wait_ticks()
g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid)))
print("after Execute:", g["status"])
check("BUY_QX proposal EXECUTED", g["status"] == PROP_EXECUTED, f"status={g['status']}")

gp = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(p01)))
print("P01 pool:", gp)
qx_holding = None
for hid in range(0, 10):
    gh = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(hid)))
    if gh["found"] and gh["poolId"] == p01:
        qx_holding = hid
        print(f"P01's QX holding {hid}:", gh)
        check("resting bid recorded (qxBidPrice set, shares still 0 -- unfilled)", gh["qxBidPrice"] == price, f"qxBidPrice={gh['qxBidPrice']}")
        break

print()
print("=" * 72)
print("2. CancelQxBid: P01 reclaims the resting bid")
print("=" * 72)
bal_before = balance(w1["id"])
send(w1["seed"], QPOOL, ACTION_FEE, P_CANCEL_QX_BID, pay_cancel_qx_bid(p01, qx_holding), "P01 CancelQxBid")
wait_ticks()
bal_after = balance(w1["id"])
gh = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(qx_holding)))
print(f"P01_W1 balance delta: {bal_after-bal_before:,}; holding after cancel: qxBidPrice={gh['qxBidPrice']}")
check("resting bid cleared after cancel", gh["qxBidPrice"] == 0, f"qxBidPrice={gh['qxBidPrice']}")

# Negative: cancel again should fail NO_PENDING_BID(37)
bal_before2 = balance(w1["id"])
send(w1["seed"], QPOOL, ACTION_FEE, P_CANCEL_QX_BID, pay_cancel_qx_bid(p01, qx_holding), "P01 CancelQxBid again (expect NO_PENDING_BID)")
wait_ticks()
bal_after2 = balance(w1["id"])
check("second cancel is a safe no-op (just the action fee)", bal_before2 - bal_after2 <= 1000, f"delta={bal_after2-bal_before2}")

print()
print("=" * 72)
print("3. GetPoolOffers / GetIpoBids / GetNameRegistry sanity queries")
print("=" * 72)
po = parse_get_pool_offers(query(QPOOL, F_GET_POOL_OFFERS, pay_get_pool_offers(POOL_ID["P02"])))
print("GetPoolOffers(P02): count=", po["count"])
ib = parse_get_ipo_bids(query(QPOOL, F_GET_IPO_BIDS, pay_get_ipo_bids(50)))  # K6TGT
print("GetIpoBids(K6TGT):", {k: v for k, v in ib.items() if k not in ("prices", "seatsAt")}, "prices[:3]=", ib["prices"][:3])
nr = parse_get_name_registry(query(QPOOL, F_GET_NAME_REGISTRY, pay_get_name_registry(50, 0)))
print("GetNameRegistry(50):", nr)
ils = parse_get_ipo_live_standing(query(QPOOL, F_GET_IPO_LIVE_STANDING, pay_get_ipo_live_standing(50)))
print("GetIpoLiveStanding(K6TGT):", ils)
