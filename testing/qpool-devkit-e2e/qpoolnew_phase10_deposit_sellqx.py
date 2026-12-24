#!/usr/bin/env python3
"""Phase 10: DepositHoldingAsset (P08) and SELL_QX_LIMIT + CancelQxAsk (P02)."""
import json, time
from qpoolnew_lib import *

def wait_ticks(n=30, label=""):
    target = cur_tick() + n
    print(f"  waiting {n} ticks (~{n*0.43:.0f}s) {label}...")
    while cur_tick() < target:
        time.sleep(5)

POOL_ID = json.load(open(f"{SC}/qpoolnew_pool_ids.json"))

print("=" * 72)
print("1. DepositHoldingAsset on P08: issue DEPTOK, give to creator, transfer mgmt to QPOOL, deposit")
print("=" * 72)
p08 = POOL_ID["P08"]
w1 = W["P08_W1"]
issuer2 = W["ASSET_ISSUER2"]
DEPTOK = name_u64("DEPTOK")

send(issuer2["seed"], QX, 1_000_000_000, QX_P_ISSUE_ASSET, pay_qx_issue_asset(DEPTOK, 1_000_000), "issue DEPTOK")
wait_ticks()
send(issuer2["seed"], QX, QX_TRANSFER_FEE, QX_P_TRANSFER_OWNERSHIP,
     pay_qx_transfer_ownership(issuer2["id"], w1["id"], DEPTOK, 10_000), "transfer 10,000 DEPTOK to P08_W1")
wait_ticks()
send(w1["seed"], QX, 0, QX_P_TRANSFER_SHARE_MGMT_RIGHTS,
     pay_qx_transfer_mgmt_rights(issuer2["id"], DEPTOK, 10_000, QPOOL), "P08_W1 transfers DEPTOK mgmt rights to QPOOL")
wait_ticks()

send(w1["seed"], QPOOL, ACTION_FEE, P_DEPOSIT_HOLDING_ASSET,
     pay_deposit_holding_asset(p08, issuer2["id"], DEPTOK, 10_000, 10_000, 0), "P08_W1 DepositHoldingAsset(DEPTOK, 10000)")
wait_ticks()

gp = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(p08)))
print("P08 pool:", gp)
deptok_holding = None
for hid in range(0, 15):
    gh = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(hid)))
    if gh["found"] and gh["poolId"] == p08 and gh["assetName"] == DEPTOK:
        deptok_holding = hid
        print(f"P08's DEPTOK holding {hid}:", gh)
        break
check("DepositHoldingAsset created a holding with the deposited shares, no QU committed",
      deptok_holding is not None and parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(deptok_holding)))["deposited"] == 1)

print()
print("=" * 72)
print("2. SELL_QX_LIMIT on P02's KOIN holding + CancelQxAsk")
print("=" * 72)
p02 = POOL_ID["P02"]
HOLDING = 0
gh = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(HOLDING)))
issuer = W["ASSET_ISSUER1"]
sell_shares = min(1000, gh["shares"])
sell_price = 200  # ask price per share, well above typical fill
# SELL_QX_LIMIT requires quAmount == 0 exactly (price is the limit, shares is the size,
# there is no separate minimum-proceeds field for this kind -- unlike SELL_QX/SELL_QSWAP).
send(W["P02_W1"]["seed"], QPOOL, ACTION_FEE, P_PROPOSE,
     pay_propose(p02, KIND_SELL_QX_LIMIT, issuer["id"], name_u64("KOIN"), 0, sell_shares, sell_price, HOLDING),
     f"P02 Propose SELL_QX_LIMIT {sell_shares} KOIN @ {sell_price}")
wait_ticks()

pid = None
for cand in range(0, 10):
    g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(cand)))
    if g["found"] and g["poolId"] == p02 and g["kind"] == KIND_SELL_QX_LIMIT:
        pid = cand
        break
print("SELL_QX_LIMIT proposal id:", pid)
check("SELL_QX_LIMIT proposal found", pid is not None)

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
