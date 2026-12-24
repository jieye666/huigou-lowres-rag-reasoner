# -*- coding: utf-8 -*-
"""Feature distribution calibration & single-step confidence-gated prototype update.

Unifies Report 4 (小样本特征校准: base-NN mean shrinkage, diagonal variance scaling,
confidence-gated single-step transductive update) with Track C's low-resource query
distribution shift (paraphrase, typo/missing char, and code-switched expressions).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Tuple


def _vec_mean(vecs: List[List[float]]) -> List[float]:
    if not vecs:
        return []
    d = len(vecs[0])
    out = [0.0] * d
    for v in vecs:
        for i in range(d):
            out[i] += v[i]
    return [x / len(vecs) for x in out]


def _vec_var(vecs: List[List[float]], mean: Optional[List[float]] = None) -> List[float]:
    if not vecs:
        return []
    d = len(vecs[0])
    mu = mean if mean is not None else _vec_mean(vecs)
    out = [0.0] * d
    for v in vecs:
        for i in range(d):
            diff = v[i] - mu[i]
            out[i] += diff * diff
    return [x / max(1, len(vecs)) for x in out]


def cosine_sim(a: List[float], b: List[float]) -> float:
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return sum(x * y for x, y in zip(a, b)) / (na * nb)


def softmax(logits: List[float], temp: float = 10.0) -> List[float]:
    if not logits:
        return []
    scaled = [x * temp for x in logits]
    m = max(scaled)
    exps = [math.exp(x - m) for x in scaled]
    s = sum(exps)
    return [e / s for e in exps]


def l2_distance(a: List[float], b: List[float]) -> float:
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


class FeatureDistributionCalibrator:
    """Distribution calibration over low-resource projection vectors.

    Parameters mirror Report 4:
    - mean_alpha = 0.65 (retain 0.65 support mean + 0.35 top-2 base-class NN prior)
    - var_alpha = 0.75 (0.75 base variance + 0.25 support variance + eps)
    - eps = 0.01 (stability term preventing divide-by-zero on 1-shot support)
    - conf_threshold = 0.57 (temperature=10 softmax gate for transductive update)
    - update_weight = 0.25 (single-step prototype update blend weight)
    """

    def __init__(
        self,
        subcat_ids: List[str],
        base_prototypes: Dict[str, List[float]],
        mean_alpha: float = 0.65,
        var_alpha: float = 0.75,
        eps: float = 0.01,
        conf_threshold: float = 0.57,
        update_weight: float = 0.25,
        softmax_temp: float = 10.0,
    ) -> None:
        self.subcat_ids = list(subcat_ids)
        self.base_prototypes = {k: list(v) for k, v in base_prototypes.items()}
        self.mean_alpha = mean_alpha
        self.var_alpha = var_alpha
        self.eps = eps
        self.conf_threshold = conf_threshold
        self.update_weight = update_weight
        self.softmax_temp = softmax_temp

        # Compute base-class global diagonal variance across prototype vectors
        all_base = [self.base_prototypes[sc] for sc in self.subcat_ids]
        self.base_mean = _vec_mean(all_base)
        self.base_var = _vec_var(all_base, self.base_mean)

        # Calibrated prototypes per subcategory (initialized from base prototypes)
        self.calibrated_prototypes: Dict[str, List[float]] = {
            sc: list(self.base_prototypes[sc]) for sc in self.subcat_ids
        }
        self.scale_vec: List[float] = [math.sqrt(v + self.eps) for v in self.base_var]

    def calibrate_single_query(
        self,
        raw_logits: List[float],
        support_vectors: Optional[Dict[str, List[List[float]]]] = None,
    ) -> Dict[str, Any]:
        """Compute uncalibrated vs calibrated cosine scores over the 17 subcategory coordinates."""
        if support_vectors:
            # Build calibrated prototype using k=2 nearest base-class priors
            cal_protos: Dict[str, List[float]] = {}
            sup_vars: List[List[float]] = []
            for sc in self.subcat_ids:
                s_vecs = support_vectors.get(sc, [self.base_prototypes[sc]])
                mu_sup = _vec_mean(s_vecs)
                sup_vars.append(_vec_var(s_vecs, mu_sup))
                # 2 nearest neighbor base classes by MSE distance
                dists = [
                    (sum((a - b) ** 2 for a, b in zip(mu_sup, self.base_prototypes[other])), other)
                    for other in self.subcat_ids
                    if other != sc
                ]
                dists.sort(key=lambda x: x[0])
                nn_vecs = [self.base_prototypes[dists[0][1]], self.base_prototypes[dists[1][1]]]
                mu_nn = _vec_mean(nn_vecs)
                cal_protos[sc] = [
                    self.mean_alpha * a + (1.0 - self.mean_alpha) * b
                    for a, b in zip(mu_sup, mu_nn)
                ]
            avg_sup_var = _vec_var([v for vs in support_vectors.values() for v in vs])
            mixed_var = [
                self.var_alpha * bv + (1.0 - self.var_alpha) * sv + self.eps
                for bv, sv in zip(self.base_var, avg_sup_var)
            ]
        else:
            cal_protos = self.base_prototypes
            mixed_var = [bv + self.eps for bv in self.base_var]

        scales = [math.sqrt(v) for v in mixed_var]
        q_norm = sum(x * x for x in raw_logits)

        uncal_sims: Dict[str, float] = {}
        cal_sims: Dict[str, float] = {}
        scaled_q = [x / s for x, s in zip(raw_logits, scales)]

        for sc in self.subcat_ids:
            bp = self.base_prototypes[sc]
            cp = cal_protos[sc]
            uncal_sims[sc] = round(cosine_sim(raw_logits, bp), 4)
            scaled_p = [x / s for x, s in zip(cp, scales)]
            cal_sims[sc] = round(cosine_sim(scaled_q, scaled_p), 4)

        uncal_top = max(uncal_sims.items(), key=lambda kv: kv[1])
        cal_top = max(cal_sims.items(), key=lambda kv: kv[1])
        probs = softmax([cal_sims[sc] for sc in self.subcat_ids], temp=self.softmax_temp)
        max_prob = max(probs) if probs else 0.0

        # Measure feature drift distance against top base prototype
        drift = round(l2_distance(raw_logits, self.base_prototypes[cal_top[0]]), 4) if q_norm > 0 else 0.0

        return {
            "is_zero_vector": q_norm == 0.0,
            "uncalibrated_scores": uncal_sims,
            "calibrated_scores": cal_sims,
            "uncalibrated_top": {"subcategory": uncal_top[0], "score": uncal_top[1]},
            "calibrated_top": {"subcategory": cal_top[0], "score": cal_top[1]},
            "confidence": round(max_prob, 4),
            "passes_gate": max_prob >= self.conf_threshold and q_norm > 0.0,
            "drift_l2": drift,
        }

    def transductive_prototype_update(
        self,
        initial_protos: Dict[str, List[float]],
        query_vectors: List[List[float]],
    ) -> Tuple[Dict[str, List[float]], Dict[str, Any]]:
        """Single-step confidence-gated prototype update (Report 4 Eq. 3 & Section 4.4)."""
        d = len(self.subcat_ids)
        weighted_sum = {sc: [0.0] * d for sc in self.subcat_ids}
        mass = {sc: 0.0 for sc in self.subcat_ids}
        accepted_queries = 0

        for q in query_vectors:
            if sum(x * x for x in q) == 0.0:
                continue
            sims = [cosine_sim(q, initial_protos[sc]) for sc in self.subcat_ids]
            probs = softmax(sims, temp=self.softmax_temp)
            if max(probs) >= self.conf_threshold:
                accepted_queries += 1
                for sc, p in zip(self.subcat_ids, probs):
                    mass[sc] += p
                    ws = weighted_sum[sc]
                    for i in range(d):
                        ws[i] += p * q[i]

        updated: Dict[str, List[float]] = {}
        updated_classes = 0
        for sc in self.subcat_ids:
            if mass[sc] > 0.0:
                updated_classes += 1
                q_mean = [x / mass[sc] for x in weighted_sum[sc]]
                blend = self.update_weight * min(mass[sc], 1.0)
                updated[sc] = [
                    (1.0 - blend) * p0 + blend * qm
                    for p0, qm in zip(initial_protos[sc], q_mean)
                ]
            else:
                updated[sc] = list(initial_protos[sc])

        stats = {
            "total_queries": len(query_vectors),
            "accepted_queries": accepted_queries,
            "updated_classes": updated_classes,
            "conf_threshold": self.conf_threshold,
            "update_weight": self.update_weight,
        }
        return updated, stats

    def evaluate_drift_metrics(
        self,
        clean_vectors: List[Tuple[str, List[float]]],
        noisy_vectors: List[Tuple[str, List[float]]],
        use_calibration: bool = True,
        use_update: bool = False,
    ) -> Dict[str, Any]:
        """Measure accuracy & drift distance under clean vs noisy/paraphrase queries."""
        # Mean prototype from clean vectors (or base prototypes)
        init_protos: Dict[str, List[float]] = {}
        by_sc: Dict[str, List[List[float]]] = {}
        for sc, v in clean_vectors:
            by_sc.setdefault(sc, []).append(v)
        for sc in self.subcat_ids:
            init_protos[sc] = _vec_mean(by_sc[sc]) if sc in by_sc else list(self.base_prototypes[sc])

        # Apply base-NN shrinkage & diagonal variance scaling
        if use_calibration:
            cal_protos: Dict[str, List[float]] = {}
            for sc in self.subcat_ids:
                mu_sup = init_protos[sc]
                dists = [
                    (sum((a - b) ** 2 for a, b in zip(mu_sup, self.base_prototypes[other])), other)
                    for other in self.subcat_ids
                    if other != sc
                ]
                dists.sort(key=lambda x: x[0])
                mu_nn = _vec_mean([self.base_prototypes[dists[0][1]], self.base_prototypes[dists[1][1]]])
                cal_protos[sc] = [
                    self.mean_alpha * a + (1.0 - self.mean_alpha) * b
                    for a, b in zip(mu_sup, mu_nn)
                ]
            scales = [math.sqrt(v + self.eps) for v in self.base_var]
        else:
            cal_protos = init_protos
            scales = [1.0] * len(self.subcat_ids)

        update_stats = None
        if use_update:
            scaled_init = {sc: [x / s for x, s in zip(p, scales)] for sc, p in cal_protos.items()}
            scaled_qs = [[x / s for x, s in zip(v, scales)] for _, v in noisy_vectors]
            final_protos, update_stats = self.transductive_prototype_update(scaled_init, scaled_qs)
        else:
            final_protos = {sc: [x / s for x, s in zip(p, scales)] for sc, p in cal_protos.items()}

        correct = 0
        drifts = []
        conf_pass = 0
        for gold_sc, vec in noisy_vectors:
            if sum(x * x for x in vec) == 0.0:
                continue
            sv = [x / s for x, s in zip(vec, scales)]
            sims = {sc: cosine_sim(sv, final_protos[sc]) for sc in self.subcat_ids}
            pred_sc = max(sims.items(), key=lambda kv: kv[1])[0]
            probs = softmax([sims[sc] for sc in self.subcat_ids], temp=self.softmax_temp)
            if max(probs) >= self.conf_threshold:
                conf_pass += 1
            if pred_sc == gold_sc:
                correct += 1
            drifts.append(l2_distance(sv, final_protos[gold_sc]))

        total = len(noisy_vectors)
        return {
            "total": total,
            "correct": correct,
            "accuracy": round(correct / max(1, total), 4),
            "avg_drift_l2": round(sum(drifts) / max(1, len(drifts)), 4),
            "gate_accept_rate": round(conf_pass / max(1, total), 4),
            "update_stats": update_stats,
        }
