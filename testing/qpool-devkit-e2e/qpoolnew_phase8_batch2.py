#!/usr/bin/env python3
"""Phase 8: JoinPool, SetPermissioned toggle, CancelOffer (standalone),
DepositHoldingAsset, ReleaseManagedShares, RegisterDividendPayer two-step."""
import json, time
from qpoolnew_lib import *

def wait_ticks(n=30, label=""):
    target = cur_tick() + n
    print(f"  waiting {n} ticks (~{n*0.43:.0f}s) {label}...")
    while cur_tick() < target:
        time.sleep(5)

POOL_ID = json.load(open(f"{SC}/qpoolnew_pool_ids.json"))

print("=" * 72)
print("1. JoinPool: SPARE2 joins P01 with zero capital")
print("=" * 72)
p01 = POOL_ID["P01"]
spare2 = W["SPARE2"]
gp_before = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(p01)))
send(spare2["seed"], QPOOL, JOIN_FEE, P_JOIN_POOL, pay_join_pool(p01), "SPARE2 JoinPool(P01) zero-capital join")
wait_ticks()
gp_after = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(p01)))
print(f"P01 contributorCount: {gp_before['contributorCount']} -> {gp_after['contributorCount']}")
check("JoinPool added a contributor with zero capital", gp_after["contributorCount"] == gp_before["contributorCount"] + 1)

# Negative: joining again should fail ALREADY_MEMBER(43)
bal_before = balance(spare2["id"])
send(spare2["seed"], QPOOL, JOIN_FEE, P_JOIN_POOL, pay_join_pool(p01), "SPARE2 JoinPool(P01) again (expect ALREADY_MEMBER)")
wait_ticks()
bal_after = balance(spare2["id"])
check("second JoinPool refused (fee refunded, no double count)", bal_before - bal_after <= 1000, f"delta={bal_after-bal_before}")

print()
print("=" * 72)
print("2. SetPermissioned toggle on P01 (open -> permissioned -> open)")
print("=" * 72)
send(W["P01_W1"]["seed"], QPOOL, ACTION_FEE, P_SET_PERMISSIONED, pay_set_permissioned(p01, 1), "P01 SetPermissioned(1)")
wait_ticks()
g1 = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(p01)))
check("P01 now permissioned", g1["permissioned"] == 1, f"{g1['permissioned']}")
send(W["P01_W1"]["seed"], QPOOL, ACTION_FEE, P_SET_PERMISSIONED, pay_set_permissioned(p01, 0), "P01 SetPermissioned(0) back to open")
wait_ticks()
g2 = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(p01)))
check("P01 back to open", g2["permissioned"] == 0, f"{g2['permissioned']}")

print()
print("=" * 72)
print("3. OfferPosition + CancelOffer (standalone, no buyer)")
print("=" * 72)
HOLDING = 0  # P02's KOIN holding
w5 = W["P02_W5"]
pos_before = parse_get_position_raw(HOLDING, w5["id"])
print("P02_W5 position:", pos_before)
if pos_before["cost"] > 0:
    send(w5["seed"], QPOOL, ACTION_FEE, P_OFFER_POSITION, pay_offer_position(HOLDING, pos_before["cost"], 50_000), "P02_W5 offers whole seat")
    wait_ticks()
    pos_mid = parse_get_position_raw(HOLDING, w5["id"])
    check("offer recorded", pos_mid["offeredCostUnits"] == pos_before["cost"], f"{pos_mid}")
    send(w5["seed"], QPOOL, ACTION_FEE, P_CANCEL_OFFER, pay_cancel_offer(HOLDING), "P02_W5 cancels its own offer")
    wait_ticks()
    pos_after = parse_get_position_raw(HOLDING, w5["id"])
    check("offer cancelled (offeredCostUnits back to 0, cost retained)",
          pos_after["offeredCostUnits"] == 0 and pos_after["cost"] == pos_before["cost"], f"{pos_after}")
else:
    print("  SKIP: P02_W5 has no cost units to offer")

print()
print("=" * 72)
print("4. RegisterDividendPayer two-step handoff for KOIN")
print("=" * 72)
issuer = W["ASSET_ISSUER1"]
payer = W["ASSET_ISSUER2"]  # a different wallet acting as the named payer
send(issuer["seed"], QPOOL, ACTION_FEE, P_REGISTER_DIVIDEND_PAYER,
     pay_register_dividend_payer(issuer["id"], name_u64("KOIN"), payer["id"]), "ASSET_ISSUER1 names ASSET_ISSUER2 as KOIN's dividend payer")
wait_ticks()
# The payer must separately accept: same procedure, called BY the payer, naming itself.
send(payer["seed"], QPOOL, ACTION_FEE, P_REGISTER_DIVIDEND_PAYER,
     pay_register_dividend_payer(issuer["id"], name_u64("KOIN"), payer["id"]), "ASSET_ISSUER2 accepts the KOIN payer role")
wait_ticks()
src = parse_get_source(query(QPOOL, F_GET_SOURCE, pay_get_source(issuer["id"], 0, name_u64("KOIN"))))
print("GetSource(issuer, KOIN) after payer registration:", src)

print()
print("=" * 72)
print("5. ReleaseManagedShares: ASSET_ISSUER2 reclaims its own externally-managed shares")
print("=" * 72)
# ASSET_ISSUER2 doesn't hold any QPOOL-managed shares directly in this run (SPARE1
# holds the bought seat's underlying KOIN shares via QPOOL's pool accounting, not
# a personal external grant) -- this call should cleanly refuse rather than misbehave.
bal_before = balance(payer["id"])
send(payer["seed"], QPOOL, ACTION_FEE, P_RELEASE_MANAGED_SHARES,
     pay_release_managed_shares(issuer["id"], name_u64("KOIN"), 1, QX), "ASSET_ISSUER2 ReleaseManagedShares (expect refused, holds none directly)")
wait_ticks()
bal_after = balance(payer["id"])
check("ReleaseManagedShares with nothing to release is a safe refusal", bal_before - bal_after <= 1000, f"delta={bal_after-bal_before}")
