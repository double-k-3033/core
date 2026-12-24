#!/usr/bin/env python3
"""Phase 3 round 1: competitive IPO into K6TGT (index 50, bid window = epoch 225,
see contract_def.h). NOTE: IPOTGT1-8 (indices 40-47) and QREWARD (48) are all
BELOW QPOOL's own index (49) and are therefore rejected at Propose with
INVALID_INPUT -- Propose validates `holdingId > SELF_INDEX` (a target contract
must come after QPOOL in construction order). Only K6TGT(50)/K6TGT2(51)/K6W1-60
(52+) qualify. Sequence designed so each pool's fate is distinct:
  P04 (IPOLOSE) bids first, fills the whole 676-seat book at price 1800 -- wins
    everything initially.
  P03 (IPOWIN) bids second at price 2500, outbidding P04 entirely -- the book
    is now full of P03's seats at 2500, P04 fully evicted (truly "outbid", not
    just never-filled).
  P05 (IPOFLOOR) bids third at price 1800 (below the new floor of 2500) -- must
    be refused at Execute with PRICE_TOO_LOW (34), proposal FAILED not stuck.
All three Propose+Vote happen back-to-back so they share ~one vote window,
then Tally all three, then Execute strictly in the P04 -> P03 -> P05 order.
"""
import json, time
from qpoolnew_lib import *

POOL_ID = json.load(open(f"{SC}/qpoolnew_pool_ids.json"))
TARGET = K6TGT   # index 50, bid window = epoch 225

def propose_ipo(pool_label, price, shares):
    pool_id = POOL_ID[pool_label]
    w1 = W[f"{pool_label}_W1"]
    qu_amount = price * shares
    send(w1["seed"], QPOOL, ACTION_FEE, P_PROPOSE,
         pay_propose(pool_id, KIND_BUY_IPO, NULL_ID, 0, qu_amount, shares, price, TARGET),
         f"{pool_label} Propose BUY_IPO target={TARGET} price={price} shares={shares} (qu={qu_amount:,})")

print("=" * 72)
print(f"Phase 3 round 1: competitive IPO into K6TGT (index {TARGET})")
print("=" * 72)
print("tick info before:", tickinfo())

propose_ipo("P04", 1800, 676)
propose_ipo("P03", 2500, 676)
propose_ipo("P05", 1800, 560)
time.sleep(4)

# Resolve each pool's just-opened proposal id (scan backwards from current tick's
# recent slots -- proposals are stored by an internal id; easiest robust way is to
# scan a reasonable range and match poolId+kind+status=OPEN+quAmount).
def find_proposal(pool_label, qu_amount):
    pool_id = POOL_ID[pool_label]
    for pid in range(0, 40):
        g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid)))
        if g["found"] and g["poolId"] == pool_id and g["kind"] == KIND_BUY_IPO and g["quAmount"] == qu_amount:
            return pid, g
    return None, None

targets = [("P04", 1800 * 676), ("P03", 2500 * 676), ("P05", 1800 * 560)]
PROP_ID = {}
for lbl, qu in targets:
    pid, g = find_proposal(lbl, qu)
    print(f"  {lbl}: proposalId={pid} status={g['status'] if g else None}")
    PROP_ID[lbl] = pid
check("all 3 IPO proposals found (OPEN)", all(v is not None for v in PROP_ID.values()), f"{PROP_ID}")

# -- Vote YES from all 5 members of each pool --
txs = []
for lbl in ("P04", "P03", "P05"):
    pid = PROP_ID[lbl]
    for i in range(1, 6):
        w = W[f"{lbl}_W{i}"]
        txs.append((w["seed"], QPOOL, ACTION_FEE, P_VOTE, pay_vote(pid, True), f"{lbl}_W{i} vote YES on {pid}"))
batch(txs, "vote YES on all 3 IPO proposals (15 txs)")

print("\ntick info after voting:", tickinfo())
print(f"Waiting {VOTE_WINDOW + 20} ticks (~{(VOTE_WINDOW+20)*0.43/60:.1f} min) for the vote window to elapse...")

target_tick = cur_tick() + VOTE_WINDOW + 20
while cur_tick() < target_tick:
    time.sleep(10)
    print(f"  tick {cur_tick()} / {target_tick}", flush=True)

print("\ntick info before Tally:", tickinfo())
for lbl in ("P04", "P03", "P05"):
    send(W[f"{lbl}_W1"]["seed"], QPOOL, ACTION_FEE, P_TALLY, pay_tally(PROP_ID[lbl]), f"{lbl} Tally {PROP_ID[lbl]}")
time.sleep(4)

for lbl in ("P04", "P03", "P05"):
    g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(PROP_ID[lbl])))
    print(f"  {lbl} proposal {PROP_ID[lbl]}: status={g['status']} yesWeight={g['yesWeight']:,} noWeight={g['noWeight']:,} eligibleWeight={g['eligibleWeight']:,}")
check("all 3 proposals PASSED after Tally", all(
    parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(PROP_ID[l])))["status"] == PROP_PASSED
    for l in ("P04", "P03", "P05")))

# -- Execute strictly in order: P04 fills book, P03 outbids, P05 fails on the floor --
print("\nExecuting in order P04 -> P03 -> P05:")
for lbl in ("P04", "P03", "P05"):
    send(W[f"{lbl}_W1"]["seed"], QPOOL, ACTION_FEE, P_EXECUTE, pay_execute(PROP_ID[lbl]), f"{lbl} Execute {PROP_ID[lbl]}")
    time.sleep(4)
    g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(PROP_ID[lbl])))
    print(f"  {lbl} proposal {PROP_ID[lbl]} after Execute: status={g['status']}")

json.dump(PROP_ID, open(f"{SC}/qpoolnew_ipo_round1_proposals.json", "w"))
print("\nSaved proposal ids to qpoolnew_ipo_round1_proposals.json:", PROP_ID)
print("Final tick info:", tickinfo())
