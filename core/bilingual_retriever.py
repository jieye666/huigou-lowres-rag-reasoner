# -*- coding: utf-8 -*-
"""Cross-lingual bilingual contrastive retriever + Okapi BM25 + RRF fusion.

Integrates:
- Report 1: Okapi BM25 (k1=1.5, b=0.75) + Reciprocal Rank Fusion (k=60)
- Report 5: Asymmetric Swahili->Chinese subcategory contrastive projection encoder
  using character 3-gram (plus optional 2-gram fallback for noisy/paraphrase drift)
  trained with cross-entropy contrastive loss over 17 subcategory coordinates.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple


def char_ngrams(text: str, n: int = 3) -> List[str]:
    cleaned = re.sub(r"\s+", " ", text.strip().lower())
    if len(cleaned) < n:
        return [cleaned] if cleaned else []
    return [cleaned[i : i + n] for i in range(len(cleaned) - n + 1)]


def mixed_tokenize(text: str) -> List[str]:
    """Chinese unigrams/bigrams + ASCII alphanumeric words for BM25."""
    s = text.lower()
    tokens: List[str] = []
    # ASCII words/numbers
    tokens.extend(re.findall(r"[a-z0-9]+", s))
    # Chinese characters (unigram + bigram)
    zh_runs = re.findall(r"[\u4e00-\u9fff]+", s)
    for run in zh_runs:
        tokens.extend(list(run))
        tokens.extend(run[i : i + 2] for i in range(len(run) - 1))
    return tokens


class OkapiBM25:
    """Dependency-free Okapi BM25 sparse retriever (k1=1.5, b=0.75)."""

    def __init__(self, docs: List[str], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1 = k1
        self.b = b
        self.tokenized = [mixed_tokenize(d) for d in docs]
        self.doc_lens = [len(t) for t in self.tokenized]
        self.avgdl = sum(self.doc_lens) / max(1, len(self.doc_lens))
        self.tfs = [Counter(t) for t in self.tokenized]
        df: Counter[str] = Counter()
        for tf in self.tfs:
            for term in tf:
                df[term] += 1
        n_docs = len(docs)
        self.idf = {
            term: math.log((n_docs - freq + 0.5) / (freq + 0.5) + 1.0)
            for term, freq in df.items()
        }

    def score_all(self, query: str) -> List[float]:
        q_tokens = mixed_tokenize(query)
        scores = []
        for idx, tf in enumerate(self.tfs):
            dl = self.doc_lens[idx]
            norm = self.k1 * (1.0 - self.b + self.b * dl / max(1e-9, self.avgdl))
            s = 0.0
            for t in q_tokens:
                if t in tf:
                    f = tf[t]
                    s += self.idf.get(t, 0.0) * (f * (self.k1 + 1.0)) / (f + norm)
            scores.append(s)
        return scores


class BilingualContrastiveEncoder:
    """Lightweight asymmetric Swahili -> Chinese subcategory projection encoder.

    Doc side: fixed 17-dim one-hot subcategory basis e(c).
    Query side: L2-normalized char n-gram vector phi(x), projected via W^T phi(x).
    Trained with full-batch cross-entropy contrastive loss (1 positive + 16 negatives).
    """

    def __init__(
        self,
        subcat_ids: List[str],
        train_pairs: List[Tuple[str, str]],
        use_bigrams: bool = False,
        lr: float = 0.1,
        steps: int = 200,
    ) -> None:
        self.subcat_ids = list(subcat_ids)
        self.subcat_index = {sc: i for i, sc in enumerate(self.subcat_ids)}
        self.use_bigrams = use_bigrams

        vocab_set = set()
        for phrase, _ in train_pairs:
            for g in self._extract_grams(phrase):
                vocab_set.add(g)
        self.vocab = sorted(vocab_set)
        self.vocab_index = {g: i for i, g in enumerate(self.vocab)}
        self.dim_in = len(self.vocab)
        self.dim_out = len(self.subcat_ids)

        # Weight matrix W: shape [dim_in][dim_out], zero-initialized
        self.W: List[List[float]] = [[0.0] * self.dim_out for _ in range(self.dim_in)]
        self.loss_history: List[float] = []
        self._train(train_pairs, lr=lr, steps=steps)

    def _extract_grams(self, phrase: str) -> List[str]:
        grams = [f"3:{g}" for g in char_ngrams(phrase, 3)]
        if self.use_bigrams:
            grams.extend(f"2:{g}" for g in char_ngrams(phrase, 2))
        return grams

    def encode_features(self, phrase: str) -> Tuple[List[float], int]:
        vec = [0.0] * self.dim_in
        hits = 0
        for g in self._extract_grams(phrase):
            idx = self.vocab_index.get(g)
            if idx is not None:
                if vec[idx] == 0.0:
                    vec[idx] = 1.0
                    hits += 1
        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0.0:
            vec = [v / norm for v in vec]
        return vec, hits

    def _logits_from_vec(self, vec: List[float]) -> List[float]:
        out = [0.0] * self.dim_out
        for i, v in enumerate(vec):
            if v == 0.0:
                continue
            row = self.W[i]
            for j in range(self.dim_out):
                out[j] += v * row[j]
        return out

    def project(self, phrase: str) -> Dict[str, Any]:
        vec, hit_count = self.encode_features(phrase)
        logits = self._logits_from_vec(vec)
        return {
            "vector": vec,
            "logits": logits,
            "hit_grams": hit_count,
            "total_grams": len(self._extract_grams(phrase)),
            "coverage": round(hit_count / max(1, len(self._extract_grams(phrase))), 4),
        }

    def _train(self, train_pairs: List[Tuple[str, str]], lr: float, steps: int) -> None:
        encoded = []
        for phrase, sc in train_pairs:
            vec, _ = self.encode_features(phrase)
            encoded.append((vec, self.subcat_index[sc]))

        for step in range(steps):
            grads = [[0.0] * self.dim_out for _ in range(self.dim_in)]
            total_loss = 0.0
            for vec, target in encoded:
                logits = self._logits_from_vec(vec)
                m = max(logits)
                exps = [math.exp(x - m) for x in logits]
                s = sum(exps)
                probs = [e / s for e in exps]
                total_loss += math.log(s) + m - logits[target]
                for i, v in enumerate(vec):
                    if v == 0.0:
                        continue
                    g_row = grads[i]
                    for j in range(self.dim_out):
                        diff = probs[j] - (1.0 if j == target else 0.0)
                        g_row[j] += v * diff

            for i in range(self.dim_in):
                w_row = self.W[i]
                g_row = grads[i]
                for j in range(self.dim_out):
                    w_row[j] -= lr * g_row[j]

            if step in (0, 49, 99, 149, steps - 1):
                self.loss_history.append(round(total_loss, 4))

    def param_count(self) -> int:
        return self.dim_in * self.dim_out

    def class_prototypes(self, train_pairs: List[Tuple[str, str]]) -> Dict[str, List[float]]:
        """Base-class logit prototypes used by FeatureDistributionCalibrator."""
        protos: Dict[str, List[float]] = {}
        for phrase, sc in train_pairs:
            protos[sc] = self.project(phrase)["logits"]
        return protos


def rrf_fuse(rankings: List[List[str]], k: int = 60) -> Dict[str, float]:
    """Reciprocal Rank Fusion over multiple ranked SKU ID lists."""
    scores: Dict[str, float] = {}
    for rank_list in rankings:
        for idx, doc_id in enumerate(rank_list, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + idx)
    return scores


class ParsedLowResQuery:
    """Structured parse result for a Swahili/mixed pricing query."""

    def __init__(
        self,
        raw_query: str,
        brand: Optional[str],
        phrase: str,
        price_intent: str,
        target_field: str,
    ) -> None:
        self.raw_query = raw_query
        self.brand = brand
        self.phrase = phrase
        self.price_intent = price_intent
        self.target_field = target_field


def parse_lowres_query(query: str, known_brands: List[str]) -> ParsedLowResQuery:
    """Extract brand, category phrase, and price intent from Swahili or mixed query."""
    text = query.strip()
    lower = text.lower()

    # Price intent detection
    if any(k in lower for k in ["awali", "zamani", "原价", "original"]):
        intent, field = "awali", "original_price"
    else:
        intent, field = "sasa", "final_price"

    # Brand extraction: prefer parenthesized token, then scan known brands
    brand: Optional[str] = None
    m_paren = re.search(r"\(([^)]+)\)", text)
    if m_paren:
        cand = m_paren.group(1).strip()
        for kb in known_brands:
            if kb.lower() == cand.lower():
                brand = kb
                break
        if brand is None:
            brand = cand
    else:
        for kb in sorted(known_brands, key=len, reverse=True):
            if re.search(rf"\b{re.escape(kb.lower())}\b", lower):
                brand = kb
                break

    # Extract category phrase from Swahili template: "Bei ya <intent> ya <phrase> (<brand>) ..."
    m_tpl = re.search(
        r"bei\s+ya\s+(?:sasa|leo|awali|zamani)\s+ya\s+(.+?)(?:\s*\([^)]*\)|\s+ni\s+yuan|\s*\?|$)",
        lower,
    )
    if m_tpl:
        phrase = m_tpl.group(1).strip()
    else:
        # Fallback: strip brand token and common question words
        cleaned = re.sub(r"\([^)]*\)", " ", lower)
        if brand:
            cleaned = re.sub(re.escape(brand.lower()), " ", cleaned)
        for stop in ["bei", "ya", "ni", "yuan", "ngapi", "sasa", "awali", "leo", "zamani", "?"]:
            cleaned = re.sub(rf"\b{stop}\b", " ", cleaned)
        phrase = re.sub(r"\s+", " ", cleaned).strip()

    return ParsedLowResQuery(text, brand, phrase, intent, field)


class HybridBilingualRetriever:
    """Combines brand recall, BM25 sparse retrieval, contrastive reranking, and RRF."""

    def __init__(self, catalog: List[Dict[str, Any]], lexicon: Dict[str, Any], use_bigrams: bool = False) -> None:
        self.catalog = catalog
        self.subcat_ids = [p["subcategory"] for p in lexicon["pairs"]]
        self.train_pairs = [(p["sw_base"], p["subcategory"]) for p in lexicon["pairs"]]
        self.subcat_zh = {p["subcategory"]: p["zh_name"] for p in lexicon["pairs"]}
        self.known_brands = sorted({s["brand"] for s in catalog})

        self.encoder = BilingualContrastiveEncoder(
            subcat_ids=self.subcat_ids,
            train_pairs=self.train_pairs,
            use_bigrams=use_bigrams,
            lr=0.1,
            steps=200,
        )
        doc_texts = [
            f"{s['brand']} {s['subcategory_zh']} {s['title']} {s['parent_category_zh']}"
            for s in catalog
        ]
        self.bm25 = OkapiBM25(doc_texts)
        self.sku_map = {s["sku_id"]: s for s in catalog}

    def initial_brand_recall(
        self,
        brand: Optional[str],
        top_k: int = 3,
        strict_brand: bool = False,
    ) -> List[Dict[str, Any]]:
        """Brand-first recall. When strict_brand=True, do not pad single-SKU brands with other brands."""
        b_low = (brand or "").strip().lower()
        exact = [sku for sku in self.catalog if b_low and sku["brand"].lower() == b_low]
        if strict_brand and exact:
            return exact[:top_k] if top_k > 0 else exact
        scored = []
        for idx, sku in enumerate(self.catalog):
            match = 1 if b_low and sku["brand"].lower() == b_low else 0
            scored.append((match, -idx, sku))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return [x[2] for x in scored[:top_k]]

    def monolingual_bm25_topk(self, query: str, top_k: int = 3) -> List[Dict[str, Any]]:
        scores = self.bm25.score_all(query)
        order = sorted(range(len(self.catalog)), key=lambda i: (scores[i], -i), reverse=True)
        return [self.catalog[i] for i in order[:top_k]]

    def score_subcategories(self, phrase: str) -> Tuple[List[float], Dict[str, Any]]:
        proj = self.encoder.project(phrase)
        return proj["logits"], proj

    def rerank_candidates(
        self,
        candidates: List[Dict[str, Any]],
        subcat_scores: List[float],
    ) -> List[Dict[str, Any]]:
        idx_map = self.encoder.subcat_index
        ranked = []
        for pos, sku in enumerate(candidates):
            sc_score = subcat_scores[idx_map[sku["subcategory"]]]
            ranked.append((sc_score, -pos, sku))
        ranked.sort(key=lambda x: (x[0], x[1]), reverse=True)
        out = []
        for sc_score, _, sku in ranked:
            item = dict(sku)
            item["subcat_score"] = round(sc_score, 4)
            out.append(item)
        return out

    def hybrid_rrf_search(self, query: str, phrase: str, top_k: int = 5) -> List[Dict[str, Any]]:
        bm25_scores = self.bm25.score_all(query)
        bm25_order = [self.catalog[i]["sku_id"] for i in sorted(range(len(self.catalog)), key=lambda i: bm25_scores[i], reverse=True)]
        logits, _ = self.score_subcategories(phrase)
        idx_map = self.encoder.subcat_index
        dense_order = [
            s["sku_id"]
            for s in sorted(self.catalog, key=lambda x: logits[idx_map[x["subcategory"]]], reverse=True)
        ]
        fused = rrf_fuse([bm25_order, dense_order], k=60)
        ordered = sorted(fused.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
        res = []
        for sku_id, score in ordered:
            item = dict(self.sku_map[sku_id])
            item["rrf_score"] = round(score, 5)
            item["subcat_score"] = round(logits[idx_map[item["subcategory"]]], 4)
            res.append(item)
        return res
