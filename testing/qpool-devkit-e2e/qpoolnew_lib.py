"""Shared payload builders + response parsers for the feat/qpool-new (double-k-3033/core)
10-pool x 5-wallet cross test. Struct layouts extracted directly from
src/contracts/QPool.h in that branch (NOT the old QPoolK6 lineage already on this
devkit -- see tools-bin/qpoolk6_lib.py for that, and QPool.h.pre-featqpoolnew-*.bak
for the file this replaced). Procedure/function numbers, error codes and struct
field order below are all freshly re-derived from the real source, not copied
from qpoolk6_lib.py -- the two lineages diverge materially (different error-code
numbering, different structs, no RegisterDividendPayer two-step accept step in
the old one, etc).

Imported by each phase script, same convention as qpoolk6_lib.py / bitedao_lib.py:
    from qpoolnew_lib import *
"""
import os, sys, struct, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qt
from qt import *

# Campaign-specific tx ledger (same convention as bitedao_lib.py) -- keeps this
# run's detailed tx records separate from other campaigns'. RUN_LOG/EVIDENCE-REPORT.md
# stay the shared/unified ones (generate_report.py's own convention), so the one
# continuously-updating report still covers this run chronologically alongside others.
# NOTE: must set qt.TX_LEDGER (the module attribute), not a bare local name --
# batch()/send() are defined in qt.py and resolve the free variable TX_LEDGER against
# qt's own module globals, not the caller's. A plain "TX_LEDGER = ..." here would
# silently do nothing (confirmed: phase 1/2 of this run landed in qt.py's own
# tx_ledger.jsonl instead, harmless -- same data, just not segregated).
qt.TX_LEDGER = f"{SC}/qpoolnew_tx_ledger.jsonl"

# ---- contract indices (verified empirically against the live node, not just static
# grep -- contract_def.h's array has an unnamed {"",0,0,0} placeholder at position 0
# (the null/burn sentinel) AND another one before IPOTGT1-8/QREWARD/QPOOL, which a naive
# grep for {"[A-Z]+" silently skips, undercounting everything after it by 1. Confirmed
# via live querySmartContract: index 48 errors (that's QREWARD, uncrafted), index 49
# is the real QPOOL and responds correctly.) ----
QPOOL = 49
K6TGT = 50     # TEST-ONLY IPO target #1 (constructionEpoch 226, IPO window epoch 225)
K6TGT2 = 51    # TEST-ONLY IPO target #2, same window as K6TGT -- used for the IPO_TARGET_BUSY test
QPAYHUB = 29   # real contract
QTREAT = 30    # real contract
QX = 1
QSWAP = 13
# IPOTGT1-8: TEST-ONLY scaffolding purpose-built for exactly this kind of multi-pool
# competitive-IPO test (see contract_def.h's own comment: "5-epoch mega-comprehensive
# multi-pool live test"). IPOTGT1 is a lone target (window epoch 223, fastest to reach).
# IPOTGT4+IPOTGT5 share a window (epoch 229, "double-IPO epoch") for IPO_TARGET_BUSY-style
# tests, but K6TGT+K6TGT2 (window 225) reach that same shape sooner.
IPOTGT1, IPOTGT2, IPOTGT3 = 40, 41, 42
IPOTGT4, IPOTGT5 = 43, 44
IPOTGT6, IPOTGT7, IPOTGT8 = 45, 46, 47
QREWARD = 48
CONTRACT_NAMES[QPOOL] = "QPOOL"
CONTRACT_NAMES[K6TGT] = "K6TGT"
CONTRACT_NAMES[K6TGT2] = "K6TGT2"
CONTRACT_NAMES[QPAYHUB] = "QPAYHUB"
CONTRACT_NAMES[QTREAT] = "QTREAT"
CONTRACT_NAMES[QX] = "QX"
CONTRACT_NAMES[QSWAP] = "QSWAP"
for _i, _n in [(IPOTGT1,"IPOTGT1"),(IPOTGT2,"IPOTGT2"),(IPOTGT3,"IPOTGT3"),(IPOTGT4,"IPOTGT4"),
               (IPOTGT5,"IPOTGT5"),(IPOTGT6,"IPOTGT6"),(IPOTGT7,"IPOTGT7"),(IPOTGT8,"IPOTGT8"),
               (QREWARD,"QREWARD")]:
    CONTRACT_NAMES[_i] = _n

# ---- procedures (1-28, exactly as registered in QPool.h) ----
P_CREATE_POOL = 1
P_CONTRIBUTE = 2
P_WITHDRAW_UNCOMMITTED = 3
P_PROPOSE = 4
P_VOTE = 5
P_TALLY = 6
P_EXECUTE = 7
P_RECONCILE_HOLDING = 8
P_CLAIM_PAYOUT = 9
P_OFFER_POSITION = 10
P_CANCEL_OFFER = 11
P_BUY_POSITION = 12
P_REBID_IPO = 13
P_SETTLE_IPO = 14
P_DEPOSIT_HOLDING_ASSET = 15
P_SET_ADMISSION = 16
P_SET_PERMISSIONED = 17
P_RELEASE_MANAGED_SHARES = 18
P_CLOSE_EMPTY_POOL = 19
P_BUY_AND_BURN_QPAY = 20
P_CANCEL_QX_BID = 21
P_SET_POOL_ADMINS = 22
P_CANCEL_QX_ASK = 23
P_REGISTER_DIVIDEND_PAYER = 24
P_JOIN_POOL = 25
P_RESCALE_HOLDING = 26
P_PAY_DIVIDEND = 27
P_CLAIM_PAYOUT_FOR = 28   # new in this branch: anyone may trigger another member's claim; QU always goes to the member

# ---- functions (1-12) ----
F_GET_POOL = 1
F_GET_MEMBER = 2
F_GET_HOLDING = 3
F_GET_POSITION = 4
F_GET_PROPOSAL = 5
F_GET_STATS = 6
F_GET_SOURCE = 7
F_GET_IPO_TARGET = 8
F_GET_IPO_BIDS = 9
F_GET_NAME_REGISTRY = 10
F_GET_POOL_OFFERS = 11
F_GET_IPO_LIVE_STANDING = 12

# ---- QX (unchanged across lineages) ----
QX_P_ISSUE_ASSET, QX_P_TRANSFER_OWNERSHIP = 1, 2
QX_P_ADD_TO_ASK_ORDER, QX_P_ADD_TO_BID_ORDER = 5, 6
QX_P_REMOVE_FROM_ASK_ORDER, QX_P_REMOVE_FROM_BID_ORDER = 7, 8
QX_P_TRANSFER_SHARE_MGMT_RIGHTS = 9
QX_F_ASSET_ASK_ORDERS, QX_F_ASSET_BID_ORDERS = 2, 3

# ---- proposal kinds (QPOOL_KIND_*) ----
KIND_BUY_QSWAP = 1
KIND_BUY_QX = 2
KIND_BUY_IPO = 3
KIND_SELL_QSWAP = 4
KIND_SELL_QX = 5
KIND_SELL_QX_LIMIT = 6
# Confirmed against QPool.h:216 -- this branch has no KIND_ALLOCATE; kinds are
# 1..6 (BUY_QSWAP, BUY_QX, BUY_IPO, SELL_QSWAP, SELL_QX, SELL_QX_LIMIT). The
# previous guess of 7 (carried over from old-lineage numbering with a gap at 6)
# was wrong and caused every SELL_QX_LIMIT Propose to be silently refused with
# QPOOL_ERR_INVALID_INPUT (kind out of range), never creating a proposal.

# ---- proposal status (QPOOL_PROP_*) ----
PROP_OPEN, PROP_PASSED, PROP_REJECTED, PROP_EXECUTED, PROP_EXPIRED, PROP_FAILED = 0, 1, 2, 3, 4, 5

# ---- return codes (QPOOL_ERR_*, exactly as numbered in this branch -- do NOT
# reuse qpoolk6_lib.py's ERR dict, the numbering is completely different) ----
OK = 0
ERR = {
    "INVALID_INPUT": 1, "CAPACITY": 2, "NOT_FOUND": 3, "NOT_MEMBER": 4,
    "INSUFFICIENT_FEE": 5, "INSUFFICIENT_BALANCE": 6, "WRONG_STATUS": 7,
    "WINDOW_OPEN": 8, "WINDOW_CLOSED": 9, "ALREADY_VOTED": 10, "EXTERNAL_CALL": 11,
    "TRANSFER_FAILED": 12, "NOTHING_OWED": 13, "PRICE_TOO_HIGH": 14, "NO_OFFER": 15,
    "IPO_REJECTED": 16, "IPO_PRICE_TAKEN": 17, "IPO_NOT_ACTIVE": 18, "PROPOSAL_PENDING": 19,
    "NOT_ADMITTED": 20, "NOT_AUTHORIZED": 21, "SOURCE_CONFLICT": 22, "SETTLEMENT_PENDING": 23,
    "QX_BID_PENDING": 24, "QX_ONLY": 25, "CONTRACT_MISMATCH": 26, "CONTRACT_NOT_LIVE": 27,
    "NO_FILL": 28, "BOOKS_INCONSISTENT": 29, "SEAT_LOCKED": 30, "DEPOSIT_AFTER_OPEN": 31,
    "NAME_UNPROVEN": 32, "IPO_NO_SNAPSHOT": 33, "PRICE_TOO_LOW": 34, "OFFER_CHANGED": 35,
    "NOTHING_TO_BUY": 36, "NO_PENDING_BID": 37, "NAME_PENDING": 38, "NO_PENDING_ASK": 39,
    "SELF_CROSS": 40, "POOL_SLOTS": 41, "DUPLICATE_NAME": 42, "ALREADY_MEMBER": 43,
    "OFFERS_PENDING": 44, "PAYER_LOCKED": 45, "PROPOSAL_OPEN": 46, "IPO_TARGET_BUSY": 47,
    "IPO_BID_TOO_SMALL": 48, "BUY_TOO_SMALL": 49,
}
ERR_NAME = {v: k for k, v in ERR.items()}
def err_name(code): return ERR_NAME.get(code, f"UNKNOWN({code})")

# ---- key constants (for sizing payloads / funding / boundary tests) ----
CREATE_POOL_FEE = 25_000_000
CREATE_POOL_FEE_QPAY = 10_000
JOIN_FEE = 25_000
ACTION_FEE = 1_000
MIN_CONTRIBUTION = 10_000
MIN_OFFER_UNITS = MIN_CONTRIBUTION
FEE_RESERVE_TARGET = 1_000_000_000
MANAGEMENT_PERMILLE = 10
QX_TRANSFER_FEE = 100
QSWAP_SELL_FEE = 100_000
QSWAP_MIN_BUY = 10 * QSWAP_SELL_FEE          # 1,000,000 -- the dev's QSwap fix boundary
IPO_MIN_BID = 1_000_000                       # the dev's IPO min-bid boundary
QPAY_MAX_PRICE = 10_000
QPAY_MAX_LEVELS = 8
MIN_DIVIDEND = 1_000
# Devkit-only timing (TESTNET branch in QPool.h): real branch uses 500_000.
EPOCH_TICKS_ESTIMATE = 1400
VOTE_WINDOW = EPOCH_TICKS_ESTIMATE // 4       # 350
EXECUTE_WINDOW = EPOCH_TICKS_ESTIMATE // 4    # 350
PROPOSAL_LIFETIME = VOTE_WINDOW + EXECUTE_WINDOW   # 700

NULL_ID = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAFXIB"

# ---- wallet roster: 10 pools x 5 wallets (P01_W1..P10_W5) + utility wallets,
# generated by tools-bin/genwallets and funded by rebuild_genesis_qpoolnew.sh.
# W["P03_W1"] -> {"idx":.., "label":"P03_W1", "seed":.., "id":..}
W = {w["label"]: w for w in json.load(open(os.path.join(SC, "qpoolnew_wallets.json")))}
for _lbl, _w in W.items():
    register_wallet(_w["seed"], _w["id"], _lbl)

POOL_LABELS = [f"P{p:02d}" for p in range(1, 11)]

def pool_wallets(pool_label):
    """[W1,...,W5] dicts for a given pool label, e.g. pool_wallets('P03')."""
    return [W[f"{pool_label}_W{i}"] for i in range(1, 6)]

def id_hex(ident):
    import subprocess as sp
    return sp.run([f"{TOOLS}/id2hex", ident], capture_output=True, text=True, check=True).stdout.strip()

def name_u64(label):
    assert 1 <= len(label) <= 8
    return struct.unpack("<Q", label.encode().ljust(8, b"\x00"))[0]

def asset_hex(issuer_id, asset_name):
    """Asset = issuer(32 bytes id) + assetName(uint64), 40 bytes -- matches QPI's Asset struct."""
    return id_hex(issuer_id) + u64(asset_name)

# ---- procedure payload builders -----------------------------------------
# All inputs below are padded to a multiple of 8 bytes automatically by construction
# (every field is 8 or 32 bytes) -- see NEXT-SESSION-RUNBOOK.md Rule 3 on why this matters.

def pay_create_pool(name, permissioned=0):
    return u64(name_u64(name)) + u64(permissioned)

def pay_contribute(pool_id):
    return u64(pool_id)

def pay_withdraw_uncommitted(pool_id, amount):
    return u64(pool_id) + u64(amount)

def pay_propose(pool_id, kind, issuer_id, asset_name, qu_amount, shares, price, holding_id=0):
    """Propose_input: poolId, kind, asset(issuer+assetName), quAmount, shares, price, holdingId.
    BUY_IPO: asset must be NULL_ID/0 (share name not typed), holdingId = target contract index.
    BUY_QSWAP: `shares` doubles as the min-out (see QPool.h Execute's min-out scaling comment)."""
    return (u64(pool_id) + u64(kind) + asset_hex(issuer_id, asset_name)
            + u64(qu_amount) + u64(shares) + u64(price) + u64(holding_id))

def pay_vote(proposal_id, approve):
    return u64(proposal_id) + u64(1 if approve else 0)

def pay_tally(proposal_id):
    return u64(proposal_id)

def pay_execute(proposal_id):
    return u64(proposal_id)

def pay_reconcile_holding(holding_id):
    return u64(holding_id)

def pay_claim_payout(holding_id):
    return u64(holding_id)

def pay_offer_position(holding_id, cost_units, ask_price):
    return u64(holding_id) + u64(cost_units) + u64(ask_price)

def pay_cancel_offer(holding_id):
    return u64(holding_id)

def pay_buy_position(holding_id, seller_id, expected_cost_units, expected_shares):
    return u64(holding_id) + id_hex(seller_id) + u64(expected_cost_units) + u64(expected_shares)

def pay_rebid_ipo(holding_id, price, quantity):
    return u64(holding_id) + u64(price) + u64(quantity)

def pay_settle_ipo(holding_id):
    return u64(holding_id)

def pay_deposit_holding_asset(pool_id, issuer_id, asset_name, amount, seat_units, contract_index=0):
    return (u64(pool_id) + asset_hex(issuer_id, asset_name) + u64(amount) + u64(seat_units)
            + u64(contract_index))

def pay_set_admission(pool_id, member_id, allowed):
    return u64(pool_id) + id_hex(member_id) + u64(1 if allowed else 0)

def pay_set_permissioned(pool_id, permissioned):
    return u64(pool_id) + u64(permissioned)

def pay_release_managed_shares(issuer_id, asset_name, amount, destination_index):
    return asset_hex(issuer_id, asset_name) + u64(amount) + u64(destination_index)

def pay_close_empty_pool(pool_id):
    return u64(pool_id)

def pay_buy_and_burn_qpay(max_levels=0):
    return u64(max_levels)

def pay_cancel_qx_bid(pool_id, holding_id):
    return u64(pool_id) + u64(holding_id)

def pay_set_pool_admins(pool_id, admin0=NULL_ID, admin1=NULL_ID, admin2=NULL_ID):
    return u64(pool_id) + id_hex(admin0) + id_hex(admin1) + id_hex(admin2)

def pay_cancel_qx_ask(pool_id, holding_id):
    return u64(pool_id) + u64(holding_id)

def pay_register_dividend_payer(issuer_id, asset_name, payer_id):
    return asset_hex(issuer_id, asset_name) + id_hex(payer_id)

def pay_join_pool(pool_id):
    return u64(pool_id)

def pay_rescale_holding(holding_id, factor):
    return u64(holding_id) + u64(factor)

def pay_pay_dividend(issuer_id, asset_name):
    return asset_hex(issuer_id, asset_name)

def pay_claim_payout_for(owner_id, holding_id):
    return id_hex(owner_id) + u64(holding_id)

# ---- function (view) payload builders ------------------------------------
def pay_get_pool(pool_id): return u64(pool_id)
def pay_get_member(pool_id, member_id): return u64(pool_id) + id_hex(member_id)
def pay_get_holding(holding_id): return u64(holding_id)
def pay_get_position(holding_id, member_id): return u64(holding_id) + id_hex(member_id)

def parse_get_position(raw):
    # uint32 found; [4-byte pad]; uint64 cost, costBasis, owed, offeredCostUnits,
    # askPrice, offeredShares, voteLockUntilTick, holdingAskShares (8 fields).
    keys = ("cost", "costBasis", "owed", "offeredCostUnits", "askPrice",
            "offeredShares", "voteLockUntilTick", "holdingAskShares")
    vals = struct.unpack_from("<I4x" + "Q" * len(keys), _b(raw))
    return dict(found=vals[0], **dict(zip(keys, vals[1:])))

def parse_get_position_raw(holding_id, member_id):
    """Convenience: query + parse GetPosition in one call."""
    return parse_get_position(query(QPOOL, F_GET_POSITION, pay_get_position(holding_id, member_id)))
def pay_get_proposal(proposal_id): return u64(proposal_id)
def pay_get_stats(): return ""
def pay_get_source(source_id, kind, asset_name=0): return id_hex(source_id) + u64(kind) + u64(asset_name)
def pay_get_ipo_target(ipo_contract_index, price=0): return u64(ipo_contract_index) + u64(price)
def pay_get_ipo_bids(holding_id): return u64(holding_id)
def pay_get_name_registry(index, asset_name=0): return u64(index) + u64(asset_name)
def pay_get_pool_offers(pool_id): return u64(pool_id)
def pay_get_ipo_live_standing(holding_id): return u64(holding_id)

# ---- QX payload builders -- copied byte-for-byte from the proven qpoolk6_lib.py versions
# (QX itself is unchanged across lineages), not re-derived from memory. Accepts either a
# string or a pre-encoded uint64 for asset_name, for convenience.
def _an(asset_name):
    return name_u64(asset_name) if isinstance(asset_name, str) else asset_name

def pay_qx_issue_asset(asset_name, shares, unit=0, decimals=0):
    """No issuer field -- QX takes the issuer as the invocator, not part of the payload."""
    return u64(_an(asset_name)) + struct.pack("<q", shares).hex() + u64(unit) + struct.pack("<b", decimals).hex()

def pay_qx_transfer_ownership(issuer_id, new_owner_id, asset_name, shares):
    return id_hex(issuer_id) + id_hex(new_owner_id) + u64(_an(asset_name)) + struct.pack("<q", shares).hex()

def pay_qx_transfer_mgmt_rights(issuer_id, asset_name, shares, dest_contract_index):
    return id_hex(issuer_id) + u64(_an(asset_name)) + struct.pack("<q", shares).hex() + u32(dest_contract_index)

def pay_qx_add_to_ask_order(issuer_id, asset_name, price, shares):
    return id_hex(issuer_id) + u64(_an(asset_name)) + struct.pack("<q", price).hex() + struct.pack("<q", shares).hex()

def pay_qx_add_to_bid_order(issuer_id, asset_name, price, shares):
    return id_hex(issuer_id) + u64(_an(asset_name)) + struct.pack("<q", price).hex() + struct.pack("<q", shares).hex()

def pay_qx_remove_from_ask_order(issuer_id, asset_name, price, shares):
    return id_hex(issuer_id) + u64(_an(asset_name)) + struct.pack("<q", price).hex() + struct.pack("<q", shares).hex()

def _b(raw):
    """query()/qt.py returns raw bytes already; accept a hex string too for flexibility."""
    return bytes.fromhex(raw) if isinstance(raw, str) else raw

# ---- output parsers (little-endian struct.unpack, field order from QPool.h) ----
# IMPORTANT: every struct below starts with a 4-byte uint32 (returnCode/found) followed
# by uint64/id fields. C++'s default struct layout pads 4 bytes after a uint32 to align
# the next 8-byte field -- Python's "<" format does NOT insert that padding on its own,
# so every format string below uses an explicit "4x" (skip 4 bytes) right after the "I".
# Verified directly against QPool.h's actual struct declarations (not assumed).
def parse_create_pool(raw): return dict(zip(("returnCode", "poolId"), struct.unpack_from("<I4xQ", _b(raw))))
def parse_contribute(raw): return dict(zip(("returnCode", "uncommitted"), struct.unpack_from("<I4xQ", _b(raw))))
def parse_withdraw(raw): return dict(zip(("returnCode", "withdrawn"), struct.unpack_from("<I4xQ", _b(raw))))
def parse_propose(raw): return dict(zip(("returnCode", "proposalId"), struct.unpack_from("<I4xQ", _b(raw))))
def parse_vote(raw): return dict(zip(("returnCode", "weight"), struct.unpack_from("<I4xQ", _b(raw))))
def parse_tally(raw): return dict(zip(("returnCode", "status"), struct.unpack_from("<I4xQ", _b(raw))))
def parse_execute(raw):
    return dict(zip(("returnCode", "holdingId", "acquired", "proceeds", "sold", "refunded"),
                     struct.unpack_from("<I4xQQQQQ", _b(raw))))
def parse_reconcile_holding(raw):
    return dict(zip(("returnCode", "shares", "pendingShares", "askShares"), struct.unpack_from("<I4xQQQ", _b(raw))))
def parse_claim_payout(raw): return dict(zip(("returnCode", "paid"), struct.unpack_from("<I4xQ", _b(raw))))
def parse_claim_payout_for(raw): return dict(zip(("returnCode", "paid"), struct.unpack_from("<I4xQ", _b(raw))))
def parse_offer_position(raw): return {"returnCode": struct.unpack_from("<I", _b(raw))[0]}
def parse_cancel_offer(raw): return {"returnCode": struct.unpack_from("<I", _b(raw))[0]}
def parse_buy_position(raw): return dict(zip(("returnCode", "costUnitsBought"), struct.unpack_from("<I4xQ", _b(raw))))
def parse_rebid_ipo(raw):
    return dict(zip(("returnCode", "bidsRegistered", "seatsBefore", "freed", "atRisk", "available", "livePrices", "bidQuantity"),
                     struct.unpack_from("<I4xQQQQQQQ", _b(raw))))
def parse_settle_ipo(raw):
    return dict(zip(("returnCode", "shares", "returnedToMembers"), struct.unpack_from("<I4xQQ", _b(raw))))
def parse_deposit_holding_asset(raw): return dict(zip(("returnCode", "holdingId"), struct.unpack_from("<I4xQ", _b(raw))))
def parse_rc_only(raw): return {"returnCode": struct.unpack_from("<I", _b(raw))[0]}
def parse_release_managed_shares(raw):
    return dict(zip(("returnCode", "released", "feePaid", "requiredFee"), struct.unpack_from("<I4xQQQ", _b(raw))))
def parse_buy_and_burn(raw):
    return dict(zip(("returnCode", "bought", "spent", "burned", "potLeft", "unburned"),
                     struct.unpack_from("<I4xQQQQQ", _b(raw))))
def parse_cancel_qx_bid(raw):
    return dict(zip(("returnCode", "cancelledShares", "refunded", "pendingLeft"), struct.unpack_from("<I4xQQQ", _b(raw))))
def parse_cancel_qx_ask(raw):
    return dict(zip(("returnCode", "cancelledShares", "pendingLeft"), struct.unpack_from("<I4xQQ", _b(raw))))
def parse_rescale_holding(raw): return dict(zip(("returnCode", "newCostBasis"), struct.unpack_from("<I4xQ", _b(raw))))
def parse_pay_dividend(raw): return dict(zip(("returnCode", "paid"), struct.unpack_from("<I4xQ", _b(raw))))

def parse_get_pool(raw):
    # uint32 found; [4-byte pad]; id creator; uint64 poolName...depositCount (10 fields);
    # uint64 ipoHoldings; id admin0; id admin1; id admin2.
    b = _b(raw)
    found, = struct.unpack_from("<I", b, 0)
    creator = b[8:40]
    rest = struct.unpack_from("<QQQQQQQQQQ", b, 40)
    keys = ("poolName", "uncommittedTotal", "committedTotal", "contributorCount", "holdingCount",
            "permissioned", "offerCount", "admittedCount", "ownershipRows", "depositCount")
    d = {"found": found, "creator_hex": creator.hex()}
    d.update(dict(zip(keys, rest)))
    off = 40 + 8 * 10   # 120
    d["ipoHoldings"], = struct.unpack_from("<Q", b, off)
    off += 8            # 128
    d["admin0_hex"] = b[off:off+32].hex(); off += 32
    d["admin1_hex"] = b[off:off+32].hex(); off += 32
    d["admin2_hex"] = b[off:off+32].hex()
    return d

def parse_get_member(raw):
    # uint32 found; [4-byte pad]; uint64 uncommitted, committed, locked.
    return dict(zip(("found", "uncommitted", "committed", "locked"), struct.unpack_from("<I4xQQQ", _b(raw))))

def parse_get_holding(raw):
    # uint32 found; [pad]; uint64 poolId; id issuer; uint64 assetName...askTick (20 fields).
    b = _b(raw)
    found, = struct.unpack_from("<I", b, 0)
    poolId, = struct.unpack_from("<Q", b, 8)
    issuer = b[16:48]
    rest = struct.unpack_from("<" + "Q" * 20, b, 48)
    keys = ("assetName", "shares", "costBasis", "totalPayouts", "pendingShares", "ipoContractIndex",
            "active", "ipoMaxPrice", "ipoAtRisk", "ipoAvailable", "deposited", "ipoSettled",
            "sourceEscrow", "payerIndex", "rows", "qxBidPrice", "qxBidTick",
            "askShares", "askPrice", "askTick")
    d = {"found": found, "poolId": poolId, "issuer_hex": issuer.hex()}
    d.update(dict(zip(keys, rest)))
    return d

def parse_get_proposal(raw):
    b = _b(raw)
    found, = struct.unpack_from("<I", b, 0)
    poolId, kind = struct.unpack_from("<QQ", b, 8)
    proposer = b[24:56]
    issuer = b[56:88]
    rest = struct.unpack_from("<" + "Q" * 8, b, 88)
    keys = ("assetName", "quAmount", "shares", "price", "holdingId", "yesWeight", "noWeight", "eligibleWeight")
    d = {"found": found, "poolId": poolId, "kind": kind, "proposer_hex": proposer.hex(), "issuer_hex": issuer.hex()}
    d.update(dict(zip(keys, rest)))
    off = 88 + 8 * 8
    d["openTick"], d["status"] = struct.unpack_from("<QQ", b, off)
    return d

def parse_get_stats(raw):
    b = _b(raw)
    keys = ("poolCount", "holdingCount", "proposalCount", "totalContributed", "totalDeployed",
             "totalPayoutsDistributed", "globalUnattributed", "ipoRefundEscrow", "totalIpoRefunded",
             "pendingRevenue", "totalRevenue", "totalManagementFees", "totalDistributedToShareholders",
             "totalBurned", "dividendEscrowTotal", "totalUnownedSwept", "qpayBuyPot", "qpayUnburned",
             "totalQpayhubDeposited", "totalQpaySpent", "totalQpayBurned", "readyUnsettled",
             "autoSettleEpoch", "autoSettleDone", "autoSettleSkipped", "autoSettleTotal",
             "restingAsks", "restingBids", "totalQtreatDeposited", "totalQdogeSpent",
             "totalQdogeBought", "totalQdogeBurned", "revenueDeficit", "ipoReconcileChanged",
             "ipoReconcileFallbacks")
    vals = struct.unpack_from("<" + "Q" * len(keys), b, 0)
    return dict(zip(keys, vals))

def parse_get_ipo_target(raw):
    return dict(zip(("found", "unsettled", "bidEpoch", "snapshotEpoch", "finalPrice", "seats", "spent"),
                     struct.unpack_from("<I4xQQQQQQ", _b(raw))))

def parse_get_ipo_live_standing(raw):
    b = _b(raw)
    found, live = struct.unpack_from("<II", b, 0)
    seats, value = struct.unpack_from("<QQ", b, 8)
    return {"found": found, "live": live, "seats": seats, "value": value}

def parse_get_source(raw):
    # uint32 found; [pad]; uint64 assetName...unresolved (12 fields).
    keys = ("assetName", "holdings", "recognized", "unsettled", "escrow", "pendingQx",
            "accHigh", "accLow", "qxCount", "askCount", "askTotal", "unresolved")
    vals = struct.unpack_from("<I4x" + "Q" * len(keys), _b(raw))
    return dict(zip(("found",) + keys, vals))

QPOOL_MAX_IPO_BIDS = 16

def parse_get_ipo_bids(raw):
    # uint32 found; [pad]; uint64 ipoContractIndex...count (8 fields);
    # Array<uint64,16> prices; Array<uint64,16> seatsAt.
    b = _b(raw)
    keys = ("ipoContractIndex", "budget", "maxPrice", "seats", "freeFunds", "atRisk", "refundPot", "count")
    vals = struct.unpack_from("<I4x" + "Q" * len(keys), b)
    d = {"found": vals[0]}
    d.update(dict(zip(keys, vals[1:])))
    off = 8 + 8 * len(keys)   # 8 (found+pad) + 64 = 72
    d["prices"] = list(struct.unpack_from("<" + "Q" * QPOOL_MAX_IPO_BIDS, b, off))
    off += 8 * QPOOL_MAX_IPO_BIDS
    d["seatsAt"] = list(struct.unpack_from("<" + "Q" * QPOOL_MAX_IPO_BIDS, b, off))
    return d

def parse_get_name_registry(raw):
    # No uint32 prefix at all -- starts directly with uint64 pairEpoch, tight-packs cleanly.
    keys = ("pairEpoch", "paired", "queueLength", "queueEpoch", "overflow", "baselineDone",
            "mismatches", "lastMismatchEpoch", "lastMismatchNew", "lastMismatchQueued",
            "name", "nameSource", "nameState", "nameIndex")
    vals = struct.unpack_from("<" + "Q" * len(keys), _b(raw))
    return dict(zip(keys, vals))

QPOOL_MAX_OFFERS_PER_POOL = 64

def parse_get_pool_offers(raw):
    # uint64 count (no uint32 prefix); Array<id,64> seller; Array<uint64,64> holdingId/costUnits/askPrice/shares.
    b = _b(raw)
    count, = struct.unpack_from("<Q", b, 0)
    off = 8
    sellers = [b[off + i*32: off + i*32 + 32].hex() for i in range(QPOOL_MAX_OFFERS_PER_POOL)]
    off += 32 * QPOOL_MAX_OFFERS_PER_POOL
    holding_id = list(struct.unpack_from("<" + "Q" * QPOOL_MAX_OFFERS_PER_POOL, b, off)); off += 8 * QPOOL_MAX_OFFERS_PER_POOL
    cost_units = list(struct.unpack_from("<" + "Q" * QPOOL_MAX_OFFERS_PER_POOL, b, off)); off += 8 * QPOOL_MAX_OFFERS_PER_POOL
    ask_price = list(struct.unpack_from("<" + "Q" * QPOOL_MAX_OFFERS_PER_POOL, b, off)); off += 8 * QPOOL_MAX_OFFERS_PER_POOL
    shares = list(struct.unpack_from("<" + "Q" * QPOOL_MAX_OFFERS_PER_POOL, b, off))
    return {"count": count, "seller_hex": sellers, "holdingId": holding_id,
            "costUnits": cost_units, "askPrice": ask_price, "shares": shares}
