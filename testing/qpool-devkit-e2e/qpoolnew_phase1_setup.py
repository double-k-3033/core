#!/usr/bin/env python3
"""Phase 1: create the 10-pool roster (P01-P10) and have all 50 wallets join/contribute."""
import time
from qpoolnew_lib import *

POOL_NAMES = {
    "P01": "QXVENUE", "P02": "SWAPVEN", "P03": "IPOWIN", "P04": "IPOLOSE",
    "P05": "IPOFLOOR", "P06": "IPOBUSY", "P07": "GOVCLUB", "P08": "DIVPAYER",
    "P09": "SEATMKT", "P10": "UTILITY",
}
PERMISSIONED = {"P07"}

print("=" * 72)
print("Phase 1: create P01-P10, all 50 wallets Contribute")
print("=" * 72)

# -- Create all 10 pools --
for p in POOL_LABELS:
    w1 = W[f"{p}_W1"]
    perm = 1 if p in PERMISSIONED else 0
    send(w1["seed"], QPOOL, CREATE_POOL_FEE, P_CREATE_POOL, pay_create_pool(POOL_NAMES[p], perm), f"{p} CreatePool({POOL_NAMES[p]})")
time.sleep(3)

# -- Resolve poolId for each label by scanning GetPool until names match --
POOL_ID = {}
for slot in range(0, 20):
    out = query(QPOOL, F_GET_POOL, pay_get_pool(slot))
    g = parse_get_pool(out)
    if not g["found"]:
        continue
    for p, nm in POOL_NAMES.items():
        if g["poolName"] == name_u64(nm) and p not in POOL_ID:
            POOL_ID[p] = slot
            break
print("Resolved pool IDs:", POOL_ID)
check("all 10 pools created and resolved", len(POOL_ID) == 10, f"got {POOL_ID}")

# -- All 50 wallets Contribute (W1 already a member via CreatePool, but Contribute
# again is harmless -- it just adds more uncommitted funds; W2-W5 join for real) --
txs = []
for p in POOL_LABELS:
    pool_id = POOL_ID[p]
    for i in range(1, 6):
        w = W[f"{p}_W{i}"]
        amt = 20_000_000 if i == 1 else 5_000_000
        txs.append((w["seed"], QPOOL, amt, P_CONTRIBUTE, pay_contribute(pool_id), f"{p}_W{i} Contribute"))
batch(txs, "50-wallet Contribute across all 10 pools")
time.sleep(5)

# -- Verify every pool shows 5 contributors --
all_ok = True
for p in POOL_LABELS:
    out = query(QPOOL, F_GET_POOL, pay_get_pool(POOL_ID[p]))
    g = parse_get_pool(out)
    ok = g["found"] == 1 and g["contributorCount"] == 5
    all_ok = all_ok and ok
    print(f"  {p} (id {POOL_ID[p]}): contributorCount={g['contributorCount']} uncommittedTotal={g['uncommittedTotal']:,} permissioned={g['permissioned']}")
check("all 10 pools show 5 contributors each", all_ok)

import json as _json
_json.dump(POOL_ID, open(f"{SC}/qpoolnew_pool_ids.json", "w"))
print("\nPool IDs saved to qpoolnew_pool_ids.json:", POOL_ID)
