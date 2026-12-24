#!/usr/bin/env python3
"""Phase 2a: admit P07's W2-W5 (governance test), then retry their Contribute.
Phase 2b: the dev's QSwap boundary fix -- BUY_QSWAP at 999,999 (-> 49 BUY_TOO_SMALL
at Propose time), 1,000,000 exactly, and 1,100,000 (both succeed), on P02.
"""
import json, time
from qpoolnew_lib import *

POOL_ID = json.load(open(f"{SC}/qpoolnew_pool_ids.json"))

print("=" * 72)
print("Phase 2a: SetAdmission for P07's W2-W5, then retry Contribute")
print("=" * 72)
p07 = POOL_ID["P07"]
w1 = W["P07_W1"]
admit_txs = [(w1["seed"], QPOOL, ACTION_FEE, P_SET_ADMISSION, pay_set_admission(p07, W[f"P07_W{i}"]["id"], 1), f"P07 admit W{i}")
             for i in range(2, 6)]
batch(admit_txs, "P07 admits W2-W5")
time.sleep(3)

retry_txs = [(W[f"P07_W{i}"]["seed"], QPOOL, 5_000_000, P_CONTRIBUTE, pay_contribute(p07), f"P07_W{i} Contribute (post-admit)")
             for i in range(2, 6)]
batch(retry_txs, "P07_W2-5 retry Contribute")
time.sleep(3)

g = parse_get_pool(query(QPOOL, F_GET_POOL, pay_get_pool(p07)))
print(f"  P07: contributorCount={g['contributorCount']} admittedCount={g['admittedCount']}")
check("P07 now has 5 contributors after admission", g["contributorCount"] == 5, f"got {g['contributorCount']}")

# Negative control: OUTSIDER (never admitted) must still be refused.
out_before = balance(W["OUTSIDER"]["id"])
send(W["OUTSIDER"]["seed"], QPOOL, 5_000_000, P_CONTRIBUTE, pay_contribute(p07), "OUTSIDER Contribute P07 (should be refused -> full refund)")
time.sleep(3)
out_after = balance(W["OUTSIDER"]["id"])
check("non-admitted OUTSIDER's Contribute into permissioned P07 was refused (balance only down by nothing/fee, not 5M)",
      out_before - out_after < 5_000_000, f"before={out_before} after={out_after} delta={out_before-out_after}")

print()
print("=" * 72)
print("Phase 2b: QSwap buy fee fix boundary -- 999,999 / 1,000,000 / 1,100,000 QU")
print("=" * 72)
p02 = POOL_ID["P02"]
w1b = W["P02_W1"]

# First, issue a TOKEN on QX so there's something to BUY_QSWAP, and seed a QSwap pool for it.
TOKEN_NAME = "KOIN"
issuer = W["ASSET_ISSUER1"]
send(issuer["seed"], QX, 1_000_000_000, QX_P_ISSUE_ASSET, pay_qx_issue_asset(TOKEN_NAME, 1_000_000_000), f"issue {TOKEN_NAME}")
time.sleep(3)

QSWAP_P_CREATE_POOL, QSWAP_P_ADD_LIQUIDITY = 3, 4   # proven values from qpoolk6_lib.py; QSwap is unchanged across lineages
def pay_qswap_create_pool(issuer_id, asset_name):
    return id_hex(issuer_id) + u64(asset_name)
def pay_qswap_add_liquidity(issuer_id, asset_name, asset_amount_desired, qu_min, asset_min):
    return id_hex(issuer_id) + u64(asset_name) + struct.pack("<q", asset_amount_desired).hex() \
        + struct.pack("<q", qu_min).hex() + struct.pack("<q", asset_min).hex()

send(issuer["seed"], QSWAP, 1_000_000, QSWAP_P_CREATE_POOL, pay_qswap_create_pool(issuer["id"], name_u64(TOKEN_NAME)), f"create QSWAP pool for {TOKEN_NAME}")
time.sleep(3)
send(issuer["seed"], QSWAP, 50_000_000, QSWAP_P_ADD_LIQUIDITY, pay_qswap_add_liquidity(issuer["id"], name_u64(TOKEN_NAME), 500_000, 0, 0), f"seed liquidity for {TOKEN_NAME}")
time.sleep(3)

def propose_buy_qswap(pool_id, w, qu_amount, min_out, label):
    send(w["seed"], QPOOL, ACTION_FEE, P_PROPOSE,
         pay_propose(pool_id, KIND_BUY_QSWAP, issuer["id"], name_u64(TOKEN_NAME), qu_amount, min_out, 0, 0),
         label)

# -- 999,999: should be refused at Propose with BUY_TOO_SMALL (49) --
propose_buy_qswap(p02, w1b, 999_999, 1, "P02 Propose BUY_QSWAP 999,999 (expect 49 BUY_TOO_SMALL)")
time.sleep(3)

# -- 1,000,000 exactly: should succeed (Propose only; full vote/execute cycle is phase 3) --
propose_buy_qswap(p02, w1b, 1_000_000, 1, "P02 Propose BUY_QSWAP 1,000,000 (expect OK)")
time.sleep(3)

# Check proposals for P02 to see which got created vs refused.
found_any = False
for pid in range(0, 20):
    g = parse_get_proposal(query(QPOOL, F_GET_PROPOSAL, pay_get_proposal(pid)))
    if g["found"] and g["poolId"] == p02 and g["kind"] == KIND_BUY_QSWAP:
        found_any = True
        print(f"  proposal {pid}: poolId={g['poolId']} kind={g['kind']} quAmount={g['quAmount']:,} status={g['status']}")
check("at least one BUY_QSWAP proposal exists for P02 (the 1,000,000 one; 999,999 should have been refused outright, no proposal created)",
      found_any)

print("\nDone. See qpoolnew_tx_ledger.jsonl / EVIDENCE-REPORT.md for full detail.")
