#!/usr/bin/env python3
"""Phase 4b: redo the QSwap BUY flow cleanly on P02, this time waiting properly
(send()/batch() target tick+25 by default -- ~11s -- the original phase4 attempt
only slept 5s after Execute before checking, so it was reading stale state, not
a real contract bug). Uses a fresh proposal since slot 0 got reused by the P06
IPO-busy test in the meantime."""
import json, time
from qpoolnew_lib import *

def wait_ticks(n, label=""):
    target = cur_tick() + n
    print(f"  waiting {n} ticks (~{n*0.43:.0f}s) {label}...")
    while cur_tick() < target:
        time.sleep(5)

POOL_ID = json.load(open(f"{SC}/qpoolnew_pool_ids.json"))
p02 = POOL_ID["P02"]
issuer = W["ASSET_ISSUER1"]
w1 = W["P02_W1"]

print("tick info:", tickinfo())
send(w1["seed"], QPOOL, ACTION_FEE, P_PROPOSE,
     pay_propose(p02, KIND_BUY_QSWAP, issuer["id"], name_u64("KOIN"), 1_000_000, 1, 0, 0),
     "P02 Propose BUY_QSWAP 1,000,000 (fresh)")
wait_ticks(30, "for propose to land")

pid, g = None, None
for cand in range(0, 10):
    gg = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(cand)))
    if gg["found"] and gg["poolId"] == p02 and gg["kind"] == KIND_BUY_QSWAP and gg["status"] == PROP_OPEN:
        pid, g = cand, gg
        break
print("resolved proposal:", pid, g)
check("fresh BUY_QSWAP proposal found and OPEN", pid is not None)

txs = [(W[f"P02_W{i}"]["seed"], QPOOL, ACTION_FEE, P_VOTE, pay_vote(pid, True), f"P02_W{i} vote YES")
       for i in range(1, 6)]
batch(txs, "P02 votes YES")
wait_ticks(VOTE_WINDOW + 30, "for vote window")

send(w1["seed"], QPOOL, ACTION_FEE, P_TALLY, pay_tally(pid), "P02 Tally")
wait_ticks(30, "for tally to land")
g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid)))
print("after Tally:", g)
check("proposal PASSED", g["status"] == PROP_PASSED, f"status={g['status']}")

send(w1["seed"], QPOOL, ACTION_FEE, P_EXECUTE, pay_execute(pid), "P02 Execute")
wait_ticks(30, "for execute to land")
g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid)))
print("after Execute:", g)
check("proposal EXECUTED", g["status"] == PROP_EXECUTED, f"status={g['status']}")

gp = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(p02)))
print("P02 pool:", gp)
for hid in range(0, 5):
    gh = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(hid)))
    if gh["found"] and gh["poolId"] == p02:
        print(f"  holding {hid}: {gh}")
        check("P02's KOIN holding has nonzero shares", gh["shares"] > 0, f"shares={gh['shares']}")
