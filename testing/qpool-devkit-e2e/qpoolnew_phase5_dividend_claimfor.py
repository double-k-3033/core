#!/usr/bin/env python3
"""Phase 5: PayDividend on P02's real KOIN holding, then ClaimPayout (self) and
ClaimPayoutFor (the new procedure 28 - OUTSIDER triggers it on behalf of a P02
member, QU must land in the member's wallet, never the caller's)."""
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

# Find P02's KOIN holding id.
holding_id = None
for hid in range(0, 10):
    gh = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(hid)))
    if gh["found"] and gh["poolId"] == p02 and gh["assetName"] == name_u64("KOIN"):
        holding_id = hid
        print(f"P02's KOIN holding: id={hid} {gh}")
        break
check("found P02's KOIN holding", holding_id is not None)

DIVIDEND_AMOUNT = 5_000_000
print(f"\nissuer balance before dividend: {balance(issuer['id']):,}")
send(issuer["seed"], QPOOL, DIVIDEND_AMOUNT, P_PAY_DIVIDEND,
     pay_pay_dividend(issuer["id"], name_u64("KOIN")), f"ASSET_ISSUER1 PayDividend {DIVIDEND_AMOUNT:,} QU for KOIN")
wait_ticks(30, "for dividend to land")

gh = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(holding_id)))
print("holding after dividend:", gh)
check("holding totalPayouts increased", gh["totalPayouts"] > 0, f"totalPayouts={gh['totalPayouts']}")

# -- ClaimPayout: P02_W2 claims for itself --
w2 = W["P02_W2"]
bal_before = balance(w2["id"])
send(w2["seed"], QPOOL, ACTION_FEE, P_CLAIM_PAYOUT, pay_claim_payout(holding_id), "P02_W2 ClaimPayout (self)")
wait_ticks(30, "for claim to land")
bal_after = balance(w2["id"])
print(f"P02_W2 balance: before={bal_before:,} after={bal_after:,} delta={bal_after-bal_before:,}")
check("P02_W2's ClaimPayout paid out something (minus the 1000 action fee)", bal_after > bal_before - 1000, f"delta={bal_after-bal_before}")

# -- ClaimPayoutFor: OUTSIDER (zero relationship to P02) triggers P02_W3's claim --
w3 = W["P02_W3"]
outsider = W["OUTSIDER"]
w3_before = balance(w3["id"])
outsider_before = balance(outsider["id"])
send(outsider["seed"], QPOOL, ACTION_FEE, P_CLAIM_PAYOUT_FOR, pay_claim_payout_for(w3["id"], holding_id),
     "OUTSIDER triggers ClaimPayoutFor on behalf of P02_W3")
wait_ticks(30, "for claim-for to land")
w3_after = balance(w3["id"])
outsider_after = balance(outsider["id"])
print(f"P02_W3: before={w3_before:,} after={w3_after:,} delta={w3_after-w3_before:,}")
print(f"OUTSIDER: before={outsider_before:,} after={outsider_after:,} delta={outsider_after-outsider_before:,}")
check("the member (P02_W3) received the payout, not the caller", w3_after > w3_before, f"delta={w3_after-w3_before}")
check("the caller (OUTSIDER) did NOT receive the payout (only paid its own action fee)",
      outsider_after <= outsider_before and outsider_before - outsider_after <= ACTION_FEE,
      f"outsider delta={outsider_after-outsider_before}")

# -- ClaimPayoutFor with nothing owed (claim again immediately) --
w3_before2 = balance(w3["id"])
send(outsider["seed"], QPOOL, ACTION_FEE, P_CLAIM_PAYOUT_FOR, pay_claim_payout_for(w3["id"], holding_id),
     "OUTSIDER ClaimPayoutFor again (expect NOTHING_OWED, no double-pay)")
wait_ticks(30, "for second claim-for to land")
w3_after2 = balance(w3["id"])
print(f"P02_W3 second claim: before={w3_before2:,} after={w3_after2:,} delta={w3_after2-w3_before2:,}")
check("repeated ClaimPayoutFor is a safe no-op (no double payout)", w3_after2 == w3_before2, f"delta={w3_after2-w3_before2}")
