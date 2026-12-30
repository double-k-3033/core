#!/usr/bin/env python3
"""Phase 10e: SELL_QSWAP on P02's KOIN holding. Two purposes:
1. Exercises SELL_QSWAP (kind=4), untested so far.
2. A resting SELL_QX_LIMIT needs to move shares under QX management, which
   costs QPOOL_QX_TRANSFER_FEE and is paid from pendingRevenue (there's no
   proceeds yet to draw from on a resting order) -- and pendingRevenue was
   found to be 0 (drained by earlier phases), causing SELL_QX_LIMIT's Execute
   to refuse with INSUFFICIENT_FEE despite everything else validating fine.
   A real SELL_QSWAP fill credits 1% of its proceeds to pendingRevenue via
   CreditProceeds, which seeds enough for the SELL_QX_LIMIT retry after this.
"""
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
issuer = W["ASSET_ISSUER1"]

gh = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(HOLDING)))
print("holding before SELL_QSWAP:", gh)
st = parse_get_stats(query(QPOOL, F_GET_STATS, pay_get_stats()))
print("pendingRevenue before:", st["pendingRevenue"])

sell_shares = min(2500, gh["shares"])
min_proceeds = 150_000  # > QSWAP_SELL_FEE(100,000) + QX_TRANSFER_FEE(100)

send(W["P02_W1"]["seed"], QPOOL, ACTION_FEE, P_PROPOSE,
     pay_propose(p02, KIND_SELL_QSWAP, issuer["id"], name_u64("KOIN"), min_proceeds, sell_shares, 0, HOLDING),
     f"P02 Propose SELL_QSWAP {sell_shares} KOIN, min proceeds {min_proceeds:,}")
wait_ticks()

pid = None
for cand in range(0, 15):
    g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(cand)))
    if g["found"] and g["poolId"] == p02 and g["kind"] == KIND_SELL_QSWAP and g["status"] == PROP_OPEN:
        pid = cand
        break
print("SELL_QSWAP proposal id:", pid)
check("SELL_QSWAP proposal found OPEN", pid is not None)
if pid is None:
    raise SystemExit("cannot continue without a valid proposal id")

txs = [(W[f"P02_W{i}"]["seed"], QPOOL, ACTION_FEE, P_VOTE, pay_vote(pid, True), f"P02_W{i} vote YES on SELL_QSWAP")
       for i in range(1, 6)]
batch(txs, "P02 votes YES on SELL_QSWAP")
wait_ticks(VOTE_WINDOW + 30, "for vote window")

send(W["P02_W1"]["seed"], QPOOL, ACTION_FEE, P_TALLY, pay_tally(pid), "P02 Tally SELL_QSWAP")
wait_ticks()
g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid)))
check("SELL_QSWAP PASSED", g["status"] == PROP_PASSED, f"status={g['status']}")

send(W["P02_W1"]["seed"], QPOOL, ACTION_FEE, P_EXECUTE, pay_execute(pid), "P02 Execute SELL_QSWAP")
wait_ticks()
g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid)))
print("after Execute:", g["status"])
check("SELL_QSWAP EXECUTED", g["status"] == PROP_EXECUTED, f"status={g['status']}")

gh2 = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(HOLDING)))
print("holding after SELL_QSWAP:", gh2)
check("shares reduced by the sold amount", gh2["shares"] == gh["shares"] - sell_shares, f"shares={gh2['shares']}")

st2 = parse_get_stats(query(QPOOL, F_GET_STATS, pay_get_stats()))
print("pendingRevenue after:", st2["pendingRevenue"])
check("pendingRevenue seeded above the QX transfer fee (100)", st2["pendingRevenue"] > 100, f"pendingRevenue={st2['pendingRevenue']}")
