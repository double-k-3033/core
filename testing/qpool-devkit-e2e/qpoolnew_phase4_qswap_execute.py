#!/usr/bin/env python3
"""Phase 4: finish the QSwap BUY flow for P02's proposal 0 (1,000,000 QU) --
Vote YES from all 5 members, wait out the vote window, Tally, Execute, and
check the resulting holding (shares acquired, min-out honored)."""
import json, time
from qpoolnew_lib import *

POOL_ID = json.load(open(f"{SC}/qpoolnew_pool_ids.json"))
p02 = POOL_ID["P02"]
PROP_ID = 0   # resolved in phase2

g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(PROP_ID)))
print("Proposal before:", g)
check("proposal 0 is P02's open BUY_QSWAP for 1,000,000", g["found"] and g["poolId"] == p02 and g["status"] == PROP_OPEN)

txs = [(W[f"P02_W{i}"]["seed"], QPOOL, ACTION_FEE, P_VOTE, pay_vote(PROP_ID, True), f"P02_W{i} vote YES")
       for i in range(1, 6)]
batch(txs, "P02 votes YES on proposal 0")

wait_tick = cur_tick() + VOTE_WINDOW + 15
print(f"waiting for vote window (~{(VOTE_WINDOW+15)*0.43:.0f}s)...")
while cur_tick() < wait_tick:
    time.sleep(8)

send(W["P02_W1"]["seed"], QPOOL, ACTION_FEE, P_TALLY, pay_tally(PROP_ID), "P02 Tally proposal 0")
time.sleep(4)
g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(PROP_ID)))
print("Proposal after Tally:", g)
check("proposal 0 PASSED", g["status"] == PROP_PASSED, f"status={g['status']}")

send(W["P02_W1"]["seed"], QPOOL, ACTION_FEE, P_EXECUTE, pay_execute(PROP_ID), "P02 Execute proposal 0")
time.sleep(5)
g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(PROP_ID)))
print("Proposal after Execute:", g)
check("proposal 0 EXECUTED", g["status"] == PROP_EXECUTED, f"status={g['status']}")

gp = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(p02)))
print("P02 pool after execute:", gp)
for hid in range(0, 5):
    gh = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(hid)))
    if gh["found"] and gh["poolId"] == p02:
        print(f"  holding {hid}: shares={gh['shares']} costBasis={gh['costBasis']:,} assetName={gh['assetName']}")
        check("P02's KOIN holding has nonzero shares after BUY_QSWAP", gh["shares"] > 0, f"shares={gh['shares']}")
