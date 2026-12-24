# -*- coding: utf-8 -*-
"""Neuro-symbolic fact verifier, selective abstention, and dual-track aftersales arbitrator.

Integrates:
- Report 1: Deterministic temporal state machine (168h return / 360h price guarantee)
- Report 2: FOPL forward chaining with Set-of-Support pruning + ProofTree,
  D-S evidence theory (classic Dempster vs Murphy correction for Zadeh paradox K=0.9999),
  and Mamdani fuzzy reasoning with discrete COG defuzzification (N=200).
- Report 5: Fact consistency check (identity, requested price field, numeric match),
  field-swap correction, single retry lookup, and selective abstention.
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# 1. Fact Consistency Verifier (Report 5)
# ---------------------------------------------------------------------------
def verify_and_revise_quote(
    parsed_brand: Optional[str],
    subcat_scores: List[float],
    subcat_ids: List[str],
    candidate: Optional[Dict[str, Any]],
    target_field: str,
    draft_price: Optional[float],
    catalog: List[Dict[str, Any]],
    allow_retry: bool = True,
    min_margin: float = 0.0,
) -> Dict[str, Any]:
    """Verify identity (brand + unique positive global argmax subcat + optional margin) and price field.

    Returns status in: VERIFIED, FIELD_FIXED, RETRIED, ABSTAINED.
    """
    sorted_scores = sorted(subcat_scores, reverse=True) if subcat_scores else [0.0]
    max_score = sorted_scores[0]
    second_score = sorted_scores[1] if len(sorted_scores) > 1 else 0.0
    margin = max_score - second_score
    max_indices = [i for i, v in enumerate(subcat_scores) if abs(v - max_score) < 1e-12]
    unique_pos_subcat: Optional[str] = (
        subcat_ids[max_indices[0]]
        if (max_score > 0.0 and len(max_indices) == 1 and margin >= min_margin)
        else None
    )

    def check_identity(sku: Optional[Dict[str, Any]]) -> Tuple[bool, str]:
        if sku is None:
            return False, "NO_CANDIDATE"
        if not parsed_brand or sku["brand"].lower() != parsed_brand.lower():
            return False, "BRAND_MISMATCH"
        if unique_pos_subcat is None:
            return False, "LOW_CONFIDENCE_OR_OOD" if max_score > 0.0 and margin < min_margin else "SUBCAT_AMBIGUOUS_OR_OOD"
        if sku["subcategory"] != unique_pos_subcat:
            return False, "SUBCAT_MISMATCH"
        return True, "OK"

    ok_id, reason = check_identity(candidate)
    if ok_id and candidate is not None:
        gold = float(candidate[target_field])
        if draft_price is not None and abs(float(draft_price) - gold) < 1e-6:
            return {
                "status": "VERIFIED",
                "abstained": False,
                "sku": candidate,
                "price": gold,
                "reason": "身份与目标字段数值均核验通过",
                "field_conflict_fixed": False,
                "retried": False,
            }
        # Identity matched, field/numeric mismatch -> deterministic re-read fix
        return {
            "status": "FIELD_FIXED",
            "abstained": False,
            "sku": candidate,
            "price": gold,
            "reason": f"检测到字段数值冲突（草稿={draft_price}，目标字段 {target_field}={gold}），已从真源重读修正",
            "field_conflict_fixed": True,
            "retried": False,
        }

    # Single catalog retry when identity failed but global unique argmax exists
    if allow_retry and parsed_brand and unique_pos_subcat is not None:
        matches = [
            s
            for s in catalog
            if s["brand"].lower() == parsed_brand.lower() and s["subcategory"] == unique_pos_subcat
        ]
        if len(matches) == 1:
            sku = matches[0]
            return {
                "status": "RETRIED",
                "abstained": False,
                "sku": sku,
                "price": float(sku[target_field]),
                "reason": f"初检候选未通过身份核验({reason})，触发一次全库回查唯一锁定 {sku['sku_id']}",
                "field_conflict_fixed": False,
                "retried": True,
            }

    return {
        "status": "ABSTAINED",
        "abstained": True,
        "sku": None,
        "price": None,
        "reason": f"证据不足已选择性拒答（原因码: {reason}），请补充商品型号或具体品类",
        "field_conflict_fixed": False,
        "retried": allow_retry,
    }


# ---------------------------------------------------------------------------
# 2. FOPL Forward Chaining + ProofTree + Set-of-Support Pruning (Report 2)
# ---------------------------------------------------------------------------
class Rule:
    def __init__(
        self,
        rule_id: str,
        premises: List[str],
        conclusion: str,
        priority: int = 10,
        is_terminal: bool = False,
        description: str = "",
    ) -> None:
        self.rule_id = rule_id
        self.premises = premises
        self.conclusion = conclusion
        self.priority = priority
        self.is_terminal = is_terminal
        self.description = description


def build_aftersales_rules(filler_count: int = 0) -> List[Rule]:
    rules = [
        Rule("RULE-BL-001", ["Blacklisted"], "HardReject", priority=100, is_terminal=True, description="黑名单一票否决"),
        Rule("RULE-OP-001", ["Opened"], "ReturnRejectedOpened", priority=95, is_terminal=False, description="已拆封拒绝无理由退货"),
        Rule("RULE-RET-001", ["Delivered", "Within168", "Unopened"], "ReturnEligible", priority=50, description="签收168h内且未拆封可退货"),
        Rule("RULE-INS-001", ["ReturnEligible", "HasInsurance"], "FreeReturnShipping", priority=40, description="符合退货且含运费险免运费"),
        Rule("RULE-ARB-001", ["Delivered", "MicroOverdue", "Unopened"], "EscalateToArbitration", priority=45, description="微超期(168-216h)且未拆封进入双轨仲裁"),
        Rule("RULE-EXP-001", ["Delivered", "HardExpired"], "HardRejectExpired", priority=90, is_terminal=False, description="超期超过216h拒绝常规退货"),
        Rule("RULE-PG-001", ["Within360", "PriceDropped"], "PriceGuaranteeEligible", priority=40, description="支付360h内降价可退差"),
    ]
    for i in range(filler_count):
        rules.append(Rule(f"RULE-FILL-{i:04d}", [f"AuxCondA_{i}", f"AuxCondB_{i}"], f"AuxOut_{i}", priority=10))
    return rules


def forward_chain_baseline(rules: List[Rule], facts: set[str]) -> Tuple[set[str], int, List[Dict[str, Any]], float]:
    t0 = time.perf_counter()
    wm = set(facts)
    scans = 0
    proof: List[Dict[str, Any]] = []
    changed = True
    while changed:
        changed = False
        for r in rules:
            scans += 1
            if r.conclusion not in wm and all(p in wm for p in r.premises):
                wm.add(r.conclusion)
                proof.append({"rule_id": r.rule_id, "premises": r.premises, "conclusion": r.conclusion, "desc": r.description})
                changed = True
    return wm, scans, proof, (time.perf_counter() - t0) * 1e6


def forward_chain_sos_pruned(rules: List[Rule], facts: set[str]) -> Tuple[set[str], int, List[Dict[str, Any]], float]:
    """Set-of-Support agenda + high-priority short-circuit pruning."""
    t0 = time.perf_counter()
    wm = set(facts)
    proof: List[Dict[str, Any]] = []
    steps = 0

    # 1. Terminal high-priority check (fast short-circuit)
    high_pri = sorted([r for r in rules if r.priority >= 90], key=lambda x: x.priority, reverse=True)
    for r in high_pri:
        steps += 1
        if r.conclusion not in wm and all(p in wm for p in r.premises):
            wm.add(r.conclusion)
            proof.append({"rule_id": r.rule_id, "premises": r.premises, "conclusion": r.conclusion, "desc": r.description})
            if r.is_terminal:
                return wm, steps, proof, (time.perf_counter() - t0) * 1e6

    # 2. Inverted predicate index
    dep_index: Dict[str, List[Rule]] = {}
    for r in rules:
        if r.priority >= 90:
            continue
        for p in r.premises:
            dep_index.setdefault(p, []).append(r)

    agenda = list(wm)
    while agenda:
        f = agenda.pop(0)
        for r in dep_index.get(f, []):
            steps += 1
            if r.conclusion not in wm and all(p in wm for p in r.premises):
                wm.add(r.conclusion)
                agenda.append(r.conclusion)
                proof.append({"rule_id": r.rule_id, "premises": r.premises, "conclusion": r.conclusion, "desc": r.description})
    return wm, steps, proof, (time.perf_counter() - t0) * 1e6


# ---------------------------------------------------------------------------
# 3. D-S Evidence Theory: Classic Dempster vs Murphy Correction (Report 2)
# ---------------------------------------------------------------------------
def dempster_combine(m1: Dict[str, float], m2: Dict[str, float]) -> Tuple[Dict[str, float], float]:
    """Classic Dempster orthogonal sum over singleton frame {B, S, L}."""
    keys = ("B", "S", "L")
    conflict = 0.0
    unnorm: Dict[str, float] = {k: 0.0 for k in keys}
    for k1, v1 in m1.items():
        for k2, v2 in m2.items():
            if k1 == k2:
                unnorm[k1] += v1 * v2
            else:
                conflict += v1 * v2
    denom = max(1e-12, 1.0 - conflict)
    out = {k: round(unnorm[k] / denom, 6) for k in keys}
    return out, round(conflict, 6)


def murphy_combine(mass_list: List[Dict[str, float]]) -> Dict[str, float]:
    """Murphy weighted-average correction eliminating Zadeh paradox."""
    if not mass_list:
        return {"B": 0.0, "S": 0.0, "L": 0.0}
    n = len(mass_list)
    keys = ("B", "S", "L")
    avg_m = {k: sum(m.get(k, 0.0) for m in mass_list) / n for k in keys}
    res = dict(avg_m)
    for _ in range(n - 1):
        res, _ = dempster_combine(res, avg_m)
    return res


def build_evidence_masses(evidence: Dict[str, Any]) -> Tuple[List[Dict[str, float]], bool]:
    if evidence.get("zadeh_extreme"):
        # Canonical extreme conflict K=0.9999 test case (Zadeh 1979 / Report 2 Table 3)
        m1 = {"B": 0.01, "S": 0.0, "L": 0.99}
        m2 = {"B": 0.01, "S": 0.99, "L": 0.0}
        return [m1, m2], True

    g = float(evidence.get("sensor_g", 0.15))
    cv = float(evidence.get("cv_defect", 0.05))
    rk = float(evidence.get("risk_score", 0.10))

    # Sensor -> logistics responsibility
    m_sensor = {"L": min(0.95, 0.05 + g * 0.9), "S": 0.05, "B": 0.05}
    s = sum(m_sensor.values())
    m_sensor = {k: v / s for k, v in m_sensor.items()}

    # CV defect -> seller responsibility
    m_cv = {"S": min(0.95, 0.05 + cv * 0.9), "L": 0.05, "B": 0.05}
    s = sum(m_cv.values())
    m_cv = {k: v / s for k, v in m_cv.items()}

    # Risk control -> buyer responsibility
    m_risk = {"B": min(0.92, 0.05 + rk * 0.87), "S": 0.08, "L": 0.08}
    s = sum(m_risk.values())
    m_risk = {k: v / s for k, v in m_risk.items()}

    return [m_sensor, m_cv, m_risk], False


# ---------------------------------------------------------------------------
# 4. Mamdani Fuzzy Reasoning with Discrete COG Defuzzification (Report 2)
# ---------------------------------------------------------------------------
def _tri_mf(x: float, a: float, b: float, c: float) -> float:
    if x <= a or x >= c:
        return 0.0
    if x == b:
        return 1.0
    if x < b:
        return (x - a) / max(1e-9, b - a)
    return (c - x) / max(1e-9, c - b)


def _trap_mf(x: float, a: float, b: float, c: float, d: float) -> float:
    if x <= a or x >= d:
        return 0.0
    if b <= x <= c:
        return 1.0
    if x < b:
        return (x - a) / max(1e-9, b - a)
    return (d - x) / max(1e-9, d - c)


def mamdani_care_voucher(overdue_hours: float, credit: float, grid_n: int = 200) -> Dict[str, Any]:
    """Compute flexible care voucher (0..50 RMB) via Mamdani COG defuzzification."""
    oh = max(0.0, min(48.0, overdue_hours))
    cr = max(60.0, min(100.0, credit))

    # Input memberships
    mu_oh = {
        "minimal": _trap_mf(oh, 0.0, 0.0, 10.0, 18.0),
        "moderate": _tri_mf(oh, 12.0, 24.0, 36.0),
        "severe": _trap_mf(oh, 30.0, 38.0, 48.0, 48.0),
    }
    mu_cr = {
        "fair": _tri_mf(cr, 60.0, 68.0, 78.0),
        "good": _tri_mf(cr, 72.0, 82.0, 92.0),
        "excellent": _trap_mf(cr, 86.0, 92.0, 100.0, 100.0),
    }

    # 3x3 rule matrix matching Report 2 Table 1
    rule_matrix = {
        ("minimal", "fair"): "medium",
        ("minimal", "good"): "generous",
        ("minimal", "excellent"): "generous",
        ("moderate", "fair"): "low",
        ("moderate", "good"): "medium",
        ("moderate", "excellent"): "generous",
        ("severe", "fair"): "low",
        ("severe", "good"): "low",
        ("severe", "excellent"): "medium",
    }

    alphas = {"low": 0.0, "medium": 0.0, "generous": 0.0}
    for (k_oh, k_cr), out_lbl in rule_matrix.items():
        strength = min(mu_oh[k_oh], mu_cr[k_cr])
        if strength > alphas[out_lbl]:
            alphas[out_lbl] = strength

    # Output fuzzy sets over [0, 50]
    num = 0.0
    den = 0.0
    dz = 50.0 / grid_n
    for i in range(grid_n + 1):
        z = i * dz
        m_low = min(alphas["low"], _tri_mf(z, 0.0, 7.5, 15.0))
        m_med = min(alphas["medium"], _tri_mf(z, 10.0, 22.5, 35.0))
        m_gen = min(alphas["generous"], _tri_mf(z, 25.0, 42.0, 50.0))
        agg = max(m_low, m_med, m_gen)
        num += z * agg
        den += agg

    voucher = round(num / den, 2) if den > 1e-9 else 0.0
    return {
        "voucher_rmb": voucher,
        "overdue_hours": round(oh, 2),
        "buyer_credit": cr,
        "rule_strengths": {k: round(v, 4) for k, v in alphas.items()},
    }


# ---------------------------------------------------------------------------
# 5. Unified Dual-Track Hybrid Arbitrator
# ---------------------------------------------------------------------------
DEFAULT_REF_TIME = datetime.fromisoformat("2026-10-08T12:00:00+08:00")


def arbitrate_order(
    order: Dict[str, Any],
    sku: Dict[str, Any],
    ref_time: datetime = DEFAULT_REF_TIME,
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    signed_at = datetime.fromisoformat(order["signed_at"])
    paid_at = datetime.fromisoformat(order["paid_at"])
    signed_h = (ref_time - signed_at).total_seconds() / 3600.0
    paid_h = (ref_time - paid_at).total_seconds() / 3600.0
    price_paid = float(order["price_paid"])
    price_cur = float(sku["final_price"])
    refund_diff = round(max(0.0, price_paid - price_cur), 2)

    facts: set[str] = set()
    if order.get("status") == "signed":
        facts.add("Delivered")
    if signed_h <= 168.0:
        facts.add("Within168")
    elif signed_h <= 216.0:
        facts.add("MicroOverdue")
    else:
        facts.add("HardExpired")
    if order.get("is_opened"):
        facts.add("Opened")
    else:
        facts.add("Unopened")
    if order.get("has_insurance"):
        facts.add("HasInsurance")
    if order.get("blacklisted"):
        facts.add("Blacklisted")
    if paid_h <= 360.0:
        facts.add("Within360")
    if price_paid > price_cur:
        facts.add("PriceDropped")

    rules = build_aftersales_rules(filler_count=0)
    derived, steps, proof, _ = forward_chain_sos_pruned(rules, facts)

    masses, is_zadeh = build_evidence_masses(order.get("evidence", {}))
    classic_res = masses[0]
    conflict_k = 0.0
    for m_next in masses[1:]:
        classic_res, k_step = dempster_combine(classic_res, m_next)
        conflict_k = max(conflict_k, k_step)
    murphy_res = murphy_combine(masses)

    overdue_h = max(0.0, signed_h - 168.0)
    fuzzy = mamdani_care_voucher(overdue_h, float(order.get("buyer_credit", 80))) if "EscalateToArbitration" in derived else None

    if "HardReject" in derived:
        verdict = "HARD_REJECT_BLACKLIST"
        verdict_zh = "硬门禁熔断拒退（命中黑名单）"
    elif "ReturnEligible" in derived:
        verdict = "ELIGIBLE_RETURN"
        verdict_zh = "符合 7 天无理由退货" + ("（免运费险）" if "FreeReturnShipping" in derived else "")
    elif "ReturnRejectedOpened" in derived:
        verdict = "REJECTED_OPENED"
        verdict_zh = "退货驳回（商品已拆封）"
    elif "EscalateToArbitration" in derived:
        verdict = "SPECIAL_APPROVED"
        verdict_zh = f"双轨特批通过（微超期 {overdue_h:.1f}h，关怀券 ¥{fuzzy['voucher_rmb']:.2f}）"
    else:
        verdict = "HARD_REJECT_EXPIRED"
        verdict_zh = f"超期拒退（已签收 {signed_h:.1f}h > 216h）"

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

    return {
        "order_id": order["order_id"],
        "sku_id": sku["sku_id"],
        "sku_title": sku["title"],
        "signed_hours": round(signed_h, 2),
        "paid_hours": round(paid_h, 2),
        "price_paid": price_paid,
        "current_price": price_cur,
        "price_guarantee_eligible": "PriceGuaranteeEligible" in derived,
        "price_guarantee_refund": refund_diff if "PriceGuaranteeEligible" in derived else 0.0,
        "verdict": verdict,
        "verdict_zh": verdict_zh,
        "facts": sorted(facts),
        "derived_facts": sorted(derived - facts),
        "proof_tree": proof,
        "rule_steps": steps,
        "ds_evidence": {
            "is_zadeh_extreme": is_zadeh,
            "conflict_factor_k": conflict_k,
            "classic_dempster": {k: round(v, 4) for k, v in classic_res.items()},
            "murphy_corrected": {k: round(v, 4) for k, v in murphy_res.items()},
        },
        "fuzzy_compensation": fuzzy,
        "latency_ms": latency_ms,
    }
