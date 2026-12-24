#!/usr/bin/env python3
"""Phase 6: OfferPosition/BuyPosition (seat market) on P02's KOIN holding, using
it to set up ClaimPayoutFor's REAL intended case. Re-reading ClaimSeat's source
directly (not just the dev's one-line description) shows ClaimPayoutFor
(cleanupOnly=1) is refused with WRONG_STATUS on a LIVE seat (cost!=0, holding
active) -- "anyone may call" means anyone may close out a seat that's already
down to cost=0 with a residual unclaimed payout (an abandoned/fully-sold seat),
not a general proxy-claim on an active position. P02_W3 sells its whole seat to
SPARE1 via OfferPosition->BuyPosition (crystallising W3's pending payout as
claimable, cost->0), then OUTSIDER's ClaimPayoutFor should succeed and pay W3."""
import struct
import time
from qpoolnew_lib import *

def wait_ticks(n, label=""):
    target = cur_tick() + n
    print(f"  waiting {n} ticks (~{n*0.43:.0f}s) {label}...")
    while cur_tick() < target:
        time.sleep(5)

HOLDING = 0  # P02's KOIN holding, from phase4/5
w3 = W["P02_W3"]
buyer = W["SPARE1"]
outsider = W["OUTSIDER"]

def pos(holding_id, member_id):
    raw = query(QPOOL, F_GET_POSITION, u64(holding_id) + id_hex(member_id))
    found, = struct.unpack_from("<I", raw, 0)
    cost, costBasis, owed, offeredCostUnits, askPrice, offeredShares, voteLockUntilTick, holdingAskShares = struct.unpack_from("<QQQQQQQQ", raw, 8)
    return dict(found=found, cost=cost, owed=owed, offeredCostUnits=offeredCostUnits, askPrice=askPrice, offeredShares=offeredShares)

g = pos(HOLDING, w3["id"])
print("P02_W3 position before offer:", g)
check("P02_W3 has a live, nonzero seat to sell", g["cost"] > 0)

gh = parse_get_holding(query(QPOOL, F_GET_HOLDING, pay_get_holding(HOLDING)))
print("holding:", gh)

# -- OfferPosition: W3 lists its whole seat --
send(w3["seed"], QPOOL, ACTION_FEE, P_OFFER_POSITION,
     pay_offer_position(HOLDING, g["cost"], 100_000), f"P02_W3 offers whole seat ({g['cost']} cost units) for 100,000 QU")
wait_ticks(30)

g2 = pos(HOLDING, w3["id"])
print("P02_W3 position after offer:", g2)
check("offer recorded (offeredCostUnits matches)", g2["offeredCostUnits"] == g["cost"], f"{g2}")

# -- BuyPosition: SPARE1 buys it --
buyer_before = balance(buyer["id"])
send(buyer["seed"], QPOOL, 150_000, P_BUY_POSITION,
     pay_buy_position(HOLDING, w3["id"], g["cost"], gh["shares"]), "SPARE1 BuyPosition (buys P02_W3's whole seat; extra margin for join fee, excess refunds)")
wait_ticks(30)

g3 = pos(HOLDING, w3["id"])
print("P02_W3 position after sale:", g3)
check("P02_W3's cost is now 0 (fully sold)", g3["cost"] == 0, f"{g3}")
check("P02_W3 still has something owed/claimable (crystallised at sale time)", g3["owed"] > 0, f"owed={g3['owed']}")

gb = pos(HOLDING, buyer["id"])
print("SPARE1 position after buy:", gb)
check("SPARE1 (buyer) now holds the cost units", gb["cost"] == g["cost"], f"{gb}")

# -- NOW ClaimPayoutFor should succeed on W3's worthless (cost=0) seat --
w3_before = balance(w3["id"])
outsider_before = balance(outsider["id"])
send(outsider["seed"], QPOOL, ACTION_FEE, P_CLAIM_PAYOUT_FOR, pay_claim_payout_for(w3["id"], HOLDING),
     "OUTSIDER ClaimPayoutFor on P02_W3's now-worthless (cost=0) seat")
wait_ticks(30)
w3_after = balance(w3["id"])
outsider_after = balance(outsider["id"])
print(f"P02_W3: before={w3_before:,} after={w3_after:,} delta={w3_after-w3_before:,}")
print(f"OUTSIDER: before={outsider_before:,} after={outsider_after:,} delta={outsider_after-outsider_before:,}")
check("ClaimPayoutFor on a worthless seat pays the MEMBER", w3_after > w3_before, f"delta={w3_after-w3_before}")
check("the caller (OUTSIDER) is not the one paid", outsider_after - outsider_before <= 0, f"delta={outsider_after-outsider_before}")

g4 = pos(HOLDING, w3["id"])
print("P02_W3 position after ClaimPayoutFor:", g4)
check("seat row fully cleaned up (owed back to 0)", g4["owed"] == 0, f"{g4}")
