# -*- coding: utf-8 -*-
"""Typed Knowledge Graph & multi-hop reasoning engine (BFS, A*, GA-A*, A*+LogReg, MCTS).

Integrates Report 3 faithfully:
- Builds typed directed KG from 60 SKUs, 17 subcategories, 3 parent categories,
  brands, spec records, 10 orders, and 3 platform rules.
- Excludes sample eligibility shortcut edges (`expected_sample_eligibility`) via expert rule!
- All search kernels share exact same state transition, cycle check, relation template,
  anchor constraint, and target-type acceptance contract.
- Supports optional Fault Injection (artificial high score on an irrelevant branch) to
  demonstrate how expert validation blocks baseless answers while surfacing budget risk.
"""

from __future__ import annotations

import heapq
import math
import random
import time
from typing import Any, Dict, List, Optional, Tuple


class KnowledgeGraph:
    """Typed directed knowledge graph with adjacency lists and blocked shortcut audit."""

    def __init__(self, bundle: Any) -> None:
        self.nodes: Dict[str, Dict[str, Any]] = {}
        self.adj: Dict[str, List[Tuple[str, str]]] = {}
        self.relations: set[str] = set()
        self.blocked_shortcut_edges: List[Dict[str, str]] = []
        self._edge_set: set[Tuple[str, str, str]] = set()
        self._build(bundle)

    def _add_node(self, node_id: str, node_type: str, label: str) -> None:
        if node_id not in self.nodes:
            self.nodes[node_id] = {"id": node_id, "type": node_type, "label": label}
            self.adj[node_id] = []

    def _add_edge(self, src: str, rel: str, dst: str) -> None:
        key = (src, rel, dst)
        if key not in self._edge_set:
            self._edge_set.add(key)
            self.relations.add(rel)
            self.adj[src].append((rel, dst))

    def _build(self, bundle: Any) -> None:
        subcat_meta = bundle.subcat_map
        parent_names = bundle.spec_registry["parent_categories"]

        # Parent categories
        for pid, pzh in parent_names.items():
            self._add_node(f"parent:{pid}", "parent_category", pzh)

        # Subcategories
        for sid, meta in subcat_meta.items():
            sn = f"subcat:{sid}"
            pn = f"parent:{meta['parent']}"
            self._add_node(sn, "subcategory", meta["zh_name"])
            self._add_edge(sn, "belongs_to_parent", pn)
            self._add_edge(pn, "parent_has_subcat", sn)

        # SKUs, brands, prices, stocks, specs
        for sku in bundle.catalog:
            sku_n = f"sku:{sku['sku_id']}"
            self._add_node(sku_n, "sku", f"{sku['sku_id']} {sku['title']}")

            brand_n = f"brand:{sku['brand']}"
            self._add_node(brand_n, "brand", sku["brand"])
            self._add_edge(sku_n, "has_brand", brand_n)
            self._add_edge(brand_n, "brand_has_sku", sku_n)

            subcat_n = f"subcat:{sku['subcategory']}"
            self._add_edge(sku_n, "belongs_to_subcat", subcat_n)
            self._add_edge(subcat_n, "subcat_has_sku", sku_n)

            fp_n = f"price:{sku['final_price']}"
            op_n = f"orig_price:{sku['original_price']}"
            self._add_node(fp_n, "price", f"¥{sku['final_price']:.1f}")
            self._add_node(op_n, "orig_price", f"¥{sku['original_price']:.1f}")
            self._add_edge(sku_n, "has_final_price", fp_n)
            self._add_edge(sku_n, "has_original_price", op_n)

            st_n = f"stock:{sku['stock']}"
            self._add_node(st_n, "stock", f"{sku['stock']}件")
            self._add_edge(sku_n, "has_stock", st_n)

            for spec_k, spec_v in sku["specs"].items():
                sp_n = f"spec:{sku['sku_id']}:{spec_k}"
                val_n = f"val:{spec_k}:{spec_v}"
                spec_zh = subcat_meta[sku["subcategory"]]["specs"].get(spec_k, {}).get("zh", spec_k)
                self._add_node(sp_n, "spec_record", f"{spec_zh}")
                self._add_node(val_n, "spec_value", str(spec_v))
                self._add_edge(sku_n, "has_spec", sp_n)
                self._add_edge(sp_n, "spec_value", val_n)

        # Platform rules
        for r in bundle.platform_rules:
            rn = f"rule:{r['rule_id']}"
            self._add_node(rn, "rule", r["name"])
            wn = f"window:{int(r['window_hours'])}"
            self._add_node(wn, "window", f"{int(r['window_hours'])}h")
            self._add_edge(rn, "rule_window", wn)
            an = f"anchor:{r['anchor_field']}"
            self._add_node(an, "anchor_field", r["anchor_field"])
            self._add_edge(rn, "rule_anchor", an)
            if r.get("depends_on"):
                self._add_edge(rn, "depends_on", f"rule:{r['depends_on']}")

        # Orders (explicitly excluding `expected_sample_eligibility` shortcut edges!)
        for o in bundle.orders:
            on = f"order:{o['order_id']}"
            self._add_node(on, "order", o["order_id"])
            self._add_edge(on, "ordered_sku", f"sku:{o['sku_id']}")
            st_n = f"order_status:{o['status']}"
            self._add_node(st_n, "order_status", o["status"])
            self._add_edge(on, "has_status", st_n)
            for rid in o.get("rules_ref", []):
                self._add_edge(on, "refs_rule", f"rule:{rid}")
            # Record blocked sample eligibility edge for safety audit transparency
            if o.get("expected_sample_eligibility"):
                self.blocked_shortcut_edges.append(
                    {
                        "src": on,
                        "rel": "expected_sample_eligibility",
                        "dst": f"sample_flag:{o['expected_sample_eligibility']}",
                    }
                )

        # Stable deterministic ordering of adjacency lists
        for nid in self.adj:
            self.adj[nid].sort(key=lambda pair: (pair[0], pair[1]))

    def stats(self) -> Dict[str, Any]:
        return {
            "num_nodes": len(self.nodes),
            "num_edges": len(self._edge_set),
            "num_relations": len(self.relations),
            "relations": sorted(self.relations),
            "blocked_shortcut_edges": len(self.blocked_shortcut_edges),
        }

    def neighbors(self, node_id: str) -> List[Tuple[str, str]]:
        return self.adj.get(node_id, [])


# 6-dim prefix features matching Report 3
DEFAULT_MANUAL_WEIGHTS = [0.18, 0.16, 0.22, 0.45, 0.08, 0.06]


def extract_prefix_features(
    kg: KnowledgeGraph,
    path_nodes: List[str],
    path_rels: List[str],
    q: Dict[str, Any],
) -> List[float]:
    target_hops = int(q["hops"])
    rel_tpl: List[str] = q["relation_template"]
    anchors: Dict[str, str] = q.get("anchor_constraints", {})
    d = len(path_rels)

    # 1. Exact position relation match ratio
    pos_hits = sum(1 for i, r in enumerate(path_rels) if i < len(rel_tpl) and r == rel_tpl[i])
    x1 = pos_hits / max(1, d) if d > 0 else 0.0
    # 2. Ratio of relations present anywhere in template
    tpl_set = set(rel_tpl)
    x2 = sum(1 for r in path_rels if r in tpl_set) / max(1, d) if d > 0 else 0.0
    # 3. Anchor consistency ratio across visited positions
    checked_anchors = 0
    matched_anchors = 0
    for k_str, expected_node in anchors.items():
        pos = int(k_str)
        if pos < len(path_nodes):
            checked_anchors += 1
            if path_nodes[pos] == expected_node:
                matched_anchors += 1
    x3 = (matched_anchors / checked_anchors) if checked_anchors > 0 else 1.0
    # 4. Target node type match indicator
    curr_type = kg.nodes[path_nodes[-1]]["type"]
    x4 = 1.0 if curr_type == q["target_type"] else 0.0
    # 5. Smoothed inverse out-degree
    deg = len(kg.neighbors(path_nodes[-1]))
    x5 = 1.0 / (1.0 + deg)
    # 6. Depth progress ratio
    x6 = d / max(1, target_hops)
    return [x1, x2, x3, x4, x5, x6]


def is_redundant_prefix(path_nodes: List[str], path_rels: List[str], q: Dict[str, Any]) -> bool:
    rel_tpl: List[str] = q["relation_template"]
    anchors: Dict[str, str] = q.get("anchor_constraints", {})
    for i, r in enumerate(path_rels):
        if i >= len(rel_tpl) or r != rel_tpl[i]:
            return True
    for k_str, expected_node in anchors.items():
        pos = int(k_str)
        if pos < len(path_nodes) and path_nodes[pos] != expected_node:
            return True
    return False


def is_valid_goal(kg: KnowledgeGraph, path_nodes: List[str], path_rels: List[str], q: Dict[str, Any]) -> bool:
    if len(path_rels) != int(q["hops"]):
        return False
    if path_rels != q["relation_template"]:
        return False
    for k_str, expected_node in q.get("anchor_constraints", {}).items():
        pos = int(k_str)
        if pos >= len(path_nodes) or path_nodes[pos] != expected_node:
            return False
    return kg.nodes[path_nodes[-1]]["type"] == q["target_type"]


def dot(w: List[float], x: List[float]) -> float:
    return sum(a * b for a, b in zip(w, x))


class LogisticPathClassifier:
    """Lightweight L2-regularized class-balanced logistic regression over 6-dim prefix features."""

    def __init__(self, weights: Optional[List[float]] = None, bias: float = 0.0) -> None:
        self.weights = list(weights) if weights is not None else [0.0] * 6
        self.bias = bias
        self.pos_count = 0
        self.neg_count = 0

    def predict_proba(self, x: List[float]) -> float:
        z = max(-20.0, min(20.0, dot(self.weights, x) + self.bias))
        return 1.0 / (1.0 + math.exp(-z))

    def fit(self, kg: KnowledgeGraph, train_questions: List[Dict[str, Any]], epochs: int = 110, lr: float = 0.45, l2: float = 0.01) -> None:
        samples: List[Tuple[List[float], int]] = []
        for q in train_questions:
            max_d = int(q["hops"])
            stack: List[Tuple[List[str], List[str]]] = [([q["start_node"]], [])]
            visited_cap = 0
            while stack and visited_cap < 80:
                nodes, rels = stack.pop()
                if len(rels) >= max_d:
                    continue
                for rel, nxt in kg.neighbors(nodes[-1]):
                    if nxt in nodes:
                        continue
                    nn = nodes + [nxt]
                    nr = rels + [rel]
                    label = 0 if is_redundant_prefix(nn, nr, q) else 1
                    feats = extract_prefix_features(kg, nn, nr, q)
                    samples.append((feats, label))
                    visited_cap += 1
                    if visited_cap >= 80:
                        break
                    if label == 1 or len(nr) < max_d:
                        stack.append((nn, nr))

        pos = sum(1 for _, y in samples if y == 1)
        neg = len(samples) - pos
        self.pos_count = pos
        self.neg_count = neg
        if pos == 0 or neg == 0:
            return
        w_pos = len(samples) / (2.0 * pos)
        w_neg = len(samples) / (2.0 * neg)

        for _ in range(epochs):
            gw = [0.0] * 6
            gb = 0.0
            for x, y in samples:
                p = self.predict_proba(x)
                sw = w_pos if y == 1 else w_neg
                diff = sw * (p - y)
                for i in range(6):
                    gw[i] += diff * x[i]
                gb += diff
            inv_n = 1.0 / len(samples)
            for i in range(6):
                self.weights[i] -= lr * (gw[i] * inv_n + l2 * self.weights[i])
            self.bias -= lr * (gb * inv_n)


def format_evidence_chain(kg: KnowledgeGraph, path_nodes: List[str], path_rels: List[str]) -> List[Dict[str, str]]:
    steps = []
    for i, rel in enumerate(path_rels):
        src = path_nodes[i]
        dst = path_nodes[i + 1]
        steps.append(
            {
                "step": str(i + 1),
                "src_id": src,
                "src_label": kg.nodes[src]["label"],
                "relation": rel,
                "dst_id": dst,
                "dst_label": kg.nodes[dst]["label"],
            }
        )
    return steps


def search_bfs(kg: KnowledgeGraph, q: Dict[str, Any], max_expansions: int = 450) -> Dict[str, Any]:
    t0 = time.perf_counter()
    target_hops = int(q["hops"])
    queue: List[Tuple[List[str], List[str]]] = [([q["start_node"]], [])]
    head = 0
    expansions = 0
    redundant = 0
    trace: List[Dict[str, Any]] = []

    while head < len(queue) and expansions < max_expansions:
        nodes, rels = queue[head]
        head += 1
        if is_valid_goal(kg, nodes, rels, q):
            dt_ms = (time.perf_counter() - t0) * 1000.0
            return {
                "algorithm": "BFS",
                "found": True,
                "correct": nodes[-1] == q["gold_node"],
                "answer_node": nodes[-1],
                "answer_label": kg.nodes[nodes[-1]]["label"],
                "hops": len(rels),
                "expansions": expansions,
                "redundant": redundant,
                "latency_ms": round(dt_ms, 3),
                "evidence_chain": format_evidence_chain(kg, nodes, rels),
                "trace_sample": trace[:12],
            }
        expansions += 1
        if rels and is_redundant_prefix(nodes, rels, q):
            redundant += 1
        if len(trace) < 12:
            trace.append({"depth": len(rels), "node": nodes[-1], "rel": rels[-1] if rels else "START", "redundant": bool(rels and is_redundant_prefix(nodes, rels, q))})
        if len(rels) >= target_hops:
            continue
        for rel, nxt in kg.neighbors(nodes[-1]):
            if nxt in nodes:
                continue
            queue.append((nodes + [nxt], rels + [rel]))

    dt_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "algorithm": "BFS",
        "found": False,
        "correct": False,
        "answer_node": None,
        "answer_label": "未在预算内找到合法证据",
        "hops": 0,
        "expansions": expansions,
        "redundant": redundant,
        "latency_ms": round(dt_ms, 3),
        "evidence_chain": [],
        "trace_sample": trace[:12],
    }


def search_astar(
    kg: KnowledgeGraph,
    q: Dict[str, Any],
    weights: Optional[List[float]] = None,
    classifier: Optional[LogisticPathClassifier] = None,
    classifier_alpha: float = 0.26,
    max_expansions: int = 450,
    fault_injection: bool = False,
    algo_name: str = "A*",
) -> Dict[str, Any]:
    t0 = time.perf_counter()
    w = weights if weights is not None else DEFAULT_MANUAL_WEIGHTS
    target_hops = int(q["hops"])
    # min-heap items: (f, -q_score, seq, nodes, rels)
    counter = 0
    heap: List[Tuple[int, float, int, List[str], List[str]]] = [(target_hops, 0.0, counter, [q["start_node"]], [])]
    expansions = 0
    redundant = 0
    trace: List[Dict[str, Any]] = []
    blocked_events: List[str] = []

    while heap and expansions < max_expansions:
        f_val, neg_q, _, nodes, rels = heapq.heappop(heap)
        if is_valid_goal(kg, nodes, rels, q):
            dt_ms = (time.perf_counter() - t0) * 1000.0
            return {
                "algorithm": algo_name,
                "found": True,
                "correct": nodes[-1] == q["gold_node"],
                "answer_node": nodes[-1],
                "answer_label": kg.nodes[nodes[-1]]["label"],
                "hops": len(rels),
                "expansions": expansions,
                "redundant": redundant,
                "latency_ms": round(dt_ms, 3),
                "evidence_chain": format_evidence_chain(kg, nodes, rels),
                "trace_sample": trace[:12],
                "fault_injection": fault_injection,
                "blocked_events": blocked_events,
            }
        expansions += 1
        is_red = bool(rels and is_redundant_prefix(nodes, rels, q))
        if is_red:
            redundant += 1
        if len(trace) < 12:
            trace.append(
                {
                    "depth": len(rels),
                    "node": nodes[-1],
                    "rel": rels[-1] if rels else "START",
                    "score": round(-neg_q, 4),
                    "redundant": is_red,
                }
            )
        if len(rels) >= target_hops:
            continue
        for rel, nxt in kg.neighbors(nodes[-1]):
            if nxt in nodes:
                continue
            nn = nodes + [nxt]
            nr = rels + [rel]
            g = len(nr)
            h0 = max(0, target_hops - g)
            feats = extract_prefix_features(kg, nn, nr, q)
            q_score = dot(w, feats)
            if classifier is not None:
                q_score += classifier_alpha * classifier.predict_proba(feats)
            # Fault injection: give irrelevant branch artificial +5.0 score to simulate hallucinated scorer
            if fault_injection and is_redundant_prefix(nn, nr, q):
                q_score += 5.0
                if len(blocked_events) < 3:
                    blocked_events.append(f"故障注入诱导分支 {nr[-1]} -> {nxt} (人为加分+5.0，仍受终点规则约束拦截)")
            counter += 1
            heapq.heappush(heap, (g + h0, -q_score, counter, nn, nr))

    dt_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "algorithm": algo_name,
        "found": False,
        "correct": False,
        "answer_node": None,
        "answer_label": "预算耗尽（专家规则已拦截无依据输出）" if fault_injection else "未在预算内找到合法证据",
        "hops": 0,
        "expansions": expansions,
        "redundant": redundant,
        "latency_ms": round(dt_ms, 3),
        "evidence_chain": [],
        "trace_sample": trace[:12],
        "fault_injection": fault_injection,
        "blocked_events": blocked_events,
    }


class MCTSNode:
    __slots__ = ("nodes", "rels", "parent", "children", "untried", "visits", "value")

    def __init__(self, nodes: List[str], rels: List[str], untried: List[Tuple[str, str]], parent: Optional["MCTSNode"] = None) -> None:
        self.nodes = nodes
        self.rels = rels
        self.parent = parent
        self.children: List[MCTSNode] = []
        self.untried = untried
        self.visits = 0
        self.value = 0.0


def search_mcts(kg: KnowledgeGraph, q: Dict[str, Any], simulations: int = 120, seed: int = 42) -> Dict[str, Any]:
    t0 = time.perf_counter()
    rng = random.Random(seed)
    target_hops = int(q["hops"])
    rel_tpl: List[str] = q["relation_template"]

    root_untried = list(kg.neighbors(q["start_node"]))
    root = MCTSNode([q["start_node"]], [], root_untried)
    expansions = 0  # newly created tree nodes
    redundant = 0
    trace: List[Dict[str, Any]] = []

    def legal_actions(nodes: List[str], rels: List[str]) -> List[Tuple[str, str]]:
        if len(rels) >= target_hops:
            return []
        return [(r, nxt) for r, nxt in kg.neighbors(nodes[-1]) if nxt not in nodes]

    def uct_select(node: MCTSNode) -> MCTSNode:
        c = math.sqrt(2.0)
        log_parent = math.log(max(1, node.visits))
        best = node.children[0]
        best_score = -1e9
        for ch in node.children:
            if ch.visits == 0:
                return ch
            score = (ch.value / ch.visits) + c * math.sqrt(log_parent / ch.visits)
            if score > best_score:
                best_score = score
                best = ch
        return best

    for _ in range(simulations):
        node = root
        # Selection
        while not node.untried and node.children:
            node = uct_select(node)

        # Expansion
        if node.untried and len(node.rels) < target_hops:
            idx = rng.randrange(len(node.untried))
            rel, nxt = node.untried.pop(idx)
            nn = node.nodes + [nxt]
            nr = node.rels + [rel]
            child = MCTSNode(nn, nr, legal_actions(nn, nr), parent=node)
            node.children.append(child)
            node = child
            expansions += 1
            is_red = is_redundant_prefix(nn, nr, q)
            if is_red:
                redundant += 1
            if len(trace) < 12:
                trace.append({"depth": len(nr), "node": nxt, "rel": rel, "redundant": is_red})

            if is_valid_goal(kg, nn, nr, q):
                dt_ms = (time.perf_counter() - t0) * 1000.0
                return {
                    "algorithm": f"MCTS-{simulations}",
                    "found": True,
                    "correct": nxt == q["gold_node"],
                    "answer_node": nxt,
                    "answer_label": kg.nodes[nxt]["label"],
                    "hops": len(nr),
                    "expansions": expansions,
                    "redundant": redundant,
                    "simulations": simulations,
                    "latency_ms": round(dt_ms, 3),
                    "evidence_chain": format_evidence_chain(kg, nn, nr),
                    "trace_sample": trace[:12],
                }

        # Rollout
        r_nodes = list(node.nodes)
        r_rels = list(node.rels)
        while len(r_rels) < target_hops:
            acts = legal_actions(r_nodes, r_rels)
            if not acts:
                break
            rel, nxt = rng.choice(acts)
            r_nodes.append(nxt)
            r_rels.append(rel)
            if is_valid_goal(kg, r_nodes, r_rels, q):
                dt_ms = (time.perf_counter() - t0) * 1000.0
                return {
                    "algorithm": f"MCTS-{simulations}",
                    "found": True,
                    "correct": r_nodes[-1] == q["gold_node"],
                    "answer_node": r_nodes[-1],
                    "answer_label": kg.nodes[r_nodes[-1]]["label"],
                    "hops": len(r_rels),
                    "expansions": expansions,
                    "redundant": redundant,
                    "simulations": simulations,
                    "latency_ms": round(dt_ms, 3),
                    "evidence_chain": format_evidence_chain(kg, r_nodes, r_rels),
                    "trace_sample": trace[:12],
                }

        # Small partial reward based on relation position hits
        hits = sum(1 for i, r in enumerate(r_rels) if i < len(rel_tpl) and r == rel_tpl[i])
        reward = 0.25 * (hits / max(1, target_hops))

        # Backprop
        cur: Optional[MCTSNode] = node
        while cur is not None:
            cur.visits += 1
            cur.value += reward
            cur = cur.parent

    dt_ms = (time.perf_counter() - t0) * 1000.0
    return {
        "algorithm": f"MCTS-{simulations}",
        "found": False,
        "correct": False,
        "answer_node": None,
        "answer_label": f"MCTS {simulations}次模拟未命中完整证据链",
        "hops": 0,
        "expansions": expansions,
        "redundant": redundant,
        "simulations": simulations,
        "latency_ms": round(dt_ms, 3),
        "evidence_chain": [],
        "trace_sample": trace[:12],
    }


def optimize_astar_ga(
    kg: KnowledgeGraph,
    val_questions: List[Dict[str, Any]],
    pop_size: int = 14,
    generations: int = 12,
    seed: int = 2026,
) -> Dict[str, Any]:
    """Real genetic algorithm optimization over 6 A* tie-break weights."""
    rng = random.Random(seed)
    population: List[List[float]] = [list(DEFAULT_MANUAL_WEIGHTS)]
    for _ in range(pop_size - 1):
        population.append([rng.uniform(-1.0, 1.0) for _ in range(6)])

    def fitness(w: List[float]) -> Tuple[float, float, float]:
        ok = 0
        exps = 0
        hops = 0
        for q in val_questions:
            res = search_astar(kg, q, weights=w, max_expansions=450)
            if res["correct"]:
                ok += 1
                hops += res["hops"]
            exps += res["expansions"]
        n = max(1, len(val_questions))
        acc = ok / n
        avg_exp = exps / n
        avg_hop = hops / max(1, ok)
        score = acc - 0.0018 * avg_exp - 0.002 * avg_hop
        return score, acc, avg_exp

    history: List[Dict[str, float]] = []
    best_w = list(DEFAULT_MANUAL_WEIGHTS)
    best_score = -1e9

    for gen in range(generations):
        scored = []
        for w in population:
            sc, acc, avg_exp = fitness(w)
            scored.append((sc, acc, avg_exp, w))
        scored.sort(key=lambda x: x[0], reverse=True)
        if scored[0][0] > best_score:
            best_score = scored[0][0]
            best_w = list(scored[0][3])
        history.append(
            {
                "generation": gen + 1,
                "best_fitness": round(scored[0][0], 5),
                "best_acc": round(scored[0][1], 4),
                "best_avg_exp": round(scored[0][2], 3),
            }
        )
        # Elitism: keep top 4
        elites = [list(item[3]) for item in scored[:4]]
        next_pop = list(elites)
        while len(next_pop) < pop_size:
            p1 = rng.choice(elites)
            p2 = rng.choice(elites)
            child = []
            for d in range(6):
                g = p1[d] if rng.random() < 0.5 else p2[d]
                if rng.random() < 0.3:
                    g += rng.gauss(0.0, 0.22)
                child.append(max(-1.0, min(1.0, g)))
            next_pop.append(child)
        population = next_pop

    return {
        "best_weights": [round(x, 4) for x in best_w],
        "best_fitness": round(best_score, 5),
        "history": history,
    }
