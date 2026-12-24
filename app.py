# -*- coding: utf-8 -*-
"""Flask backend for the HuiGou Low-Resource RAG Reasoning System (Track C)."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

from flask import Flask, jsonify, render_template, request

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from core.data_loader import DATA_DIR, load_json, save_json
from core.pipeline import TrackCReasoningSystem

app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["JSON_AS_ASCII"] = False

# Lazy-loaded global system instance
SYSTEM = TrackCReasoningSystem(use_bigrams=True)
MULTIHOP_DATA = load_json("multihop_qa_benchmark.json")
LOWRES_DATA = load_json("lowres_qa_benchmark.json")
AFTERSALES_CASES = load_json("aftersales_cases.json")
SYSTEM.ensure_kg_models(MULTIHOP_DATA)


def _load_experiment_results() -> Dict[str, Any]:
    path = ROOT / "results" / "experiment_results.json"
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _load_human_eval() -> List[Dict[str, Any]]:
    path = DATA_DIR / "human_eval_records.json"
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


@app.route("/")
def index() -> str:
    return render_template("index.html")


@app.route("/api/meta", methods=["GET"])
def api_meta() -> Any:
    sample_swahili = [
        {"label": "绿联电脑包到手价 (原词)", "query": "Bei ya sasa ya begi la kompyuta (UGREEN) ni yuan ngapi?", "tag": "base"},
        {"label": "绿联电脑包原价 (改写)", "query": "Bei ya awali ya mkoba wa kompyuta (UGREEN) ni yuan ngapi?", "tag": "paraphrase"},
        {"label": "漫步者耳机到手价 (难改写)", "query": "Bei ya sasa ya hedifoni (Edifier) ni yuan ngapi?", "tag": "ood"},
        {"label": "绿联充电器拼写噪声", "query": "Bei ya sasa ya chaja y simu (UGREEN) ni yuan ngapi?", "tag": "noisy"},
        {"label": "倍思拓展坞原价 (同价易混)", "query": "Bei ya awali ya kituo cha uunganisho (Baseus) ni yuan ngapi?", "tag": "collision"},
        {"label": "完全未登录词 (应拒答)", "query": "Bei ya sasa ya kifaa kisichojulikana (UGREEN) ni yuan ngapi?", "tag": "abstain"},
    ]
    sample_multihop = [
        q
        for q in MULTIHOP_DATA["questions"]
        if q["hops"] in (2, 3, 4)
    ]
    # Pick a balanced showcase of 2/3/4-hop questions
    picked: List[Dict[str, Any]] = []
    for h in (4, 3, 2):
        for q in sample_multihop:
            if q["hops"] == h and len([x for x in picked if x["hops"] == h]) < 4:
                picked.append(q)

    return jsonify(
        {
            "catalog_stats": {
                "skus": len(SYSTEM.bundle.catalog),
                "brands": len(SYSTEM.bundle.brand_set()),
                "subcategories": len(SYSTEM.bundle.subcat_map),
                "orders": len(SYSTEM.bundle.orders),
                "rules": len(SYSTEM.bundle.platform_rules),
            },
            "kg_stats": SYSTEM.kg.stats(),
            "encoder_params": SYSTEM.retriever.encoder.param_count(),
            "encoder_vocab": SYSTEM.retriever.encoder.dim_in,
            "sample_swahili": sample_swahili,
            "sample_multihop": picked,
            "aftersales_cases": AFTERSALES_CASES,
        }
    )


@app.route("/api/lowres/query", methods=["POST"])
def api_lowres_query() -> Any:
    body = request.get_json(silent=True) or {}
    query = str(body.get("query", "")).strip()
    if not query:
        return jsonify({"error": "请输入斯瓦希里语或混合查询语句"}), 400
    use_calibration = bool(body.get("use_calibration", True))
    simulate_field_swap = bool(body.get("simulate_field_swap", False))
    top_k = max(1, min(6, int(body.get("top_k", 3))))
    result = SYSTEM.answer_lowres_query(
        query=query,
        top_k=top_k,
        use_calibration=use_calibration,
        simulate_field_swap=simulate_field_swap,
    )
    return jsonify(result)


@app.route("/api/kg/search", methods=["POST"])
def api_kg_search() -> Any:
    body = request.get_json(silent=True) or {}
    qid = str(body.get("question_id", "")).strip()
    algo = str(body.get("algorithm", "astar_ga")).strip()
    fault_injection = bool(body.get("fault_injection", False))
    compare_all = bool(body.get("compare_all", True))

    q = next((x for x in MULTIHOP_DATA["questions"] if x["id"] == qid), None)
    if not q:
        return jsonify({"error": f"未找到问题 {qid}"}), 404

    primary = SYSTEM.run_kg_query(q, algo, fault_injection=fault_injection)
    comparisons: List[Dict[str, Any]] = []
    if compare_all:
        for a in ("bfs", "astar_fixed", "astar_ga", "astar_clf", "mcts_120", "mcts_350"):
            r = SYSTEM.run_kg_query(q, a, fault_injection=False)
            comparisons.append(
                {
                    "id": a,
                    "algorithm": r["algorithm"],
                    "found": r["found"],
                    "correct": r["correct"],
                    "hops": r["hops"],
                    "expansions": r["expansions"],
                    "redundant": r["redundant"],
                    "latency_ms": r["latency_ms"],
                }
            )
    return jsonify({"question": q, "primary": primary, "comparisons": comparisons})


@app.route("/api/aftersales/arbitrate", methods=["POST"])
def api_aftersales_arbitrate() -> Any:
    body = request.get_json(silent=True) or {}
    order_id = str(body.get("order_id", "")).strip()
    try:
        res = SYSTEM.arbitrate(order_id)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 404
    return jsonify(res)


@app.route("/api/benchmarks", methods=["GET"])
def api_benchmarks() -> Any:
    data = _load_experiment_results()
    if not data:
        return jsonify({"error": "尚未生成实验结果，请先运行 python scripts/run_experiments.py"}), 404
    return jsonify(data)


@app.route("/api/human-eval", methods=["GET", "POST"])
def api_human_eval() -> Any:
    records = _load_human_eval()
    if request.method == "POST":
        body = request.get_json(silent=True) or {}
        try:
            relevance = int(body.get("relevance", 0))
            traceability = int(body.get("traceability", 0))
            fluency = int(body.get("fluency", 0))
            safety = int(body.get("safety", 0))
        except (TypeError, ValueError):
            return jsonify({"error": "评分必须为 1-5 整数"}), 400
        for score in (relevance, traceability, fluency, safety):
            if not (1 <= score <= 5):
                return jsonify({"error": "各维度评分范围为 1 至 5 分"}), 400

        entry = {
            "id": f"HE-{int(time.time() * 1000)}",
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "annotator": str(body.get("annotator", "匿名评审")).strip() or "匿名评审",
            "sample_query": str(body.get("sample_query", "")).strip()[:200],
            "relevance": relevance,
            "traceability": traceability,
            "fluency": fluency,
            "safety": safety,
            "comment": str(body.get("comment", "")).strip()[:300],
        }
        records.append(entry)
        save_json("human_eval_records.json", records)

    # Compute live summary averages
    count = len(records)
    if count > 0:
        summary = {
            "count": count,
            "avg_relevance": round(sum(r["relevance"] for r in records) / count, 2),
            "avg_traceability": round(sum(r["traceability"] for r in records) / count, 2),
            "avg_fluency": round(sum(r["fluency"] for r in records) / count, 2),
            "avg_safety": round(sum(r["safety"] for r in records) / count, 2),
        }
        summary["avg_overall"] = round(
            (summary["avg_relevance"] + summary["avg_traceability"] + summary["avg_fluency"] + summary["avg_safety"]) / 4.0,
            2,
        )
    else:
        summary = {
            "count": 0,
            "avg_relevance": 0.0,
            "avg_traceability": 0.0,
            "avg_fluency": 0.0,
            "avg_safety": 0.0,
            "avg_overall": 0.0,
        }
    return jsonify({"summary": summary, "records": list(reversed(records))})


@app.route("/api/human-eval/clear", methods=["POST"])
def api_human_eval_clear() -> Any:
    save_json("human_eval_records.json", [])
    return jsonify({"ok": True})


if __name__ == "__main__":
    print("HuiGou Track C Low-Resource RAG Reasoning System running at http://127.0.0.1:5050")
    app.run(host="127.0.0.1", port=5050, debug=False)
