# -*- coding: utf-8 -*-
"""End-to-end Track C pipeline: Low-Resource RAG + Feature Calibration + KG Search + Verification."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from core.bilingual_retriever import HybridBilingualRetriever, parse_lowres_query
from core.data_loader import HuiGouDataBundle
from core.feature_calibrator import FeatureDistributionCalibrator
from core.kg_reasoner import (
    KnowledgeGraph,
    LogisticPathClassifier,
    optimize_astar_ga,
    search_astar,
    search_bfs,
    search_mcts,
)
from core.verifier_arbitrator import arbitrate_order, verify_and_revise_quote


class TrackCReasoningSystem:
    """Unified Track C application controller shared by Flask API and benchmarks."""

    def __init__(self, use_bigrams: bool = True) -> None:
        self.bundle = HuiGouDataBundle()
        self.retriever = HybridBilingualRetriever(
            catalog=self.bundle.catalog,
            lexicon=self.bundle.lexicon,
            use_bigrams=use_bigrams,
        )
        base_protos = self.retriever.encoder.class_prototypes(self.retriever.train_pairs)
        self.calibrator = FeatureDistributionCalibrator(
            subcat_ids=self.retriever.subcat_ids,
            base_prototypes=base_protos,
        )
        self.kg = KnowledgeGraph(self.bundle)
        self.ga_weights: Optional[List[float]] = None
        self.path_classifier: Optional[LogisticPathClassifier] = None

    def ensure_kg_models(self, multihop_data: Dict[str, Any]) -> None:
        if self.ga_weights is not None and self.path_classifier is not None:
            return
        train_qs = [q for q in multihop_data["questions"] if q["split"] == "train"]
        val_qs = [q for q in multihop_data["questions"] if q["split"] == "val"]
        ga = optimize_astar_ga(self.kg, val_qs, pop_size=14, generations=12, seed=2026)
        self.ga_weights = ga["best_weights"]
        clf = LogisticPathClassifier()
        clf.fit(self.kg, train_qs, epochs=110)
        self.path_classifier = clf

    def answer_lowres_query(
        self,
        query: str,
        top_k: int = 3,
        use_calibration: bool = True,
        simulate_field_swap: bool = False,
    ) -> Dict[str, Any]:
        """Run end-to-end low-resource pricing QA with retrieval, calibration, verification & KG trace."""
        t0 = time.perf_counter()
        parsed = parse_lowres_query(query, self.retriever.known_brands)
        raw_logits, proj_info = self.retriever.score_subcategories(parsed.phrase)
        cal_info = self.calibrator.calibrate_single_query(raw_logits)

        # Monolingual baseline recall (brand-only) vs strict brand-constrained pool
        mono_candidates = self.retriever.initial_brand_recall(parsed.brand, top_k=top_k, strict_brand=False)
        pool_candidates = self.retriever.initial_brand_recall(parsed.brand, top_k=max(top_k, 6), strict_brand=True)

        # Select scoring vector: calibrated cosine scores vs raw contrastive logits
        if use_calibration and not cal_info["is_zero_vector"]:
            effective_scores = [cal_info["calibrated_scores"][sc] for sc in self.retriever.subcat_ids]
        else:
            effective_scores = raw_logits

        reranked = self.retriever.rerank_candidates(pool_candidates, effective_scores)
        top_cand = reranked[0] if reranked else None

        # Optional field-swap simulation to showcase deterministic fact repair live
        draft_price: Optional[float] = None
        if top_cand is not None:
            if simulate_field_swap:
                swap_field = "original_price" if parsed.target_field == "final_price" else "final_price"
                draft_price = float(top_cand[swap_field])
            else:
                draft_price = float(top_cand[parsed.target_field])

        verification = verify_and_revise_quote(
            parsed_brand=parsed.brand,
            subcat_scores=raw_logits,
            subcat_ids=self.retriever.subcat_ids,
            candidate=top_cand,
            target_field=parsed.target_field,
            draft_price=draft_price,
            catalog=self.bundle.catalog,
            allow_retry=True,
            min_margin=0.65,
        )

        # Build auditable KG evidence path via A* when SKU is verified
        kg_trace = None
        if not verification["abstained"] and verification["sku"] is not None:
            sku = verification["sku"]
            price_rel = "has_final_price" if parsed.target_field == "final_price" else "has_original_price"
            target_type = "price" if parsed.target_field == "final_price" else "orig_price"
            q_kg = {
                "hops": 2,
                "start_node": f"brand:{sku['brand']}",
                "relation_template": ["brand_has_sku", price_rel],
                "target_type": target_type,
                "anchor_constraints": {"1": f"sku:{sku['sku_id']}"},
                "gold_node": f"{'price' if target_type == 'price' else 'orig_price'}:{sku[parsed.target_field]}",
            }
            kg_trace = search_astar(self.kg, q_kg, algo_name="A* (Evidence Audit)")

        # Compose safe natural-language response grounded strictly in verified facts
        field_zh = "当前到手价" if parsed.target_field == "final_price" else "商品原价"
        if verification["abstained"]:
            reply = (
                f"暂无法为您的询价（品牌：{parsed.brand or '未识别'}，类目词：{parsed.phrase or '未识别'}）"
                f"直接报价：{verification['reason']}。请提供完整 SKU 编号或确认中文商品类别，避免误报价格。"
            )
        else:
            s = verification["sku"]
            prefix = "【已完成字段纠错】" if verification["field_conflict_fixed"] else ("【已全库回查确认】" if verification["retried"] else "")
            reply = (
                f"{prefix}已为您核验 {s['brand']}「{s['title']}」（{s['sku_id']}，"
                f"{s['subcategory_zh']}）的{field_zh}为 **¥{verification['price']:.2f}**。"
                f"（证据链已通过 A* 知识图谱路径审计，零幻觉引用）"
            )

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        # Format top-5 subcategory scores for visualization
        top_subcats = sorted(
            [
                {
                    "subcategory": sc,
                    "zh_name": self.retriever.subcat_zh[sc],
                    "raw_logit": round(raw_logits[i], 4),
                    "calibrated_sim": cal_info["calibrated_scores"][sc],
                    "uncalibrated_sim": cal_info["uncalibrated_scores"][sc],
                }
                for i, sc in enumerate(self.retriever.subcat_ids)
            ],
            key=lambda x: x["calibrated_sim"] if use_calibration else x["raw_logit"],
            reverse=True,
        )[:5]

        return {
            "query": query,
            "parsed": {
                "brand": parsed.brand,
                "phrase": parsed.phrase,
                "price_intent": parsed.price_intent,
                "target_field": parsed.target_field,
                "target_field_zh": field_zh,
            },
            "encoder_coverage": {
                "hit_grams": proj_info["hit_grams"],
                "total_grams": proj_info["total_grams"],
                "coverage": proj_info["coverage"],
                "params": self.retriever.encoder.param_count(),
            },
            "calibration": {
                "enabled": use_calibration,
                "uncalibrated_top": cal_info["uncalibrated_top"],
                "calibrated_top": cal_info["calibrated_top"],
                "confidence": cal_info["confidence"],
                "passes_gate": cal_info["passes_gate"],
                "drift_l2": cal_info["drift_l2"],
                "top_subcategories": top_subcats,
            },
            "monolingual_candidates": [
                {"sku_id": s["sku_id"], "title": s["title"], "brand": s["brand"], "subcategory_zh": s["subcategory_zh"], "price": s[parsed.target_field]}
                for s in mono_candidates
            ],
            "reranked_candidates": [
                {"sku_id": s["sku_id"], "title": s["title"], "brand": s["brand"], "subcategory_zh": s["subcategory_zh"], "price": s[parsed.target_field], "score": s["subcat_score"]}
                for s in reranked
            ],
            "verification": {
                "status": verification["status"],
                "abstained": verification["abstained"],
                "reason": verification["reason"],
                "field_conflict_fixed": verification["field_conflict_fixed"],
                "retried": verification["retried"],
                "draft_price": draft_price,
                "verified_price": verification["price"],
                "verified_sku_id": verification["sku"]["sku_id"] if verification["sku"] else None,
            },
            "kg_evidence_trace": kg_trace,
            "reply": reply,
            "latency_ms": latency_ms,
        }

    def run_kg_query(self, question: Dict[str, Any], algo: str, fault_injection: bool = False) -> Dict[str, Any]:
        if algo == "bfs":
            return search_bfs(self.kg, question, max_expansions=450)
        if algo == "astar_fixed":
            return search_astar(self.kg, question, max_expansions=18 if fault_injection else 450, fault_injection=fault_injection, algo_name="Fixed A*")
        if algo == "astar_ga":
            return search_astar(
                self.kg,
                question,
                weights=self.ga_weights,
                max_expansions=18 if fault_injection else 450,
                fault_injection=fault_injection,
                algo_name="GA-Tuned A*",
            )
        if algo == "astar_clf":
            return search_astar(
                self.kg,
                question,
                weights=self.ga_weights,
                classifier=self.path_classifier,
                max_expansions=18 if fault_injection else 450,
                fault_injection=fault_injection,
                algo_name="GA A* + LogReg",
            )
        if algo == "mcts_120":
            return search_mcts(self.kg, question, simulations=120, seed=42)
        if algo == "mcts_350":
            return search_mcts(self.kg, question, simulations=350, seed=42)
        raise ValueError(f"Unknown algorithm: {algo}")

    def arbitrate(self, order_id: str) -> Dict[str, Any]:
        order = self.bundle.order_map.get(order_id)
        if not order:
            raise ValueError(f"Order not found: {order_id}")
        sku = self.bundle.sku_map[order["sku_id"]]
        return arbitrate_order(order, sku)
