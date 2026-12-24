#!/usr/bin/env python3
"""Phase 10b: SELL_QX_LIMIT + CancelQxAsk retry (fixed: quAmount must be 0 for
this kind, not price*shares -- that was the bug in the first attempt)."""
import json, time
from qpoolnew_lib import *

def wait_ticks(n=30, label=""):
    target = cur_tick() + n
    print(f"  waiting {n} ticks (~{n*0.43:.0f}s) {label}...")
    while cur_tick() < target:
        time.sleep(5)

POOL_ID = json.load(open(f"{SC}/qpoolnew_pool_ids.json"))
p02 = POOL_ID["P02"]
HOLDING = 0
gh = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(HOLDING)))
issuer = W["ASSET_ISSUER1"]
sell_shares = min(1000, gh["shares"])
sell_price = 200

send(W["P02_W1"]["seed"], QPOOL, ACTION_FEE, P_PROPOSE,
     pay_propose(p02, KIND_SELL_QX_LIMIT, issuer["id"], name_u64("KOIN"), 0, sell_shares, sell_price, HOLDING),
     f"P02 Propose SELL_QX_LIMIT {sell_shares} KOIN @ {sell_price} (quAmount=0, fixed)")
wait_ticks()

pid = None
for cand in range(0, 10):
    g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(cand)))
    if g["found"] and g["poolId"] == p02 and g["kind"] == KIND_SELL_QX_LIMIT and g["status"] == PROP_OPEN:
        pid = cand
        break
print("SELL_QX_LIMIT proposal id:", pid)
check("SELL_QX_LIMIT proposal found OPEN", pid is not None)
if pid is None:
    raise SystemExit("cannot continue without a valid proposal id")

txs = [(W[f"P02_W{i}"]["seed"], QPOOL, ACTION_FEE, P_VOTE, pay_vote(pid, True), f"P02_W{i} vote YES on SELL")
       for i in range(1, 6)]
batch(txs, "P02 votes YES on SELL_QX_LIMIT")
wait_ticks(VOTE_WINDOW + 30, "for vote window")

send(W["P02_W1"]["seed"], QPOOL, ACTION_FEE, P_TALLY, pay_tally(pid), "P02 Tally SELL_QX_LIMIT")
wait_ticks()
g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid)))
check("SELL_QX_LIMIT PASSED", g["status"] == PROP_PASSED, f"status={g['status']}")

send(W["P02_W1"]["seed"], QPOOL, ACTION_FEE, P_EXECUTE, pay_execute(pid), "P02 Execute SELL_QX_LIMIT")
wait_ticks()
g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid)))
print("after Execute:", g["status"])
check("SELL_QX_LIMIT EXECUTED", g["status"] == PROP_EXECUTED, f"status={g['status']}")

gh2 = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(HOLDING)))
print("holding after SELL_QX_LIMIT:", gh2)
check("resting ask recorded", gh2["askPrice"] == sell_price, f"askPrice={gh2['askPrice']}")

send(W["P02_W1"]["seed"], QPOOL, ACTION_FEE, P_CANCEL_QX_ASK, pay_cancel_qx_ask(p02, HOLDING), "P02 CancelQxAsk")
wait_ticks()
gh3 = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(HOLDING)))
print("holding after cancel:", gh3)
check("resting ask cleared after CancelQxAsk", gh3["askPrice"] == 0, f"askPrice={gh3['askPrice']}")
