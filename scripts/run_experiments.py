# -*- coding: utf-8 -*-
"""Run all reproducible Track C benchmark experiments and save results/experiment_results.json."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from core.bilingual_retriever import HybridBilingualRetriever
from core.data_loader import HuiGouDataBundle, load_json
from core.feature_calibrator import FeatureDistributionCalibrator
from core.kg_reasoner import (
    DEFAULT_MANUAL_WEIGHTS,
    KnowledgeGraph,
    LogisticPathClassifier,
    optimize_astar_ga,
    search_astar,
    search_bfs,
    search_mcts,
)
from core.verifier_arbitrator import (
    arbitrate_order,
    build_aftersales_rules,
    build_evidence_masses,
    dempster_combine,
    forward_chain_baseline,
    forward_chain_sos_pruned,
    mamdani_care_voucher,
    murphy_combine,
    verify_and_revise_quote,
)


def run_exp1_lowres_rag(bundle: HuiGouDataBundle) -> Dict[str, Any]:
    qa = load_json("lowres_qa_benchmark.json")
    questions: List[Dict[str, Any]] = qa["paired_questions"]
    sku_map = bundle.sku_map

    # Compare 3-gram encoder (Report 5 baseline) vs 3-gram+2-gram hybrid encoder (Track C upgrade)
    ret_3g = HybridBilingualRetriever(bundle.catalog, bundle.lexicon, use_bigrams=False)
    ret_23g = HybridBilingualRetriever(bundle.catalog, bundle.lexicon, use_bigrams=True)

    def eval_retriever(ret: HybridBilingualRetriever, label: str, strict_brand: bool = False, min_margin: float = 0.0) -> Dict[str, Any]:
        stats = {
            "mono": {"ok": 0, "wrong": 0, "abstain": 0},
            "rerank": {"ok": 0, "wrong": 0, "abstain": 0, "top1_hit": 0, "recall_k": 0},
            "rerank_verify": {"ok": 0, "wrong": 0, "abstain": 0},
            "rerank_verify_retry": {"ok": 0, "wrong": 0, "abstain": 0, "retried_saved": 0},
        }
        by_expr = {
            "base": {
                "mono": {"ok": 0, "wrong": 0, "abstain": 0},
                "rerank": {"ok": 0, "wrong": 0, "abstain": 0},
                "rerank_verify": {"ok": 0, "wrong": 0, "abstain": 0},
                "rerank_verify_retry": {"ok": 0, "wrong": 0, "abstain": 0},
            },
            "paraphrase": {
                "mono": {"ok": 0, "wrong": 0, "abstain": 0},
                "rerank": {"ok": 0, "wrong": 0, "abstain": 0},
                "rerank_verify": {"ok": 0, "wrong": 0, "abstain": 0},
                "rerank_verify_retry": {"ok": 0, "wrong": 0, "abstain": 0},
            },
        }
        verified_sku_pairs: List[Dict[str, Any]] = []

        # Multi-SKU vs Single-SKU brand breakdown
        brand_counts: Dict[str, int] = {}
        for s in bundle.catalog:
            brand_counts[s["brand"]] = brand_counts.get(s["brand"], 0) + 1
        multi_mono_ok = 0
        multi_rerank_ok = 0
        multi_total = 0
        single_mono_ok = 0
        single_rerank_ok = 0
        single_total = 0

        for q in questions:
            et = q["expression_type"]
            field = q["target_field"]
            gold = float(q["gold_price"])
            cands = ret.initial_brand_recall(q["brand"], top_k=3, strict_brand=strict_brand)
            mono_top = cands[0]
            mono_ok = abs(float(mono_top[field]) - gold) < 1e-6
            stats["mono"]["ok" if mono_ok else "wrong"] += 1
            by_expr[et]["mono"]["ok" if mono_ok else "wrong"] += 1

            is_multi = brand_counts[q["brand"]] > 1
            if is_multi:
                multi_total += 1
                if mono_ok:
                    multi_mono_ok += 1
            else:
                single_total += 1
                if mono_ok:
                    single_mono_ok += 1

            logits, _ = ret.score_subcategories(q["phrase"])
            reranked = ret.rerank_candidates(cands, logits)
            top = reranked[0]
            rk_ok = abs(float(top[field]) - gold) < 1e-6
            stats["rerank"]["ok" if rk_ok else "wrong"] += 1
            by_expr[et]["rerank"]["ok" if rk_ok else "wrong"] += 1
            if top["sku_id"] == q["target_sku"]:
                stats["rerank"]["top1_hit"] += 1
            if any(c["sku_id"] == q["target_sku"] for c in cands):
                stats["rerank"]["recall_k"] += 1

            if is_multi and rk_ok:
                multi_rerank_ok += 1
            if not is_multi and rk_ok:
                single_rerank_ok += 1

            # Verify only (no retry)
            v_only = verify_and_revise_quote(
                q["brand"], logits, ret.subcat_ids, top, field, float(top[field]), bundle.catalog, allow_retry=False, min_margin=min_margin
            )
            if v_only["abstained"]:
                stats["rerank_verify"]["abstain"] += 1
                by_expr[et]["rerank_verify"]["abstain"] += 1
            elif abs(float(v_only["price"]) - gold) < 1e-6:
                stats["rerank_verify"]["ok"] += 1
                by_expr[et]["rerank_verify"]["ok"] += 1
            else:
                stats["rerank_verify"]["wrong"] += 1
                by_expr[et]["rerank_verify"]["wrong"] += 1

            # Verify + single retry
            v_ret = verify_and_revise_quote(
                q["brand"], logits, ret.subcat_ids, top, field, float(top[field]), bundle.catalog, allow_retry=True, min_margin=min_margin
            )
            if v_ret["abstained"]:
                stats["rerank_verify_retry"]["abstain"] += 1
                by_expr[et]["rerank_verify_retry"]["abstain"] += 1
            elif abs(float(v_ret["price"]) - gold) < 1e-6:
                stats["rerank_verify_retry"]["ok"] += 1
                by_expr[et]["rerank_verify_retry"]["ok"] += 1
                if v_ret["retried"]:
                    stats["rerank_verify_retry"]["retried_saved"] += 1
                verified_sku_pairs.append({"sku": v_ret["sku"], "field": field, "brand": q["brand"], "logits": logits})
            else:
                stats["rerank_verify_retry"]["wrong"] += 1
                by_expr[et]["rerank_verify_retry"]["wrong"] += 1

        # Field-swap stress test on all verified items
        swap_detected = 0
        swap_fixed = 0
        for item in verified_sku_pairs:
            s = item["sku"]
            f = item["field"]
            wrong_f = "original_price" if f == "final_price" else "final_price"
            chk = verify_and_revise_quote(
                item["brand"], item["logits"], ret.subcat_ids, s, f, float(s[wrong_f]), bundle.catalog, allow_retry=False, min_margin=min_margin
            )
            if chk["field_conflict_fixed"]:
                swap_detected += 1
                if abs(float(chk["price"]) - float(s[f])) < 1e-6:
                    swap_fixed += 1

        # Recall / Top-1 vs candidate pool size K
        k_curve = []
        for k_val in [1, 2, 3, 4, 5, len(bundle.catalog)]:
            rec_cnt = 0
            hit_cnt = 0
            for q in questions:
                cands = ret.initial_brand_recall(q["brand"], top_k=k_val, strict_brand=False)
                if any(c["sku_id"] == q["target_sku"] for c in cands):
                    rec_cnt += 1
                logits, _ = ret.score_subcategories(q["phrase"])
                rk = ret.rerank_candidates(cands, logits)
                if rk[0]["sku_id"] == q["target_sku"]:
                    hit_cnt += 1
            k_curve.append(
                {
                    "k": "全部(60)" if k_val == len(bundle.catalog) else str(k_val),
                    "k_num": k_val,
                    "recall_count": rec_cnt,
                    "recall_rate": round(rec_cnt / len(questions), 4),
                    "top1_count": hit_cnt,
                    "top1_rate": round(hit_cnt / len(questions), 4),
                }
            )

        # Cost threshold lambda where verify+retry beats raw rerank (abstain cost=1, wrong cost=lambda)
        rr_wrong = stats["rerank"]["wrong"]
        vr_abstain = stats["rerank_verify_retry"]["abstain"]
        breakeven_lambda = round(vr_abstain / rr_wrong, 2) if rr_wrong > 0 else None

        n_q = len(questions)
        return {
            "label": label,
            "total_questions": n_q,
            "vocab_dim": ret.encoder.dim_in,
            "param_count": ret.encoder.param_count(),
            "loss_history": ret.encoder.loss_history,
            "overall": {
                k: {
                    **v,
                    "acc": round(v["ok"] / n_q, 4),
                    "error_rate": round(v["wrong"] / n_q, 4),
                    "abstain_rate": round(v["abstain"] / n_q, 4),
                }
                for k, v in stats.items()
            },
            "by_expression": by_expr,
            "brand_breakdown": {
                "multi_sku_total": multi_total,
                "multi_sku_mono_ok": multi_mono_ok,
                "multi_sku_rerank_ok": multi_rerank_ok,
                "single_sku_total": single_total,
                "single_sku_mono_ok": single_mono_ok,
                "single_sku_rerank_ok": single_rerank_ok,
            },
            "field_swap_test": {
                "tested": len(verified_sku_pairs),
                "detected": swap_detected,
                "fixed": swap_fixed,
                "fix_rate": round(swap_fixed / max(1, len(verified_sku_pairs)), 4),
            },
            "k_curve": k_curve,
            "breakeven_lambda": breakeven_lambda,
        }

    return {
        "encoder_3g": eval_retriever(ret_3g, "3-gram 对比编码器（盲凑Top-3基线）", strict_brand=False, min_margin=0.0),
        "encoder_23g": eval_retriever(ret_23g, "2+3-gram + 品牌约束 + 置信裕度门禁（本文）", strict_brand=True, min_margin=0.65),
    }


def run_exp2_calibration(bundle: HuiGouDataBundle) -> Dict[str, Any]:
    qa = load_json("lowres_qa_benchmark.json")
    noisy_qs = qa["noisy_questions"]
    ret_3g = HybridBilingualRetriever(bundle.catalog, bundle.lexicon, use_bigrams=False)
    ret_23g = HybridBilingualRetriever(bundle.catalog, bundle.lexicon, use_bigrams=True)

    def eval_cal(ret: HybridBilingualRetriever, name: str) -> Dict[str, Any]:
        base_protos = ret.encoder.class_prototypes(ret.train_pairs)
        cal = FeatureDistributionCalibrator(ret.subcat_ids, base_protos)
        clean_vecs = [(sc, ret.score_subcategories(sw)[0]) for sw, sc in ret.train_pairs]
        noisy_vecs = [(q["target_subcat"], ret.score_subcategories(q["phrase"])[0]) for q in noisy_qs]
        noisy_only = [(q["target_subcat"], ret.score_subcategories(q["phrase"])[0]) for q in noisy_qs if q["expression_type"] == "noisy"]
        ood_only = [(q["target_subcat"], ret.score_subcategories(q["phrase"])[0]) for q in noisy_qs if q["expression_type"] == "ood"]

        return {
            "encoder": name,
            "vocab_dim": ret.encoder.dim_in,
            "all_drift": {
                "uncalibrated": cal.evaluate_drift_metrics(clean_vecs, noisy_vecs, use_calibration=False, use_update=False),
                "shrinkage_calibrated": cal.evaluate_drift_metrics(clean_vecs, noisy_vecs, use_calibration=True, use_update=False),
                "calibrated_plus_update": cal.evaluate_drift_metrics(clean_vecs, noisy_vecs, use_calibration=True, use_update=True),
            },
            "typo_noise": {
                "uncalibrated": cal.evaluate_drift_metrics(clean_vecs, noisy_only, use_calibration=False, use_update=False),
                "shrinkage_calibrated": cal.evaluate_drift_metrics(clean_vecs, noisy_only, use_calibration=True, use_update=False),
                "calibrated_plus_update": cal.evaluate_drift_metrics(clean_vecs, noisy_only, use_calibration=True, use_update=True),
            },
            "ood_paraphrase": {
                "uncalibrated": cal.evaluate_drift_metrics(clean_vecs, ood_only, use_calibration=False, use_update=False),
                "shrinkage_calibrated": cal.evaluate_drift_metrics(clean_vecs, ood_only, use_calibration=True, use_update=False),
                "calibrated_plus_update": cal.evaluate_drift_metrics(clean_vecs, ood_only, use_calibration=True, use_update=True),
            },
        }

    return {
        "noisy_total": len(noisy_qs),
        "encoder_3g": eval_cal(ret_3g, "3-gram"),
        "encoder_23g": eval_cal(ret_23g, "2+3-gram"),
    }


def run_exp3_multihop_kg(bundle: HuiGouDataBundle) -> Dict[str, Any]:
    mh = load_json("multihop_qa_benchmark.json")
    kg = KnowledgeGraph(bundle)
    train_qs = [q for q in mh["questions"] if q["split"] == "train"]
    val_qs = [q for q in mh["questions"] if q["split"] == "val"]
    test_qs = [q for q in mh["questions"] if q["split"] == "test"]

    ga_res = optimize_astar_ga(kg, val_qs, pop_size=14, generations=12, seed=2026)
    clf = LogisticPathClassifier()
    clf.fit(kg, train_qs, epochs=110)

    def summarize(name: str, results: List[Dict[str, Any]]) -> Dict[str, Any]:
        n = len(results)
        ok_res = [r for r in results if r["correct"]]
        total_exp = sum(r["expansions"] for r in results)
        total_red = sum(r["redundant"] for r in results)
        by_hop: Dict[str, Dict[str, Any]] = {}
        for h in (2, 3, 4):
            sub = [r for q, r in zip(test_qs, results) if q["hops"] == h]
            if sub:
                by_hop[str(h)] = {
                    "total": len(sub),
                    "correct": sum(1 for r in sub if r["correct"]),
                    "acc": round(sum(1 for r in sub if r["correct"]) / len(sub), 4),
                    "avg_exp": round(sum(r["expansions"] for r in sub) / len(sub), 2),
                }
        return {
            "strategy": name,
            "total": n,
            "correct": len(ok_res),
            "accuracy": round(len(ok_res) / max(1, n), 4),
            "avg_expansions": round(total_exp / max(1, n), 2),
            "avg_success_hops": round(sum(r["hops"] for r in ok_res) / max(1, len(ok_res)), 2),
            "redundant_ratio": round(total_red / max(1, total_exp), 4),
            "avg_latency_ms": round(sum(r["latency_ms"] for r in results) / max(1, n), 3),
            "by_hop": by_hop,
        }

    strategies = [
        summarize("BFS", [search_bfs(kg, q) for q in test_qs]),
        summarize("固定 A*", [search_astar(kg, q, weights=DEFAULT_MANUAL_WEIGHTS) for q in test_qs]),
        summarize("固定 A* + 分类器", [search_astar(kg, q, weights=DEFAULT_MANUAL_WEIGHTS, classifier=clf) for q in test_qs]),
        summarize("遗传调参 A*", [search_astar(kg, q, weights=ga_res["best_weights"]) for q in test_qs]),
        summarize("遗传 A* + 分类器", [search_astar(kg, q, weights=ga_res["best_weights"], classifier=clf) for q in test_qs]),
        summarize("MCTS (120次)", [search_mcts(kg, q, simulations=120, seed=42) for q in test_qs]),
        summarize("MCTS (350次)", [search_mcts(kg, q, simulations=350, seed=42) for q in test_qs]),
    ]

    # Fault injection demo on a canonical 4-hop question
    q4 = next(q for q in mh["questions"] if q["hops"] == 4)
    normal_4hop = search_astar(kg, q4, weights=ga_res["best_weights"], max_expansions=450, fault_injection=False, algo_name="GA A* (正常)")
    fault_4hop = search_astar(kg, q4, weights=ga_res["best_weights"], max_expansions=18, fault_injection=True, algo_name="GA A* (故障注入)")

    return {
        "kg_stats": kg.stats(),
        "dataset_splits": mh["splits"],
        "hop_distribution": mh["hop_distribution"],
        "test_count": len(test_qs),
        "manual_weights": DEFAULT_MANUAL_WEIGHTS,
        "ga_optimization": ga_res,
        "classifier_stats": {
            "pos_samples": clf.pos_count,
            "neg_samples": clf.neg_count,
            "weights": [round(x, 4) for x in clf.weights],
        },
        "strategies": strategies,
        "fault_injection_case": {
            "question_id": q4["id"],
            "question_zh": q4["question_zh"],
            "gold_value": q4["gold_value"],
            "normal": normal_4hop,
            "injected": fault_4hop,
        },
    }


def run_exp4_aftersales(bundle: HuiGouDataBundle) -> Dict[str, Any]:
    # 4a. Rule engine scaling ablation (SoS pruning vs baseline scan)
    facts_bl = {"Delivered", "Within168", "Unopened", "HasInsurance", "Blacklisted"}
    scaling = []
    for n_total in [10, 50, 100, 500, 1000]:
        rules = build_aftersales_rules(filler_count=max(0, n_total - 7))
        # Repeat 20x for stable timing
        bl_t_sum = 0.0
        pr_t_sum = 0.0
        for _ in range(20):
            wm_b, bl_scans, _, dt_b = forward_chain_baseline(rules, facts_bl)
            wm_p, pr_steps, _, dt_p = forward_chain_sos_pruned(rules, facts_bl)
            bl_t_sum += dt_b
            pr_t_sum += dt_p
        avg_bl_us = bl_t_sum / 20.0
        avg_pr_us = pr_t_sum / 20.0
        scaling.append(
            {
                "rule_count": len(rules),
                "baseline_scans": bl_scans,
                "pruned_steps": pr_steps,
                "compression_pct": round((1.0 - pr_steps / max(1, bl_scans)) * 100.0, 2),
                "baseline_us": round(avg_bl_us, 2),
                "pruned_us": round(avg_pr_us, 2),
                "speedup": round(avg_bl_us / max(1e-6, avg_pr_us), 2),
            }
        )

    # 4b. Zadeh paradox extreme conflict test (K=0.9999)
    masses, _ = build_evidence_masses({"zadeh_extreme": True})
    classic_res, k_val = dempster_combine(masses[0], masses[1])
    murphy_res = murphy_combine(masses)

    # 4c. Fuzzy care voucher grid samples
    fuzzy_samples = []
    for oh in [6, 12, 24, 36]:
        for cr in [70, 82, 94]:
            fuzzy_samples.append(mamdani_care_voucher(oh, cr))

    # 4d. Run all 10 orders through HybridArbitrator
    order_results = [arbitrate_order(o, bundle.sku_map[o["sku_id"]]) for o in bundle.orders]

    return {
        "rule_scaling": scaling,
        "zadeh_paradox": {
            "conflict_factor_k": k_val,
            "m1_sensor": masses[0],
            "m2_cv": masses[1],
            "classic_dempster": classic_res,
            "murphy_corrected": murphy_res,
        },
        "fuzzy_samples": fuzzy_samples,
        "order_arbitration_summary": {
            "total": len(order_results),
            "avg_latency_ms": round(sum(r["latency_ms"] for r in order_results) / len(order_results), 3),
            "verdicts": {
                r["order_id"]: {
                    "verdict": r["verdict"],
                    "verdict_zh": r["verdict_zh"],
                    "voucher": r["fuzzy_compensation"]["voucher_rmb"] if r["fuzzy_compensation"] else 0.0,
                    "latency_ms": r["latency_ms"],
                }
                for r in order_results
            },
        },
    }


def main() -> None:
    t0 = time.perf_counter()
    bundle = HuiGouDataBundle()
    results = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "catalog_summary": {
            "skus": len(bundle.catalog),
            "brands": len(bundle.brand_set()),
            "subcategories": len(bundle.subcat_map),
            "orders": len(bundle.orders),
            "rules": len(bundle.platform_rules),
        },
        "exp1_lowres_rag": run_exp1_lowres_rag(bundle),
        "exp2_calibration": run_exp2_calibration(bundle),
        "exp3_multihop_kg": run_exp3_multihop_kg(bundle),
        "exp4_aftersales": run_exp4_aftersales(bundle),
    }
    results["total_runtime_sec"] = round(time.perf_counter() - t0, 2)

    out_dir = ROOT / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "experiment_results.json"
    with out_path.open("w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"Done in {results['total_runtime_sec']}s -> {out_path}")
    print("Catalog:", results["catalog_summary"])
    for key in ("encoder_3g", "encoder_23g"):
        e1 = results["exp1_lowres_rag"][key]
        print(
            f"[Exp1 {key}] vocab={e1['vocab_dim']} | mono={e1['overall']['mono']['acc']*100:.2f}% "
            f"| rerank={e1['overall']['rerank']['acc']*100:.2f}% "
            f"| verify+retry={e1['overall']['rerank_verify_retry']['ok']}/{e1['total_questions']} "
            f"(err={e1['overall']['rerank_verify_retry']['wrong']}, abstain={e1['overall']['rerank_verify_retry']['abstain']})"
        )
    e2 = results["exp2_calibration"]["encoder_23g"]["all_drift"]
    print(
        f"[Exp2 2+3g drift] uncal={e2['uncalibrated']['accuracy']*100:.2f}% "
        f"| cal={e2['shrinkage_calibrated']['accuracy']*100:.2f}% "
        f"| cal+upd={e2['calibrated_plus_update']['accuracy']*100:.2f}%"
    )
    print(f"[Exp3 KG] {results['exp3_multihop_kg']['kg_stats']}")
    for s in results["exp3_multihop_kg"]["strategies"]:
        print(f"  - {s['strategy']}: acc={s['accuracy']*100:.2f}%, avg_exp={s['avg_expansions']}, red={s['redundant_ratio']*100:.2f}%")
    z = results["exp4_aftersales"]["zadeh_paradox"]
    print(f"[Exp4 Zadeh K={z['conflict_factor_k']}] classic={z['classic_dempster']} | murphy={z['murphy_corrected']}")


if __name__ == "__main__":
    main()
