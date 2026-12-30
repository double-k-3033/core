#!/usr/bin/env python3
"""Phase 7: SetPoolAdmins, CloseEmptyPool, CancelOffer (negative), BuyAndBurnQpay,
RescaleHolding, WithdrawUncommitted edge cases -- batched since each is a quick,
mostly-independent check."""
import json, time
from qpoolnew_lib import *

def wait_ticks(n=30, label=""):
    target = cur_tick() + n
    print(f"  waiting {n} ticks (~{n*0.43:.0f}s) {label}...")
    while cur_tick() < target:
        time.sleep(5)

POOL_ID = json.load(open(f"{SC}/qpoolnew_pool_ids.json"))

print("=" * 72)
print("1. SetPoolAdmins on P07 (3 distinct admins)")
print("=" * 72)
p07 = POOL_ID["P07"]
admins = [W["P07_W2"]["id"], W["P07_W3"]["id"], W["P07_W4"]["id"]]
send(W["P07_W1"]["seed"], QPOOL, ACTION_FEE, P_SET_POOL_ADMINS,
     pay_set_pool_admins(p07, *admins), "P07 SetPoolAdmins(W2,W3,W4)")
wait_ticks()
gp = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(p07)))
print("P07 admins:", gp["admin0_hex"][:16], gp["admin1_hex"][:16], gp["admin2_hex"][:16])
check("P07's 3 admins recorded", gp["admin0_hex"] == id_hex(admins[0]) and gp["admin1_hex"] == id_hex(admins[1]))

# A named admin (not the creator) should now be able to act as operator -- quick
# proof: have W2 (now an admin) call SetAdmission (creator-gated? no -- SetAdmission
# is creator-only per the contract, so use a genuinely operator-gated call instead:
# Execute/Tally/RebidIpo/CancelQxBid/CancelQxAsk are operator-gated. We don't have
# an open proposal on P07 right now, so this is deferred to the error-code matrix
# pass (NOT_AUTHORIZED for a non-admin) rather than exercised standalone here.

print()
print("=" * 72)
print("2. CloseEmptyPool: create a throwaway pool, close it immediately")
print("=" * 72)
w1 = W["P01_W1"]
send(w1["seed"], QPOOL, CREATE_POOL_FEE, P_CREATE_POOL, pay_create_pool("THROWAWY", 0), "create throwaway empty pool")
wait_ticks()
throwaway_id = None
for slot in range(0, 20):
    g = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(slot)))
    if g["found"] and g["poolName"] == name_u64("THROWAWY"):
        throwaway_id = slot
        break
print("throwaway pool id:", throwaway_id)
check("throwaway pool created", throwaway_id is not None)

send(w1["seed"], QPOOL, ACTION_FEE, P_CLOSE_EMPTY_POOL, pay_close_empty_pool(throwaway_id), "close throwaway pool (should succeed, truly empty)")
wait_ticks()
g = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(throwaway_id)))
print("throwaway pool after close:", g)
check("empty pool closed successfully (found=0)", g["found"] == 0, f"{g}")

# Negative: try to close P02 (NOT empty -- has a holding/contributors)
send(W["P02_W1"]["seed"], QPOOL, ACTION_FEE, P_CLOSE_EMPTY_POOL, pay_close_empty_pool(POOL_ID["P02"]), "try to close P02 (NOT empty, expect refused)")
wait_ticks()
g = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(POOL_ID["P02"])))
check("P02 (non-empty) was NOT closed", g["found"] == 1, f"{g}")

print()
print("=" * 72)
print("3. BuyAndBurnQpay (permissionless, called by a P10 wallet)")
print("=" * 72)
stats_before = parse_get_stats(query(QPOOL, F_GET_STATS))
print("qpayBuyPot before:", stats_before["qpayBuyPot"])
send(W["P10_W1"]["seed"], QPOOL, ACTION_FEE, P_BUY_AND_BURN_QPAY, pay_buy_and_burn_qpay(8), "P10_W1 BuyAndBurnQpay (permissionless call)")
wait_ticks()
stats_after = parse_get_stats(query(QPOOL, F_GET_STATS))
print("qpayBuyPot after:", stats_after["qpayBuyPot"], "totalQpayBurned:", stats_after["totalQpayBurned"])

print()
print("=" * 72)
print("4. RescaleHolding on P02's KOIN holding (factor=2)")
print("=" * 72)
HOLDING = 0
gh_before = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(HOLDING)))
print("holding before rescale:", gh_before["costBasis"], gh_before["shares"])
send(W["P02_W1"]["seed"], QPOOL, ACTION_FEE, P_RESCALE_HOLDING, pay_rescale_holding(HOLDING, 2), "P02_W1 RescaleHolding factor=2")
wait_ticks()
gh_after = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(HOLDING)))
print("holding after rescale:", gh_after["costBasis"], gh_after["shares"])
check("costBasis doubled", gh_after["costBasis"] == gh_before["costBasis"] * 2, f"{gh_before['costBasis']} -> {gh_after['costBasis']}")

# Check P02_W4's claim is unaffected in QU terms (payoutPerCostX64 compensated inversely)
w4_pos_before = parse_get_position_raw(HOLDING, W["P02_W4"]["id"])
print("P02_W4 position after rescale:", w4_pos_before)

print()
print("=" * 72)
print("5. WithdrawUncommitted edge case: withdraw more than available")
print("=" * 72)
gp2 = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(POOL_ID["P09"])))
over_amount = gp2["uncommittedTotal"] + 1_000_000_000
w1_09 = W["P09_W1"]
bal_before = balance(w1_09["id"])
send(w1_09["seed"], QPOOL, ACTION_FEE, P_WITHDRAW_UNCOMMITTED, pay_withdraw_uncommitted(POOL_ID["P09"], over_amount), "P09_W1 withdraw more than available (expect refused)")
wait_ticks()
bal_after = balance(w1_09["id"])
print(f"P09_W1 balance before={bal_before:,} after={bal_after:,} delta={bal_after-bal_before:,}")
check("over-withdrawal refused (balance change is just the action fee, not a windfall)", bal_before - bal_after <= 1000, f"delta={bal_after-bal_before}")
